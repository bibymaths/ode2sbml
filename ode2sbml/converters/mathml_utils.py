"""
MathML utilities: SymPy ↔ SBML-MathML conversion via sbmlmath.
"""
from __future__ import annotations

import re
from typing import List, Optional

import libsbml
import sympy as sp
from sbmlmath import SBMLMathMLPrinter, SBMLMathMLParser

# Symbols that are not valid in SBML math
_INVALID_PREFIXES = ("np.", "numpy.", "math.", "scipy.")

# SymPy built-in names that must not be overridden with plain Symbols
_SYMPY_BUILTINS: frozenset = frozenset(dir(sp)) | frozenset({
    "exp", "log", "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "sqrt", "Abs", "Min", "Max", "Piecewise", "Heaviside", "sign",
    "ceiling", "floor", "factorial", "gamma", "beta",
})

# Regex to strip sbml:units annotations from MathML (libsbml may reject them)
_SBML_UNITS_RE = re.compile(r'\s+sbml:units="[^"]*"')
_SBML_NS_RE = re.compile(r'\s+xmlns:sbml="[^"]*"')


def _check_for_invalid_symbols(formula: str) -> None:
    """Raise ValueError if *formula* contains Python-only function prefixes."""
    for prefix in _INVALID_PREFIXES:
        if prefix in formula:
            raise ValueError(
                f"Formula '{formula}' contains Python-only prefix '{prefix}'. "
                "Strip numpy/math prefixes before converting to SBML."
            )


def _sympify_formula(formula: str) -> sp.Expr:
    """
    Parse *formula* as a SymPy expression.

    Builds a locals dict of plain :class:`~sympy.Symbol` objects for every
    identifier in *formula* that is **not** being called as a function
    (i.e., not followed by ``(``).  This correctly handles cases where
    parameter names like ``beta`` or ``gamma`` clash with SymPy built-ins,
    while still allowing ``exp(...)``, ``log(...)``, etc. to be treated as
    SymPy functions.
    """
    ident_re = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
    func_call_re = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")

    all_identifiers = set(ident_re.findall(formula))
    function_calls = set(func_call_re.findall(formula))

    # Only create Symbol locals for names not used as function calls
    locals_dict = {
        name: sp.Symbol(name)
        for name in all_identifiers - function_calls
    }
    return sp.sympify(formula, locals=locals_dict)


def _clean_mathml(mathml_str: str) -> str:
    """Remove sbml:units and xmlns:sbml attributes that confuse libsbml."""
    mathml_str = _SBML_UNITS_RE.sub("", mathml_str)
    mathml_str = _SBML_NS_RE.sub("", mathml_str)
    # Strip XML declaration if present (libsbml handles it fine with or without)
    stripped = mathml_str.strip()
    # Ensure there is exactly one <math …> wrapper
    has_math_tag = "<math" in stripped
    if not has_math_tag:
        mathml_str = (
            '<math xmlns="http://www.w3.org/1998/Math/MathML">'
            f"{stripped}"
            "</math>"
        )
    return mathml_str


def formula_to_astnode(formula: str) -> libsbml.ASTNode:
    """
    Convert a SymPy-parseable formula string to a libsbml ASTNode.

    Conversion pipeline:
      1. Validate the string (no np./math. prefixes)
      2. sympify → SymPy expression (with Symbol locals to avoid name clashes)
      3. Print to SBML MathML via sbmlmath
      4. Strip sbml:units annotations and parse with libsbml.readMathMLFromString
      5. Return the libsbml ASTNode

    Falls back to ``libsbml.parseL3Formula`` for simple expressions if
    sbmlmath conversion fails.
    """
    _check_for_invalid_symbols(formula)

    try:
        expr = _sympify_formula(formula)
    except Exception as exc:
        raise ValueError(f"Cannot parse formula '{formula}': {exc}") from exc

    return sympy_to_astnode(expr)


def sympy_to_astnode(expr: sp.Expr) -> libsbml.ASTNode:
    """Convert a SymPy expression to a libsbml ASTNode."""
    expr = _preprocess_sympy(expr)

    try:
        mathml_str = SBMLMathMLPrinter().doprint(expr)
        mathml_str = _clean_mathml(mathml_str)
        node = libsbml.readMathMLFromString(mathml_str)
        if node is not None:
            return node
    except Exception:
        pass

    # Fallback: use libsbml's own L3 formula parser on the string representation
    formula_str = str(expr)
    node = libsbml.parseL3Formula(formula_str)
    if node is None:
        raise ValueError(
            f"Cannot convert expression '{expr}' to libsbml ASTNode."
        )
    return node


def astnode_to_sympy(node: libsbml.ASTNode) -> sp.Expr:
    """Convert a libsbml ASTNode to a SymPy expression."""
    mathml = libsbml.writeMathMLToString(node)
    return SBMLMathMLParser().parse_str(mathml)


def _preprocess_sympy(expr: sp.Expr) -> sp.Expr:
    """
    Rewrite SymPy constructs that sbmlmath cannot handle directly.

    Currently handles:
    - ``Heaviside(x)`` → ``Piecewise((1, x >= 0), (0, True))``
    """
    expr = expr.rewrite(sp.Piecewise)
    return expr


def formula_to_mathml_str(formula: str) -> str:
    """
    Return the SBML MathML string for a formula.

    Useful for debugging and testing.
    """
    _check_for_invalid_symbols(formula)
    expr = _sympify_formula(formula)
    expr = _preprocess_sympy(expr)
    return SBMLMathMLPrinter().doprint(expr)
