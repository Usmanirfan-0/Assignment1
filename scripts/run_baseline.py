"""
Baseline benchmark runner.

Runs the baseline prover on a curated set of TPTP FOF problems plus our local
examples, with a per-problem wall-clock budget. Emits:
  - results/baseline_<timestamp>.csv  -- one row per problem
  - a console summary (counts, mean/median/p95 timings, expansions)

Usage:
    python3 -m scripts.run_baseline                 # default budget 1000 ms
    python3 -m scripts.run_baseline --timeout 2000
    python3 -m scripts.run_baseline --pelletier-only
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from src import ast as A
from src.parser import parse_file
from src.prover import Result
from src.prover.baseline import prove_problem


REPO_ROOT = Path(__file__).resolve().parent.parent
TPTP_ROOT = REPO_ROOT / "TPTP-v9.2.1" / "Problems"
EXAMPLES_DIR = REPO_ROOT / "examples"
RESULTS_DIR = REPO_ROOT / "results"

# Pelletier problems live in TPTP/SYN/SYN040+1.p ... SYN075+1.p (with gaps).
PELLETIER_RANGE = (40, 75)


# ---------------------------------------------------------------------------


@dataclass
class Row:
    source: str          # "examples" or "tptp/SYN" etc.
    problem: str         # filename
    conjecture: str      # name of the conjecture in the file
    n_axioms: int        # number of supporting axioms
    result: str          # proved / no_proof / unknown / error
    elapsed_ms: float
    expansions: int


# ---------------------------------------------------------------------------


def collect_pelletier() -> List[Path]:
    """All TPTP/SYN problems whose comments mention 'Pelletier Problem'."""
    syn = TPTP_ROOT / "SYN"
    out: List[Path] = []
    for p in sorted(syn.glob("SYN0*+*.p")):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:600]
        except OSError:
            continue
        if "Pelletier Problem" in head:
            out.append(p)
    return out


def collect_examples() -> List[Path]:
    return sorted(EXAMPLES_DIR.glob("*.p"))


def run_one(path: Path, timeout_ms: int) -> List[Row]:
    """Parse one file, prove every conjecture in it, return one row per."""
    try:
        formulae = parse_file(path)
    except Exception as e:  # noqa: BLE001
        return [
            Row(
                source=path.parent.name,
                problem=path.name,
                conjecture="<parse-error>",
                n_axioms=0,
                result="error",
                elapsed_ms=0.0,
                expansions=0,
            )
        ]

    axioms: List[A.Formula] = []
    conjectures: List[Tuple[str, A.Formula]] = []
    for af in formulae:
        if af.role == "conjecture":
            conjectures.append((af.name, af.formula))
        elif af.role in {"axiom", "hypothesis", "definition", "lemma", "assumption"}:
            axioms.append(af.formula)

    if not conjectures:
        return [
            Row(
                source=path.parent.name,
                problem=path.name,
                conjecture="<no-conjecture>",
                n_axioms=len(axioms),
                result="error",
                elapsed_ms=0.0,
                expansions=0,
            )
        ]

    rows: List[Row] = []
    for name, conj in conjectures:
        try:
            r = prove_problem_fn(axioms, conj, timeout_ms=timeout_ms)
        except Exception as e:  # noqa: BLE001
            rows.append(
                Row(
                    source=path.parent.name,
                    problem=path.name,
                    conjecture=name,
                    n_axioms=len(axioms),
                    result=f"error:{type(e).__name__}",
                    elapsed_ms=0.0,
                    expansions=0,
                )
            )
            continue
        rows.append(
            Row(
                source=path.parent.name,
                problem=path.name,
                conjecture=name,
                n_axioms=len(axioms),
                result=r.result.value,
                elapsed_ms=r.elapsed_ms,
                expansions=r.expansions,
            )
        )
    return rows


# ---------------------------------------------------------------------------


def write_csv(rows: List[Row], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "source",
                "problem",
                "conjecture",
                "n_axioms",
                "result",
                "elapsed_ms",
                "expansions",
            ]
        )
        for r in rows:
            w.writerow(
                [
                    r.source,
                    r.problem,
                    r.conjecture,
                    r.n_axioms,
                    r.result,
                    f"{r.elapsed_ms:.3f}",
                    r.expansions,
                ]
            )


def summarise(rows: List[Row], timeout_ms: int) -> None:
    by_result = {}
    for r in rows:
        by_result.setdefault(r.result, []).append(r)

    n = len(rows)
    print(f"\nBaseline summary  ({n} problems, {timeout_ms} ms budget each)")
    print("-" * 60)
    for k in ("proved", "no_proof", "unknown", "error"):
        bucket = by_result.get(k, [])
        pct = 100 * len(bucket) / n if n else 0
        print(f"  {k:<10} {len(bucket):>4}   ({pct:5.1f}%)")

    proved = by_result.get("proved", [])
    if proved:
        times = [r.elapsed_ms for r in proved]
        exps = [r.expansions for r in proved]
        print("\nOn problems we PROVED:")
        print(
            f"  time_ms     median={statistics.median(times):7.2f}   "
            f"mean={statistics.mean(times):7.2f}   max={max(times):7.2f}"
        )
        print(
            f"  expansions  median={int(statistics.median(exps)):>5}    "
            f"mean={int(statistics.mean(exps)):>5}    max={max(exps):>5}"
        )

    timeouts = by_result.get("unknown", [])
    if timeouts:
        exps = [r.expansions for r in timeouts]
        print("\nOn problems that TIMED OUT:")
        print(
            f"  expansions  median={int(statistics.median(exps)):>5}    "
            f"mean={int(statistics.mean(exps)):>5}    max={max(exps):>5}"
        )
        print(
            "  (every timeout is wasted Tier-4 work — quantifier copies "
            "with no closure)"
        )


# ---------------------------------------------------------------------------


def main(argv: Optional[Iterable[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Baseline benchmark runner")
    p.add_argument("--timeout", type=int, default=1000, help="Per-problem budget (ms)")
    p.add_argument(
        "--pelletier-only",
        action="store_true",
        help="Skip the local examples; just run Pelletier problems from TPTP/SYN",
    )
    p.add_argument(
        "--max-problems",
        type=int,
        default=None,
        help="Cap total number of problems (useful for quick smoke-runs)",
    )
    p.add_argument(
        "--algo",
        choices=("baseline", "improved"),
        default="baseline",
        help="Which prover to run (default: baseline)",
    )
    args = p.parse_args(argv)

    prove_fn = (
        prove_problem_improved if args.algo == "improved" else prove_problem_baseline
    )

    files: List[Path] = []
    if not args.pelletier_only:
        files.extend(collect_examples())
    files.extend(collect_pelletier())

    if args.max_problems is not None:
        files = files[: args.max_problems]

    print(f"Running {args.algo} on {len(files)} problem files...")

    all_rows: List[Row] = []
    t0 = time.monotonic()
    for i, f in enumerate(files, start=1):
        print(f"  [{i:>3}/{len(files)}] {f.parent.name}/{f.name}", flush=True)
        for row in run_one(f, args.timeout, prove_fn):
            all_rows.append(row)
            print(
                f"        -> {row.conjecture[:30]:<30} {row.result:<9} "
                f"{row.elapsed_ms:7.1f} ms  {row.expansions} exp",
                flush=True,
            )
    wall = time.monotonic() - t0

    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"{args.algo}_{stamp}.csv"
    write_csv(all_rows, out_path)

    summarise(all_rows, args.timeout)
    print(f"\nWall time: {wall:.1f} s")
    print(f"CSV: {out_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
