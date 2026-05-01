"""
Baseline prover tests.

Three layers:
  1. Tier 1-3 only (propositional)            — must prove fast.
  2. Tier 4 quantifiers (valid formulae)      — should still terminate.
  3. Invalid quantifier formulae              — must time out cleanly with UNKNOWN.

Every test goes via parsing TPTP source so the parser/prover boundary is
exercised end-to-end.
"""
from __future__ import annotations

import pytest

from src.parser import parse_string
from src.prover import prove, Result


# Generous timeout for valid cases so a slow CI doesn't false-fail.
VALID_TIMEOUT_MS = 5000

# Short timeout for invalid quantifier cases — they're supposed to loop.
INVALID_TIMEOUT_MS = 300


def _prove_str(formula_text: str, timeout_ms: int = VALID_TIMEOUT_MS):
    src = f"fof(t, conjecture, {formula_text})."
    [af] = parse_string(src)
    return prove(af.formula, timeout_ms=timeout_ms)


def _assert_proved(formula_text: str):
    r = _prove_str(formula_text)
    assert r.result is Result.PROVED, (
        f"expected PROVED for {formula_text!r}, got {r.result.name} "
        f"after {r.expansions} expansions in {r.elapsed_ms:.1f} ms"
    )


def _assert_unknown(formula_text: str):
    r = _prove_str(formula_text, timeout_ms=INVALID_TIMEOUT_MS)
    assert r.result is Result.UNKNOWN, (
        f"expected UNKNOWN (timeout) for {formula_text!r}, got {r.result.name}"
    )


# ---------------------------------------------------------------------------
# 1. Trivial / closure
# ---------------------------------------------------------------------------


class TestTrivial:
    def test_self_implication(self):
        _assert_proved("p => p")

    def test_truth(self):
        _assert_proved("$true")

    def test_imp_truth(self):
        _assert_proved("p => $true")

    def test_falsity_implies_anything(self):
        _assert_proved("$false => p")

    def test_and_elim(self):
        _assert_proved("(p & q) => p")
        _assert_proved("(p & q) => q")

    def test_or_intro(self):
        _assert_proved("p => (p | q)")
        _assert_proved("p => (q | p)")

    def test_contradiction(self):
        _assert_proved("(p & ~ p) => q")


# ---------------------------------------------------------------------------
# 2. Propositional
# ---------------------------------------------------------------------------


class TestPropositional:
    def test_transitivity(self):
        _assert_proved("((p => q) & (q => r)) => (p => r)")

    def test_contrapositive(self):
        _assert_proved("(p => q) => (~ q => ~ p)")

    def test_double_negation_elim(self):
        _assert_proved("~ ~ p => p")

    def test_excluded_middle(self):
        _assert_proved("p | ~ p")

    def test_disjunctive_syllogism(self):
        _assert_proved("((p | q) & ~ p) => q")

    def test_de_morgan_and(self):
        _assert_proved("~ (p & q) => (~ p | ~ q)")

    def test_de_morgan_or(self):
        _assert_proved("~ (p | q) => (~ p & ~ q)")

    def test_iff_decomposition(self):
        # Iff is rewritten internally to (a->b) & (b->a) — make sure the
        # rewrite is sound by proving an iff tautology.
        _assert_proved("(p <=> q) => (q <=> p)")


# ---------------------------------------------------------------------------
# 3. Valid quantifier formulae (Tier 2 + Tier 4)
# ---------------------------------------------------------------------------


class TestValidQuantifiers:
    def test_universal_to_existential(self):
        # (forall X. P(X)) -> (exists X. P(X))   (assumes non-empty domain)
        _assert_proved("(! [X] : p(X)) => (? [X] : p(X))")

    def test_negation_push(self):
        # (~ forall X. P(X)) -> (exists X. ~ P(X))     -- TEST_EXAMPLES.md ex.2
        _assert_proved("(~ ! [X] : p(X)) => (? [X] : ~ p(X))")

    def test_drinker_style(self):
        # (exists X. forall Y. R(X,Y)) -> (forall Y. exists X. R(X,Y))
        # Example 1 from TEST_EXAMPLES.md.
        _assert_proved(
            "(? [X] : ! [Y] : r(X, Y)) => (! [Y] : ? [X] : r(X, Y))"
        )

    def test_forall_distributes_over_and(self):
        # (forall X. P(X) & Q(X)) -> (forall X. P(X)) & (forall X. Q(X))
        _assert_proved(
            "(! [X] : (p(X) & q(X))) => "
            "((! [X] : p(X)) & (! [X] : q(X)))"
        )

    def test_modus_ponens_under_forall(self):
        # (forall X. P(X) -> Q(X)) & (forall X. P(X)) -> (forall X. Q(X))
        _assert_proved(
            "((! [X] : (p(X) => q(X))) & (! [X] : p(X))) "
            "=> (! [X] : q(X))"
        )

    def test_textbook_example_2_6_distribute(self):
        # Example 2.6 (textbook book p.61 / PDF p.70):
        #   forall x. R1(x) -> (forall x. R2(x) -> forall y. (R1(y) & R2(y)))
        _assert_proved(
            "(! [X] : r1(X)) => "
            "((! [X] : r2(X)) => (! [Y] : (r1(Y) & r2(Y))))"
        )


# ---------------------------------------------------------------------------
# 4. Invalid quantifier formulae
#
# Two distinct failure modes for Algorithm 2:
#   (a) the search loops on Tier 4 -> wall-clock timeout fires -> UNKNOWN.
#   (b) the search halts with an open branch and no rule applies -> NO_PROOF.
# Both are correct textbook outcomes; neither is "invalid" (which we never
# return because FOL validity is undecidable).
# ---------------------------------------------------------------------------


class TestInvalidQuantifiers:
    def test_drinker_converse_timeouts(self):
        # Converse of the drinker formula: NOT valid (Example 2.4 in textbook).
        # Algorithm 2 keeps re-applying Tier 4 to the retained quantifiers and
        # the wall-clock timeout fires before any branch closes.
        _assert_unknown(
            "(! [Y] : ? [X] : r(X, Y)) => (? [X] : ! [Y] : r(X, Y))"
        )

    def test_exists_to_forall_halts_no_proof(self):
        # ?X.P(X) -> !X.P(X) is invalid. After ->R / ex-L / all-R the sequent
        # is  p(c0) |- p(c1)  with no quantifier left for Tier 4 to target,
        # so Algorithm 2 halts cleanly with NO_PROOF (not UNKNOWN).
        r = _prove_str(
            "(? [X] : p(X)) => (! [X] : p(X))",
            timeout_ms=INVALID_TIMEOUT_MS,
        )
        assert r.result is Result.NO_PROOF, (
            f"expected NO_PROOF, got {r.result.name}"
        )


# ---------------------------------------------------------------------------
# 5. Output sanity
# ---------------------------------------------------------------------------


def test_proof_result_carries_metrics():
    r = _prove_str("p => p")
    assert r.result is Result.PROVED
    assert r.elapsed_ms >= 0
    assert r.expansions >= 1
