"""Tests for MathML utilities."""

import libsbml
import pytest
import sympy as sp

from ode2sbml.converters.mathml_utils import (
    _check_for_invalid_symbols,
    astnode_to_sympy,
    formula_to_astnode,
    formula_to_mathml_str,
    sympy_to_astnode,
)


class TestFormulaToAstnode:
    def test_simple_product(self):
        node = formula_to_astnode("k1 * x")
        assert node is not None
        assert isinstance(node, libsbml.ASTNode)

    def test_subtraction(self):
        node = formula_to_astnode("alpha*x - beta*x*y")
        assert node is not None

    def test_exponential(self):
        node = formula_to_astnode("exp(-k*t)")
        assert node is not None

    def test_invalid_np_prefix_raises(self):
        with pytest.raises(ValueError, match="np."):
            formula_to_astnode("np.exp(-k*t)")

    def test_invalid_math_prefix_raises(self):
        with pytest.raises(ValueError, match="math."):
            formula_to_astnode("math.sqrt(x)")

    def test_zero_formula(self):
        node = formula_to_astnode("0")
        assert node is not None

    def test_negative_constant(self):
        node = formula_to_astnode("-0.5")
        assert node is not None


class TestMathMLRoundTrip:
    def test_sympy_to_astnode_roundtrip(self):
        x, k = sp.symbols("x k")
        expr = -k * x
        node = sympy_to_astnode(expr)
        assert node is not None
        mathml = libsbml.writeMathMLToString(node)
        assert "math" in mathml

    def test_astnode_to_sympy(self):
        node = formula_to_astnode("k*x")
        expr = astnode_to_sympy(node)
        assert isinstance(expr, sp.Basic)

    def test_formula_to_mathml_str(self):
        mathml = formula_to_mathml_str("k*x")
        assert isinstance(mathml, str)
        assert len(mathml) > 0

    def test_piecewise_expression(self):
        x = sp.Symbol("x")
        expr = sp.Piecewise((1, x >= 0), (0, True))
        node = sympy_to_astnode(expr)
        assert node is not None


class TestInvalidSymbols:
    def test_numpy_prefix_detected(self):
        with pytest.raises(ValueError):
            _check_for_invalid_symbols("np.exp(x)")

    def test_numpy_full_prefix_detected(self):
        with pytest.raises(ValueError):
            _check_for_invalid_symbols("numpy.sqrt(x)")

    def test_math_prefix_detected(self):
        with pytest.raises(ValueError):
            _check_for_invalid_symbols("math.log(x)")

    def test_clean_formula_passes(self):
        _check_for_invalid_symbols("k * x - gamma * x * y")


def test_sympy_real_part_artifacts_are_dropped():
    """SymPy turns Abs(exp(x)) into exp(re(x)); SBML values are real, so re(x) = x."""
    import libsbml
    import sympy as sp

    from ode2sbml.converters.mathml_utils import sympy_to_astnode, sympy_to_formula

    x = sp.Symbol("x")
    expr = sp.Abs(sp.exp(x))
    assert expr.has(sp.re)
    node = sympy_to_astnode(expr)
    assert libsbml.formulaToL3String(node) == "exp(x)"
    assert sympy_to_formula(sp.im(x) + sp.re(x)) == "x"


def test_complex_constants_are_reported_clearly():
    import pytest
    import sympy as sp

    from ode2sbml.converters.mathml_utils import sympy_to_astnode

    with pytest.raises(ValueError, match="complex number"):
        sympy_to_astnode(sp.asin(sp.Float(2.0)))
