"""
Structural equivalence of two SBML documents, for cases no simulator can check.

Both documents are read and re-written by libsbml (so number and MathML formatting
match), then their element trees are compared with three allowances, each
semantically neutral:

* the order of ``listOfRules`` children (L3 gives rule order no meaning);
* math is compared by value: both blocks become SymPy expressions (literal
  ``sbml:units`` dropped, DEC-006), rebuilt with evaluation on, and must be equal,
  so ``kon*E*S`` equals ``E*S*kon`` and ``<cn type="rational">1 2`` equals ``1/2``;
* floats are compared to 14 significant digits after evaluation (1e-13 relative
  where a value sits on a rounding boundary): libsbml writes 15 digits (DEC-017),
  and the writer folds constant float arithmetic, so ``2.0/3.0`` is written
  ``0.666666666666667`` and ``tanh(-0.4)`` ``-0.379948962255225`` (DEC-020);
* a number used as a boolean is written as the comparison §3.4.4 (p. 24) defines:
  ``and(x)`` with a numeric ``x`` reads back as ``x != 0``;
* whitespace inside text.

Everything else (every element and attribute) must be identical.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import libsbml
import sympy as sp
from sympy.functions.elementary.piecewise import ExprCondPair

_MATHML = "{http://www.w3.org/1998/Math/MathML}"
_RULES = "{http://www.sbml.org/sbml/level3/version2/core}listOfRules"


def _canonical(xml: str) -> ET.Element:
    doc = libsbml.readSBMLFromString(xml)
    return ET.fromstring(libsbml.writeSBMLToString(doc).encode())


def _text(t: str | None) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def _evaluated(e):
    return e.func(*(_evaluated(a) for a in e.args)) if e.args else e


def _math_value(m: ET.Element):
    from ode2sbml.converters.mathml_utils import astnode_to_sympy

    node = libsbml.readMathMLFromString(ET.tostring(m, encoding="unicode"))
    if node is None:
        return ("unreadable", ET.tostring(m))
    if node.isLambda():  # body on its own, as from_sbml reads it: SymPy folds Lambda(x, And(x)) to x
        args = tuple(node.getChild(i).getName() for i in range(node.getNumBvars()))
        body = node.getChild(node.getNumChildren() - 1)
        return sp.Tuple(*map(sp.Symbol, args), _value(astnode_to_sympy(body)))
    return _value(astnode_to_sympy(node))


def _value(expr):
    from ode2sbml.converters.mathml_utils import units

    expr = expr.replace(lambda x: isinstance(x, units), lambda x: x.args[0])
    value = _evaluated(_explicit_booleans(expr))
    with sp.evaluate(False):  # no rebuild-time evaluation while rounding (DEC-018)
        rounded = value.xreplace({f: sp.Float(f"{float(f):.14g}") for f in value.atoms(sp.Float) if f.is_finite})
    try:
        return _evaluated(rounded)  # re-sort: rounding can change the canonical order
    except (TypeError, ValueError, ArithmeticError):
        return rounded


def _close(a, b) -> bool:
    """Same tree, numbers equal to 1e-13 relative (for values on a rounding boundary)."""
    if a == b:
        return True
    if a.is_Number and b.is_Number:
        fa, fb = float(a), float(b)
        return abs(fa - fb) <= 1e-13 * max(abs(fa), abs(fb), 1e-300)
    if not a.args or not b.args:
        return False  # unequal atoms (symbols, booleans, names) or an atom against a tree
    return a.func == b.func and len(a.args) == len(b.args) and all(map(_close, a.args, b.args))


_BOOL_OPS = (sp.And, sp.Or, sp.Xor, sp.Not, sp.Implies, sp.ITE)


def _as_boolean(a):
    # not isinstance(a, Boolean): SymPy's Symbol subclasses Boolean
    boolean = isinstance(a, (sp.logic.boolalg.BooleanFunction, sp.logic.boolalg.BooleanAtom)) or a.is_Relational
    return a if boolean else sp.Ne(a, 0)


def _explicit_booleans(e):
    """Write every number used as a boolean as ``value != 0`` (§3.4.4)."""
    if not e.args:
        return e
    args = [_explicit_booleans(a) for a in e.args]
    if isinstance(e, _BOOL_OPS):
        args = [_as_boolean(a) for a in args]
    elif isinstance(e, sp.Piecewise):
        args = [ExprCondPair(pair.args[0], _as_boolean(pair.args[1])) for pair in args]
    elif isinstance(e, ExprCondPair):
        return ExprCondPair(args[0], _as_boolean(args[1]))
    return e.func(*args)


def _rule_key(e: ET.Element) -> tuple:
    # stable sort: algebraic rules (no variable) keep their relative order
    return (e.tag, e.get("variable") or "")


def differences(a: ET.Element, b: ET.Element, path: str = "") -> list[str]:
    here = f"{path}/{a.tag.split('}')[-1]}"
    if a.tag != b.tag:
        return [f"{here}: tag {a.tag} != {b.tag}"]
    if a.tag == _MATHML + "math":
        va, vb = _math_value(a), _math_value(b)
        return [] if _close(va, vb) else [f"{here}: math {va} != {vb}"]
    out = []
    if a.attrib != b.attrib:
        out.append(f"{here}: attributes {a.attrib} != {b.attrib}")
    if _text(a.text) != _text(b.text):
        out.append(f"{here}: text {_text(a.text)!r} != {_text(b.text)!r}")
    ca, cb = list(a), list(b)
    if a.tag == _RULES:
        ca, cb = sorted(ca, key=_rule_key), sorted(cb, key=_rule_key)
    if [c.tag for c in ca] != [c.tag for c in cb]:
        tags = [[c.tag.split("}")[-1] for c in x] for x in (ca, cb)]
        return out + [f"{here}: children {tags[0]} != {tags[1]}"]
    for i, (x, y) in enumerate(zip(ca, cb, strict=True)):
        out += differences(x, y, f"{here}[{i}]")
    return out


def equivalent(original: str, written: str) -> list[str]:
    """Differences between two SBML documents (empty: equivalent)."""
    return differences(_canonical(written), _canonical(original))
