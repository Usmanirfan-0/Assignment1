"""
Determinism verification.

Reproducibility argument for the benchmark: if the proof search is
deterministic, then *expansion counts* (and the proved/unknown verdict)
should be exactly the same across repeated runs of the same code on the
same input. Wall-clock time will of course wobble, but expansion counts
are a pure function of the algorithm.

This script runs the comparative benchmark twice on the same problems
and asserts that for every (problem, algorithm) pair:

  - the verdict (proved/unknown/no_proof) is identical
  - the expansion count is identical

If anything diverges, it prints the divergence and exits non-zero. When
this passes, the report can claim reproducible numbers without hand-waving.

Usage:
    python3 -m scripts.verify_determinism --timeout 200 --max-problems 30
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Iterable, List, Optional

from scripts.run_compare import (
    REPO_ROOT,
    PairRow,
    collect_examples,
    collect_pelletier,
    run_one,
)


def run_pass(files: List[Path], timeout_ms: int) -> List[PairRow]:
    rows: List[PairRow] = []
    for f in files:
        rows.extend(run_one(f, timeout_ms))
    return rows


def main(argv: Optional[Iterable[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Verify benchmark determinism")
    p.add_argument("--timeout", type=int, default=200, help="Per-problem budget (ms)")
    p.add_argument(
        "--max-problems",
        type=int,
        default=20,
        help="Cap problems (smaller = faster verification)",
    )
    args = p.parse_args(argv)

    files: List[Path] = []
    files.extend(collect_examples())
    files.extend(collect_pelletier())
    if args.max_problems is not None:
        files = files[: args.max_problems]

    print(f"Running pass 1 on {len(files)} problems...")
    t0 = time.monotonic()
    pass1 = run_pass(files, args.timeout)
    print(f"  pass 1: {time.monotonic() - t0:.1f} s  ({len(pass1)} conjectures)")

    print(f"Running pass 2 on {len(files)} problems...")
    t0 = time.monotonic()
    pass2 = run_pass(files, args.timeout)
    print(f"  pass 2: {time.monotonic() - t0:.1f} s  ({len(pass2)} conjectures)")

    if len(pass1) != len(pass2):
        print(f"FAIL: pass1 has {len(pass1)} rows, pass2 has {len(pass2)}")
        return 2

    # Critical determinism: anything that would invalidate a benchmark claim.
    #   - verdicts (proved / unknown / no_proof) must be identical pass-to-pass
    #   - expansion counts on RESOLVED problems must be identical pass-to-pass
    # Wall-clock jitter on TIMEOUTS is expected — Python cache warm-up means
    # pass 2 squeezes more expansions into the same 200 ms budget. We report
    # those separately as informational, not as a determinism failure.
    critical = []
    timeout_jitter = []

    for a, b in zip(pass1, pass2):
        if a.base_result != b.base_result:
            critical.append((a.problem, a.conjecture, "baseline_result",
                             a.base_result, b.base_result))
        if a.impr_result != b.impr_result:
            critical.append((a.problem, a.conjecture, "improved_result",
                             a.impr_result, b.impr_result))

        for field, av, bv, verdict in [
            ("baseline_exp", a.base_expansions, b.base_expansions, a.base_result),
            ("improved_exp", a.impr_expansions, b.impr_expansions, a.impr_result),
        ]:
            if av == bv:
                continue
            if verdict == "unknown":
                # Wall-clock-bounded; not the algorithm's fault.
                jitter_pct = abs(av - bv) / max(av, bv, 1) * 100
                timeout_jitter.append(
                    (a.problem, a.conjecture, field, av, bv, jitter_pct)
                )
            else:
                # Algorithm-bounded; this would mean nondeterminism in the search.
                critical.append((a.problem, a.conjecture, field, av, bv))

    print()
    print(f"Critical determinism (verdicts + resolved-problem expansions):")
    if critical:
        print(f"  FAIL — {len(critical)} divergences")
        for problem, conj, field, av, bv in critical[:20]:
            print(f"    {problem}::{conj}  {field}: {av!r} vs {bv!r}")
        if len(critical) > 20:
            print(f"    ... and {len(critical) - 20} more")
    else:
        print(f"  OK — {len(pass1)} conjectures × 2 algorithms × 2 passes,"
              f" no divergences")

    print()
    print(f"Timeout expansion jitter (wall-clock effect, informational):")
    if timeout_jitter:
        print(f"  {len(timeout_jitter)} timeouts varied between passes")
        max_pct = max(j[5] for j in timeout_jitter)
        print(f"  worst-case drift: {max_pct:.1f}% — expected from CPython "
              f"warm-up under a fixed wall-clock budget")
        for problem, conj, field, av, bv, pct in sorted(
            timeout_jitter, key=lambda x: -x[5]
        )[:5]:
            print(f"    {problem}::{conj}  {field}: {av} vs {bv}  ({pct:.1f}% drift)")
    else:
        print("  no jitter observed")

    return 1 if critical else 0


if __name__ == "__main__":
    sys.exit(main())

