"""
Baseline-R: literal Algorithm 2 from page 67 of
Hou, *Fundamentals of Logic and Computation* (2021).

This file is a refinement of ``baseline.py``.  Two fixes bring the prover
into full literal alignment with the textbook spec, so that the
"improved" prover is benchmarked against an honest baseline.

==============================================================
What changed vs. baseline.py
==============================================================

(R1)  TIER 2 / TIER 3 RULES NOW KEEP THE PRINCIPAL FORMULA.
      Fig. 2.3 of LK' shows every rule retaining its principal formula
      in the premise (because LK' absorbs structural rules — there is
      no need for an explicit contraction).  ``baseline.py`` removed
      the principal formula in ``∧L``, ``∨R``, ``→R``, ``¬L``, ``¬R``,
      ``∧R``, ``∨L``, and ``→L``.  The two formulations produce the
      same proofs in set semantics, but the textual match against
      Fig. 2.3 is broken.  ``Baseline-R`` keeps the principal formula
      everywhere the textbook does, and uses an APPLICABILITY GUARD on
      each rule so the search cannot loop on the same decomposition.

      ``∀R`` and ``∃L`` continue to REMOVE the principal formula —
      that matches the textbook (eigenvariable rules don't need to be
      re-applied, and removing the principal naturally terminates
      their firing).

(R2)  TIER 4 CANDIDATES NOW INCLUDE COMPOUND GROUND TERMS.
      Algorithm 2 says "any term t which has not been used to
      instantiate the quantified variable x".  The Herbrand universe
      over a signature with function symbols includes compound terms
      (``f(c)``, ``g(c, d)``, ``f(f(c))``, ...), and the textbook
      explicitly allows them.  ``baseline.py`` collected only atomic
      constants and free variables, which silently weakens the prover
      whenever a problem uses function symbols.  ``Baseline-R``
      collects every ground term that appears anywhere in the current
      sequent — atomic OR compound.

(R3)  Equality is still treated as an opaque atomic formula and
      ``Iff`` is still preprocessed away as ``(L→R) ∧ (R→L)``.  Both
      match the textbook (LK' has no ``↔`` primitive and no
      paramodulation rule).

==============================================================
What is intentionally left alone
==============================================================

  * DFS recursion across Tier 3 branches, with wall-clock timeout
    (Algorithm 2 is undecidable, so a timeout is mandatory).
  * Tier 4a iteration order: depth-first per target (target 1 with all
    candidates, then target 2 with all candidates, ...).  The textbook
    is nondeterministic; this is one valid concretisation.
  * Tier 4b: pick the first target and invent a fresh constant.
  * Per-tier counters and ``ProofResult.dominant_tier`` for benchmark
    observability.
  * ``RecursionError → UNKNOWN`` defensive catch.

A round-robin Tier 4a scheduler is a strict improvement over
depth-first-per-target and belongs in the *improved* prover, not here.

==============================================================
Tier order (unchanged from baseline.py and the textbook)
==============================================================

  1.  Closure         id, ⊤R, ⊥L
  2.  Single-premise  ∧L, ∨R, →R, ¬L, ¬R, ∀R, ∃L
  3.  Branching       ∧R, ∨L, →L
  4a. ∀L / ∃R with a previously-unused term from the sequent
  4b. ∀L / ∃R with a freshly-invented constant
  6.  Stop            (the leaf is open ⇒ the formula is not provable)
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from src import ast as A

# Python's default recursion limit (1000) is too tight for deep proof
# search on harder formulae.  The wall-clock timeout still bounds total
# work, so an unbounded recursion limit is safe.
sys.setrecursionlimit(50000)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class Result(Enum):
    PROVED = "proved"
    NO_PROOF = "no_proof"
    UNKNOWN = "unknown"     # timed out


@dataclass
class ProofResult:
    result: Result
    elapsed_ms: float
    expansions: int
    t1_closures: int = 0
    t2_applications: int = 0
    t3_branchings: int = 0
    t4a_substitutions: int = 0
    t4b_fresh_inventions: int = 0
    last_tier_fired: str = ""

    @property
    def dominant_tier(self) -> str:
        counts = {
            "t1": self.t1_closures,
            "t2": self.t2_applications,
            "t3": self.t3_branchings,
            "t4a": self.t4a_substitutions,
            "t4b": self.t4b_fresh_inventions,
        }
        if max(counts.values()) == 0:
            return ""
        return max(counts, key=counts.get)


# ---------------------------------------------------------------------------
# Internal state
# ---------------------------------------------------------------------------


class _TimeoutSignal(Exception):
    """Internal: raised when wall-clock budget is exhausted."""


@dataclass
class _SearchState:
    deadline: Optional[float]   # monotonic time at which to give up
    expansions: int = 0
    fresh_counter: int = 0
    t1_closures: int = 0
    t2_applications: int = 0
    t3_branchings: int = 0
    t4a_substitutions: int = 0
    t4b_fresh_inventions: int = 0
    last_tier_fired: str = ""

    def check(self) -> None:
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise _TimeoutSignal()

    def fresh_const(self, used_names: FrozenSet[str]) -> A.Const:
        while True:
            name = f"c{self.fresh_counter}"
            self.fresh_counter += 1
            if name not in used_names:
                return A.Const(name)


# Per-quantifier instantiation history used for Tier 4a freshness tracking.
# Key:   (side, formula)  with side in {'L', 'R'}
# Value: terms already used to instantiate that quantifier on this branch.
_HistKey = Tuple[str, A.Formula]
_History = Dict[_HistKey, Set[A.Term]]


def _copy_history(h: _History) -> _History:
    return {k: set(v) for k, v in h.items()}


# ---------------------------------------------------------------------------
# Sequent helpers
# ---------------------------------------------------------------------------


def _sorted(formulae) -> List[A.Formula]:
    """Stable, deterministic order over a set of formulae."""
    return sorted(formulae, key=A.pretty)


def _collect_names(node, out: Set[str]) -> None:
    """Names (variables, constants, functors, predicates) anywhere in `node`."""
    if isinstance(node, (A.Var, A.Const)):
        out.add(node.name)
    elif isinstance(node, A.Func):
        out.add(node.name)
        for a in node.args:
            _collect_names(a, out)
    elif isinstance(node, A.Atom):
        out.add(node.pred)
        for a in node.args:
            _collect_names(a, out)
    elif isinstance(node, A.Eq):
        _collect_names(node.left, out)
        _collect_names(node.right, out)
    elif isinstance(node, A.Not):
        _collect_names(node.f, out)
    elif isinstance(node, (A.And, A.Or, A.Imp, A.Iff)):
        _collect_names(node.left, out)
        _collect_names(node.right, out)
    elif isinstance(node, (A.Forall, A.Exists)):
        out.add(node.var)
        _collect_names(node.body, out)


def _names_in_seq(seq: A.Sequent) -> FrozenSet[str]:
    out: Set[str] = set()
    for f in seq.gamma | seq.delta:
        _collect_names(f, out)
    return frozenset(out)


# --- (R2) candidate-term collection: atomic AND compound ground terms ------

def _term_uses_bound(t: A.Term, bound: FrozenSet[str]) -> bool:
    """True if `t` mentions a variable whose name is currently bound."""
    if isinstance(t, A.Var):
        return t.name in bound
    if isinstance(t, A.Const):
        return False
    if isinstance(t, A.Func):
        return any(_term_uses_bound(a, bound) for a in t.args)
    return False


def _collect_candidate_terms(
    node, terms: Set[A.Term], free_vars: Set[A.Var], bound: FrozenSet[str]
) -> None:
    """Walk `node` and add every term eligible for Tier 4a substitution.

    "Eligible" means: a constant, a free variable, or a compound term whose
    arguments do not mention any variable bound *outside* the term's own
    appearance in the sequent.  In practice the algorithm only ever produces
    closed terms — eigenvariables and Tier 4b constants are fresh
    constants, and Tier 4a substitutions use closed candidates — so the
    bound-variable filter is purely defensive.
    """
    if isinstance(node, A.Const):
        terms.add(node)
        return
    if isinstance(node, A.Var):
        if node.name not in bound:
            free_vars.add(node)
        return
    if isinstance(node, A.Func):
        # Add the compound term itself (if it's free of locally-bound vars),
        # AND recurse into its args so subterms become candidates too.
        if not _term_uses_bound(node, bound):
            terms.add(node)
        for a in node.args:
            _collect_candidate_terms(a, terms, free_vars, bound)
        return
    if isinstance(node, A.Atom):
        for a in node.args:
            _collect_candidate_terms(a, terms, free_vars, bound)
        return
    if isinstance(node, A.Eq):
        _collect_candidate_terms(node.left, terms, free_vars, bound)
        _collect_candidate_terms(node.right, terms, free_vars, bound)
        return
    if isinstance(node, A.Not):
        _collect_candidate_terms(node.f, terms, free_vars, bound)
        return
    if isinstance(node, (A.And, A.Or, A.Imp, A.Iff)):
        _collect_candidate_terms(node.left, terms, free_vars, bound)
        _collect_candidate_terms(node.right, terms, free_vars, bound)
        return
    if isinstance(node, (A.Forall, A.Exists)):
        _collect_candidate_terms(
            node.body, terms, free_vars, bound | {node.var}
        )
        return


def _candidate_terms(seq: A.Sequent) -> List[A.Term]:
    """All terms (atomic constants, free variables, compound terms) appearing
    in the sequent — the candidates for Tier 4a per Algorithm 2.

    Sorted deterministically by ``A.pretty`` so search is reproducible.
    Atomic terms (constants and free vars) come before compound terms when
    pretty-print order coincides with size — this is a soft preference,
    not a guarantee, and Algorithm 2 doesn't require any particular order.
    """
    terms: Set[A.Term] = set()
    free_vars: Set[A.Var] = set()
    for f in seq.gamma | seq.delta:
        _collect_candidate_terms(f, terms, free_vars, bound=frozenset())
    out: List[A.Term] = list(terms) + list(free_vars)
    out.sort(key=lambda t: (_term_size(t), A.pretty(t)))
    return out


def _term_size(t: A.Term) -> int:
    """Ply-count of a term: constants/vars are 1, f(t1,...,tn) is 1+sum(...)."""
    if isinstance(t, (A.Var, A.Const)):
        return 1
    if isinstance(t, A.Func):
        return 1 + sum(_term_size(a) for a in t.args)
    return 1


# ---------------------------------------------------------------------------
# Tier 1: closure
# ---------------------------------------------------------------------------


def _closes(seq: A.Sequent) -> bool:
    """True iff one of {id, ⊤R, ⊥L} fires on `seq`."""
    if A.Top() in seq.delta:        # ⊤R
        return True
    if A.Bot() in seq.gamma:        # ⊥L
        return True
    if seq.gamma & seq.delta:       # id (LK' generalised: any common formula)
        return True
    return False


# ---------------------------------------------------------------------------
# Tier 2: single-premise rules — (R1) KEEP principal formula in the premise
# ---------------------------------------------------------------------------


def _try_tier2(seq: A.Sequent, state: _SearchState) -> Optional[A.Sequent]:
    """Apply the first applicable Tier 2 rule.  ``None`` if none apply.

    Per Fig. 2.3, the principal formula is kept in the premise of every
    rule listed here EXCEPT ``∀R`` and ``∃L`` (which remove it; an
    eigenvariable only needs to be introduced once).  Each rule has an
    APPLICABILITY GUARD: it fires only when the result would change the
    sequent, so a "kept" principal does not cause the rule to spin.
    """

    # ∧L:  Γ, A∧B ⊢ Δ  ──>  Γ, A∧B, A, B ⊢ Δ      (fires iff A or B is missing)
    for f in _sorted(seq.gamma):
        if isinstance(f, A.And):
            if f.left not in seq.gamma or f.right not in seq.gamma:
                new_g = seq.gamma | {f.left, f.right}
                return A.Sequent.from_iter(new_g, seq.delta)

    # ∨R:  Γ ⊢ A∨B, Δ  ──>  Γ ⊢ A∨B, A, B, Δ      (fires iff A or B is missing)
    for f in _sorted(seq.delta):
        if isinstance(f, A.Or):
            if f.left not in seq.delta or f.right not in seq.delta:
                new_d = seq.delta | {f.left, f.right}
                return A.Sequent.from_iter(seq.gamma, new_d)

    # →R:  Γ ⊢ A→B, Δ  ──>  Γ, A ⊢ A→B, B, Δ      (fires iff A∉Γ or B∉Δ)
    for f in _sorted(seq.delta):
        if isinstance(f, A.Imp):
            if f.left not in seq.gamma or f.right not in seq.delta:
                new_g = seq.gamma | {f.left}
                new_d = seq.delta | {f.right}
                return A.Sequent.from_iter(new_g, new_d)

    # ¬L:  Γ, ¬A ⊢ Δ   ──>  Γ, ¬A ⊢ A, Δ          (fires iff A∉Δ)
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Not):
            if f.f not in seq.delta:
                new_d = seq.delta | {f.f}
                return A.Sequent.from_iter(seq.gamma, new_d)

    # ¬R:  Γ ⊢ ¬A, Δ   ──>  Γ, A ⊢ ¬A, Δ          (fires iff A∉Γ)
    for f in _sorted(seq.delta):
        if isinstance(f, A.Not):
            if f.f not in seq.gamma:
                new_g = seq.gamma | {f.f}
                return A.Sequent.from_iter(new_g, seq.delta)

    # ∀R:  Γ ⊢ ∀x.A, Δ ──>  Γ ⊢ A[c/x], Δ         (c fresh; ∀x.A REMOVED)
    for f in _sorted(seq.delta):
        if isinstance(f, A.Forall):
            fresh = state.fresh_const(_names_in_seq(seq))
            new_body = A.substitute(f.body, f.var, fresh)
            new_d = (seq.delta - {f}) | {new_body}
            return A.Sequent.from_iter(seq.gamma, new_d)

    # ∃L:  Γ, ∃x.A ⊢ Δ ──>  Γ, A[c/x] ⊢ Δ         (c fresh; ∃x.A REMOVED)
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Exists):
            fresh = state.fresh_const(_names_in_seq(seq))
            new_body = A.substitute(f.body, f.var, fresh)
            new_g = (seq.gamma - {f}) | {new_body}
            return A.Sequent.from_iter(new_g, seq.delta)

    return None


# ---------------------------------------------------------------------------
# Tier 3: branching rules — (R1) KEEP principal formula in both premises
# ---------------------------------------------------------------------------


def _try_tier3(seq: A.Sequent) -> Optional[List[A.Sequent]]:
    """Apply the first applicable Tier 3 rule.  ``None`` if none apply."""

    # ∧R:  Γ ⊢ A∧B, Δ  ──>  [Γ ⊢ A∧B, A, Δ ;   Γ ⊢ A∧B, B, Δ]
    #       (fires iff neither A nor B is already in Δ)
    for f in _sorted(seq.delta):
        if isinstance(f, A.And):
            if f.left not in seq.delta and f.right not in seq.delta:
                return [
                    A.Sequent.from_iter(seq.gamma, seq.delta | {f.left}),
                    A.Sequent.from_iter(seq.gamma, seq.delta | {f.right}),
                ]

    # ∨L:  Γ, A∨B ⊢ Δ  ──>  [Γ, A∨B, A ⊢ Δ ;    Γ, A∨B, B ⊢ Δ]
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Or):
            if f.left not in seq.gamma and f.right not in seq.gamma:
                return [
                    A.Sequent.from_iter(seq.gamma | {f.left}, seq.delta),
                    A.Sequent.from_iter(seq.gamma | {f.right}, seq.delta),
                ]

    # →L:  Γ, A→B ⊢ Δ  ──>  [Γ, A→B ⊢ A, Δ ;    Γ, A→B, B ⊢ Δ]
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Imp):
            if f.left not in seq.delta and f.right not in seq.gamma:
                return [
                    A.Sequent.from_iter(seq.gamma, seq.delta | {f.left}),
                    A.Sequent.from_iter(seq.gamma | {f.right}, seq.delta),
                ]

    return None


# ---------------------------------------------------------------------------
# Iff preprocessing (LK' has no ↔ primitive — see module docstring)
# ---------------------------------------------------------------------------


def _expand_iff(f: A.Formula) -> A.Formula:
    """Rewrite every ``Iff(L, R)`` as ``And(Imp(L, R), Imp(R, L))``."""
    if isinstance(f, (A.Top, A.Bot, A.Atom, A.Eq)):
        return f
    if isinstance(f, A.Not):
        return A.Not(_expand_iff(f.f))
    if isinstance(f, A.And):
        return A.And(_expand_iff(f.left), _expand_iff(f.right))
    if isinstance(f, A.Or):
        return A.Or(_expand_iff(f.left), _expand_iff(f.right))
    if isinstance(f, A.Imp):
        return A.Imp(_expand_iff(f.left), _expand_iff(f.right))
    if isinstance(f, A.Iff):
        l = _expand_iff(f.left)
        r = _expand_iff(f.right)
        return A.And(A.Imp(l, r), A.Imp(r, l))
    if isinstance(f, A.Forall):
        return A.Forall(f.var, _expand_iff(f.body))
    if isinstance(f, A.Exists):
        return A.Exists(f.var, _expand_iff(f.body))
    raise TypeError(f"_expand_iff: unhandled node {type(f).__name__}")


# ---------------------------------------------------------------------------
# Tier 4: ∀L / ∃R — principal formula KEPT (textbook: needed for re-instantiation)
# ---------------------------------------------------------------------------


def _tier4_targets(seq: A.Sequent) -> List[_HistKey]:
    """All ``∀``-LHS and ``∃``-RHS formulae, in deterministic order."""
    targets: List[_HistKey] = []
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Forall):
            targets.append(("L", f))
    for f in _sorted(seq.delta):
        if isinstance(f, A.Exists):
            targets.append(("R", f))
    return targets


def _apply_tier4(seq: A.Sequent, key: _HistKey, term: A.Term) -> A.Sequent:
    """Apply ``∀L`` (side='L') or ``∃R`` (side='R').  Quantifier KEPT."""
    side, f = key
    if side == "L":
        new_body = A.substitute(f.body, f.var, term)
        new_g = seq.gamma | {new_body}      # ∀x.A retained per Fig. 2.3
        return A.Sequent.from_iter(new_g, seq.delta)
    new_body = A.substitute(f.body, f.var, term)
    new_d = seq.delta | {new_body}          # ∃x.A retained per Fig. 2.3
    return A.Sequent.from_iter(seq.gamma, new_d)


# ---------------------------------------------------------------------------
# Recursive proof search — verbatim Algorithm 2
# ---------------------------------------------------------------------------


def _prove(seq: A.Sequent, history: _History, state: _SearchState) -> bool:
    state.check()
    state.expansions += 1

    # --- Tier 1: closure ---------------------------------------------------
    if _closes(seq):
        state.t1_closures += 1
        state.last_tier_fired = "t1"
        return True

    # --- Tier 2: single-premise --------------------------------------------
    new_seq = _try_tier2(seq, state)
    if new_seq is not None:
        state.t2_applications += 1
        state.last_tier_fired = "t2"
        return _prove(new_seq, history, state)

    # --- Tier 3: branching -------------------------------------------------
    branches = _try_tier3(seq)
    if branches is not None:
        state.t3_branchings += 1
        state.last_tier_fired = "t3"
        for b in branches:
            # Each branch gets its own copy of the history dict so updates
            # on one branch don't bleed into the sibling branch.
            if not _prove(b, _copy_history(history), state):
                return False
        return True

    # --- Tier 4: ∀L / ∃R ---------------------------------------------------
    targets = _tier4_targets(seq)
    if targets:
        candidates = _candidate_terms(seq)

        # Tier 4a: pick the first (target, term) pair where `term` has not
        # been used for `target` on this branch.
        for key in targets:
            used = history.get(key, set())
            for t in candidates:
                if t not in used:
                    new_seq = _apply_tier4(seq, key, t)
                    history.setdefault(key, set()).add(t)
                    state.t4a_substitutions += 1
                    state.last_tier_fired = "t4a"
                    return _prove(new_seq, history, state)

        # Tier 4b: every existing term has been tried — invent a fresh one.
        key = targets[0]
        fresh = state.fresh_const(_names_in_seq(seq))
        new_seq = _apply_tier4(seq, key, fresh)
        history.setdefault(key, set()).add(fresh)
        state.t4b_fresh_inventions += 1
        state.last_tier_fired = "t4b"
        return _prove(new_seq, history, state)

    # --- Tier 6: stop ------------------------------------------------------
    return False


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def prove(formula: A.Formula, timeout_ms: Optional[int] = 5000) -> ProofResult:
    """Try to prove ``formula`` using literal Algorithm 2 within ``timeout_ms``.

    Pass ``timeout_ms=None`` to disable the timeout (use only for tiny
    formulae — Algorithm 2 is not guaranteed to terminate on invalid
    inputs).
    """
    formula = _expand_iff(formula)
    seq = A.Sequent.from_iter([], [formula])
    deadline = (
        time.monotonic() + timeout_ms / 1000.0 if timeout_ms is not None else None
    )
    state = _SearchState(deadline=deadline)
    start = time.monotonic()

    def _make_result(verdict: Result) -> ProofResult:
        return ProofResult(
            result=verdict,
            elapsed_ms=(time.monotonic() - start) * 1000.0,
            expansions=state.expansions,
            t1_closures=state.t1_closures,
            t2_applications=state.t2_applications,
            t3_branchings=state.t3_branchings,
            t4a_substitutions=state.t4a_substitutions,
            t4b_fresh_inventions=state.t4b_fresh_inventions,
            last_tier_fired=state.last_tier_fired,
        )

    try:
        ok = _prove(seq, {}, state)
    except _TimeoutSignal:
        return _make_result(Result.UNKNOWN)
    except RecursionError:
        # Stack ran out before the wall-clock budget.  The search was
        # making progress but couldn't unwind further — treat as UNKNOWN.
        return _make_result(Result.UNKNOWN)
    return _make_result(Result.PROVED if ok else Result.NO_PROOF)


def prove_problem(
    axioms: List[A.Formula],
    conjecture: A.Formula,
    timeout_ms: Optional[int] = 5000,
) -> ProofResult:
    """Prove ``conjecture`` from ``axioms`` (TPTP-style problem)."""
    if not axioms:
        return prove(conjecture, timeout_ms=timeout_ms)
    conj = axioms[0]
    for ax in axioms[1:]:
        conj = A.And(conj, ax)
    return prove(A.Imp(conj, conjecture), timeout_ms=timeout_ms)
