"""
Robinson unification on first-order terms and atomic formulae.

A *substitution* is a ``dict[str, Term]`` mapping variable names to terms.
``unify_terms`` and ``unify_formula`` return either a most general unifier
(MGU) or ``None`` if no unifier exists.

Used by the improved prover (``src/prover/improved.py``) to drive Tier 4a
term selection: when ``forall x. A`` fires on the LHS, we try to unify ``A``
against each formula on the RHS; if any unifier binds ``x`` to a concrete
term, that term is the obvious choice for the substitution.

The implementation is the textbook recursive Robinson algorithm with an
occurs-check, which keeps it sound. It is not the linear-time
Martelli-Montanari version, but at the formula sizes our benchmarks exercise
the difference is well below per-problem variance.
"""
from __future__ import annotations

from typing import Dict, Optional

from src import ast as A


# A substitution maps variable *names* (str) to Term values. Variable names
# rather than Var objects so that lookup is cheap and copying is trivial.
Substitution = Dict[str, A.Term]


# ---------------------------------------------------------------------------
# Substitution application (specialised for Term and Formula)
# ---------------------------------------------------------------------------


def apply_subst_term(term: A.Term, sigma: Substitution) -> A.Term:
    """Apply ``sigma`` to a term."""
    if isinstance(term, A.Var):
        # Repeated lookup — handle chained substitutions like {X -> Y, Y -> a}.
        seen = set()
        cur = term
        while isinstance(cur, A.Var) and cur.name in sigma:
            if cur.name in seen:
                # Cycle (should not happen with occurs-check, but defend).
                return cur
            seen.add(cur.name)
            cur = sigma[cur.name]
        if isinstance(cur, A.Var):
            return cur
        return apply_subst_term(cur, sigma)
    if isinstance(term, A.Const):
        return term
    if isinstance(term, A.Func):
        return A.Func(term.name, tuple(apply_subst_term(a, sigma) for a in term.args))
    raise TypeError(f"apply_subst_term: not a term: {type(term).__name__}")


def apply_subst_formula(node, sigma: Substitution):
    """Apply ``sigma`` to a formula. Substitutes free variables only."""
    if isinstance(node, A.Atom):
        return A.Atom(node.pred, tuple(apply_subst_term(a, sigma) for a in node.args))
    if isinstance(node, A.Eq):
        return A.Eq(apply_subst_term(node.left, sigma), apply_subst_term(node.right, sigma))
    if isinstance(node, (A.Top, A.Bot)):
        return node
    if isinstance(node, A.Not):
        return A.Not(apply_subst_formula(node.f, sigma))
    if isinstance(node, (A.And, A.Or, A.Imp, A.Iff)):
        return type(node)(
            apply_subst_formula(node.left, sigma),
            apply_subst_formula(node.right, sigma),
        )
    if isinstance(node, (A.Forall, A.Exists)):
        # Drop any binding for the bound variable while descending under it.
        sub = {k: v for k, v in sigma.items() if k != node.var}
        return type(node)(node.var, apply_subst_formula(node.body, sub))
    raise TypeError(f"apply_subst_formula: unknown node {type(node).__name__}")


# ---------------------------------------------------------------------------
# Occurs-check
# ---------------------------------------------------------------------------


def _occurs_in(var_name: str, term: A.Term) -> bool:
    """True if ``var_name`` occurs anywhere inside ``term``."""
    if isinstance(term, A.Var):
        return term.name == var_name
    if isinstance(term, A.Const):
        return False
    if isinstance(term, A.Func):
        return any(_occurs_in(var_name, a) for a in term.args)
    return False


# ---------------------------------------------------------------------------
# Term unification (Robinson)
# ---------------------------------------------------------------------------


def unify_terms(
    t1: A.Term, t2: A.Term, sigma: Optional[Substitution] = None
) -> Optional[Substitution]:
    """Return a substitution that makes ``t1`` and ``t2`` equal, or ``None``."""
    if sigma is None:
        sigma = {}
    t1 = apply_subst_term(t1, sigma)
    t2 = apply_subst_term(t2, sigma)

    if t1 == t2:
        return sigma

    if isinstance(t1, A.Var):
        return _bind(t1.name, t2, sigma)
    if isinstance(t2, A.Var):
        return _bind(t2.name, t1, sigma)

    if isinstance(t1, A.Const) and isinstance(t2, A.Const):
        return None  # different constants, can't unify

    if isinstance(t1, A.Func) and isinstance(t2, A.Func):
        if t1.name != t2.name or len(t1.args) != len(t2.args):
            return None
        for a, b in zip(t1.args, t2.args):
            sigma = unify_terms(a, b, sigma)
            if sigma is None:
                return None
        return sigma

    return None  # type mismatch (Const vs Func, etc.)


def _bind(var: str, term: A.Term, sigma: Substitution) -> Optional[Substitution]:
    """Add ``var := term`` to ``sigma``, with occurs-check."""
    if isinstance(term, A.Var) and term.name == var:
        return sigma
    if _occurs_in(var, term):
        return None
    new_sigma = dict(sigma)
    new_sigma[var] = term
    return new_sigma


# ---------------------------------------------------------------------------
# Formula unification (atom-level, what the prover actually uses)
# ---------------------------------------------------------------------------


def unify_formula(
    f1, f2, sigma: Optional[Substitution] = None
) -> Optional[Substitution]:
    """Try to make ``f1`` and ``f2`` syntactically equal via a substitution.

    Returns the unifier or ``None``. Handles atomic forms and structural
    matches over compound formulae and quantifiers.
    """
    if sigma is None:
        sigma = {}

    if type(f1) is not type(f2):
        return None

    if isinstance(f1, (A.Top, A.Bot)):
        return sigma

    if isinstance(f1, A.Atom):
        if f1.pred != f2.pred or len(f1.args) != len(f2.args):
            return None
        for a, b in zip(f1.args, f2.args):
            sigma = unify_terms(a, b, sigma)
            if sigma is None:
                return None
        return sigma

    if isinstance(f1, A.Eq):
        sigma = unify_terms(f1.left, f2.left, sigma)
        if sigma is None:
            return None
        return unify_terms(f1.right, f2.right, sigma)

    if isinstance(f1, A.Not):
        return unify_formula(f1.f, f2.f, sigma)

    if isinstance(f1, (A.And, A.Or, A.Imp, A.Iff)):
        sigma = unify_formula(f1.left, f2.left, sigma)
        if sigma is None:
            return None
        return unify_formula(f1.right, f2.right, sigma)

    if isinstance(f1, (A.Forall, A.Exists)):
        # Conservative: only unify if bound variable names agree. A fully
        # principled treatment alpha-renames first; Tier 4a only ever calls
        # this on the body of a quantifier, so the strict version suffices.
        if f1.var != f2.var:
            return None
        return unify_formula(f1.body, f2.body, sigma)

    return None
