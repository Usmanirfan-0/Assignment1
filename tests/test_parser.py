"""
Parser unit tests.

Three layers:
  1. Direct parse checks  -- each connective and quantifier.
  2. AST helper checks    -- free_vars, substitute (capture-avoiding).
  3. Round-trip property  -- parse -> pretty -> parse == identity.
"""
from __future__ import annotations

import pytest

from src import ast as A
from src.parser import parse_string


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def parse_one(formula: str) -> A.Formula:
    """Wrap a bare formula in a fof annotation and return just the formula."""
    src = f"fof(t, conjecture, {formula})."
    annotated = parse_string(src)
    assert len(annotated) == 1
    return annotated[0].formula


# ---------------------------------------------------------------------------
# 1. Atomic formulae
# ---------------------------------------------------------------------------


class TestAtomic:
    def test_true_false(self):
        assert parse_one("$true") == A.Top()
        assert parse_one("$false") == A.Bot()

    def test_propositional_atom(self):
        assert parse_one("p") == A.Atom("p", ())

    def test_unary_predicate(self):
        assert parse_one("p(a)") == A.Atom("p", (A.Const("a"),))

    def test_predicate_with_variable(self):
        assert parse_one("p(X)") == A.Atom("p", (A.Var("X"),))

    def test_nested_function_term(self):
        # p(f(g(X), a))
        expected = A.Atom(
            "p",
            (
                A.Func(
                    "f",
                    (A.Func("g", (A.Var("X"),)), A.Const("a")),
                ),
            ),
        )
        assert parse_one("p(f(g(X), a))") == expected

    def test_equality(self):
        assert parse_one("a = b") == A.Eq(A.Const("a"), A.Const("b"))

    def test_inequality(self):
        assert parse_one("a != b") == A.Not(A.Eq(A.Const("a"), A.Const("b")))


# ---------------------------------------------------------------------------
# 2. Connectives
# ---------------------------------------------------------------------------


class TestConnectives:
    def test_negation(self):
        assert parse_one("~ p") == A.Not(A.Atom("p", ()))

    def test_double_negation(self):
        assert parse_one("~ ~ p") == A.Not(A.Not(A.Atom("p", ())))

    def test_and_left_associative(self):
        # p & q & r  ==>  And(And(p, q), r)
        p, q, r = (A.Atom(n, ()) for n in "pqr")
        assert parse_one("p & q & r") == A.And(A.And(p, q), r)

    def test_or_left_associative(self):
        p, q, r = (A.Atom(n, ()) for n in "pqr")
        assert parse_one("p | q | r") == A.Or(A.Or(p, q), r)

    def test_implication(self):
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p => q") == A.Imp(p, q)

    def test_reverse_implication(self):
        # p <= q  is  q -> p  per TPTP
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p <= q") == A.Imp(q, p)

    def test_iff(self):
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p <=> q") == A.Iff(p, q)

    def test_xor_desugars(self):
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p <~> q") == A.Not(A.Iff(p, q))

    def test_nand_desugars(self):
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p ~& q") == A.Not(A.And(p, q))

    def test_nor_desugars(self):
        p, q = A.Atom("p", ()), A.Atom("q", ())
        assert parse_one("p ~| q") == A.Not(A.Or(p, q))

    def test_mixed_requires_parens(self):
        # p & (q | r) parses; p & q | r is a TPTP syntax error
        p, q, r = (A.Atom(n, ()) for n in "pqr")
        assert parse_one("p & (q | r)") == A.And(p, A.Or(q, r))
        with pytest.raises(Exception):
            parse_one("p & q | r")


# ---------------------------------------------------------------------------
# 3. Quantifiers
# ---------------------------------------------------------------------------


class TestQuantifiers:
    def test_forall(self):
        # ! [X] : p(X)
        expected = A.Forall("X", A.Atom("p", (A.Var("X"),)))
        assert parse_one("! [X] : p(X)") == expected

    def test_exists(self):
        expected = A.Exists("X", A.Atom("p", (A.Var("X"),)))
        assert parse_one("? [X] : p(X)") == expected

    def test_multivar_quantifier_nests_right(self):
        # ! [X, Y] : p(X, Y)  ==  ! [X] : ! [Y] : p(X, Y)
        body = A.Atom("p", (A.Var("X"), A.Var("Y")))
        expected = A.Forall("X", A.Forall("Y", body))
        assert parse_one("! [X, Y] : p(X, Y)") == expected

    def test_quantifier_binds_tighter_than_binary(self):
        # ! [X] : p(X) & q  ==  (! [X] : p(X)) & q
        # NOT  ! [X] : (p(X) & q)
        inner = A.Forall("X", A.Atom("p", (A.Var("X"),)))
        expected = A.And(inner, A.Atom("q", ()))
        assert parse_one("! [X] : p(X) & q") == expected

    def test_parenthesised_quantifier_body_extends(self):
        body = A.And(A.Atom("p", (A.Var("X"),)), A.Atom("q", ()))
        expected = A.Forall("X", body)
        assert parse_one("! [X] : (p(X) & q)") == expected


# ---------------------------------------------------------------------------
# 4. Comments and whitespace
# ---------------------------------------------------------------------------


class TestComments:
    def test_line_comment_skipped(self):
        src = """
        % this is a comment
        fof(t, axiom, p).
        """
        assert parse_string(src)[0].formula == A.Atom("p", ())

    def test_block_comment_skipped(self):
        src = """
        /* multi
           line */
        fof(t, axiom, p).
        """
        assert parse_string(src)[0].formula == A.Atom("p", ())


# ---------------------------------------------------------------------------
# 5. AST helpers
# ---------------------------------------------------------------------------


class TestFreeVars:
    def test_atom_vars(self):
        f = A.Atom("p", (A.Var("X"), A.Const("a")))
        assert A.free_vars(f) == frozenset({"X"})

    def test_quantifier_binds(self):
        # ! [X] : p(X, Y)  has Y free, X bound
        f = A.Forall("X", A.Atom("p", (A.Var("X"), A.Var("Y"))))
        assert A.free_vars(f) == frozenset({"Y"})

    def test_nested_quantifier(self):
        f = A.Forall("X", A.Exists("Y", A.Atom("p", (A.Var("X"), A.Var("Y")))))
        assert A.free_vars(f) == frozenset()


class TestSubstitute:
    def test_substitute_in_atom(self):
        f = A.Atom("p", (A.Var("X"),))
        out = A.substitute(f, "X", A.Const("a"))
        assert out == A.Atom("p", (A.Const("a"),))

    def test_substitute_does_not_enter_bound(self):
        # Substituting X in (! [X] : p(X)) is a no-op.
        f = A.Forall("X", A.Atom("p", (A.Var("X"),)))
        out = A.substitute(f, "X", A.Const("a"))
        assert out == f

    def test_substitute_avoids_capture(self):
        # Substituting Y := X in (! [X] : p(X, Y))
        # Naive subst would capture: ! [X] : p(X, X). WRONG.
        # Correct: alpha-rename the X bound, then substitute.
        f = A.Forall("X", A.Atom("p", (A.Var("X"), A.Var("Y"))))
        out = A.substitute(f, "Y", A.Var("X"))
        # The bound X must have been renamed (e.g. to X1) so that the
        # substituted X stays free in the inner atom.
        assert isinstance(out, A.Forall)
        assert out.var != "X"
        # After renaming, the inner atom should reference (renamed_var, X)
        body = out.body
        assert isinstance(body, A.Atom)
        assert body.args == (A.Var(out.var), A.Var("X"))


# ---------------------------------------------------------------------------
# 6. Round-trip: parse -> pretty -> parse == identity
# ---------------------------------------------------------------------------


ROUND_TRIP_CASES = [
    "p",
    "~ p",
    "p & q",
    "(p | q) & r",
    "p => q",
    "p <=> q",
    "! [X] : p(X)",
    "? [X] : ! [Y] : r(X, Y)",
    "(? [X] : ! [Y] : r(X, Y)) => (! [Y] : ? [X] : r(X, Y))",
    "~ (p & q) | r",
    "f(g(X), a) = h(b)",
    "p(X) & ~ q(Y)",
]


@pytest.mark.parametrize("formula", ROUND_TRIP_CASES)
def test_round_trip(formula):
    f1 = parse_one(formula)
    printed = A.pretty(f1)
    f2 = parse_one(printed)
    assert f1 == f2, f"round trip failed:\n  in: {formula}\n  pretty: {printed}"


# ---------------------------------------------------------------------------
# 7. Annotated formula structure
# ---------------------------------------------------------------------------


def test_annotated_formula_round_trip():
    src = "fof(my_name, conjecture, p(X) => p(X))."
    [af] = parse_string(src)
    assert af.name == "my_name"
    assert af.role == "conjecture"
    assert af.formula == A.Imp(
        A.Atom("p", (A.Var("X"),)), A.Atom("p", (A.Var("X"),))
    )


def test_multiple_formulae_in_one_file():
    src = """
    fof(a, axiom, p).
    fof(b, axiom, q).
    fof(c, conjecture, p & q).
    """
    out = parse_string(src)
    assert [af.name for af in out] == ["a", "b", "c"]
    assert [af.role for af in out] == ["axiom", "axiom", "conjecture"]


# ---------------------------------------------------------------------------
# 8. Textbook examples from TEST_EXAMPLES.md (translated to TPTP syntax)
# ---------------------------------------------------------------------------


def test_drinker_style_example_parses():
    # (exists X. forall Y. R(X, Y)) -> (forall Y. exists X. R(X, Y))
    src = (
        "fof(drinker, conjecture, "
        "(? [X] : ! [Y] : r(X, Y)) => (! [Y] : ? [X] : r(X, Y)))."
    )
    [af] = parse_string(src)
    expected = A.Imp(
        A.Exists("X", A.Forall("Y", A.Atom("r", (A.Var("X"), A.Var("Y"))))),
        A.Forall("Y", A.Exists("X", A.Atom("r", (A.Var("X"), A.Var("Y"))))),
    )
    assert af.formula == expected


def test_negation_push_example_parses():
    # (~ forall X. R(X)) -> (exists X. ~R(X))
    src = "fof(negpush, conjecture, (~ ! [X] : r(X)) => (? [X] : ~ r(X)))."
    [af] = parse_string(src)
    expected = A.Imp(
        A.Not(A.Forall("X", A.Atom("r", (A.Var("X"),)))),
        A.Exists("X", A.Not(A.Atom("r", (A.Var("X"),)))),
    )
    assert af.formula == expected
