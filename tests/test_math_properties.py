"""
Property tests for the math layer (Phase 2b): random expression trees go
SymPy → MathML → libsbml ASTNode → SymPy (and → formula string → SymPy) and must
stay equal, symbolically where SymPy can decide it, otherwise numerically at
random points.
"""

from __future__ import annotations

import math

import libsbml
import mpmath
import numpy as np
import pytest
import sympy as sp
from sympy.functions.elementary.piecewise import ExprCondPair

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import HealthCheck, assume, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from ode2sbml.converters.mathml_utils import (  # noqa: E402
    astnode_to_formula,
    astnode_to_sympy,
    parse_formula,
    quotient,
    rem,
    sympy_to_astnode,
)

X, Y, Z = sp.symbols("x y z")
SYMS = (X, Y, Z)

leaf = st.one_of(
    st.sampled_from(SYMS),
    st.integers(min_value=-5, max_value=9).map(sp.Integer),
    # |v| in [1e-3, 50]: tiny literals make comparisons ill-conditioned once SymPy
    # rearranges them (1 < 1 + 7e-49 is False in floating point).
    st.tuples(st.floats(min_value=1e-3, max_value=50), st.booleans()).map(
        lambda t: sp.Float(repr(-t[0] if t[1] else t[0]), 17)
    ),
    st.just(sp.pi),
    st.just(sp.E),
)

UNARY = [sp.exp, sp.sin, sp.cos, sp.tan, sp.Abs, sp.floor, sp.ceiling, sp.sqrt, sp.log, sp.tanh, sp.asin]
BINARY = [
    lambda a, b: a + b,
    lambda a, b: a - b,
    lambda a, b: a * b,
    lambda a, b: a / b,
    lambda a, b: a**b,
    lambda a, b: sp.Max(a, b),
    lambda a, b: sp.Min(a, b),
    lambda a, b: rem(a, b),
    lambda a, b: quotient(a, b),
    lambda a, b: sp.Mod(a, b),
]
RELATIONS = [sp.Lt, sp.Le, sp.Gt, sp.Ge, sp.Eq, sp.Ne]


def _safe(build):
    """SymPy evaluates while building; drop trees SBML cannot express (complex, zoo)."""

    def f(t):
        try:
            e = build(t)
        except (ValueError, TypeError, ZeroDivisionError):
            return None
        if e.has(sp.I, sp.zoo) or isinstance(e, sp.logic.boolalg.Boolean):
            return None
        # Non-real constants (asin(2), (-pi/5)**log(4)) are NaN in SBML, but SymPy folds them
        # as complex numbers, differently in equivalent forms, and Piecewise can recurse
        # without end on them (DEC-018).
        if _has_nonreal_constant(e):
            return None
        # SymPy folds constant subtrees exactly; floor(50.0**(50.0**50.0)) would be
        # an integer with ~1e85 digits. Keep literals in float range.
        if any(abs(n) > 1e30 for n in e.atoms(sp.Number) if n.is_finite and n.is_real):
            return None
        return e

    return f


def _compares_a_variable(lhs, rhs) -> bool:
    """False for a comparison of two constants: SymPy 1.14 can loop forever making
    ``Piecewise((x, Eq(-1, (-pi/5)**log(4))), (y, True))`` (DEC-018)."""
    return bool(sp.sympify(lhs).free_symbols | sp.sympify(rhs).free_symbols)


def _clear_of_literals(expr, pts) -> bool:
    """No sample coordinate within 1e-12 (relative) of a float literal in *expr*.

    MathML written by libsbml holds 15 significant digits (DEC-017), so a comparison
    evaluated exactly at its threshold (``y > 1.8882796607265349`` at y = that value)
    can flip after the round trip.
    """
    lits = [abs(float(n)) for n in expr.atoms(sp.Float) if n.is_finite]
    return not any(abs(abs(v) - c) <= 1e-12 * max(c, 1.0) for p in pts for v in p for c in lits)


def _as_written(expr):
    """*expr* with every float, and every integer outside 32 bits, at the 15 significant
    digits libsbml writes (DEC-017).

    What a MathML round trip through libsbml promises: near a discontinuity
    (``rem(10.999999999999993, y)`` is written ``rem(11, y)``) the 16th digit matters,
    and ``sin(5710499588167406)`` is written ``sin(5.71049958816741e15)``.
    """
    def written(n):  # the double libsbml reads back, not a 60-bit Float of the text
        return sp.Float(float(f"{float(n):.15g}"))

    swap = {f: written(f) for f in expr.atoms(sp.Float) if f.is_finite}
    swap |= {n: written(n) for n in expr.atoms(sp.Integer) if not -(2**31) <= n < 2**31}
    with sp.evaluate(False):
        return expr.xreplace(swap)


_MPMATH = [
    {
        "rem": lambda a, b: mpmath.sign(a / b) * mpmath.floor(abs(a / b)) * -b + a,
        "quotient": lambda a, b: mpmath.sign(a / b) * mpmath.floor(abs(a / b)),
    },
    "mpmath",
]


def _has_nonreal_constant(e) -> bool:
    """True if a constant subtree of *e* evaluates to a non-real number.

    Evaluated with mpmath, not with SymPy's assumptions: those are cached globally, so
    the answer (or an evalf PrecisionExhausted) could differ between hypothesis runs.
    """
    for t in sp.preorder_traversal(e):
        if t.free_symbols or t.is_Atom or isinstance(t, (sp.logic.boolalg.Boolean, ExprCondPair)) or t.is_Relational:
            continue  # an ExprCondPair is one piece of a Piecewise, which is checked as a whole
        try:
            with mpmath.workdps(30):
                v = sp.lambdify((), t, modules=_MPMATH)()
        except (ArithmeticError, ValueError, TypeError, NameError, NotImplementedError):
            return True  # cannot be evaluated as a number: leave the tree out
        if isinstance(v, mpmath.mpc) and abs(v.imag) > 1e-25 * max(1, abs(v)):
            return True
    return False


def _extend(children):
    unary = st.tuples(st.sampled_from(UNARY), children).map(_safe(lambda t: t[0](t[1])))
    binary = st.tuples(st.sampled_from(BINARY), children, children).map(
        _safe(lambda t: t[0](t[1], t[2]))
    )
    piecewise = (
        st.tuples(children, children, st.sampled_from(RELATIONS), children, children)
        .filter(lambda t: _compares_a_variable(t[3], t[4]))
        .map(_safe(lambda t: sp.Piecewise((t[0], t[2](t[3], t[4])), (t[1], True))))
    )
    return st.one_of(unary, binary, piecewise).filter(lambda e: e is not None)


exprs = st.recursive(leaf, _extend, max_leaves=6)
small_exprs = st.recursive(leaf, _extend, max_leaves=3)  # four of these per boolean case
points = st.tuples(*[st.floats(min_value=0.1, max_value=4.0) for _ in SYMS])


_MODULES = [
    {
        "rem": lambda a, b: np.fmod(a, b),
        "quotient": lambda a, b: np.trunc(a / b),
        "Mod": lambda a, b: a - b * np.floor(a / b),
    },
    "numpy",
]


def _num(expr, pt):
    """IEEE evaluation with NumPy: domain errors give NaN, as in SBML simulators.

    NumPy evaluates every branch, so equivalent forms (ITE vs And/Or) agree even
    where one branch is undefined.
    """
    # NumPy's mod differs from a - b*floor(a/b) at discontinuities (np.mod(1, 0.1) is
    # 0.0999...); SBML writes Mod in the expanded form, so evaluate both sides that way.
    # Unevaluated, or SymPy distributes 1/b into a Piecewise b and folds 1/0.75 to a
    # 15-digit 1.33333333333333, so floor(0.75/b) becomes floor(0.999...) = 0.
    with sp.evaluate(False):
        expr = expr.replace(sp.Mod, lambda a, b: a - b * sp.floor(a / b))
        # lambdify prints a 53-bit Float with 15 digits (1/0.75 as 1.33333333333333);
        # at 25 digits it prints the exact double
        expr = expr.xreplace({f: sp.Float(f, 25) for f in expr.atoms(sp.Float)})
    try:
        f = sp.lambdify(SYMS, expr, modules=_MODULES)
        with np.errstate(all="ignore"):
            # np.float64 arguments keep every operation in NumPy: with Python floats,
            # (-1.8)**z**(1/2) is complex while (-1.8)**sqrt(z) is NaN.
            v = complex(np.asarray(f(*map(np.float64, pt)), dtype=float))
    except (ZeroDivisionError, OverflowError, TypeError, ValueError, RecursionError, NameError):
        return None
    return v


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    if math.isnan(a.real) or math.isnan(b.real):
        return math.isnan(a.real) and math.isnan(b.real)
    if any(not math.isfinite(c) for c in (a.real, a.imag, b.real, b.imag)):
        return (not all(math.isfinite(c) for c in (a.real, a.imag))) and (
            not all(math.isfinite(c) for c in (b.real, b.imag))
        )
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def _equal(a, b, pts) -> bool:
    # Structural equality first (cheap); otherwise compare at random points.
    # sp.simplify is not used: on nested piecewise trees it can take minutes.
    if a == b:
        return True
    return all(_close(_num(a, p), _num(b, p)) for p in pts)


SETTINGS = settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)


@SETTINGS
@given(expr=exprs, pts=st.lists(points, min_size=3, max_size=3))
def test_sympy_mathml_libsbml_round_trip(expr, pts):
    """Spec §3.4.1 (pp. 20-21): random expression trees over the MathML subset survive SymPy -> MathML -> libsbml -> SymPy."""
    assume(_clear_of_literals(expr, pts))
    node = sympy_to_astnode(expr)
    assert node is not None, "libsbml rejected the generated MathML"
    assert libsbml.writeMathMLToString(node)
    back = astnode_to_sympy(node)
    assert _equal(_as_written(expr), back, pts), f"{expr}  →  {back}"


@SETTINGS
@given(expr=exprs, pts=st.lists(points, min_size=3, max_size=3))
def test_formula_string_round_trip(expr, pts):
    """The formula text written by the reader parses back to the same expression."""
    assume(_clear_of_literals(expr, pts))
    text = astnode_to_formula(sympy_to_astnode(expr))
    back = parse_formula(text, component_ids={"x", "y", "z"})
    assert _equal(_as_written(expr), back, pts), f"{expr}  →  {text!r}  →  {back}"


@SETTINGS
@given(
    a=small_exprs,
    b=small_exprs,
    rel=st.sampled_from(RELATIONS),
    op=st.sampled_from([sp.And, sp.Or, sp.Xor]),
    c=small_exprs,
    d=small_exprs,
    rel2=st.sampled_from(RELATIONS),
    pts=st.lists(points, min_size=3, max_size=3),
)
def test_boolean_round_trip(a, b, rel, op, c, d, rel2, pts):
    """Spec §3.4.1 (p. 21): relational and logical operators survive the round trip."""
    assume(_compares_a_variable(a, b) and _compares_a_variable(c, d))
    try:
        cond = op(rel(a, b), rel2(c, d))
        assume(cond not in (sp.true, sp.false))
        expr = sp.Piecewise((X, cond), (Y, True))
    except TypeError:  # comparing a non-real constant: not expressible in SBML
        assume(False)
    except RecursionError:  # SymPy's Piecewise.eval, building the input itself (DEC-018)
        assume(False)
    assume(not expr.has(sp.I, sp.zoo))
    assume(_clear_of_literals(expr, pts))
    back = astnode_to_sympy(sympy_to_astnode(expr))
    assert _equal(_as_written(expr), back, pts), f"{expr}  →  {back}"
