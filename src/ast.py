"""
Abstract syntax tree for first-order logic formulae.

Terms and Formulae are strictly disjoint, following Definition 2.2 of the
textbook (book p.47 / PDF p.56). Function symbols build terms; relation
symbols build atomic formulae. Mixing them is a type error, not a parser
error.

All nodes are frozen dataclasses so that:
  - they are hashable (required for sequent set semantics)
  - structural equality is automatic
  - they can serve as dict keys (used for instantiation history in Tier 4a)
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from typing import FrozenSet, Tuple, Union

# ---------------------------------------------------------------------------
# Terms
# ---------------------------------------------------------------------------


class Term:
    """Marker base class for terms. Use isinstance(x, Term) to test."""

    __slots__ = ()


@dataclass(frozen=True)
class Var(Term):
    """A variable. By TPTP convention the name starts with an uppercase letter."""

    name: str


@dataclass(frozen=True)
class Const(Term):
    """A 0-ary function symbol (a constant). Lowercase by TPTP convention."""

    name: str


@dataclass(frozen=True)
class Func(Term):
    """An n-ary function application f(t1, ..., tn) with n >= 1."""

    name: str
    args: Tuple[Term, ...]


# ---------------------------------------------------------------------------
# Formulae
# ---------------------------------------------------------------------------


class Formula:
    """Marker base class for formulae."""

    __slots__ = ()


@dataclass(frozen=True)
class Top(Formula):
    """Truth (T in the lecture, $true in TPTP, top in the textbook)."""


@dataclass(frozen=True)
class Bot(Formula):
    """Falsity (F in the lecture, $false in TPTP, bottom in the textbook)."""


@dataclass(frozen=True)
class Atom(Formula):
    """An atomic formula R(t1, ..., tn). n may be 0 for propositional letters."""

    pred: str
    args: Tuple[Term, ...]


@dataclass(frozen=True)
class Eq(Formula):
    """First-order equality: t1 = t2. Treated as a built-in atomic formula."""

    left: Term
    right: Term


@dataclass(frozen=True)
class Not(Formula):
    f: Formula


@dataclass(frozen=True)
class And(Formula):
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Or(Formula):
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Imp(Formula):
    """Implication left -> right."""

    left: Formula
    right: Formula


@dataclass(frozen=True)
class Iff(Formula):
    """Bi-implication left <-> right. Not in LK' directly; expand to (l->r) & (r->l)."""

    left: Formula
    right: Formula


@dataclass(frozen=True)
class Forall(Formula):
    var: str
    body: Formula


@dataclass(frozen=True)
class Exists(Formula):
    var: str
    body: Formula


# ---------------------------------------------------------------------------
# Sequents
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Sequent:
    """Gamma |- Delta. Antecedent and succedent are SETS of formulae per LK'."""

    gamma: FrozenSet[Formula]
    delta: FrozenSet[Formula]

    @staticmethod
    def from_iter(gamma, delta) -> "Sequent":
        return Sequent(frozenset(gamma), frozenset(delta))


@dataclass(frozen=True)
class AnnotatedFormula:
    """A TPTP fof(name, role, formula) annotation."""

    name: str
    role: str
    formula: Formula


# ---------------------------------------------------------------------------
# Free variables
# ---------------------------------------------------------------------------


def free_vars(node: Union[Term, Formula]) -> FrozenSet[str]:
    """Return the set of free variable names in a term or formula."""
    if isinstance(node, Var):
        return frozenset((node.name,))
    if isinstance(node, Const):
        return frozenset()
    if isinstance(node, Func):
        return reduce(
            lambda acc, a: acc | free_vars(a), node.args, frozenset()
        )
    if isinstance(node, (Top, Bot)):
        return frozenset()
    if isinstance(node, Atom):
        return reduce(
            lambda acc, a: acc | free_vars(a), node.args, frozenset()
        )
    if isinstance(node, Eq):
        return free_vars(node.left) | free_vars(node.right)
    if isinstance(node, Not):
        return free_vars(node.f)
    if isinstance(node, (And, Or, Imp, Iff)):
        return free_vars(node.left) | free_vars(node.right)
    if isinstance(node, (Forall, Exists)):
        return free_vars(node.body) - frozenset((node.var,))
    raise TypeError(f"free_vars: unknown node {type(node).__name__}")


# ---------------------------------------------------------------------------
# Bound and all variables (helpers for fresh-name generation)
# ---------------------------------------------------------------------------


def all_vars(node: Union[Term, Formula]) -> FrozenSet[str]:
    """Return every variable name appearing in node, free or bound."""
    if isinstance(node, Var):
        return frozenset((node.name,))
    if isinstance(node, (Const, Top, Bot)):
        return frozenset()
    if isinstance(node, Func):
        return reduce(lambda a, b: a | all_vars(b), node.args, frozenset())
    if isinstance(node, Atom):
        return reduce(lambda a, b: a | all_vars(b), node.args, frozenset())
    if isinstance(node, Eq):
        return all_vars(node.left) | all_vars(node.right)
    if isinstance(node, Not):
        return all_vars(node.f)
    if isinstance(node, (And, Or, Imp, Iff)):
        return all_vars(node.left) | all_vars(node.right)
    if isinstance(node, (Forall, Exists)):
        return all_vars(node.body) | frozenset((node.var,))
    raise TypeError(f"all_vars: unknown node {type(node).__name__}")


def fresh_var_name(used: FrozenSet[str], base: str = "X") -> str:
    """Return a variable name that is not in `used`, derived from `base`."""
    if base not in used:
        return base
    i = 1
    while True:
        candidate = f"{base}{i}"
        if candidate not in used:
            return candidate
        i += 1


# ---------------------------------------------------------------------------
# Capture-avoiding substitution
# ---------------------------------------------------------------------------


def substitute(
    node: Union[Term, Formula], var: str, term: Term
) -> Union[Term, Formula]:
    """Replace free occurrences of variable `var` in `node` with `term`.

    Capture-avoiding: when descending under a quantifier whose bound variable
    appears free in `term`, alpha-rename the quantifier first.
    """
    if isinstance(node, Var):
        return term if node.name == var else node
    if isinstance(node, Const):
        return node
    if isinstance(node, Func):
        return Func(
            node.name, tuple(substitute(a, var, term) for a in node.args)
        )
    if isinstance(node, (Top, Bot)):
        return node
    if isinstance(node, Atom):
        return Atom(
            node.pred, tuple(substitute(a, var, term) for a in node.args)
        )
    if isinstance(node, Eq):
        return Eq(
            substitute(node.left, var, term),
            substitute(node.right, var, term),
        )
    if isinstance(node, Not):
        return Not(substitute(node.f, var, term))
    if isinstance(node, And):
        return And(
            substitute(node.left, var, term),
            substitute(node.right, var, term),
        )
    if isinstance(node, Or):
        return Or(
            substitute(node.left, var, term),
            substitute(node.right, var, term),
        )
    if isinstance(node, Imp):
        return Imp(
            substitute(node.left, var, term),
            substitute(node.right, var, term),
        )
    if isinstance(node, Iff):
        return Iff(
            substitute(node.left, var, term),
            substitute(node.right, var, term),
        )
    if isinstance(node, (Forall, Exists)):
        cls = type(node)
        # Bound by this quantifier: substitution does not enter the body.
        if node.var == var:
            return node
        # No capture risk.
        if node.var not in free_vars(term):
            return cls(node.var, substitute(node.body, var, term))
        # Alpha-rename to avoid capture.
        used = (
            all_vars(node.body)
            | free_vars(term)
            | frozenset((var, node.var))
        )
        new_var = fresh_var_name(used, node.var)
        renamed_body = substitute(node.body, node.var, Var(new_var))
        return cls(new_var, substitute(renamed_body, var, term))
    raise TypeError(f"substitute: unknown node {type(node).__name__}")


# ---------------------------------------------------------------------------
# Pretty-printing (TPTP-flavoured, fully parenthesised — round-trip safe)
# ---------------------------------------------------------------------------


def pretty(node: Union[Term, Formula]) -> str:
    """Render a term or formula as a TPTP-flavoured string.

    Fully parenthesises binary connectives, so reparsing produces an equal AST
    (modulo associativity which the parser left-folds).

    The result is memoised on the node (via ``object.__setattr__`` to bypass
    frozen-dataclass write protection). This is essential when the AST shares
    subtrees — e.g. after ``_expand_iff`` produces a DAG with O(N) unique
    nodes but 2^N logical paths. Without memoisation, ``pretty`` recurses
    along every path and hangs on deep ``<=>`` chains (SYN007+1.014 with 27
    nested biconditionals being the canonical case). With memoisation the
    cost is O(unique nodes).
    """
    try:
        return node.__dict__["_pretty_cache"]
    except KeyError:
        pass
    result = _compute_pretty(node)
    object.__setattr__(node, "_pretty_cache", result)
    return result


def _compute_pretty(node: Union[Term, Formula]) -> str:
    """Uncached body of :func:`pretty` — recurses through ``pretty`` so each
    unique sub-node is rendered exactly once and the result is cached."""
    if isinstance(node, Var):
        return node.name
    if isinstance(node, Const):
        return node.name
    if isinstance(node, Func):
        return f"{node.name}({', '.join(pretty(a) for a in node.args)})"
    if isinstance(node, Top):
        return "$true"
    if isinstance(node, Bot):
        return "$false"
    if isinstance(node, Atom):
        if not node.args:
            return node.pred
        return f"{node.pred}({', '.join(pretty(a) for a in node.args)})"
    if isinstance(node, Eq):
        return f"({pretty(node.left)} = {pretty(node.right)})"
    if isinstance(node, Not):
        return f"~ {pretty(node.f)}"
    if isinstance(node, And):
        return f"({pretty(node.left)} & {pretty(node.right)})"
    if isinstance(node, Or):
        return f"({pretty(node.left)} | {pretty(node.right)})"
    if isinstance(node, Imp):
        return f"({pretty(node.left)} => {pretty(node.right)})"
    if isinstance(node, Iff):
        return f"({pretty(node.left)} <=> {pretty(node.right)})"
    if isinstance(node, Forall):
        return f"! [{node.var}] : {pretty(node.body)}"
    if isinstance(node, Exists):
        return f"? [{node.var}] : {pretty(node.body)}"
    raise TypeError(f"pretty: unknown node {type(node).__name__}")


# ---------------------------------------------------------------------------
# Hash memoisation
#
# The dataclasses above rely on the auto-generated ``__hash__``, which
# recomputes ``hash(tuple_of_fields)`` from scratch on every call. For deeply
# nested ASTs that share subtrees — e.g. the expansion of ``Iff(A, B)`` to
# ``And(Imp(A, B), Imp(B, A))`` applied recursively across the 27 nested
# biconditionals in SYN007+1.014 / Pelletier 71 — the same nodes get rehashed
# exponentially many times. Inserting the formula into a frozenset (i.e.
# building the bottom sequent) then becomes effectively non-terminating, and
# the wall-clock timeout cannot pre-empt the C-level set construction.
#
# Memoising ``__hash__`` on each instance converts the cost from O(tree) to
# O(unique nodes). ``__eq__`` is unchanged, so observable behaviour is
# identical — only speed differs. ``object.__setattr__`` is used to bypass
# frozen-dataclass write protection.
# ---------------------------------------------------------------------------


def _add_cached_hash(cls):
    """Wrap ``cls.__hash__`` so the result is memoised on each instance."""
    original_hash = cls.__hash__

    def __hash__(self):
        try:
            return self.__dict__["_hash_cache"]
        except KeyError:
            h = original_hash(self)
            object.__setattr__(self, "_hash_cache", h)
            return h

    cls.__hash__ = __hash__


for _cls in (
    Var, Const, Func,
    Top, Bot, Atom, Eq, Not,
    And, Or, Imp, Iff,
    Forall, Exists,
    Sequent, AnnotatedFormula,
):
    _add_cached_hash(_cls)


__all__ = [
    "Term",
    "Var",
    "Const",
    "Func",
    "Formula",
    "Top",
    "Bot",
    "Atom",
    "Eq",
    "Not",
    "And",
    "Or",
    "Imp",
    "Iff",
    "Forall",
    "Exists",
    "Sequent",
    "AnnotatedFormula",
    "free_vars",
    "all_vars",
    "fresh_var_name",
    "substitute",
    "pretty",
]
