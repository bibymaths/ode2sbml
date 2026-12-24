"""Tests for ODEModel IR."""

import pytest

from ode2sbml.model import (
    AssignmentRule,
    Compartment,
    EventTrigger,
    ODEModel,
    Parameter,
    RateRule,
    Species,
)


def _minimal_model(model_id: str = "test_model") -> ODEModel:
    return ODEModel(
        id=model_id,
        name="Test",
        compartments=[Compartment(id="cell")],
        species=[Species(id="x", compartment="cell", initial_value=1.0)],
        parameters=[Parameter(id="k1", value=0.1)],
        rate_rules=[RateRule(variable="x", formula="-k1*x")],
    )


class TestCompartment:
    def test_defaults(self):
        c = Compartment(id="cell")
        assert c.size == 1.0
        assert c.units == "litre"
        assert c.constant is True


class TestSpecies:
    def test_defaults(self):
        s = Species(id="x", compartment="cell", initial_value=0.0)
        assert s.units == "mole"
        assert s.has_only_substance_units is True
        assert s.boundary_condition is False
        assert s.constant is False


class TestParameter:
    def test_defaults(self):
        p = Parameter(id="k", value=1.0)
        assert p.units == "dimensionless"
        assert p.constant is True


class TestODEModel:
    def test_basic_construction(self):
        m = _minimal_model()
        assert m.id == "test_model"
        assert m.get_species_ids() == ["x"]
        assert m.get_parameter_ids() == ["k1"]
        assert m.get_compartment_ids() == ["cell"]

    def test_duplicate_id_raises(self):
        with pytest.raises(ValueError, match="Duplicate ID"):
            ODEModel(
                id="bad",
                name="Bad",
                compartments=[Compartment(id="cell")],
                species=[Species(id="cell", compartment="cell", initial_value=0.0)],
                parameters=[],
                rate_rules=[],
            )

    def test_invalid_model_id_raises(self):
        with pytest.raises(ValueError, match="not a valid SBML SId"):
            ODEModel(
                id="123bad",
                name="n",
                compartments=[Compartment(id="cell")],
                species=[],
                parameters=[],
                rate_rules=[],
            )

    def test_invalid_species_id_raises(self):
        with pytest.raises(ValueError, match="not a valid SBML SId"):
            Species(id="123bad", compartment="cell", initial_value=0.0)

    def test_invalid_compartment_id_raises(self):
        with pytest.raises(ValueError, match="not a valid SBML SId"):
            Compartment(id="123-bad")

    def test_invalid_parameter_id_raises(self):
        with pytest.raises(ValueError, match="not a valid SBML SId"):
            Parameter(id="1k", value=1.0)

    def test_unicode_id_raises(self):
        """Unicode identifiers are valid Python but not valid SBML SId."""
        with pytest.raises(ValueError, match="not a valid SBML SId"):
            ODEModel(
                id="modèle",
                name="n",
                compartments=[Compartment(id="cell")],
                species=[],
                parameters=[],
                rate_rules=[],
            )

    def test_json_round_trip(self):
        m = _minimal_model()
        json_str = m.to_json()
        m2 = ODEModel.from_json(json_str)
        assert m2.id == m.id
        assert m2.species[0].id == m.species[0].id
        assert m2.parameters[0].value == m.parameters[0].value

    def test_model_with_events(self):
        m = ODEModel(
            id="ev_model",
            name="Event Model",
            compartments=[Compartment(id="cell")],
            species=[Species(id="x", compartment="cell", initial_value=1.0)],
            parameters=[Parameter(id="k", value=0.1)],
            rate_rules=[RateRule(variable="x", formula="-k*x")],
            events=[
                EventTrigger(
                    trigger_formula="t >= 10",
                    assignments={"x": "0.5"},
                    delay=0.0,
                )
            ],
        )
        assert len(m.events) == 1
        assert m.events[0].trigger_formula == "t >= 10"

    def test_assignment_rules(self):
        m = ODEModel(
            id="ar_model",
            name="AR Model",
            compartments=[Compartment(id="cell")],
            species=[
                Species(id="x", compartment="cell", initial_value=1.0),
                Species(id="y", compartment="cell", initial_value=0.0),
            ],
            parameters=[Parameter(id="k", value=0.1), Parameter(id="V", value=1.0)],
            rate_rules=[RateRule(variable="x", formula="-k*x")],
            assignment_rules=[AssignmentRule(variable="y", formula="V*x")],
        )
        assert len(m.assignment_rules) == 1
        assert m.assignment_rules[0].variable == "y"


def test_json_written_by_0_1_3_still_loads():
    """Standing order §3: 0.1.x IR JSON must load. The fixture was written by 0.1.3 (main @ abf6f40)."""
    from pathlib import Path

    import libsbml

    from ode2sbml.converters.sbml_writer import model_to_sbml_string
    from tests.helpers import sbml_errors

    text = (Path(__file__).parent / "fixtures" / "legacy_0_1_3_model.json").read_text()
    m = ODEModel.model_validate_json(text)
    assert m.schema_version == "0.2"
    assert m.species[0].initial_amount == 2.0
    assert m.events[0].trigger.formula == "t >= 5"
    assert m.events[0].delay.formula == "0.5"
    # 0.1.3 wrote constant=true on an assignment-rule target; migrated per DEC-007
    v = next(p for p in m.parameters if p.id == "v")
    assert v.constant is False
    assert sbml_errors(libsbml.readSBMLFromString(model_to_sbml_string(m))) == []
    # and the dict route behaves the same
    import json

    assert ODEModel.model_validate(json.loads(text)).model_dump() == m.model_dump()
