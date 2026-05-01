"""
TPTP FOF parser.

Reads `fof(name, role, formula).` annotations from text and produces a list of
:class:`AnnotatedFormula` nodes from :mod:`src.ast`.

The parser is Earley-based so it handles the small ambiguity between bare
predicates and bare constants in equality position (e.g. ``foo = bar``)
without manual factoring.
"""
from __future__ import annotations

from functools import reduce
from pathlib import Path
from typing import List

from lark import Lark, Transformer

from src import ast as A

# ---------------------------------------------------------------------------
# Lark setup
# ---------------------------------------------------------------------------

_GRAMMAR_PATH = Path(__file__).parent / "grammar.lark"

# Earley keeps the grammar as written; lalr would require manual factoring of
# `term EQ_OP term` vs bare predicate atoms. Earley is plenty fast at our
# benchmark sizes (hundreds to low thousands of formulae).
_PARSER = Lark.open(str(_GRAMMAR_PATH), start="start", parser="earley")


# ---------------------------------------------------------------------------
# Tree -> AST transformer
# ---------------------------------------------------------------------------


class FOFTransformer(Transformer):
    """Convert a Lark parse tree into a list of :class:`AnnotatedFormula`."""

    # ---- top level ----
    def start(self, items):
        # Filter out include directives (returned as None).
        return [x for x in items if x is not None]

    def tptp_input(self, items):
        return items[0]

    def include_directive(self, items):
        # We currently ignore includes. The benchmark loader can resolve
        # the referenced axiom file separately and concatenate sources.
        return None

    def formula_name_list(self, items):
        return list(items)

    def annotated_formula(self, items):
        name, role, formula = items
        return A.AnnotatedFormula(name=name, role=role, formula=formula)

    def name(self, items):
        tok = items[0]
        if tok.type == "SINGLE_QUOTED":
            return tok.value[1:-1]
        return tok.value

    def role(self, items):
        return items[0].value

    # ---- binary connectives ----
    def fof_or_formula(self, items):
        # Left-fold: a | b | c  ==>  Or(Or(a, b), c)
        return reduce(A.Or, items)

    def fof_and_formula(self, items):
        return reduce(A.And, items)

    def fof_nonassoc_formula(self, items):
        left, op_tok, right = items
        op = op_tok.value
        if op == "=>":
            return A.Imp(left, right)
        if op == "<=":
            return A.Imp(right, left)
        if op == "<=>":
            return A.Iff(left, right)
        if op == "<~>":
            return A.Not(A.Iff(left, right))
        if op == "~&":
            return A.Not(A.And(left, right))
        if op == "~|":
            return A.Not(A.Or(left, right))
        raise ValueError(f"Unknown nonassoc connective: {op!r}")

    # ---- unary ----
    def fof_unary_formula(self, items):
        return A.Not(items[0])

    # ---- quantifiers ----
    def fof_quantified_formula(self, items):
        q_tok, varlist, body = items
        cls = A.Forall if q_tok.value == "!" else A.Exists
        # ! [X, Y, Z] : body  is sugar for  ! [X] : ! [Y] : ! [Z] : body
        for v in reversed(varlist):
            body = cls(v, body)
        return body

    def variable_list(self, items):
        return [t.value for t in items]

    # ---- atomic ----
    def defined_atom(self, items):
        return A.Top() if items[0].value == "$true" else A.Bot()

    def equality_formula(self, items):
        left, op_tok, right = items
        if op_tok.value == "=":
            return A.Eq(left, right)
        return A.Not(A.Eq(left, right))

    def predicate_application(self, items):
        pred = items[0]  # already a str from atomic_word
        args = items[1] if len(items) > 1 else []
        return A.Atom(pred, tuple(args))

    def atomic_word(self, items):
        tok = items[0]
        if tok.type == "SINGLE_QUOTED":
            return tok.value[1:-1]
        return tok.value

    # ---- terms ----
    def variable(self, items):
        return A.Var(items[0].value)

    def function_application(self, items):
        name, args = items  # name already a str from atomic_word
        return A.Func(name, tuple(args))

    def constant(self, items):
        x = items[0]
        # Either a string from atomic_word or an INTEGER token.
        if isinstance(x, str):
            return A.Const(x)
        return A.Const(x.value)

    def term_list(self, items):
        return list(items)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def parse_string(text: str) -> List[A.AnnotatedFormula]:
    """Parse a TPTP FOF source string into annotated formulae."""
    tree = _PARSER.parse(text)
    return FOFTransformer().transform(tree)


def parse_file(path) -> List[A.AnnotatedFormula]:
    """Parse a TPTP FOF file into annotated formulae."""
    return parse_string(Path(path).read_text(encoding="utf-8"))
