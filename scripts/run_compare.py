"""
Comparative benchmark: baseline vs improved.

Runs both algorithms on the same problem set with the same per-problem
budget, then prints a paired summary plus the per-problem deltas.

Usage:
    python3 -m scripts.run_compare                 # default 1000 ms budget
    python3 -m scripts.run_compare --timeout 200
    python3 -m scripts.run_compare --max-problems 30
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
from src.prover.baseline import prove_problem as prove_baseline
from src.prover.improved import prove_problem as prove_improved


REPO_ROOT = Path(__file__).resolve().parent.parent
# After cleanup, TPTP problems live directly under SYN/ at the project root
# (no longer inside TPTP-v9.2.1/Problems/). The fall-backs below let the
# script keep working if either layout is present.
SYN_ROOT_CANDIDATES = [
    REPO_ROOT / "SYN",
    REPO_ROOT / "TPTP-v9.2.1" / "Problems" / "SYN",
]
EXAMPLES_DIR = REPO_ROOT / "examples"
RESULTS_DIR = REPO_ROOT / "results"


@dataclass
class PairRow:
    source: str
    problem: str
    conjecture: str
    n_axioms: int
    base_result: str
    base_elapsed_ms: float
    base_expansions: int
    base_t1: int = 0
    base_t2: int = 0
    base_t3: int = 0
    base_t4a: int = 0
    base_t4b: int = 0
    base_dominant_tier: str = ""
    base_last_tier: str = ""
    impr_result: str = ""
    impr_elapsed_ms: float = 0.0
    impr_expansions: int = 0
    impr_t1: int = 0
    impr_t2: int = 0
    impr_t3: int = 0
    impr_t4a: int = 0
    impr_t4b: int = 0
    impr_dominant_tier: str = ""
    impr_last_tier: str = ""


def collect_pelletier() -> List[Path]:
    """All SYN problems whose comments mention 'Pelletier Problem'."""
    syn = next((p for p in SYN_ROOT_CANDIDATES if p.is_dir()), None)
    if syn is None:
        return []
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
    if not EXAMPLES_DIR.is_dir():
        return []
    return sorted(EXAMPLES_DIR.glob("*.p"))


def split_axioms_conjectures(formulae) -> Tuple[List[A.Formula], List[Tuple[str, A.Formula]]]:
    axioms: List[A.Formula] = []
    conjs: List[Tuple[str, A.Formula]] = []
    for af in formulae:
        if af.role == "conjecture":
            conjs.append((af.name, af.formula))
        elif af.role in {"axiom", "hypothesis", "definition", "lemma", "assumption"}:
            axioms.append(af.formula)
    return axioms, conjs


def run_one(path: Path, timeout_ms: int) -> List[PairRow]:
    try:
        formulae = parse_file(path)
    except Exception:
        return []
    axioms, conjectures = split_axioms_conjectures(formulae)
    if not conjectures:
        return []

    rows: List[PairRow] = []
    for name, conj in conjectures:
        rb = prove_baseline(axioms, conj, timeout_ms=timeout_ms)
        ri = prove_improved(axioms, conj, timeout_ms=timeout_ms)
        rows.append(
            PairRow(
                source=path.parent.name,
                problem=path.name,
                conjecture=name,
                n_axioms=len(axioms),
                base_result=rb.result.value,
                base_elapsed_ms=rb.elapsed_ms,
                base_expansions=rb.expansions,
                base_t1=rb.t1_closures,
                base_t2=rb.t2_applications,
                base_t3=rb.t3_branchings,
                base_t4a=rb.t4a_substitutions,
                base_t4b=rb.t4b_fresh_inventions,
                base_dominant_tier=rb.dominant_tier,
                base_last_tier=rb.last_tier_fired,
                impr_result=ri.result.value,
                impr_elapsed_ms=ri.elapsed_ms,
                impr_expansions=ri.expansions,
                impr_t1=ri.t1_closures,
                impr_t2=ri.t2_applications,
                impr_t3=ri.t3_branchings,
                impr_t4a=ri.t4a_substitutions,
                impr_t4b=ri.t4b_fresh_inventions,
                impr_dominant_tier=ri.dominant_tier,
                impr_last_tier=ri.last_tier_fired,
            )
        )
    return rows


def write_csv(rows: List[PairRow], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "source",
                "problem",
                "conjecture",
                "n_axioms",
                "baseline_result",
                "baseline_elapsed_ms",
                "baseline_expansions",
                "baseline_t1", "baseline_t2", "baseline_t3",
                "baseline_t4a", "baseline_t4b",
                "baseline_dominant_tier", "baseline_last_tier",
                "improved_result",
                "improved_elapsed_ms",
                "improved_expansions",
                "improved_t1", "improved_t2", "improved_t3",
                "improved_t4a", "improved_t4b",
                "improved_dominant_tier", "improved_last_tier",
            ]
        )
        for r in rows:
            w.writerow(
                [
                    r.source,
                    r.problem,
                    r.conjecture,
                    r.n_axioms,
                    r.base_result,
                    f"{r.base_elapsed_ms:.3f}",
                    r.base_expansions,
                    r.base_t1, r.base_t2, r.base_t3,
                    r.base_t4a, r.base_t4b,
                    r.base_dominant_tier, r.base_last_tier,
                    r.impr_result,
                    f"{r.impr_elapsed_ms:.3f}",
                    r.impr_expansions,
                    r.impr_t1, r.impr_t2, r.impr_t3,
                    r.impr_t4a, r.impr_t4b,
                    r.impr_dominant_tier, r.impr_last_tier,
                ]
            )


def _per_prover_summary(
    rows: List[PairRow],
    label: str,
    timeout_ms: int,
    result_getter,
    elapsed_getter,
    expansions_getter,
) -> None:
    """Print a single-prover summary block in the same format as
    ``scripts.run_baseline.summarise``: outcome counts with percentages,
    time and expansion statistics on PROVED, expansion stats on
    TIMED OUT (= ``unknown``)."""
    n = len(rows)
    by_result: dict = {}
    for r in rows:
        by_result.setdefault(result_getter(r), []).append(r)

    print(f"\n{label} summary  ({n} problems, {timeout_ms} ms budget each)")
    print("-" * 60)
    for k in ("proved", "no_proof", "unknown", "error"):
        bucket = by_result.get(k, [])
        pct = 100 * len(bucket) / n if n else 0
        print(f"  {k:<10} {len(bucket):>4}   ({pct:5.1f}%)")

    proved = by_result.get("proved", [])
    if proved:
        times = [elapsed_getter(r) for r in proved]
        exps = [expansions_getter(r) for r in proved]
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
        exps = [expansions_getter(r) for r in timeouts]
        print("\nOn problems that TIMED OUT:")
        print(
            f"  expansions  median={int(statistics.median(exps)):>5}    "
            f"mean={int(statistics.mean(exps)):>5}    max={max(exps):>5}"
        )
        print(
            "  (every timeout is wasted Tier-4 work — quantifier copies "
            "with no closure)"
        )


def summarise(rows: List[PairRow], timeout_ms: int) -> None:
    n = len(rows)

    # ----- Per-prover blocks (counts + percentages + timing/expansion
    # stats) — same format as scripts.run_baseline.summarise so the two
    # scripts are directly comparable.
    _per_prover_summary(
        rows,
        label="Baseline",
        timeout_ms=timeout_ms,
        result_getter=lambda r: r.base_result,
        elapsed_getter=lambda r: r.base_elapsed_ms,
        expansions_getter=lambda r: r.base_expansions,
    )
    _per_prover_summary(
        rows,
        label="Improved",
        timeout_ms=timeout_ms,
        result_getter=lambda r: r.impr_result,
        elapsed_getter=lambda r: r.impr_elapsed_ms,
        expansions_getter=lambda r: r.impr_expansions,
    )

    def counts(getter):
        out = {"proved": 0, "no_proof": 0, "unknown": 0, "error": 0}
        for r in rows:
            v = getter(r)
            out[v] = out.get(v, 0) + 1
        return out

    base = counts(lambda r: r.base_result)
    impr = counts(lambda r: r.impr_result)

    print(f"\nBaseline vs Improved   ({n} conjectures)")
    print("-" * 60)
    print(f"  {'Outcome':<10} {'baseline':>10} {'improved':>10} {'delta':>10}")
    for k in ("proved", "no_proof", "unknown", "error"):
        d = impr.get(k, 0) - base.get(k, 0)
        sign = f"{d:+d}"
        print(f"  {k:<10} {base.get(k, 0):>10} {impr.get(k, 0):>10} {sign:>10}")

    # On problems both PROVED, compare expansions and elapsed time.
    common = [r for r in rows if r.base_result == "proved" and r.impr_result == "proved"]
    if common:
        be = [r.base_expansions for r in common]
        ie = [r.impr_expansions for r in common]
        bt = [r.base_elapsed_ms for r in common]
        it = [r.impr_elapsed_ms for r in common]
        print(f"\nOn {len(common)} problems both PROVED:")
        print(
            f"  expansions median   baseline={int(statistics.median(be)):>5}   "
            f"improved={int(statistics.median(ie)):>5}"
        )
        print(
            f"  expansions mean     baseline={int(statistics.mean(be)):>5}   "
            f"improved={int(statistics.mean(ie)):>5}"
        )
        print(
            f"  time_ms     median  baseline={statistics.median(bt):>7.2f}   "
            f"improved={statistics.median(it):>7.2f}"
        )

    # Problems improved newly proves
    newly = [r for r in rows if r.base_result != "proved" and r.impr_result == "proved"]
    if newly:
        print(f"\nImproved newly proves {len(newly)} problems the baseline did not:")
        for r in newly:
            print(
                f"  {r.problem:<22} {r.conjecture:<18} "
                f"baseline={r.base_result:<8} ->  improved=proved "
                f"({r.impr_elapsed_ms:.1f} ms, {r.impr_expansions} exp)"
            )

    # Problems improved makes WORSE (regressions)
    regressions = [
        r for r in rows
        if r.base_result == "proved" and r.impr_result != "proved"
    ]
    if regressions:
        print(f"\n*** REGRESSION: {len(regressions)} problems improved no longer proves:")
        for r in regressions:
            print(f"  {r.problem}::{r.conjecture}  baseline=proved -> improved={r.impr_result}")
    else:
        print("\nNo regressions: improved proves at least every problem the baseline did.")

    # ----- Per-tier breakdown -----
    # For each verdict bucket, show where each prover spent its work. This
    # is the answer to "in which tier does the algorithm fail / improve".
    def _avg_tiers(records, getter_set):
        if not records:
            return None
        sums = {"t1": 0, "t2": 0, "t3": 0, "t4a": 0, "t4b": 0}
        for r in records:
            t1, t2, t3, t4a, t4b = getter_set(r)
            sums["t1"] += t1; sums["t2"] += t2; sums["t3"] += t3
            sums["t4a"] += t4a; sums["t4b"] += t4b
        n = len(records)
        return {k: v / n for k, v in sums.items()}

    def _dom_dist(records, attr):
        d: dict = {}
        for r in records:
            d[getattr(r, attr)] = d.get(getattr(r, attr), 0) + 1
        return d

    base_get = lambda r: (r.base_t1, r.base_t2, r.base_t3, r.base_t4a, r.base_t4b)
    impr_get = lambda r: (r.impr_t1, r.impr_t2, r.impr_t3, r.impr_t4a, r.impr_t4b)

    print("\n" + "-" * 60)
    print("Per-tier breakdown (average firings per problem in each bucket)")
    print("-" * 60)
    for verdict in ("proved", "unknown", "no_proof"):
        b_set = [r for r in rows if r.base_result == verdict]
        i_set = [r for r in rows if r.impr_result == verdict]
        ba = _avg_tiers(b_set, base_get)
        ia = _avg_tiers(i_set, impr_get)
        print(f"\n  bucket = {verdict}  "
              f"(baseline n={len(b_set)}, improved n={len(i_set)})")
        if ba is not None:
            print(f"    baseline avg:  t1={ba['t1']:6.1f}  t2={ba['t2']:6.1f}  "
                  f"t3={ba['t3']:6.1f}  t4a={ba['t4a']:6.1f}  t4b={ba['t4b']:6.1f}")
        if ia is not None:
            print(f"    improved avg:  t1={ia['t1']:6.1f}  t2={ia['t2']:6.1f}  "
                  f"t3={ia['t3']:6.1f}  t4a={ia['t4a']:6.1f}  t4b={ia['t4b']:6.1f}")
        if b_set:
            dom = _dom_dist(b_set, "base_dominant_tier")
            print(f"    baseline dominant-tier distribution: {dict(sorted(dom.items()))}")
        if i_set:
            dom = _dom_dist(i_set, "impr_dominant_tier")
            print(f"    improved dominant-tier distribution: {dict(sorted(dom.items()))}")


def collect_input(spec: str) -> List[Path]:
    """Expand a single --input spec into a list of .p / .tptp files.

    Accepts a directory (recurses for *.p / *.tptp), a glob pattern, or a
    single file path. Lets benchmarks point at any TPTP-format dataset:
    SYN, PUZ, GEO, NLP, your own generated batch, etc.
    """
    p = Path(spec)
    if p.is_dir():
        out = sorted(p.rglob("*.p")) + sorted(p.rglob("*.tptp"))
        return out
    if any(ch in spec for ch in "*?["):
        # Glob pattern relative to repo root.
        return sorted(REPO_ROOT.glob(spec))
    if p.is_file():
        return [p]
    return []


def main(argv: Optional[Iterable[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Baseline-vs-improved benchmark")
    p.add_argument("--timeout", type=int, default=1000, help="Per-problem budget (ms)")
    p.add_argument("--pelletier-only", action="store_true")
    p.add_argument("--max-problems", type=int, default=None)
    p.add_argument(
        "--input", action="append", default=[],
        help="Path to a TPTP-format file, directory, or glob pattern. "
             "May be passed multiple times. If omitted the default is "
             "examples/ + Pelletier from TPTP/SYN.",
    )
    args = p.parse_args(argv)

    files: List[Path] = []
    if args.input:
        # User-supplied datasets — replaces the default sources entirely.
        for spec in args.input:
            picked = collect_input(spec)
            if not picked:
                print(f"warning: no .p/.tptp files matched --input {spec!r}",
                      flush=True)
            files.extend(picked)
    else:
        if not args.pelletier_only:
            files.extend(collect_examples())
        files.extend(collect_pelletier())
    if args.max_problems is not None:
        files = files[: args.max_problems]

    print(f"Comparing baseline vs improved on {len(files)} problem files...")

    all_rows: List[PairRow] = []
    t0 = time.monotonic()
    for i, f in enumerate(files, start=1):
        rows = run_one(f, args.timeout)
        for row in rows:
            all_rows.append(row)
            print(
                f"  [{i:>3}/{len(files)}] {row.problem:<22} "
                f"base={row.base_result:<8} ({row.base_expansions:>5}) | "
                f"impr={row.impr_result:<8} ({row.impr_expansions:>5})",
                flush=True,
            )
    wall = time.monotonic() - t0

    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"compare_{stamp}.csv"
    write_csv(all_rows, out_path)

    summarise(all_rows, args.timeout)
    print(f"\nWall time: {wall:.1f} s")
    print(f"CSV: {out_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
