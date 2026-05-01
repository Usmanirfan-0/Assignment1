"""
Improved prover (self-contained).

Best-first sequent search with:
  * priority-queue exploration (smaller / simpler sequents first)
  * visited-set deduplication on a normalised representation
  * unification-driven Tier 4a witness selection (top-K)
  * MAX_EXPANSIONS budget so the prover can return no_proof rather than
    spin until the wall-clock timeout fires

This module deliberately does not import from src.prover.baseline. All proof
rules — closure, single-premise, branching, quantifier instantiation — and
the ProofResult / Result / _SearchState plumbing are defined locally so that
edits to baseline.py cannot leak into improved.py's behaviour.
"""
from __future__ import annotations

import sys
import time
import heapq
from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from src import ast as A
from src.unify import unify_formula, apply_subst_term, apply_subst_formula


# Bump recursion limit eagerly at import — search is bounded by the
# wall-clock timeout and MAX_EXPANSIONS, so an unbounded recursion limit
# is safe.
sys.setrecursionlimit(50000)


# ---------------- CONFIG ----------------

TOP_K = 3
MAX_EXPANSIONS = 20000


# ---------------------------------------------------------------------------
# Public types  (formerly imported from baseline)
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
    deadline: Optional[float]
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


# Per-quantifier instantiation history.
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


def _collect_consts_and_free(
    node, consts: Set[A.Const], free: Set[A.Var], bound: FrozenSet[str]
) -> None:
    if isinstance(node, A.Const):
        consts.add(node)
    elif isinstance(node, A.Var):
        if node.name not in bound:
            free.add(node)
    elif isinstance(node, A.Func):
        for a in node.args:
            _collect_consts_and_free(a, consts, free, bound)
    elif isinstance(node, A.Atom):
        for a in node.args:
            _collect_consts_and_free(a, consts, free, bound)
    elif isinstance(node, A.Eq):
        _collect_consts_and_free(node.left, consts, free, bound)
        _collect_consts_and_free(node.right, consts, free, bound)
    elif isinstance(node, A.Not):
        _collect_consts_and_free(node.f, consts, free, bound)
    elif isinstance(node, (A.And, A.Or, A.Imp, A.Iff)):
        _collect_consts_and_free(node.left, consts, free, bound)
        _collect_consts_and_free(node.right, consts, free, bound)
    elif isinstance(node, (A.Forall, A.Exists)):
        _collect_consts_and_free(node.body, consts, free, bound | {node.var})


def _candidate_terms(seq: A.Sequent) -> List[A.Term]:
    """Constants and free variables appearing in the sequent.

    These are the terms eligible for Tier 4a substitution per the textbook.
    Sorted for determinism.
    """
    consts: Set[A.Const] = set()
    free: Set[A.Var] = set()
    for f in seq.gamma | seq.delta:
        _collect_consts_and_free(f, consts, free, bound=frozenset())
    return (
        sorted(consts, key=lambda c: c.name)
        + sorted(free, key=lambda v: v.name)
    )


# ---------------------------------------------------------------------------
# Tier 1: closure
# ---------------------------------------------------------------------------


def _closes(seq: A.Sequent) -> bool:
    if A.Top() in seq.delta:        # T-R
        return True
    if A.Bot() in seq.gamma:        # F-L
        return True
    if seq.gamma & seq.delta:       # id (relaxed: any common formula)
        return True
    return False


# ---------------------------------------------------------------------------
# Tier 2: single-premise rules
# ---------------------------------------------------------------------------


def _try_tier2(seq: A.Sequent, state: _SearchState) -> Optional[A.Sequent]:
    # &-L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.And):
            new_g = (seq.gamma - {f}) | {f.left, f.right}
            return A.Sequent.from_iter(new_g, seq.delta)

    # |-R
    for f in _sorted(seq.delta):
        if isinstance(f, A.Or):
            new_d = (seq.delta - {f}) | {f.left, f.right}
            return A.Sequent.from_iter(seq.gamma, new_d)

    # ->R
    for f in _sorted(seq.delta):
        if isinstance(f, A.Imp):
            new_g = seq.gamma | {f.left}
            new_d = (seq.delta - {f}) | {f.right}
            return A.Sequent.from_iter(new_g, new_d)

    # ~-L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Not):
            new_g = seq.gamma - {f}
            new_d = seq.delta | {f.f}
            return A.Sequent.from_iter(new_g, new_d)

    # ~-R
    for f in _sorted(seq.delta):
        if isinstance(f, A.Not):
            new_g = seq.gamma | {f.f}
            new_d = seq.delta - {f}
            return A.Sequent.from_iter(new_g, new_d)

    # all-R
    for f in _sorted(seq.delta):
        if isinstance(f, A.Forall):
            fresh = state.fresh_const(_names_in_seq(seq))
            new_body = A.substitute(f.body, f.var, fresh)
            new_d = (seq.delta - {f}) | {new_body}
            return A.Sequent.from_iter(seq.gamma, new_d)

    # ex-L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Exists):
            fresh = state.fresh_const(_names_in_seq(seq))
            new_body = A.substitute(f.body, f.var, fresh)
            new_g = (seq.gamma - {f}) | {new_body}
            return A.Sequent.from_iter(new_g, seq.delta)

    return None


# ---------------------------------------------------------------------------
# Tier 3: branching rules
# ---------------------------------------------------------------------------


def _try_tier3(seq: A.Sequent) -> Optional[List[A.Sequent]]:
    # &-R
    for f in _sorted(seq.delta):
        if isinstance(f, A.And):
            base = seq.delta - {f}
            return [
                A.Sequent.from_iter(seq.gamma, base | {f.left}),
                A.Sequent.from_iter(seq.gamma, base | {f.right}),
            ]

    # |-L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Or):
            base = seq.gamma - {f}
            return [
                A.Sequent.from_iter(base | {f.left}, seq.delta),
                A.Sequent.from_iter(base | {f.right}, seq.delta),
            ]

    # ->L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Imp):
            base = seq.gamma - {f}
            return [
                A.Sequent.from_iter(base, seq.delta | {f.left}),
                A.Sequent.from_iter(base | {f.right}, seq.delta),
            ]

    # <=>-L
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Iff):
            base = seq.gamma - {f}
            return [
                A.Sequent.from_iter(base | {f.left, f.right}, seq.delta),
                A.Sequent.from_iter(base, seq.delta | {f.left, f.right}),
            ]

    # <=>-R
    for f in _sorted(seq.delta):
        if isinstance(f, A.Iff):
            base = seq.delta - {f}
            return [
                A.Sequent.from_iter(seq.gamma | {f.left}, base | {f.right}),
                A.Sequent.from_iter(seq.gamma | {f.right}, base | {f.left}),
            ]

    return None


# ---------------------------------------------------------------------------
# Tier 4: pattern-matching quantifier rules (LK' "copy" semantics)
# ---------------------------------------------------------------------------


def _tier4_targets(seq: A.Sequent) -> List[_HistKey]:
    targets: List[_HistKey] = []
    for f in _sorted(seq.gamma):
        if isinstance(f, A.Forall):
            targets.append(("L", f))
    for f in _sorted(seq.delta):
        if isinstance(f, A.Exists):
            targets.append(("R", f))
    return targets


def _apply_tier4(seq: A.Sequent, key: _HistKey, term: A.Term) -> A.Sequent:
    side, f = key
    if side == "L":
        new_body = A.substitute(f.body, f.var, term)
        new_g = seq.gamma | {new_body}
        return A.Sequent.from_iter(new_g, seq.delta)
    else:
        new_body = A.substitute(f.body, f.var, term)
        new_d = seq.delta | {new_body}
        return A.Sequent.from_iter(seq.gamma, new_d)


# ---------------- IMPROVED-SPECIFIC UTIL ----------------


def _term_size(t: A.Term) -> int:
    if isinstance(t, A.Var):
        return 1
    if isinstance(t, A.Func):
        return 1 + sum(_term_size(a) for a in t.args)
    return 1


def _collect_atoms(node, out: list) -> None:
    if isinstance(node, (A.Atom, A.Eq)):
        out.append(node)
    elif isinstance(node, A.Not):
        _collect_atoms(node.f, out)
    elif isinstance(node, (A.And, A.Or, A.Imp, A.Iff)):
        _collect_atoms(node.left, out)
        _collect_atoms(node.right, out)


def _would_close(seq: A.Sequent, side: str, atom) -> bool:
    opposite = seq.delta if side == "L" else seq.gamma
    for f in opposite:
        if f == atom:
            return True
        if isinstance(f, A.Not) and f.f == atom:
            return True
        if isinstance(atom, A.Not) and atom.f == f:
            return True
    return False


def _sequent_size(seq: A.Sequent) -> int:
    return len(seq.gamma) + len(seq.delta)


def _score_sequent(seq: A.Sequent) -> int:
    size = len(seq.gamma) + len(seq.delta)

    num_connectives = sum(
        1 for f in seq.gamma | seq.delta
        if isinstance(f, (A.And, A.Or, A.Imp, A.Iff))
    )

    num_quantifiers = sum(
        1 for f in seq.gamma | seq.delta
        if isinstance(f, (A.Forall, A.Exists))
    )

    return (
        5 * size
        + 3 * num_connectives
        + 7 * num_quantifiers
    )


def _normalize(seq: A.Sequent) -> Tuple:
    return (
        tuple(sorted(seq.gamma, key=str)),
        tuple(sorted(seq.delta, key=str)),
    )


# ---------------- TIER 4 (improved variant) ----------------

def _generate_instantiations(
    seq: A.Sequent, history: _History
) -> List[Tuple[int, A.Sequent, _History]]:
    candidates = []

    for key in _tier4_targets(seq):
        side, qf = key
        opposite = seq.delta if side == "L" else seq.gamma
        used = history.get(key, set())

        body_atoms = []
        _collect_atoms(qf.body, body_atoms)

        for target_formula in _sorted(opposite):
            target_atoms = []
            _collect_atoms(target_formula, target_atoms)

            for body_atom in body_atoms:
                for target_atom in target_atoms:
                    sigma = unify_formula(body_atom, target_atom)
                    if sigma is None or qf.var not in sigma:
                        continue

                    term = apply_subst_term(A.Var(qf.var), sigma)

                    if _term_size(term) > 5:
                        continue

                    if term in used:
                        continue

                    score = 0

                    instantiated = apply_subst_formula(body_atom, sigma)

                    if _would_close(seq, side, instantiated):
                        score += 1000

                    score -= _term_size(term)

                    if term in _candidate_terms(seq):
                        score += 5

                    new_seq = _apply_tier4(seq, key, term)
                    new_hist = _copy_history(history)
                    new_hist.setdefault(key, set()).add(term)

                    candidates.append((score, new_seq, new_hist))

    # fallback (textbook)
    if not candidates:
        for key in _tier4_targets(seq):
            for t in _candidate_terms(seq):
                if t not in history.get(key, set()):
                    new_seq = _apply_tier4(seq, key, t)
                    new_hist = _copy_history(history)
                    new_hist.setdefault(key, set()).add(t)
                    candidates.append((0, new_seq, new_hist))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[:TOP_K]


# ---------------- MAIN SEARCH ----------------

def _prove(seq: A.Sequent, state: _SearchState) -> bool:
    pq = []
    visited: Set = set()
    counter = 0

    heapq.heappush(pq, (0, counter, seq, {}))
    counter += 1

    while pq:
        state.check()
        state.expansions += 1

        if state.expansions > MAX_EXPANSIONS:
            return False

        _, _, seq, history = heapq.heappop(pq)

        key = _normalize(seq)
        if key in visited:
            continue
        visited.add(key)

        # Tier 1
        if _closes(seq):
            state.t1_closures += 1
            state.last_tier_fired = "t1"
            return True

        # Tier 2
        new_seq = _try_tier2(seq, state)
        if new_seq is not None:
            state.t2_applications += 1
            state.last_tier_fired = "t2"
            heapq.heappush(pq, (_score_sequent(new_seq), counter, new_seq, history))
            counter += 1
            continue

        # Tier 4 (before branching!) — each generated candidate is a Tier 4a
        # substitution choice. The fallback inside _generate_instantiations
        # uses the textbook unused-term rule, also Tier 4a.
        insts = _generate_instantiations(seq, history)
        if insts:
            state.t4a_substitutions += len(insts)
            state.last_tier_fired = "t4a"
        for score, s2, h2 in insts:
            heapq.heappush(pq, (_score_sequent(s2) - score, counter, s2, h2))
            counter += 1

        # Tier 3
        branches = _try_tier3(seq)
        if branches:
            state.t3_branchings += 1
            state.last_tier_fired = "t3"
            branches = sorted(branches, key=_score_sequent)
            for b in branches:
                heapq.heappush(pq, (_score_sequent(b), counter, b, _copy_history(history)))
                counter += 1

    return False


# ---------------- PUBLIC API ----------------

def prove(formula: A.Formula, timeout_ms: Optional[int] = 5000) -> ProofResult:
    seq = A.Sequent.from_iter([], [formula])
    deadline = (
        time.monotonic() + timeout_ms / 1000.0 if timeout_ms else None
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
        ok = _prove(seq, state)
    except (_TimeoutSignal, RecursionError):
        return _make_result(Result.UNKNOWN)

    return _make_result(Result.PROVED if ok else Result.NO_PROOF)


def prove_problem(
    axioms: List[A.Formula],
    conjecture: A.Formula,
    timeout_ms: Optional[int] = 5000,
) -> ProofResult:
    if not axioms:
        return prove(conjecture, timeout_ms)

    conj = axioms[0]
    for ax in axioms[1:]:
        conj = A.And(conj, ax)

    return prove(A.Imp(conj, conjecture), timeout_ms)