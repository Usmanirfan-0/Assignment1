"""
Generate LaTeX tables from the latest benchmark CSV.

Reads the most recent results/compare_*.csv produced by run_compare.py and
emits report/tables.tex containing:
  - tab:headline-counts        verdict counts per algorithm
  - tab:common-stats           mean/median expansions and time on
                                commonly-solved problems
  - tab:newly-proved           per-problem detail for problems the improved
                                prover solves and the baseline does not

Re-run after every benchmark so the report's numbers track the code.

Usage:
    python3 -m scripts.gen_report_tables
    python3 -m scripts.gen_report_tables --csv results/compare_20260427_134403.csv
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"
REPORT_DIR = REPO_ROOT / "report"


@dataclass
class Row:
    source: str
    problem: str
    conjecture: str
    n_axioms: int
    base_result: str
    base_elapsed_ms: float
    base_expansions: int
    impr_result: str
    impr_elapsed_ms: float
    impr_expansions: int


def latest_compare_csv() -> Optional[Path]:
    candidates = sorted(RESULTS_DIR.glob("compare_*.csv"))
    return candidates[-1] if candidates else None


def load(path: Path) -> List[Row]:
    rows: List[Row] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append(
                Row(
                    source=r["source"],
                    problem=r["problem"],
                    conjecture=r["conjecture"],
                    n_axioms=int(r["n_axioms"]),
                    base_result=r["baseline_result"],
                    base_elapsed_ms=float(r["baseline_elapsed_ms"]),
                    base_expansions=int(r["baseline_expansions"]),
                    impr_result=r["improved_result"],
                    impr_elapsed_ms=float(r["improved_elapsed_ms"]),
                    impr_expansions=int(r["improved_expansions"]),
                )
            )
    return rows


def headline_counts_table(rows: List[Row]) -> str:
    counts = {"baseline": {}, "improved": {}}
    for r in rows:
        counts["baseline"][r.base_result] = counts["baseline"].get(r.base_result, 0) + 1
        counts["improved"][r.impr_result] = counts["improved"].get(r.impr_result, 0) + 1

    def cell(algo, key):
        n = counts[algo].get(key, 0)
        pct = 100 * n / len(rows) if rows else 0
        return f"{n} ({pct:.1f}\\%)"

    body = (
        "\\begin{table}[t]\n"
        "\\centering\n"
        "\\caption{Verdict distribution across "
        f"{len(rows)} conjectures (Pelletier Problems 1--62 from TPTP/SYN "
        "plus ten hand-picked formulae). Per-problem wall-clock budget: 500\\,ms.}\n"
        "\\label{tab:headline-counts}\n"
        "\\begin{tabular}{lrrr}\n"
        "\\hline\n"
        "Outcome & Baseline & Improved & $\\Delta$ \\\\\n"
        "\\hline\n"
    )
    for k in ("proved", "unknown", "no_proof", "error"):
        b = counts["baseline"].get(k, 0)
        i = counts["improved"].get(k, 0)
        sign = f"{i - b:+d}"
        label = k.replace("_", "\\_")
        body += f"{label} & {cell('baseline', k)} & {cell('improved', k)} & {sign} \\\\\n"
    body += (
        "\\hline\n"
        "\\end{tabular}\n"
        "\\end{table}\n"
    )
    return body


def common_stats_table(rows: List[Row]) -> str:
    common = [r for r in rows if r.base_result == "proved" and r.impr_result == "proved"]
    if not common:
        return "% (no problems both algorithms proved)\n"

    be = [r.base_expansions for r in common]
    ie = [r.impr_expansions for r in common]
    bt = [r.base_elapsed_ms for r in common]
    it = [r.impr_elapsed_ms for r in common]

    def fmt_int(x): return f"{int(x)}"
    def fmt_ms(x):  return f"{x:.2f}"

    body = (
        "\\begin{table}[t]\n"
        "\\centering\n"
        "\\caption{Performance on the "
        f"{len(common)} problems both provers resolve. Expansion count is the "
        "primary metric (algorithm-determined and reproducible exactly across "
        "runs); wall-clock time is reported as a median to absorb interpreter noise.}\n"
        "\\label{tab:common-stats}\n"
        "\\begin{tabular}{lrrr}\n"
        "\\hline\n"
        "Metric & Baseline & Improved & $\\Delta$ \\\\\n"
        "\\hline\n"
        f"Median expansions & {fmt_int(statistics.median(be))} & {fmt_int(statistics.median(ie))} & "
        f"{int(statistics.median(ie) - statistics.median(be)):+d} "
        f"({(statistics.median(ie) - statistics.median(be)) / statistics.median(be) * 100:+.1f}\\%) \\\\\n"
        f"Mean expansions & {fmt_int(statistics.mean(be))} & {fmt_int(statistics.mean(ie))} & "
        f"{int(statistics.mean(ie) - statistics.mean(be)):+d} "
        f"({(statistics.mean(ie) - statistics.mean(be)) / statistics.mean(be) * 100:+.1f}\\%) \\\\\n"
        f"Max expansions & {fmt_int(max(be))} & {fmt_int(max(ie))} & "
        f"{int(max(ie) - max(be)):+d} \\\\\n"
        f"Median time (ms) & {fmt_ms(statistics.median(bt))} & {fmt_ms(statistics.median(it))} & --- \\\\\n"
        "\\hline\n"
        "\\end{tabular}\n"
        "\\end{table}\n"
    )
    return body


def newly_proved_table(rows: List[Row]) -> str:
    newly = [r for r in rows if r.base_result != "proved" and r.impr_result == "proved"]
    if not newly:
        return "% (improved did not newly prove any problem the baseline failed)\n"

    body = (
        "\\begin{table}[t]\n"
        "\\centering\n"
        "\\caption{Problems the improved prover resolves that the baseline cannot. "
        "Expansions in the baseline column are counted up to the timeout; expansions in "
        "the improved column are the full proof.}\n"
        "\\label{tab:newly-proved}\n"
        "\\begin{tabular}{llrlrr}\n"
        "\\hline\n"
        "TPTP file & Conjecture & Axioms & Baseline & Improved time & Improved exp.\\ \\\\\n"
        "\\hline\n"
    )
    for r in newly:
        prob = r.problem.replace("_", "\\_")
        conj = r.conjecture.replace("_", "\\_")
        bres = r.base_result.replace("_", "\\_")
        body += (
            f"{prob} & {conj} & {r.n_axioms} & "
            f"{bres} ($\\sim${r.base_expansions} exp.) & "
            f"{r.impr_elapsed_ms:.1f}\\,ms & "
            f"{r.impr_expansions} \\\\\n"
        )
    body += (
        "\\hline\n"
        "\\end{tabular}\n"
        "\\end{table}\n"
    )
    return body


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Generate LaTeX tables from comparison CSV")
    p.add_argument("--csv", type=Path, default=None,
                   help="Path to a comparison CSV (default: latest)")
    args = p.parse_args(argv)

    csv_path = args.csv or latest_compare_csv()
    if csv_path is None or not csv_path.exists():
        print("No comparison CSV found. Run scripts.run_compare first.",
              file=sys.stderr)
        return 1

    rows = load(csv_path)
    if not rows:
        print(f"CSV is empty: {csv_path}", file=sys.stderr)
        return 1

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORT_DIR / "tables.tex"

    parts = [
        f"% Auto-generated by scripts/gen_report_tables.py from\n"
        f"%   {csv_path.relative_to(REPO_ROOT)}\n"
        f"% Re-run that script after any new benchmark to refresh.\n\n",
        headline_counts_table(rows),
        "\n",
        common_stats_table(rows),
        "\n",
        newly_proved_table(rows),
    ]
    out_path.write_text("".join(parts))
    print(f"Wrote {out_path.relative_to(REPO_ROOT)}  (from {csv_path.name})")
    print(f"  rows: {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
