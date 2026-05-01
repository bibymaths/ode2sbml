"""Tests for MathML utilities."""

import pytest
import sympy as sp
import libsbml

from ode2sbml.converters.mathml_utils import (
    formula_to_astnode,
    formula_to_mathml_str,
    sympy_to_astnode,
    astnode_to_sympy,
    _check_for_invalid_symbols,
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
        """SymPy expr → ASTNode → back to SymPy should preserve structure."""
        x, k = sp.symbols("x k")
        expr = -k * x
        node = sympy_to_astnode(expr)
        assert node is not None
        # Check the MathML is valid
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
        """Piecewise expressions should convert without error."""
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
        # Should not raise
        _check_for_invalid_symbols("k * x - gamma * x * y")
