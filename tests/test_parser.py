"""Tests for the parser (all three conventions)."""
import pytest
import sympy as sp

import ode2sbml
from ode2sbml.model import ODEModel
from ode2sbml.converters.sbml_writer import model_to_sbml_string


# ---------------------------------------------------------------------------
# Convention A fixtures
# ---------------------------------------------------------------------------


def _lv_func_model() -> ODEModel:
    """Build a Lotka-Volterra model from a Convention A (scipy-style) function."""
    from tests.fixtures.lotka_volterra import (
        model_func,
        state_vars,
        param_names,
        initial_conditions,
        parameter_values,
    )
    return ode2sbml.from_function(
        func=model_func,
        state_vars=state_vars,
        param_names=param_names,
        initial_conditions=initial_conditions,
        parameter_values=parameter_values,
        model_id="lv_a",
        model_name="LV (Convention A)",
    )


class TestConventionA:
    def test_species_extracted(self):
        m = _lv_func_model()
        assert set(m.get_species_ids()) == {"x", "y"}

    def test_parameters_extracted(self):
        m = _lv_func_model()
        assert set(m.get_parameter_ids()) == {"alpha", "beta", "delta", "gamma"}

    def test_correct_number_of_rate_rules(self):
        m = _lv_func_model()
        assert len(m.rate_rules) == 2

    def test_rate_rule_variables_match_species(self):
        m = _lv_func_model()
        rule_vars = {r.variable for r in m.rate_rules}
        assert rule_vars == {"x", "y"}

    def test_initial_conditions_set(self):
        m = _lv_func_model()
        ic = {s.id: s.initial_value for s in m.species}
        assert ic["x"] == pytest.approx(10.0)
        assert ic["y"] == pytest.approx(5.0)

    def test_parameter_values_set(self):
        m = _lv_func_model()
        pv = {p.id: p.value for p in m.parameters}
        assert pv["alpha"] == pytest.approx(1.1)
        assert pv["beta"] == pytest.approx(0.4)

    def test_no_spurious_assignment_rules(self):
        """Tuple-unpacking lines must NOT produce spurious AssignmentRules."""
        m = _lv_func_model()
        ar_vars = {r.variable for r in m.assignment_rules}
        # State vars and params should never appear as assignment rule targets
        assert not ar_vars.intersection(m.get_species_ids())
        assert not ar_vars.intersection(m.get_parameter_ids())

    def test_rate_rule_formula_contains_expected_terms(self):
        m = _lv_func_model()
        rr_x = next(r for r in m.rate_rules if r.variable == "x")
        # x rate: alpha*x - beta*x*y
        assert "alpha" in rr_x.formula
        assert "beta" in rr_x.formula
        assert "x" in rr_x.formula

    def test_sbml_export_produces_valid_xml(self):
        m = _lv_func_model()
        xml = model_to_sbml_string(m)
        assert "<rateRule" in xml
        assert "x" in xml

    def test_tuple_unpack_with_large_index(self):
        """y[10] must not be corrupted by substitution of y[1]."""

        def cascade_model_func(t, y, p):
            # 11 state variables to ensure y[10] is correctly handled
            x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10 = y
            (k,) = p
            dx0 = -k * x0
            dx1 = k * x0 - k * x1
            dx2 = k * x1 - k * x2
            dx3 = k * x2 - k * x3
            dx4 = k * x3 - k * x4
            dx5 = k * x4 - k * x5
            dx6 = k * x5 - k * x6
            dx7 = k * x6 - k * x7
            dx8 = k * x7 - k * x8
            dx9 = k * x8 - k * x9
            dx10 = k * x9 - k * x10
            return [dx0, dx1, dx2, dx3, dx4, dx5, dx6, dx7, dx8, dx9, dx10]

        state = [f"x{i}" for i in range(11)]
        m = ode2sbml.from_function(
            func=cascade_model_func,
            state_vars=state,
            param_names=["k"],
            initial_conditions={s: float(i) for i, s in enumerate(state)},
            parameter_values={"k": 0.1},
            model_id="chain_model",
            model_name="Chain",
        )
        # x10 rate rule must reference x10 not x1 followed by 0
        rr_x10 = next(r for r in m.rate_rules if r.variable == "x10")
        assert "x10" in rr_x10.formula
        assert len(m.rate_rules) == 11


# ---------------------------------------------------------------------------
# Convention B
# ---------------------------------------------------------------------------


class TestConventionB:
    def test_sir_species(self):
        from tests.fixtures.sir_model import model
        m = ode2sbml.from_dict(model, model_id="sir", model_name="SIR")
        assert set(m.get_species_ids()) == {"S", "I", "R"}

    def test_sir_rate_rules(self):
        from tests.fixtures.sir_model import model
        m = ode2sbml.from_dict(model, model_id="sir", model_name="SIR")
        assert len(m.rate_rules) == 3

    def test_assignment_rule_via_dict(self):
        spec = {
            "species": {"x": 1.0},
            "parameters": {"k": 0.1, "V": 5.0},
            "odes": {"x": "-k*x"},
            "compartments": {"cell": 1.0},
            "assignment_rules": {"flux": "k*x"},
        }
        m = ode2sbml.from_dict(spec, model_id="ar_model", model_name="AR")
        assert len(m.assignment_rules) == 1
        assert m.assignment_rules[0].variable == "flux"

    def test_events_via_dict(self):
        spec = {
            "species": {"x": 1.0},
            "parameters": {"k": 0.1},
            "odes": {"x": "-k*x"},
            "compartments": {"cell": 1.0},
            "events": [{"trigger": "t >= 5", "assignments": {"x": "1.0"}}],
        }
        m = ode2sbml.from_dict(spec, model_id="ev_model", model_name="EV")
        assert len(m.events) == 1
        assert m.events[0].trigger_formula == "t >= 5"


# ---------------------------------------------------------------------------
# Convention C
# ---------------------------------------------------------------------------


class TestConventionC:
    def test_lorenz_species(self):
        from tests.fixtures.lorenz import odes, params, inits
        m = ode2sbml.from_sympy(odes, params, inits, model_id="lorenz", model_name="L")
        assert len(m.species) == 3

    def test_lorenz_params(self):
        from tests.fixtures.lorenz import odes, params, inits
        m = ode2sbml.from_sympy(odes, params, inits, model_id="lorenz", model_name="L")
        assert len(m.parameters) == 3

    def test_lorenz_rate_rules(self):
        from tests.fixtures.lorenz import odes, params, inits
        m = ode2sbml.from_sympy(odes, params, inits, model_id="lorenz", model_name="L")
        assert len(m.rate_rules) == 3
