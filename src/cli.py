"""
Command-line entry point.

Subcommands:
  parse <file>                Parse a TPTP FOF file and print each annotated formula.
  prove <file> [--timeout N]  Run Algorithm 2 on the file. Axioms become hypotheses;
                              every conjecture is proved against them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from src import ast as A
from src.parser import parse_file
from src.prover import Result
from src.prover.baseline import prove_problem as prove_problem_baseline
from src.prover.improved import prove_problem as prove_problem_improved


# Conventional TPTP roles. Anything in CONJECTURE_ROLES is what we try to prove;
# anything in HYPOTHESIS_ROLES becomes an assumed axiom.
HYPOTHESIS_ROLES = {"axiom", "hypothesis", "definition", "lemma", "assumption"}
CONJECTURE_ROLES = {"conjecture"}


def cmd_parse(path: Path) -> int:
    formulae = parse_file(path)
    for af in formulae:
        print(f"fof({af.name}, {af.role},")
        print(f"    {A.pretty(af.formula)} ).")
    return 0


def cmd_prove(path: Path, timeout_ms: int, algo: str) -> int:
    prove = prove_problem_improved if algo == "improved" else prove_problem_baseline

    formulae = parse_file(path)
    axioms: List[A.Formula] = []
    conjectures: List[tuple[str, A.Formula]] = []

    for af in formulae:
        if af.role in CONJECTURE_ROLES:
            conjectures.append((af.name, af.formula))
        elif af.role in HYPOTHESIS_ROLES:
            axioms.append(af.formula)
        # Other roles (negated_conjecture etc.) ignored for now.

    if not conjectures:
        print(f"{path.name}: no conjecture to prove (parsed {len(formulae)} formulae)")
        return 1

    overall_rc = 0
    for name, conj in conjectures:
        result = prove(axioms, conj, timeout_ms=timeout_ms)
        verdict = result.result.value.upper()
        print(
            f"[{algo:<8}] {path.name}::{name:<20} {verdict:<9} "
            f"{result.elapsed_ms:7.1f} ms   "
            f"{result.expansions} expansions"
        )
        if result.result is not Result.PROVED:
            overall_rc = 2
    return overall_rc


def build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="prover", description="3806ICT Algorithm 2 prover (CLI)"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    parse_p = sub.add_parser("parse", help="Parse a TPTP FOF file and print AST")
    parse_p.add_argument("file", type=Path, help="Path to a .p / .tptp file")

    prove_p = sub.add_parser("prove", help="Run Algorithm 2 on a TPTP FOF file")
    prove_p.add_argument("file", type=Path, help="Path to a .p / .tptp file")
    prove_p.add_argument(
        "--timeout",
        type=int,
        default=5000,
        help="Wall-clock budget in milliseconds (default: 5000)",
    )
    prove_p.add_argument(
        "--algo",
        choices=("baseline", "improved"),
        default="baseline",
        help="Which prover to use (default: baseline, the textbook Algorithm 2)",
    )

    return p


def main(argv=None) -> int:
    args = build_argparser().parse_args(argv)
    if args.cmd == "parse":
        return cmd_parse(args.file)
    if args.cmd == "prove":
        return cmd_prove(args.file, args.timeout, args.algo)
    return 1


if __name__ == "__main__":
    sys.exit(main())
