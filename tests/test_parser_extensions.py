"""Phase 2f: every L3V2 Core construct can be declared through Conventions B and C."""

from __future__ import annotations

import warnings

import libsbml
import pytest
import sympy as sp

import ode2sbml
from ode2sbml import from_dict, from_sympy
from ode2sbml.converters.sbml_writer import model_to_sbml_string

from .helpers import sbml_errors


def _doc(ir):
    return libsbml.readSBMLFromString(model_to_sbml_string(ir))


FULL_B = {
    "id": "full",
    "name": "Full model",
    "notes": "All constructs",
    "units": {"time": "second", "substance": "mole", "volume": "litre"},
    "unit_definitions": {
        "per_second": [{"kind": "second", "exponent": -1}],
        "mM": {"name": "millimolar", "units": [{"kind": "mole", "scale": -3}, {"kind": "litre", "exponent": -1}]},
    },
    "compartments": {"cell": {"size": 2.0, "sbo_term": "SBO:0000290"}, "nucleus": 0.5},
    "species": {
        "S": {"initial_concentration": 1.0, "compartment": "cell"},
        "P": 0.0,
        "N": {"initial_amount": 3.0, "compartment": "nucleus", "boundary_condition": True},
    },
    "parameters": {
        "k": {"value": 0.5, "units": "per_second"},
        "v": {"constant": False},
        "pulse": 1.0,
        "total": {"constant": False},
    },
    "function_definitions": {"mm": {"arguments": ["x", "vmax", "km"], "formula": "vmax*x/(km + x)"}},
    "initial_assignments": {"pulse": "2*k"},
    "reactions": {
        "conv": {
            "reactants": {"S": 1},
            "products": {"P": 1},
            "modifiers": ["N"],
            "kinetic_law": {"formula": "cell*mm(S, kmax, 0.3)", "local_parameters": {"kmax": 1.2}},
            "reversible": False,
        }
    },
    "rate_rules": {"v": "-k*v"},
    "assignment_rules": {"total": "S + P"},
    "constraints": [{"formula": "S >= 0", "message": "S must stay non-negative"}],
    "events": [
        {
            "id": "boost",
            "trigger": "t >= 5",
            "persistent": False,
            "initial_value": True,
            "priority": "1",
            "delay": "k",
            "use_values_from_trigger_time": False,
            "assignments": {"P": "0"},
        },
        {"trigger": "S < 0.1", "assignments": {"S": "1"}, "delay": 0.0},
    ],
    "sbo_term": "SBO:0000004",
}


def test_convention_b_declares_every_core_construct():
    ir = from_dict(FULL_B)
    m = _doc(ir).getModel()
    assert (m.getId(), m.getName()) == ("full", "Full model")
    assert m.getNumUnitDefinitions() >= 1
    assert m.getCompartment("cell").getSBOTermID() == "SBO:0000290"
    s = m.getSpecies("S")
    assert s.isSetInitialConcentration() and not s.getHasOnlySubstanceUnits()
    assert m.getSpecies("N").getBoundaryCondition()
    assert m.getParameter("k").getUnits() == "per_second"
    assert m.getFunctionDefinition("mm").getNumArguments() == 3
    assert m.getInitialAssignmentBySymbol("pulse") is not None
    r = m.getReaction("conv")
    assert r.getNumModifiers() == 1 and r.getKineticLaw().getNumLocalParameters() == 1
    assert m.getRateRuleByVariable("v") is not None
    assert m.getAssignmentRuleByVariable("total") is not None
    assert m.getNumConstraints() == 1
    e = m.getEvent("boost")
    assert not e.getTrigger().getPersistent() and e.getTrigger().getInitialValue()
    assert e.isSetPriority() and e.isSetDelay() and not e.getUseValuesFromTriggerTime()
    assert m.getEvent(1).isSetDelay() is False  # delay 0 means no delay (0.1.x)
    assert m.getSBOTermID() == "SBO:0000004"
    assert sbml_errors(_doc(ir)) == []


def test_convention_b_legacy_keys_still_work():
    ir = from_dict(
        {
            "species": {"x": 1.0},
            "parameters": {"a": 2.0},
            "odes": {"x": "-a*x"},
            "parameter_units": {"a": "per_second"},
            "events": [{"trigger": "t > 1", "assignments": {"x": "0"}, "delay": 0.5}],
        }
    )
    assert ir.parameters[0].units == "per_second"
    assert ir.events[0].trigger.persistent is True and ir.events[0].trigger.initial_value is False
    assert ir.events[0].delay.formula == "0.5"


def test_convention_b_unknown_key_warns_not_fails():
    with pytest.warns(UserWarning, match="spcies"):
        from_dict({"species": {"x": 1.0}, "odes": {"x": "-x"}, "spcies": {}})


def test_convention_b_explicit_arguments_override_dict_id():
    assert from_dict({"id": "a", "odes": {"x": "-x"}}).id == "a"
    assert from_dict({"id": "a", "odes": {"x": "-x"}}, model_id="b").id == "b"


def test_convention_c_keywords_cover_core_constructs():
    S, P, k, t = sp.symbols("S P k t")
    ir = from_sympy(
        odes={},
        params={k: 0.2},
        inits={},
        species={"S": {"initial_concentration": 1.0}, "P": 0.0},
        reactions=[ode2sbml.Reaction(id="r", reactants={"S": 1}, products={"P": 1}, kinetic_law=k * S)],
        initial_assignments={P: 0.1 * k},
        function_definitions=[ode2sbml.FunctionDefinition(id="sq", arguments=["x"], formula="x^2")],
        events=[ode2sbml.Event(id="e", trigger=sp.Gt(t, 3), assignments={"S": "1"})],
        constraints=["S >= 0"],
        model_id="c",
    )
    m = _doc(ir).getModel()
    assert m.getReaction("r").getKineticLaw().getMath() is not None
    assert m.getInitialAssignmentBySymbol("P") is not None
    assert m.getFunctionDefinition("sq") is not None
    trig = m.getEvent("e").getTrigger().getMath()
    assert trig.getLeftChild().getType() == libsbml.AST_NAME_TIME
    assert m.getSpecies("S").isSetInitialConcentration()
    assert sbml_errors(_doc(ir)) == []


def test_convention_c_initial_concentrations_keyword():
    x = sp.Symbol("x")
    ir = from_sympy(odes={x: -x}, params={}, inits={}, initial_concentrations={x: 0.4})
    s = ir.species[0]
    assert s.initial_concentration == 0.4 and s.initial_amount is None
    assert s.has_only_substance_units is False


def test_convention_c_legacy_call_unchanged():
    x, a = sp.symbols("x a")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ir = from_sympy({x: -a * x}, {a: 1.0}, {x: 2.0})
    assert ir.species[0].initial_amount == 2.0
    assert ir.parameters[0].units == "dimensionless"


def _rhs_tau(tau, y, p):
    x = y[0]
    k = p[0]
    dx = -k * x + tau
    return [dx]


def _rhs_np(t, y, p):
    import math

    import numpy as np

    x = y[0]
    k = p[0]
    dx = -k * np.exp(x) + math.sin(t)
    return [dx]


def test_convention_a_first_argument_is_time():
    """The ODE function's first argument maps to the time csymbol, whatever its name."""
    ir = ode2sbml.from_function(_rhs_tau, ["x"], ["k"], {"x": 1.0}, {"k": 0.1})
    m = _doc(ir).getModel()
    math = m.getRateRuleByVariable("x").getMath()
    kinds = []

    def walk(n):
        kinds.append(n.getType())
        for i in range(n.getNumChildren()):
            walk(n.getChild(i))

    walk(math)
    assert libsbml.AST_NAME_TIME in kinds
    assert sbml_errors(_doc(ir)) == []


def test_convention_a_numpy_and_math_prefixes_are_accepted():
    ir = ode2sbml.from_function(_rhs_np, ["x"], ["k"], {"x": 1.0}, {"k": 0.1})
    assert ir.rate_rules[0].formula.replace(" ", "") == "-k*exp(x)+sin(t)"
    assert sbml_errors(_doc(ir)) == []
