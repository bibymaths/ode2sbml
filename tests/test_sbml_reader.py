"""Tests for from_sbml (Phase 2d). Spec references: SBML L3V2 Core Release 2."""

from __future__ import annotations

import libsbml
import pytest

import ode2sbml
from ode2sbml import SBMLReadError, from_sbml
from ode2sbml.converters.sbml_writer import model_to_sbml_string

from .helpers import sbml_errors

L3V2 = 'xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2"'


def _doc(body: str, extra_ns: str = "") -> str:
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<sbml {L3V2} {extra_ns}><model id="m">{body}</model></sbml>'


MATH = 'xmlns="http://www.w3.org/1998/Math/MathML"'


def test_optional_rule_ids_are_not_the_rule_target():
    """§4.11: a rule's optional id is not its variable (libsbml's getId() returns the variable)."""
    xml = _doc(
        '<listOfParameters><parameter id="k" value="1" constant="false"/></listOfParameters>'
        f'<listOfRules><assignmentRule variable="k"><math {MATH}><cn>2</cn></math></assignmentRule></listOfRules>'
    )
    ir = from_sbml(xml)
    assert ir.assignment_rules[0].id is None
    assert ir.assignment_rules[0].variable == "k"


def test_package_documents_are_refused():
    xml = _doc(
        "",
        'xmlns:comp="http://www.sbml.org/sbml/level3/version1/comp/version1" comp:required="true"',
    )
    with pytest.raises(SBMLReadError, match="comp"):
        from_sbml(xml)


def test_core_document_is_not_mistaken_for_a_package_document():
    """libsbml attaches an internal l3v2extendedmath plugin to every L3V2 document."""
    ir = from_sbml(_doc('<listOfCompartments><compartment id="c" constant="true"/></listOfCompartments>'))
    assert [c.id for c in ir.compartments] == ["c"]


def test_ids_named_like_python_constants_stay_identifiers():
    """`True` is a legal SId (§3.1.7); a <ci> referring to it is a reference, not a boolean."""
    xml = _doc(
        '<listOfParameters><parameter id="True" value="3" constant="true"/>'
        '<parameter id="b" constant="true"/></listOfParameters>'
        f'<listOfInitialAssignments><initialAssignment symbol="b"><math {MATH}><ci>True</ci></math>'
        "</initialAssignment></listOfInitialAssignments>"
    )
    ir = from_sbml(xml)
    assert ir.initial_assignments[0].formula == "True"
    out = libsbml.readSBMLFromString(model_to_sbml_string(ir))
    ia = out.getModel().getInitialAssignment(0).getMath()
    assert ia.getType() == libsbml.AST_NAME and ia.getName() == "True"


def test_time_csymbol_reads_as_time_and_round_trips():
    xml = _doc(
        '<listOfParameters><parameter id="x" constant="false"/></listOfParameters>'
        f'<listOfRules><assignmentRule variable="x"><math {MATH}><apply><times/><cn>2</cn>'
        '<csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">t</csymbol></apply></math>'
        "</assignmentRule></listOfRules>"
    )
    ir = from_sbml(xml)
    # an untyped <cn> is a real (§3.4.2); the formula keeps that
    assert ir.assignment_rules[0].formula.replace(" ", "") == "2.0*t"
    out = libsbml.readSBMLFromString(model_to_sbml_string(ir))
    math = out.getModel().getRule(0).getMath()
    assert math.getRightChild().getType() == libsbml.AST_NAME_TIME


def test_time_name_avoids_existing_ids_and_never_shadows_a_component():
    xml = _doc(
        '<listOfParameters><parameter id="t" value="1" constant="true"/>'
        '<parameter id="time" value="1" constant="true"/>'
        '<parameter id="x" constant="false"/></listOfParameters>'
        f'<listOfRules><assignmentRule variable="x"><math {MATH}><apply><plus/><ci>t</ci>'
        '<csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">t</csymbol></apply></math>'
        "</assignmentRule></listOfRules>"
    )
    ir = from_sbml(xml)
    assert ir.time_symbols[0] not in ("t", "time")
    out = libsbml.readSBMLFromString(model_to_sbml_string(ir))
    m = out.getModel().getRule(0).getMath()
    kinds = sorted(m.getChild(i).getType() for i in range(m.getNumChildren()))
    assert kinds == sorted([libsbml.AST_NAME, libsbml.AST_NAME_TIME])


def test_time_name_avoids_existing_ids():
    """If a model already has an id `time`, the time csymbol gets another name (§3.4.6)."""
    xml = _doc(
        '<listOfParameters><parameter id="time" value="1" constant="true"/>'
        '<parameter id="x" constant="false"/></listOfParameters>'
        f'<listOfRules><assignmentRule variable="x"><math {MATH}><apply><plus/><ci>time</ci>'
        '<csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">t</csymbol></apply></math>'
        "</assignmentRule></listOfRules>"
    )
    ir = from_sbml(xml)
    assert ir.time_symbols == ["t"]  # the csymbol's own name, since `time` is taken
    assert ir.assignment_rules[0].formula.replace(" ", "") in ("time+t", "t+time")
    out = libsbml.readSBMLFromString(model_to_sbml_string(ir))
    m = out.getModel().getRule(0).getMath()
    kinds = {m.getChild(i).getType() for i in range(m.getNumChildren())}
    assert kinds == {libsbml.AST_NAME, libsbml.AST_NAME_TIME}


def test_level2_documents_are_upconverted_with_report():
    l2 = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sbml xmlns="http://www.sbml.org/sbml/level2/version4" level="2" version="4">'
        '<model id="m"><listOfCompartments><compartment id="c" size="1"/></listOfCompartments>'
        '<listOfSpecies><species id="S" compartment="c" initialAmount="2"/></listOfSpecies>'
        "</model></sbml>"
    )
    ir, report = from_sbml(l2, return_report=True)
    assert (report.source_level, report.source_version, report.converted) == (2, 4, True)
    assert ir.species[0].initial_amount == 2
    assert sbml_errors(libsbml.readSBMLFromString(model_to_sbml_string(ir))) == []


def test_missing_file_is_a_clear_error(tmp_path):
    with pytest.raises(SBMLReadError, match="not found"):
        from_sbml(str(tmp_path / "nope.xml"))


def test_full_model_round_trip_is_stable():
    """Write → read → write gives the same document (all components, SBase fields)."""
    ir = ode2sbml.ODEModel(
        id="rt",
        compartments=[ode2sbml.Compartment(id="c", size=2.0, name="cell", sbo_term="SBO:0000290")],
        species=[ode2sbml.Species(id="S", compartment="c", initial_concentration=1.5)],
        parameters=[ode2sbml.Parameter(id="k", value=0.3, notes="rate constant")],
        function_definitions=[ode2sbml.FunctionDefinition(id="f", arguments=["x"], formula="x^2")],
        reactions=[ode2sbml.Reaction(id="r1", reactants={"S": 1}, kinetic_law="k*f(S)*c")],
        events=[ode2sbml.Event(id="e", trigger="time > 3", assignments={"k": "0.1"}, delay="1")],
    )
    xml1 = model_to_sbml_string(ir)
    xml2 = model_to_sbml_string(from_sbml(xml1))
    assert xml1 == xml2


@pytest.mark.parametrize(
    ("ids", "mathml", "value_check"),
    [
        (["nan", "NaN", "NAN"], "<notanumber/>", lambda v: v != v),
        (["pi"], "<pi/>", lambda v: abs(v - 3.141592653589793) < 1e-15),
        (["exponentiale"], "<exponentiale/>", lambda v: abs(v - 2.718281828459045) < 1e-15),
        (["oo", "inf", "infinity", "INF"], "<infinity/>", lambda v: v == float("inf")),
    ],
)
def test_constants_are_not_captured_by_same_named_ids(ids, mathml, value_check):
    """§3.4.3: <pi/> etc. are constants even when a component has the id `pi`."""
    params = "".join(f'<parameter id="{i}" value="7" constant="true"/>' for i in ids)
    xml = _doc(
        f'<listOfParameters>{params}<parameter id="out" constant="true"/></listOfParameters>'
        f'<listOfInitialAssignments><initialAssignment symbol="out"><math {MATH}>{mathml}</math>'
        "</initialAssignment></listOfInitialAssignments>"
    )
    ir = from_sbml(xml)
    formula = ir.initial_assignments[-1].formula
    assert formula not in ids
    out = libsbml.readSBMLFromString(model_to_sbml_string(ir))
    node = out.getModel().getInitialAssignment(0).getMath()
    assert node.getType() != libsbml.AST_NAME, libsbml.formulaToL3String(node)
    assert value_check(node.getValue() if node.isNumber() else _const_value(node))


def _const_value(node):
    import math as _m

    return {
        libsbml.AST_CONSTANT_PI: _m.pi,
        libsbml.AST_CONSTANT_E: _m.e,
    }.get(node.getType(), float("nan"))
