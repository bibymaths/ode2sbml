"""
Phase 2h: structural checks (``ode2sbml.validators.structure``).

Appendix B (p. 175) defines overdetermination by a bipartite matching of the
model's equations and variables; §8.2.3 (p. 151) asks for the same check on the
rules plus each event's assignments; §4.9.5 (p. 64) forbids algebraic loops.
"""

from __future__ import annotations

from pathlib import Path

import libsbml
import pytest

from ode2sbml.validators.sbml_validator import diagnose_sbml_doc
from ode2sbml.validators.structure import algebraic_loops, overdetermined, overdetermined_at_events

FIXTURES = Path(__file__).parent / "fixtures" / "spec_examples"
M = 'xmlns="http://www.w3.org/1998/Math/MathML"'


def _model(path_or_xml: str) -> libsbml.Model:
    doc = (
        libsbml.readSBMLFromString(path_or_xml)
        if path_or_xml.lstrip().startswith("<")
        else libsbml.readSBMLFromFile(str(FIXTURES / path_or_xml))
    )
    assert doc.getNumErrors(libsbml.LIBSBML_SEV_ERROR) == 0, doc.getErrorLog().toString()
    return doc.getModel()


def _doc(body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">'
        f'<model id="m">{body}</model></sbml>'
    )


_XY = (
    "<listOfParameters>"
    '<parameter id="x" value="1" constant="false"/><parameter id="y" value="1" constant="false"/>'
    "</listOfParameters>"
)


# --- Appendix B -------------------------------------------------------------


def test_appendix_b_example_is_overdetermined():
    """Appendix B (p. 177): the algebraic rule is left unmatched."""
    assert overdetermined(_model("appendix_b.xml")) == ["algebraic rule 1"]


@pytest.mark.parametrize(
    "fixture", sorted(p.name for p in FIXTURES.glob("*.xml") if p.name != "appendix_b.xml")
)
def test_spec_examples_are_not_overdetermined(fixture):
    assert overdetermined(_model(fixture)) == []


def test_assignment_and_algebraic_rule_for_one_variable():
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<assignmentRule variable="x"><math {M}><cn>1</cn></math></assignmentRule>'
            f'<algebraicRule><math {M}><apply><minus/><ci>x</ci><cn>2</cn></apply></math></algebraicRule>'
            "</listOfRules>"
        )
    )
    assert overdetermined(m) == ["algebraic rule 1"]


def test_algebraic_rule_may_take_any_free_variable():
    """Spec §3.4.9 (p. 29), Appendix B: matching, not first-come assignment: x is taken by its
    rule, y is left for the algebraic rule."""
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<algebraicRule><math {M}><apply><minus/><ci>x</ci><ci>y</ci></apply></math></algebraicRule>'
            f'<assignmentRule variable="x"><math {M}><cn>1</cn></math></assignmentRule>'
            "</listOfRules>"
        )
    )
    assert overdetermined(m) == []


def test_algebraic_rule_without_math_is_not_an_equation():
    """L3V2 math is optional; libsbml does not count an empty algebraic rule (test-suite case 01244)."""
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<assignmentRule variable="x"><math {M}><cn>1</cn></math></assignmentRule><algebraicRule/>'
            "</listOfRules>"
        )
    )
    assert overdetermined(m) == []


def test_assignment_rule_without_math_still_fixes_its_variable():
    """As libsbml: the rule names x, so an algebraic rule on x alone is one equation too many."""
    m = _model(
        _doc(
            _XY + '<listOfRules><assignmentRule variable="x"/>'
            f'<algebraicRule><math {M}><apply><minus/><ci>x</ci><cn>2</cn></apply></math></algebraicRule>'
            "</listOfRules>"
        )
    )
    assert overdetermined(m) == ["algebraic rule 1"]


# --- §8.2.3: rules plus each event's assignments -----------------------------


def test_spec_8_2_3_example_is_determined_at_its_event():
    """§8.2.3 (p. 151): the spec's own fully determined example."""
    assert overdetermined_at_events(_model("section_8_2_3.xml")) == {}


def test_event_assigning_both_variables_of_an_algebraic_rule_is_overdetermined():
    """S1 - S3 = 0 cannot hold if one event sets S1 and S3 independently."""
    xml = (FIXTURES / "section_8_2_3.xml").read_text().replace('variable="S2"', 'variable="S3"')
    found = overdetermined_at_events(_model(xml))
    assert found == {"event 1": ["algebraic rule 1"]}


def test_event_overdetermination_is_a_validation_warning():
    """libsbml has no check for §8.2.3; the validator adds one (rule 10601, Warning)."""
    xml = (FIXTURES / "section_8_2_3.xml").read_text().replace('variable="S2"', 'variable="S3"')
    diags = [d for d in diagnose_sbml_doc(libsbml.readSBMLFromString(xml)) if d.rule_id == 10601]
    assert len(diags) == 1 and diags[0].severity == "Warning" and "8.2.3" in diags[0].message


def test_rate_rule_variable_may_be_reset_by_an_event():
    """An event assignment to a rate-rule variable is a reset, not a second equation."""
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<rateRule variable="x"><math {M}><cn>1</cn></math></rateRule>'
            "</listOfRules><listOfEvents><event useValuesFromTriggerTime=\"true\">"
            f'<trigger initialValue="false" persistent="true"><math {M}><apply><gt/><ci>x</ci><cn>2</cn></apply></math></trigger>'
            f'<listOfEventAssignments><eventAssignment variable="x"><math {M}><cn>0</cn></math></eventAssignment>'
            "</listOfEventAssignments></event></listOfEvents>"
        )
    )
    assert overdetermined_at_events(m) == {}


# --- §4.9.5: algebraic loops -------------------------------------------------


def test_assignment_rule_cycle_is_a_loop():
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<assignmentRule variable="x"><math {M}><ci>y</ci></math></assignmentRule>'
            f'<assignmentRule variable="y"><math {M}><ci>x</ci></math></assignmentRule>'
            "</listOfRules>"
        )
    )
    assert algebraic_loops(m) == [["x", "y"]]


def test_loop_through_a_kinetic_law():
    """§4.9.5 (p. 64), §4.11.8 (p. 79): a reaction id in math is its rate, so x = R with R's rate
    using x is a loop."""
    m = _model(
        _doc(
            '<listOfCompartments><compartment id="c" size="1" constant="true"/></listOfCompartments>'
            '<listOfSpecies><species id="S" compartment="c" initialAmount="1" hasOnlySubstanceUnits="true"'
            ' boundaryCondition="false" constant="false"/></listOfSpecies>'
            + _XY
            + "<listOfRules>"
            f'<assignmentRule variable="x"><math {M}><ci>R</ci></math></assignmentRule>'
            "</listOfRules><listOfReactions>"
            '<reaction id="R" reversible="false"><listOfReactants>'
            '<speciesReference species="S" stoichiometry="1" constant="true"/></listOfReactants>'
            f"<kineticLaw><math {M}><apply><times/><ci>x</ci><ci>S</ci></apply></math></kineticLaw>"
            "</reaction></listOfReactions>"
        )
    )
    assert algebraic_loops(m) == [["R", "x"]]


def _compartment_rule(hosu: str, rule: str) -> str:
    return _doc(
        '<listOfCompartments><compartment id="C" size="1" constant="false"/></listOfCompartments>'
        f'<listOfSpecies><species id="S1" compartment="C" initialAmount="1" hasOnlySubstanceUnits="{hosu}"'
        ' boundaryCondition="false" constant="false"/></listOfSpecies>'
        '<listOfParameters><parameter id="p1" value="1" constant="true"/></listOfParameters>'
        + rule.format(math=f"<math {M}><apply><times/><ci>p1</ci><ci>S1</ci></apply></math>")
    )


@pytest.mark.parametrize(
    "rule",
    [
        '<listOfRules><assignmentRule variable="C">{math}</assignmentRule></listOfRules>',
        '<listOfInitialAssignments><initialAssignment symbol="C">{math}</initialAssignment></listOfInitialAssignments>',
    ],
)
def test_concentration_depends_on_its_compartment(rule):
    """S1 in math is amount/C (§4.6.5), so C = p1*S1 is a loop (test-suite syntactic 20906-fail-01-63/64)."""
    assert algebraic_loops(_model(_compartment_rule("false", rule))) == [["C"]]
    assert algebraic_loops(_model(_compartment_rule("true", rule))) == []


def test_self_reference_is_a_loop():
    m = _model(
        _doc(_XY + f'<listOfRules><assignmentRule variable="x"><math {M}><ci>x</ci></math></assignmentRule></listOfRules>')
    )
    assert algebraic_loops(m) == [["x"]]


def test_rate_rules_do_not_form_loops():
    m = _model(
        _doc(
            _XY + "<listOfRules>"
            f'<rateRule variable="x"><math {M}><ci>y</ci></math></rateRule>'
            f'<assignmentRule variable="y"><math {M}><ci>x</ci></math></assignmentRule>'
            "</listOfRules>"
        )
    )
    assert algebraic_loops(m) == []


@pytest.mark.parametrize("fixture", sorted(p.name for p in FIXTURES.glob("*.xml")))
def test_spec_examples_have_no_loops(fixture):
    assert algebraic_loops(_model(fixture)) == []
