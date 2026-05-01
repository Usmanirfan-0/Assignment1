"""
Robinson unification unit tests.

Three layers:
  1. Term unification (atoms, vars, constants, function applications).
  2. Formula unification (atomic predicates).
  3. Occurs-check.
"""
from __future__ import annotations

from src import ast as A
from src.unify import (
    apply_subst_term,
    apply_subst_formula,
    unify_terms,
    unify_formula,
)


# ---------------------------------------------------------------------------
# Substitution application
# ---------------------------------------------------------------------------


def test_apply_subst_term_var_to_const():
    out = apply_subst_term(A.Var("X"), {"X": A.Const("a")})
    assert out == A.Const("a")


def test_apply_subst_term_chained():
    # {X -> Y, Y -> a}  applied to X gives a
    out = apply_subst_term(A.Var("X"), {"X": A.Var("Y"), "Y": A.Const("a")})
    assert out == A.Const("a")


def test_apply_subst_formula_atom():
    f = A.Atom("p", (A.Var("X"), A.Var("Y")))
    out = apply_subst_formula(f, {"X": A.Const("a")})
    assert out == A.Atom("p", (A.Const("a"), A.Var("Y")))


# ---------------------------------------------------------------------------
# Term unification
# ---------------------------------------------------------------------------


def test_unify_var_with_const():
    s = unify_terms(A.Var("X"), A.Const("a"))
    assert s == {"X": A.Const("a")}


def test_unify_two_vars():
    s = unify_terms(A.Var("X"), A.Var("Y"))
    assert s == {"X": A.Var("Y")} or s == {"Y": A.Var("X")}


def test_unify_two_consts_match():
    s = unify_terms(A.Const("a"), A.Const("a"))
    assert s == {}


def test_unify_two_consts_clash():
    s = unify_terms(A.Const("a"), A.Const("b"))
    assert s is None


def test_unify_function_applications():
    # f(X, b)  vs  f(a, Y)   ==>   {X -> a, Y -> b}
    s = unify_terms(
        A.Func("f", (A.Var("X"), A.Const("b"))),
        A.Func("f", (A.Const("a"), A.Var("Y"))),
    )
    assert s == {"X": A.Const("a"), "Y": A.Const("b")}


def test_unify_arity_mismatch():
    s = unify_terms(
        A.Func("f", (A.Var("X"),)),
        A.Func("f", (A.Var("X"), A.Var("Y"))),
    )
    assert s is None


def test_unify_name_mismatch():
    s = unify_terms(
        A.Func("f", (A.Var("X"),)),
        A.Func("g", (A.Var("X"),)),
    )
    assert s is None


# ---------------------------------------------------------------------------
# Occurs-check
# ---------------------------------------------------------------------------


def test_occurs_check_blocks_X_eq_fX():
    # Unifying X with f(X) must fail (would build an infinite term).
    s = unify_terms(A.Var("X"), A.Func("f", (A.Var("X"),)))
    assert s is None


def test_occurs_check_blocks_X_eq_fY_with_Y_eq_X():
    # Unify X with f(Y), then unify Y with X: would produce X=f(X). Must fail.
    s1 = unify_terms(A.Var("X"), A.Func("f", (A.Var("Y"),)))
    assert s1 == {"X": A.Func("f", (A.Var("Y"),))}
    s2 = unify_terms(A.Var("Y"), A.Var("X"), s1)
    assert s2 is None


# ---------------------------------------------------------------------------
# Formula unification
# ---------------------------------------------------------------------------


def test_unify_atoms_simple():
    # P(X) vs P(a)
    s = unify_formula(A.Atom("p", (A.Var("X"),)), A.Atom("p", (A.Const("a"),)))
    assert s == {"X": A.Const("a")}


def test_unify_atoms_predicate_mismatch():
    s = unify_formula(A.Atom("p", (A.Var("X"),)), A.Atom("q", (A.Const("a"),)))
    assert s is None


def test_unify_atoms_two_args():
    # P(X, X) vs P(a, b) — fails because X cannot be both a and b.
    s = unify_formula(
        A.Atom("p", (A.Var("X"), A.Var("X"))),
        A.Atom("p", (A.Const("a"), A.Const("b"))),
    )
    assert s is None


def test_unify_atoms_same_var_arg():
    # P(X, X) vs P(a, a) — succeeds with X = a.
    s = unify_formula(
        A.Atom("p", (A.Var("X"), A.Var("X"))),
        A.Atom("p", (A.Const("a"), A.Const("a"))),
    )
    assert s == {"X": A.Const("a")}


def test_unify_atoms_with_function_term():
    # P(X) vs P(f(a))
    s = unify_formula(
        A.Atom("p", (A.Var("X"),)),
        A.Atom("p", (A.Func("f", (A.Const("a"),)),)),
    )
    assert s == {"X": A.Func("f", (A.Const("a"),))}


def test_unify_top_with_top():
    s = unify_formula(A.Top(), A.Top())
    assert s == {}


def test_unify_top_with_bot():
    s = unify_formula(A.Top(), A.Bot())
    assert s is None


def test_unify_negation():
    # ~P(X) vs ~P(a)
    s = unify_formula(
        A.Not(A.Atom("p", (A.Var("X"),))),
        A.Not(A.Atom("p", (A.Const("a"),))),
    )
    assert s == {"X": A.Const("a")}


def test_unify_compound_and():
    # (P(X) & Q(Y)) vs (P(a) & Q(b))
    s = unify_formula(
        A.And(A.Atom("p", (A.Var("X"),)), A.Atom("q", (A.Var("Y"),))),
        A.And(A.Atom("p", (A.Const("a"),)), A.Atom("q", (A.Const("b"),))),
    )
    assert s == {"X": A.Const("a"), "Y": A.Const("b")}
