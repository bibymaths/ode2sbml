"""Tests for the SBML writer."""

import os
import tempfile

import libsbml

import ode2sbml
from ode2sbml.model import (
    AssignmentRule,
    Compartment,
    EventTrigger,
    ODEModel,
    Parameter,
    RateRule,
    Species,
)
from ode2sbml.converters.sbml_writer import model_to_sbml_doc, model_to_sbml_string
from ode2sbml.validators.sbml_validator import validate_sbml_string


def _lv_model() -> ODEModel:
    from tests.fixtures.lotka_volterra import model

    return ode2sbml.from_dict(model, model_id="lv", model_name="LV")


def _sir_model() -> ODEModel:
    from tests.fixtures.sir_model import model

    return ode2sbml.from_dict(model, model_id="sir", model_name="SIR")


def _lorenz_model() -> ODEModel:
    from tests.fixtures.lorenz import odes, params, inits

    return ode2sbml.from_sympy(
        odes, params, inits, model_id="lorenz", model_name="Lorenz"
    )


class TestSBMLWriter:
    def test_lv_species_exported(self):
        doc = model_to_sbml_doc(_lv_model())
        sbml_model = doc.getModel()
        assert sbml_model.getNumSpecies() == 2
        species_ids = {sbml_model.getSpecies(i).getId() for i in range(2)}
        assert "x" in species_ids
        assert "y" in species_ids

    def test_lv_parameters_exported(self):
        doc = model_to_sbml_doc(_lv_model())
        m = doc.getModel()
        assert m.getNumParameters() == 4
        param_ids = {m.getParameter(i).getId() for i in range(4)}
        assert "alpha" in param_ids
        assert "beta" in param_ids

    def test_lv_rate_rules_exported(self):
        doc = model_to_sbml_doc(_lv_model())
        m = doc.getModel()
        assert m.getNumRules() == 2
        rule_vars = {m.getRule(i).getVariable() for i in range(2)}
        assert "x" in rule_vars
        assert "y" in rule_vars

    def test_sir_three_rate_rules(self):
        doc = model_to_sbml_doc(_sir_model())
        m = doc.getModel()
        assert m.getNumRules() == 3

    def test_lorenz_three_species(self):
        doc = model_to_sbml_doc(_lorenz_model())
        m = doc.getModel()
        assert m.getNumSpecies() == 3

    def test_compartment_size_set(self):
        doc = model_to_sbml_doc(_lv_model())
        m = doc.getModel()
        comp = m.getCompartment(0)
        assert comp.getSize() == 1.0

    def test_species_has_only_substance_units(self):
        doc = model_to_sbml_doc(_lv_model())
        m = doc.getModel()
        for i in range(m.getNumSpecies()):
            sp = m.getSpecies(i)
            assert sp.getHasOnlySubstanceUnits() is True

    def test_write_to_file(self):
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as tf:
            path = tf.name
        try:
            ode2sbml.to_sbml(_lv_model(), path)
            assert os.path.exists(path)
            assert os.path.getsize(path) > 100
        finally:
            os.unlink(path)

    def test_sbml_level_version(self):
        doc = model_to_sbml_doc(_lv_model())
        assert doc.getLevel() == 3
        assert doc.getVersion() == 2

    def test_model_id_and_name(self):
        doc = model_to_sbml_doc(_lv_model())
        m = doc.getModel()
        assert m.getId() == "lv"
        assert m.getName() == "LV"

    def test_notes_written(self):
        from tests.fixtures.sir_model import model

        ir = ode2sbml.from_dict(
            model, model_id="sir", model_name="SIR", notes="SIR epidemic model"
        )
        xml = model_to_sbml_string(ir)
        assert "SIR epidemic model" in xml

    def test_assignment_rule_written(self):
        m = ODEModel(
            id="ar_test",
            name="AR Test",
            compartments=[Compartment(id="cell")],
            species=[
                Species(id="x", compartment="cell", initial_value=1.0),
            ],
            parameters=[Parameter(id="k", value=0.1), Parameter(id="V", value=5.0)],
            rate_rules=[RateRule(variable="x", formula="-k*x")],
            assignment_rules=[AssignmentRule(variable="V", formula="k*2")],
        )
        doc = model_to_sbml_doc(m)
        sbml_m = doc.getModel()
        rules = [sbml_m.getRule(i) for i in range(sbml_m.getNumRules())]
        rule_types = {r.getTypeCode() for r in rules}
        # 665 = SBML_ASSIGNMENT_RULE, 664 = SBML_RATE_RULE
        assert libsbml.SBML_ASSIGNMENT_RULE in rule_types

    def test_event_written(self):
        m = ODEModel(
            id="ev_test",
            name="Event Test",
            compartments=[Compartment(id="cell")],
            species=[Species(id="x", compartment="cell", initial_value=1.0)],
            parameters=[Parameter(id="k", value=0.1)],
            rate_rules=[RateRule(variable="x", formula="-k*x")],
            events=[
                EventTrigger(
                    trigger_formula="t >= 10",
                    assignments={"x": "0.5"},
                )
            ],
        )
        doc = model_to_sbml_doc(m)
        sbml_m = doc.getModel()
        assert sbml_m.getNumEvents() == 1
        event = sbml_m.getEvent(0)
        assert event.getNumEventAssignments() == 1


class TestSBMLValidation:
    def test_lv_validates_no_errors(self):
        xml = model_to_sbml_string(_lv_model())
        # Should not raise (only warnings expected)
        msgs = validate_sbml_string(xml, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_sir_validates_no_errors(self):
        xml = model_to_sbml_string(_sir_model())
        msgs = validate_sbml_string(xml, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_lorenz_validates_no_errors(self):
        xml = model_to_sbml_string(_lorenz_model())
        msgs = validate_sbml_string(xml, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0
