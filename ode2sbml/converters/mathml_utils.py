"""
MathML utilities: formula strings ↔ SymPy ↔ SBML MathML (libsbml ASTs).

Formula strings in the IR use SymPy syntax with a few SBML-specific names:

=======================  ==========================================================
In a formula string      SBML MathML (spec §3.4, pp. 20-33)
=======================  ==========================================================
``t`` / ``time``         ``<csymbol definitionURL=".../symbols/time">`` (§3.4.6)
``avogadro``             ``<csymbol definitionURL=".../symbols/avogadro">``
``delay(x, d)``          ``<csymbol definitionURL=".../symbols/delay">`` applied
``rateOf(x)``            ``<csymbol definitionURL=".../symbols/rateOf">`` applied
``rem(a, b)``            ``<rem/>`` (truncated division: sign follows ``a``)
``quotient(a, b)``       ``<quotient/>`` (integer part of a/b, truncated toward 0)
``Mod(a, b)``            ``a - b*floor(a/b)`` (SymPy's floored modulo; no MathML twin)
``Max``/``Min``          ``<max/>``/``<min/>`` (L3V2 additions)
``Implies(a, b)``        ``<implies/>``
``Piecewise(...)``       ``<piecewise>``
``Heaviside(x)``         ``<piecewise>`` (rewritten; ``H(0) = 1/2`` as in SymPy)
``units(2, mole)``       ``<cn sbml:units="mole">2</cn>`` (§3.4.2)
``f(x)``                 call of FunctionDefinition ``f`` (§4.3.4)
``pi``, ``oo``, ``nan``  ``<pi/>``, ``<infinity/>``, ``<notanumber/>``
``exponentiale``         ``<exponentiale/>`` (``E`` and ``e`` stay ordinary ids)
``true``/``false``       ``<true/>``/``<false/>``
=======================  ==========================================================

Which names are the time symbol and the Avogadro symbol is configurable per model
(``ODEModel.time_symbols`` / ``ODEModel.avogadro_symbol``). A declared component id
always wins over a built-in constant name.

Numeric literals and units (spec §3.4.2 p. 22, §3.4.12 p. 31): a literal written as
``units(v, u)`` carries ``sbml:units="u"``. A bare literal gets
``sbml:units="dimensionless"`` only where it must be dimensionless — as a factor of a
product or quotient, an exponent, or an argument of a transcendental function. In
additive, relational, ``min``/``max`` and ``piecewise``-value positions its units are
those of its context, so none are invented (see decision DEC-006).
"""

from __future__ import annotations

import keyword
import re
from collections.abc import Iterable, Sequence

import libsbml
import sympy as sp
from sbmlmath import SBMLMathMLParser, SBMLMathMLPrinter, TimeSymbol
from sbmlmath import avogadro as _AVOGADRO
from sbmlmath import delay as _DELAY
from sbmlmath import rate_of as _RATE_OF
from sbmlmath.cfunction import CFunction
from sbmlmath.csymbol import CSymbol
from sympy.core.logic import fuzzy_and
from sympy.printing.str import StrPrinter

# Symbols that are not valid in SBML math
_INVALID_PREFIXES = ("np.", "numpy.", "math.", "scipy.")

DEFAULT_TIME_SYMBOLS: tuple[str, ...] = ("t", "time")
DEFAULT_AVOGADRO_SYMBOL = "avogadro"

URL_TIME = "http://www.sbml.org/sbml/symbols/time"
URL_AVOGADRO = "http://www.sbml.org/sbml/symbols/avogadro"
URL_DELAY = "http://www.sbml.org/sbml/symbols/delay"
URL_RATE_OF = "http://www.sbml.org/sbml/symbols/rateOf"


# ---------------------------------------------------------------------------
# SBML operators without a SymPy equivalent
# ---------------------------------------------------------------------------


def _trunc_div_args(fn, prec):
    a, b = (x.evalf(prec) for x in fn.args)
    if not (a.is_Number and b.is_Number) or b == 0 or not (a.is_finite and b.is_finite):
        return None
    return a, b, sp.Integer(int(a / b))  # int() truncates toward zero


class rem(sp.Function):  # noqa: N801 - SBML name
    """SBML ``<rem/>``: remainder of truncated division (sign of the dividend).

    Kept unevaluated (so it writes back as ``<rem/>``); evaluates numerically.
    """

    nargs = 2

    def _eval_evalf(self, prec):
        r = _trunc_div_args(self, prec)
        return None if r is None else (r[0] - r[1] * r[2]).evalf(prec)

    def _eval_is_real(self):
        return fuzzy_and(a.is_real for a in self.args)


class quotient(sp.Function):  # noqa: N801 - SBML name
    """SBML ``<quotient/>``: integer part of ``a/b``, truncated toward zero."""

    nargs = 2

    def _eval_evalf(self, prec):
        r = _trunc_div_args(self, prec)
        return None if r is None else sp.Float(r[2], prec)

    def _eval_is_real(self):
        return fuzzy_and(a.is_real for a in self.args)

    def _eval_is_integer(self):
        # an integer part, for finite real a and nonzero b; without it, floor(quotient(e, 1))
        # makes evalf tell 2 from 2 and raise PrecisionExhausted
        a, b = self.args
        return fuzzy_and([a.is_real, a.is_finite, b.is_real, b.is_finite, b.is_nonzero])


class units(sp.Function):  # noqa: N801 - formula syntax
    """``units(value, unit_id)``: a literal with an explicit ``sbml:units`` (spec §3.4.2)."""

    nargs = 2


def _n_ary(fn, name: str):
    """max/min need at least one argument: with none they are undefined (spec §3.4.1 p. 21),
    while SymPy would silently return its identity element (-oo / oo)."""

    def call(*args):
        if not args:
            raise ValueError(f"{name}() needs at least one argument (spec §3.4.1 p. 21).")
        return fn(*args)

    return call


_BUILTIN_CALLS: dict[str, object] = {
    # name in formula -> SymPy callable
    "delay": _DELAY,
    "rateOf": _RATE_OF,
    "rem": rem,
    "quotient": quotient,
    "units": units,
    "ln": sp.log,
    "log10": lambda x: sp.log(x, 10),
    "pow": sp.Pow,
    "power": sp.Pow,
    "ceil": sp.ceiling,
    "root": lambda n, x: sp.root(x, n),
    "Max": _n_ary(sp.Max, "Max"),
    "Min": _n_ary(sp.Min, "Min"),
    "max": _n_ary(sp.Max, "max"),
    "min": _n_ary(sp.Min, "min"),
    "piecewise": None,  # handled by _piecewise_l3 below
}

_CONSTANTS: dict[str, object] = {
    "pi": sp.pi,
    "oo": sp.oo,
    "inf": sp.oo,
    "infinity": sp.oo,
    "INF": sp.oo,
    "nan": sp.nan,
    "NaN": sp.nan,
    "notanumber": sp.nan,
    "exponentiale": sp.E,
    "true": sp.true,
    "false": sp.false,
    "True": sp.true,
    "False": sp.false,
}


#: Spellings the formula printer may use for each constant, in order of preference.
#: It takes the first one that no component id shadows (component ids always win
#: in :func:`parse_formula`), and falls back to the ``constant(name)`` form.
_CONST_SPELLINGS: dict[object, tuple[str, ...]] = {
    sp.nan: ("nan", "NaN", "notanumber"),
    sp.oo: ("oo", "inf", "infinity", "INF"),
    sp.pi: ("pi",),
    sp.E: ("exponentiale",),
    sp.true: ("true", "True"),
    sp.false: ("false", "False"),
}
_CONSTANT_CALL_RE = re.compile(r"\bconstant\(\s*([A-Za-z_]\w*)\s*\)")

_PY_CONSTANTS = frozenset({"True", "False", "None"})
_PY_KEYWORDS = frozenset(keyword.kwlist) - _PY_CONSTANTS


def _piecewise_l3(*args):
    """libsbml-L3-style ``piecewise(v1, c1, v2, c2, ..., otherwise)``."""
    pairs = [(args[i], args[i + 1]) for i in range(0, len(args) - 1, 2)]
    if len(args) % 2:
        pairs.append((args[-1], True))
    return sp.Piecewise(*pairs)


def _check_for_invalid_symbols(formula: str) -> None:
    """Raise ValueError if *formula* contains Python-only function prefixes."""
    for prefix in _INVALID_PREFIXES:
        if prefix in formula:
            raise ValueError(
                f"Formula '{formula}' contains Python-only prefix '{prefix}'. "
                "Strip numpy/math prefixes before converting to SBML."
            )


_IDENT_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
_CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def parse_formula(
    formula: str,
    *,
    time_symbols: Iterable[str] = DEFAULT_TIME_SYMBOLS,
    avogadro_symbol: str | None = DEFAULT_AVOGADRO_SYMBOL,
    component_ids: Iterable[str] = (),
    function_ids: Iterable[str] = (),
) -> sp.Basic:
    """
    Parse an IR formula string into a SymPy expression with SBML csymbols.

    *component_ids* are names that must be read as model symbols even when they
    collide with a built-in name (``pi``, ``beta``, ``gamma`` ...). *function_ids*
    are FunctionDefinition ids; calls to them become undefined SymPy functions.
    """
    if not isinstance(formula, str):
        formula = str(formula)
    _check_for_invalid_symbols(formula)
    time_symbols = tuple(time_symbols)
    component_ids = set(component_ids)
    function_ids = set(function_ids)

    local: dict[str, object] = {}
    if "constant" not in function_ids:

        def _const(m: re.Match) -> str:
            name = m.group(1)
            if name not in _CONSTANTS:
                raise ValueError(f"constant({name}): unknown constant in '{formula}'")
            placeholder = f"__const_{name}__"
            local[placeholder] = _CONSTANTS[name]
            return placeholder

        formula = _CONSTANT_CALL_RE.sub(_const, formula)

    identifiers = set(_IDENT_RE.findall(formula)) - set(local)
    calls = set(_CALL_RE.findall(formula))
    # SBML ids may be Python keywords (e.g. ``lambda``, ``in``); rename them for
    # sympify and map the placeholder back to a Symbol with the original name.
    reserved = (identifiers & _PY_KEYWORDS) | (identifiers & component_ids & _PY_CONSTANTS)
    for name in sorted(reserved):
        placeholder = f"__kw_{name}__"
        formula = re.sub(rf"\b{name}\b", placeholder, formula)
        identifiers.discard(name)
        calls.discard(name)
        if name in function_ids:
            local[placeholder] = sp.Function(name)
        else:
            local[placeholder] = sp.Symbol(name)
    for name in identifiers - calls:
        if name in component_ids:
            local[name] = sp.Symbol(name)
        elif name in time_symbols:
            local[name] = TimeSymbol(name)
        elif avogadro_symbol and name == avogadro_symbol:
            local[name] = _AVOGADRO
        elif name in _CONSTANTS:
            local[name] = _CONSTANTS[name]
        else:
            local[name] = sp.Symbol(name)
    for name in calls:
        if name in function_ids:
            local[name] = sp.Function(name)
        elif name == "piecewise":
            local[name] = _piecewise_l3
        elif name in _BUILTIN_CALLS:
            local[name] = _BUILTIN_CALLS[name]
    try:
        return sp.sympify(formula, locals=local)
    except Exception as exc:  # pragma: no cover - message depends on SymPy
        raise ValueError(f"Cannot parse formula '{formula}': {exc}") from exc


# Backwards-compatible private name used by 0.1.x code.
def _sympify_formula(formula: str) -> sp.Basic:
    return parse_formula(formula)


# ---------------------------------------------------------------------------
# Free symbols / calls (for IR validation)
# ---------------------------------------------------------------------------

#: SymPy function classes that map to SBML MathML built-ins (spec §3.4.1).
_MATHML_FUNCS = (
    sp.exp, sp.log, sp.Abs, sp.floor, sp.ceiling, sp.factorial,
    sp.sin, sp.cos, sp.tan, sp.sec, sp.csc, sp.cot,
    sp.sinh, sp.cosh, sp.tanh, sp.sech, sp.csch, sp.coth,
    sp.asin, sp.acos, sp.atan, sp.asec, sp.acsc, sp.acot,
    sp.asinh, sp.acosh, sp.atanh, sp.asech, sp.acsch, sp.acoth,
    sp.Max, sp.Min, sp.Piecewise, sp.Heaviside, sp.sqrt, sp.Mod, sp.sign,
    rem, quotient, units,
)


def formula_symbols(expr: sp.Basic) -> tuple[set[str], dict[str, int], set[str]]:
    """
    Return ``(symbol names, {called function name: arity}, csymbol kinds)``.

    *csymbol kinds* is a subset of ``{"time", "avogadro", "delay", "rateOf"}``.
    The unit argument of ``units(v, u)`` is a UnitSId, not a model symbol, and is
    not reported.
    """
    names: set[str] = set()
    calls: dict[str, int] = {}
    csyms: set[str] = set()

    def walk(e):
        if isinstance(e, CSymbol):
            if e.definition_url == URL_TIME:
                csyms.add("time")
            elif e.definition_url == URL_AVOGADRO:
                csyms.add("avogadro")
            return
        if isinstance(e, units):
            walk(e.args[0])
            return
        if isinstance(e, sp.Symbol):
            names.add(e.name)
            return
        if isinstance(e, sp.core.function.AppliedUndef):
            func = e.func
            if isinstance(func, CFunction) or hasattr(func, "definition_url"):
                url = getattr(func, "definition_url", "")
                csyms.add("delay" if url == URL_DELAY else "rateOf" if url == URL_RATE_OF else url)
            else:
                calls[func.__name__] = len(e.args)
        for a in e.args:
            if isinstance(a, sp.Basic):
                walk(a)

    walk(expr)
    return names, calls, csyms


def units_in_formula(expr: sp.Basic) -> set[str]:
    """Unit ids used by ``units(v, u)`` literals in *expr*."""
    out: set[str] = set()
    for node in sp.preorder_traversal(expr):
        if isinstance(node, units):
            out.add(str(node.args[1]))
    return out


# ---------------------------------------------------------------------------
# SymPy -> MathML -> libsbml AST
# ---------------------------------------------------------------------------


class _Printer(SBMLMathMLPrinter):
    """sbmlmath printer + SBML operators that SymPy lacks."""

    def __init__(self) -> None:
        super().__init__(literals_dimensionless=False)

    def _apply(self, op: str, args) -> object:
        el = self.dom.createElement("apply")
        el.appendChild(self.dom.createElement(op))
        for a in args:
            el.appendChild(self._print(a))
        return el

    def _print_rem(self, e):
        return self._apply("rem", e.args)

    def _print_quotient(self, e):
        return self._apply("quotient", e.args)

    def _print_units(self, e):
        value, unit = e.args
        if not isinstance(value, sp.Number):
            raise ValueError(f"units() needs a numeric literal, got {value}")
        el = self._print(value)
        el.setAttribute("sbml:units", str(unit))
        return el

    def _print_Function(self, e):
        name = type(e).__name__
        if name in ("rem", "quotient", "units"):
            return getattr(self, f"_print_{name}")(e)
        if isinstance(e, sp.core.function.AppliedUndef) and not hasattr(e.func, "definition_url"):
            # call of a FunctionDefinition: <apply><ci>f</ci> args </apply> (spec §4.3.4)
            el = self.dom.createElement("apply")
            ci = self.dom.createElement("ci")
            ci.appendChild(self.dom.createTextNode(name))
            el.appendChild(ci)
            for a in e.args:
                el.appendChild(self._print(a))
            return el
        return super()._print_Function(e)

    def _print_Implies(self, e):
        return self._apply("implies", e.args)

    def _print_Max(self, e):
        return self._apply("max", e.args)

    def _print_Min(self, e):
        return self._apply("min", e.args)

    def _print_Xor(self, e):
        return self._apply("xor", e.args)

    def doprint(self, expr, **kwargs):  # always include the sbml namespace
        out = super().doprint(expr, **kwargs)
        if "xmlns:sbml" not in out:
            out = out.replace(
                '<math xmlns="http://www.w3.org/1998/Math/MathML"',
                '<math xmlns="http://www.w3.org/1998/Math/MathML" ' + self.sbml_ns,
                1,
            )
        return out


def _preprocess_sympy(expr: sp.Basic) -> sp.Basic:
    """Rewrite SymPy constructs without a MathML equivalent."""
    if expr.has(sp.Heaviside):
        expr = expr.replace(
            sp.Heaviside,
            lambda x, h0=sp.Rational(1, 2): sp.Piecewise(
                (0, x < 0), (h0, sp.Eq(x, 0)), (1, True)
            ),
        )
    if expr.has(sp.sign):
        expr = expr.replace(
            sp.sign, lambda x: sp.Piecewise((-1, x < 0), (0, sp.Eq(x, 0)), (1, True))
        )
    return _drop_re_im(expr)


def _drop_re_im(expr: sp.Basic) -> sp.Basic:
    """Every SBML quantity is real, so ``re(a) = a`` and ``im(a) = 0``.

    SymPy introduces them for symbols without a ``real`` assumption, e.g.
    ``Abs(exp(x))`` → ``exp(re(x))``.
    """
    if isinstance(expr, sp.Basic) and expr.has(sp.re, sp.im):
        expr = expr.replace(sp.re, lambda a: a).replace(sp.im, lambda a: sp.Integer(0))
    return expr


def sympy_to_mathml(expr: sp.Basic) -> str:
    """SBML MathML string for a SymPy expression (no literal units added)."""
    if isinstance(expr, sp.Basic) and expr.has(sp.I):
        raise ValueError(
            f"'{expr}' contains a complex number, which SBML cannot express. SymPy "
            "evaluates constant sub-expressions such as asin(2.0) or sqrt(-1) to complex "
            "values; rewrite the formula so it stays real."
        )
    return _Printer().doprint(_preprocess_sympy(sp.sympify(expr)))


# Parents whose numeric children must be dimensionless.
_DIMLESS_PARENTS = {
    libsbml.AST_TIMES, libsbml.AST_DIVIDE, libsbml.AST_POWER, libsbml.AST_FUNCTION_POWER,
    libsbml.AST_FUNCTION_EXP, libsbml.AST_FUNCTION_LN, libsbml.AST_FUNCTION_LOG,
    libsbml.AST_FUNCTION_ROOT, libsbml.AST_FUNCTION_FACTORIAL,
    libsbml.AST_FUNCTION_SIN, libsbml.AST_FUNCTION_COS, libsbml.AST_FUNCTION_TAN,
    libsbml.AST_FUNCTION_SEC, libsbml.AST_FUNCTION_CSC, libsbml.AST_FUNCTION_COT,
    libsbml.AST_FUNCTION_SINH, libsbml.AST_FUNCTION_COSH, libsbml.AST_FUNCTION_TANH,
    libsbml.AST_FUNCTION_SECH, libsbml.AST_FUNCTION_CSCH, libsbml.AST_FUNCTION_COTH,
    libsbml.AST_FUNCTION_ARCSIN, libsbml.AST_FUNCTION_ARCCOS, libsbml.AST_FUNCTION_ARCTAN,
    libsbml.AST_FUNCTION_ARCSEC, libsbml.AST_FUNCTION_ARCCSC, libsbml.AST_FUNCTION_ARCCOT,
    libsbml.AST_FUNCTION_ARCSINH, libsbml.AST_FUNCTION_ARCCOSH,
    libsbml.AST_FUNCTION_ARCTANH, libsbml.AST_FUNCTION_ARCSECH,
    libsbml.AST_FUNCTION_ARCCSCH, libsbml.AST_FUNCTION_ARCCOTH,
}
# Parents that pass their own context through to their children.
_TRANSPARENT_PARENTS = {
    libsbml.AST_MINUS, libsbml.AST_FUNCTION_ABS, libsbml.AST_FUNCTION_FLOOR,
    libsbml.AST_FUNCTION_CEILING,
}


def _annotate_literal_units(node: libsbml.ASTNode, dimensionless_ctx: bool = False) -> None:
    """Set ``sbml:units="dimensionless"`` on literals that must be dimensionless."""
    t = node.getType()
    if node.isNumber():
        if dimensionless_ctx and not node.isSetUnits():
            node.setUnits("dimensionless")
        return
    if t in _DIMLESS_PARENTS:
        child_ctx = True
    elif t in _TRANSPARENT_PARENTS:
        # binary minus is additive; unary minus is transparent
        child_ctx = dimensionless_ctx if (t != libsbml.AST_MINUS or node.getNumChildren() == 1) else False
    else:
        child_ctx = False
    for i in range(node.getNumChildren()):
        _annotate_literal_units(node.getChild(i), child_ctx)


def _name_csymbols(node: libsbml.ASTNode, time_name: str, avogadro_name: str) -> None:
    t = node.getType()
    if t == libsbml.AST_NAME_TIME:
        node.setName(time_name)
    elif t == libsbml.AST_NAME_AVOGADRO:
        node.setName(avogadro_name)
    for i in range(node.getNumChildren()):
        _name_csymbols(node.getChild(i), time_name, avogadro_name)


def _mathml_to_ast(mathml: str) -> libsbml.ASTNode:
    node = libsbml.readMathMLFromString(mathml)
    if node is None:
        raise ValueError(f"libsbml could not read generated MathML:\n{mathml}")
    return node


def sympy_to_astnode(
    expr: sp.Basic,
    *,
    time_name: str = "time",
    avogadro_name: str = DEFAULT_AVOGADRO_SYMBOL,
) -> libsbml.ASTNode:
    """Convert a SymPy expression to a libsbml ASTNode (with literal units)."""
    node = _mathml_to_ast(sympy_to_mathml(expr))
    _annotate_literal_units(node)
    _name_csymbols(node, time_name, avogadro_name)
    return node


def formula_to_astnode(
    formula: str,
    *,
    time_symbols: Sequence[str] = DEFAULT_TIME_SYMBOLS,
    avogadro_symbol: str | None = DEFAULT_AVOGADRO_SYMBOL,
    component_ids: Iterable[str] = (),
    function_ids: Iterable[str] = (),
) -> libsbml.ASTNode:
    """
    Convert an IR formula string to a libsbml ASTNode.

    Pipeline: :func:`parse_formula` → sbmlmath MathML printer (plus SBML operators
    SymPy lacks) → libsbml → context-dependent literal units (DEC-006).
    """
    expr = parse_formula(
        formula,
        time_symbols=time_symbols,
        avogadro_symbol=avogadro_symbol,
        component_ids=component_ids,
        function_ids=function_ids,
    )
    time_symbols = tuple(time_symbols)
    return sympy_to_astnode(
        expr,
        time_name=time_symbols[0] if time_symbols else "time",
        avogadro_name=avogadro_symbol or DEFAULT_AVOGADRO_SYMBOL,
    )


def lambda_to_astnode(
    arguments: Sequence[str],
    body: str | None,
    *,
    function_ids: Iterable[str] = (),
) -> libsbml.ASTNode:
    """Build the ``<lambda>`` of a FunctionDefinition (spec §4.3.2 p. 40)."""
    bvars = "".join(f"<bvar><ci>{a}</ci></bvar>" for a in arguments)
    inner = ""
    if body is not None:
        expr = parse_formula(
            body, time_symbols=(), avogadro_symbol=None,
            component_ids=arguments, function_ids=function_ids,
        )
        mathml = sympy_to_mathml(expr)
        inner = mathml[mathml.index(">", mathml.index("<math")) + 1: mathml.rindex("</math>")]
    head = SBMLMathMLPrinter().sbml_ns
    mathml = (
        f'<math xmlns="http://www.w3.org/1998/Math/MathML" {head}>'
        f"<lambda>{bvars}{inner}</lambda></math>"
    )
    node = _mathml_to_ast(mathml)
    _annotate_literal_units(node)
    return node


def formula_to_mathml_str(formula: str) -> str:
    """Return the SBML MathML string for a formula (debugging aid)."""
    return libsbml.writeMathMLToString(formula_to_astnode(formula))


# ---------------------------------------------------------------------------
# libsbml AST -> SymPy -> formula string
# ---------------------------------------------------------------------------

_AST_OPS_AS_CALLS = {
    libsbml.AST_FUNCTION_REM: "rem",
    libsbml.AST_FUNCTION_QUOTIENT: "quotient",
}


def _prepare_ast_for_sympy(node: libsbml.ASTNode) -> libsbml.ASTNode:
    """
    Copy *node*, turning constructs sbmlmath would lower or drop into named calls:
    ``<rem/>``/``<quotient/>`` → ``rem()``/``quotient()``; ``<cn sbml:units>`` →
    ``units(v, u)``. Semantics annotations are dropped (spec §3.4.1: they carry no
    mathematical meaning in Core).
    """
    node = node.deepCopy()

    def child_context(n: libsbml.ASTNode, ctx: bool) -> bool:
        t = n.getType()
        if t in _DIMLESS_PARENTS:
            return True
        if t in _TRANSPARENT_PARENTS:
            return ctx if (t != libsbml.AST_MINUS or n.getNumChildren() == 1) else False
        return False

    def fix(n: libsbml.ASTNode, ctx: bool = False) -> libsbml.ASTNode:
        cctx = child_context(n, ctx)
        for i in range(n.getNumChildren()):
            child = n.getChild(i)
            new = fix(child, cctx)
            if new is not child:
                n.replaceChild(i, new, True)
        t = n.getType()
        if t in _AST_OPS_AS_CALLS:
            call = libsbml.ASTNode(libsbml.AST_FUNCTION)
            call.setName(_AST_OPS_AS_CALLS[t])
            for i in range(n.getNumChildren()):
                call.addChild(n.getChild(i).deepCopy())
            return call
        if n.isNumber() and n.isSetUnits():
            if ctx and n.getUnits() == "dimensionless":
                # the writer derives exactly this annotation from context (DEC-006)
                n.unsetUnits()
                return n
            call = libsbml.ASTNode(libsbml.AST_FUNCTION)
            call.setName("units")
            num = n.deepCopy()
            num.unsetUnits()
            unit = libsbml.ASTNode(libsbml.AST_NAME)
            unit.setName(n.getUnits())
            call.addChild(num)
            call.addChild(unit)
            return call
        if n.getNumSemanticsAnnotations():
            # libsbml has no remover; rebuild without annotations
            plain = libsbml.parseL3Formula(libsbml.formulaToL3String(n))
            return fix(plain, ctx) if plain is not None else n
        return n

    return fix(node)


def astnode_to_sympy(node: libsbml.ASTNode, *, keep_structure: bool = True) -> sp.Basic:
    """Convert a libsbml ASTNode to a SymPy expression."""
    if keep_structure:
        node = _prepare_ast_for_sympy(node)
    mathml = libsbml.writeMathMLToString(node)
    expr = SBMLMathMLParser(floats_as_rationals=False, ignore_units=True).parse_str(mathml)
    return _restore_calls(expr)


def _restore_calls(expr: sp.Basic) -> sp.Basic:
    """Map undefined ``rem``/``quotient``/``units`` calls back to our classes."""
    mapping = {"rem": rem, "quotient": quotient, "units": units}

    def repl(e):
        if isinstance(e, sp.core.function.AppliedUndef) and e.func.__name__ in mapping:
            return mapping[e.func.__name__](*e.args, evaluate=False)
        return None

    return expr.replace(
        lambda e: isinstance(e, sp.core.function.AppliedUndef) and e.func.__name__ in mapping,
        lambda e: repl(e),
    )


class _FormulaPrinter(StrPrinter):
    """Prints SymPy expressions as IR formula strings that :func:`parse_formula` reads."""

    def __init__(self, time_name: str, avogadro_name: str, reserved: Iterable[str] = ()) -> None:
        super().__init__({"full_prec": True})
        self.time_name = time_name
        self.avogadro_name = avogadro_name
        self.reserved = set(reserved) | {time_name, avogadro_name}

    def _constant(self, value) -> str:
        spellings = _CONST_SPELLINGS[value]
        for name in spellings:
            if name not in self.reserved:
                return name
        return f"constant({spellings[0]})"

    def _print_Float(self, e):
        f = float(e)
        if f == float("inf"):
            return self._constant(sp.oo)
        if f == float("-inf"):
            return "-" + self._constant(sp.oo)
        if f != f:
            return self._constant(sp.nan)
        return repr(f)

    def _print_Dummy(self, e):
        if isinstance(e, CSymbol):
            if e.definition_url == URL_TIME:
                return self.time_name
            if e.definition_url == URL_AVOGADRO:
                return self.avogadro_name
        return e.name

    _print_CSymbol = _print_Dummy
    _print_TimeSymbol = _print_Dummy

    def _print_Function(self, e):
        func = e.func
        url = getattr(func, "definition_url", None)
        args = ", ".join(self._print(a) for a in e.args)
        if url == URL_DELAY:
            return f"delay({args})"
        if url == URL_RATE_OF:
            return f"rateOf({args})"
        return f"{func.__name__}({args})"

    def _print_Xor(self, e):
        # StrPrinter emits `^`, which sympify reads as a power
        return "Xor(" + ", ".join(self._print(a) for a in e.args) + ")"

    def _print_BooleanTrue(self, e):
        return self._constant(sp.true)

    def _print_BooleanFalse(self, e):
        return self._constant(sp.false)

    def _print_Exp1(self, e):
        return self._constant(sp.E)

    def _print_Pi(self, e):
        return self._constant(sp.pi)

    def _print_NaN(self, e):
        return self._constant(sp.nan)

    def _print_Infinity(self, e):
        return self._constant(sp.oo)

    def _print_NegativeInfinity(self, e):
        return "-" + self._constant(sp.oo)


def sympy_to_formula(
    expr: sp.Basic,
    *,
    time_name: str = "time",
    avogadro_name: str = DEFAULT_AVOGADRO_SYMBOL,
    reserved: Iterable[str] = (),
) -> str:
    """
    Print a SymPy expression as an IR formula string.

    *reserved* are the ids in scope (components, functions, bound variables): a
    constant is never printed with a spelling that one of them shadows.
    """
    return _FormulaPrinter(time_name, avogadro_name, reserved).doprint(_drop_re_im(expr))


def _refuse_empty_max_min(node: libsbml.ASTNode) -> None:
    """max/min without arguments are undefined (spec §3.4.1 p. 21); SymPy would read -oo/oo."""
    stack = [node]
    while stack:
        n = stack.pop()
        if n.getType() in (libsbml.AST_FUNCTION_MAX, libsbml.AST_FUNCTION_MIN) and n.getNumChildren() == 0:
            name = "max" if n.getType() == libsbml.AST_FUNCTION_MAX else "min"
            raise ValueError(f"{name} with no arguments is undefined (spec §3.4.1 p. 21)")
        stack.extend(n.getChild(i) for i in range(n.getNumChildren()))


def astnode_to_formula(
    node: libsbml.ASTNode,
    *,
    time_name: str = "time",
    avogadro_name: str = DEFAULT_AVOGADRO_SYMBOL,
    reserved: Iterable[str] = (),
) -> str:
    """libsbml ASTNode → IR formula string (see :func:`sympy_to_formula`)."""
    _refuse_empty_max_min(node)
    return sympy_to_formula(
        astnode_to_sympy(node),
        time_name=time_name,
        avogadro_name=avogadro_name,
        reserved=reserved,
    )
