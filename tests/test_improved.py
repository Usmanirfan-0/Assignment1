"""
Improved prover tests.

The improved prover differs from the baseline only in Tier 4a term selection
(unification-first instead of "any unused term"). Therefore:

  1. Every test that passes on the baseline must still pass here.
  2. There is a class of formulae the baseline times out on or proves only
     after many expansions, that the improved prover should prove fast.
     These are exercised explicitly so a regression in the unification
     path will surface as a test failure, not just a benchmark wobble.
"""
from __future__ import annotations

import pytest

from src.parser import parse_string
from src.prover import Result
from src.prover.improved import prove


VALID_TIMEOUT_MS = 5000
INVALID_TIMEOUT_MS = 300


def _prove_str(formula_text: str, timeout_ms: int = VALID_TIMEOUT_MS):
    src = f"fof(t, conjecture, {formula_text})."
    [af] = parse_string(src)
    return prove(af.formula, timeout_ms=timeout_ms)


def _assert_proved(formula_text: str, max_expansions: int = None):
    r = _prove_str(formula_text)
    assert r.result is Result.PROVED, (
        f"expected PROVED for {formula_text!r}, got {r.result.name}"
    )
    if max_expansions is not None:
        assert r.expansions <= max_expansions, (
            f"{formula_text!r} took {r.expansions} expansions "
            f"(>{max_expansions}); the unification path is regressing."
        )


# ---------------------------------------------------------------------------
# 1. Inherited regression coverage — same set as test_baseline
# ---------------------------------------------------------------------------


class TestPropositionalParity:
    def test_self_implication(self):           _assert_proved("p => p")
    def test_truth(self):                      _assert_proved("$true")
    def test_falsity_implies_anything(self):   _assert_proved("$false => p")
    def test_and_elim(self):                   _assert_proved("(p & q) => p")
    def test_or_intro(self):                   _assert_proved("p => (p | q)")
    def test_contradiction(self):              _assert_proved("(p & ~ p) => q")
    def test_transitivity(self):
        _assert_proved("((p => q) & (q => r)) => (p => r)")
    def test_contrapositive(self):
        _assert_proved("(p => q) => (~ q => ~ p)")
    def test_excluded_middle(self):            _assert_proved("p | ~ p")
    def test_de_morgan_and(self):
        _assert_proved("~ (p & q) => (~ p | ~ q)")
    def test_iff_decomposition(self):
        _assert_proved("(p <=> q) => (q <=> p)")


class TestQuantifierParity:
    def test_universal_to_existential(self):
        _assert_proved("(! [X] : p(X)) => (? [X] : p(X))")

    def test_negation_push(self):
        _assert_proved("(~ ! [X] : p(X)) => (? [X] : ~ p(X))")

    def test_drinker_style(self):
        _assert_proved(
            "(? [X] : ! [Y] : r(X, Y)) => (! [Y] : ? [X] : r(X, Y))"
        )


# ---------------------------------------------------------------------------
# 2. The unification path itself
#
# Each formula here is constructed so the term to substitute is a named
# constant on the opposite side. Unification will see the match immediately;
# the textbook baseline would have to enumerate fresh terms and hope.
# ---------------------------------------------------------------------------


class TestUnificationPays:
    def test_universal_instantiation_named_constant(self):
        # (forall X. P(X)) -> P(a)
        # Improved should solve in a handful of expansions: ->R, all-L (X:=a, by
        # unification with goal P(a)), id-close.
        _assert_proved("(! [X] : p(X)) => p(a)", max_expansions=10)

    def test_universal_modus_ponens(self):
        # (forall X. P(X) -> Q(X)) & P(a) -> Q(a)
        _assert_proved(
            "((! [X] : (p(X) => q(X))) & p(a)) => q(a)",
            max_expansions=20,
        )

    def test_chained_universal_instantiation(self):
        # (forall X. R(X, b)) -> R(a, b)
        _assert_proved("(! [X] : r(X, b)) => r(a, b)", max_expansions=10)

    def test_existential_witness_from_assumption(self):
        # P(a) -> (exists X. P(X))   --- ex-R unifies with P(a) on LHS
        _assert_proved("p(a) => (? [X] : p(X))", max_expansions=10)


# ---------------------------------------------------------------------------
# 3. Invalid formulae still behave correctly
# ---------------------------------------------------------------------------


class TestInvalidStillSafe:
    def test_drinker_converse_still_does_not_falsely_prove(self):
        r = _prove_str(
            "(! [Y] : ? [X] : r(X, Y)) => (? [X] : ! [Y] : r(X, Y))",
            timeout_ms=INVALID_TIMEOUT_MS,
        )
        # We do NOT assert UNKNOWN specifically — depending on how the
        # improved heuristics interleave, this might land as NO_PROOF or
        # UNKNOWN. What MUST hold is that we never incorrectly say PROVED.
        assert r.result is not Result.PROVED, (
            "improved prover incorrectly proved an invalid formula"
        )

    def test_exists_to_forall_still_does_not_prove(self):
        r = _prove_str(
            "(? [X] : p(X)) => (! [X] : p(X))",
            timeout_ms=INVALID_TIMEOUT_MS,
        )
        assert r.result is not Result.PROVED


# ---------------------------------------------------------------------------
# 4. Sanity
# ---------------------------------------------------------------------------


def test_proof_result_carries_metrics():
    r = _prove_str("p => p")
    assert r.result is Result.PROVED
    assert r.elapsed_ms >= 0
    assert r.expansions >= 1
