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


def _annotated_model():
    cv = [ode2sbml.CVTerm(qualifier="BQB_IS", resources=["http://identifiers.org/chebi/CHEBI:17234"])]
    return ode2sbml.ODEModel(
        id="annotated",
        name="Annotated",
        notes="<p>model notes</p>",
        sbo_term="SBO:0000004",
        annotations=[ode2sbml.CVTerm(qualifier="BQM_IS_DESCRIBED_BY", resources=["http://identifiers.org/pubmed/123"])],
        history=ode2sbml.ModelHistory(
            creators=[ode2sbml.Creator(family_name="Doe", given_name="Jo", organisation="Lab")],
            created="2024-01-02T03:04:05Z",
            modified=["2024-02-03T04:05:06Z"],
        ),
        unit_definitions=[
            ode2sbml.UnitDefinition(
                id="mM",
                name="millimolar",
                units=[
                    ode2sbml.Unit(kind="mole", scale=-3),
                    ode2sbml.Unit(kind="litre", exponent=-1, multiplier=1.0),
                ],
            )
        ],
        compartments=[ode2sbml.Compartment(id="c", size=1.0, notes="the cell", annotations=cv)],
        species=[
            ode2sbml.Species(
                id="G", compartment="c", initial_concentration=5.0, units="mM", annotations=cv,
                annotation_xml='<my:info xmlns:my="http://example.org/ns">kept</my:info>',
            )
        ],
        parameters=[ode2sbml.Parameter(id="k", value=0.1, sbo_term="SBO:0000035", name="rate")],
        reactions=[
            ode2sbml.Reaction(
                id="use", reactants={"G": 1}, kinetic_law="k*G*c", sbo_term="SBO:0000176", notes="consumption"
            )
        ],
        constraints=[ode2sbml.Constraint(formula="G >= 0", message="G positive")],
        algebraic_rules=[],
    )


def test_sbase_content_round_trips():
    ir = _annotated_model()
    back = from_sbml(model_to_sbml_string(ir))
    assert back.sbo_term == "SBO:0000004"
    assert back.annotations[0].resources == ["http://identifiers.org/pubmed/123"]
    assert back.history.creators[0].family_name == "Doe"
    assert back.history.created == "2024-01-02T03:04:05Z"
    assert back.history.modified == ["2024-02-03T04:05:06Z"]
    ud = back.unit_definitions[0]
    assert (ud.id, ud.name, [u.kind for u in ud.units]) == ("mM", "millimolar", ["mole", "litre"])
    assert ud.units[0].scale == -3 and ud.units[1].exponent == -1
    sp_ = back.species[0]
    assert sp_.annotations[0].qualifier == "BQB_IS"
    assert "kept" in sp_.annotation_xml
    assert "the cell" in back.compartments[0].notes
    assert back.parameters[0].sbo_term == "SBO:0000035" and back.parameters[0].name == "rate"
    assert back.reactions[0].sbo_term == "SBO:0000176"
    assert back.constraints[0].message and "G positive" in back.constraints[0].message
    assert model_to_sbml_string(back) == model_to_sbml_string(ir)


SPEC_NESTED_RDF = (  # spec §6.7 example, p. 110 (syntax: §6.3, p. 101)
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:bqbiol="http://biomodels.net/biology-qualifiers/" '
    'xmlns:bqmodel="http://biomodels.net/model-qualifiers/">'
    '<rdf:Description rdf:about="#_000004"><bqbiol:occursIn><rdf:Bag>'
    '<rdf:li rdf:resource="https://identifiers.org/go/GO:0005764"/>'
    '<bqbiol:isDescribedBy><rdf:Bag><rdf:li rdf:resource="https://identifiers.org/pubmed/1111111"/>'
    "</rdf:Bag></bqbiol:isDescribedBy>"
    '<bqbiol:isDescribedBy><rdf:Bag><rdf:li rdf:resource="https://identifiers.org/eco/ECO:0000004"/>'
    "</rdf:Bag></bqbiol:isDescribedBy>"
    "</rdf:Bag></bqbiol:occursIn></rdf:Description></rdf:RDF>"
)


def test_nested_rdf_is_kept_verbatim():
    """DEC-005: nested CVTerms (§6.3, p. 101) are not modelled; the RDF survives as annotation XML."""
    xml = _doc(
        '<listOfCompartments><compartment id="lysosome" constant="true"/></listOfCompartments>'
        '<listOfSpecies><species id="S1" metaid="_000004" compartment="lysosome" '
        'hasOnlySubstanceUnits="false" boundaryCondition="false" constant="false">'
        f"<annotation>{SPEC_NESTED_RDF}</annotation></species></listOfSpecies>"
    )
    ir = from_sbml(xml)
    s1 = ir.species[0]
    assert s1.annotations == []
    assert "pubmed/1111111" in s1.annotation_xml
    out = model_to_sbml_string(ir)
    for uri in ("go/GO:0005764", "pubmed/1111111", "eco/ECO:0000004"):
        assert uri in out
    assert sbml_errors(libsbml.readSBMLFromString(out)) == []


def test_document_level_sbase_content_is_reported():
    xml = _doc("").replace("<model ", '<notes><p xmlns="http://www.w3.org/1999/xhtml">x</p></notes><model ')
    with pytest.warns(UserWarning, match="<sbml> element"):
        from_sbml(xml)


def test_read_from_path_and_pathlike(tmp_path):
    from pathlib import Path

    f = tmp_path / "m.xml"
    f.write_text(_doc('<listOfCompartments><compartment id="c" constant="true"/></listOfCompartments>'))
    assert from_sbml(str(f)).compartments[0].id == "c"
    assert from_sbml(Path(f)).compartments[0].id == "c"


def test_unparseable_document_is_a_clear_error():
    with pytest.raises(SBMLReadError, match="could not be parsed"):
        from_sbml("<sbml><model")


def test_document_without_model_is_refused():
    with pytest.raises(SBMLReadError, match="no model"):
        from_sbml(f'<?xml version="1.0" encoding="UTF-8"?><sbml {L3V2}/>')


def test_reactions_events_and_local_parameters_are_read():
    xml = _doc(
        '<listOfCompartments><compartment id="c" size="1" constant="true"/></listOfCompartments>'
        '<listOfSpecies><species id="A" compartment="c" initialAmount="1" hasOnlySubstanceUnits="true" '
        'boundaryCondition="false" constant="false"/><species id="B" compartment="c" initialAmount="0" '
        'hasOnlySubstanceUnits="true" boundaryCondition="false" constant="false"/></listOfSpecies>'
        '<listOfReactions><reaction id="r" reversible="true">'
        '<listOfReactants><speciesReference id="sr" species="A" stoichiometry="2" constant="true"/></listOfReactants>'
        '<listOfProducts><speciesReference species="B" stoichiometry="1" constant="true"/></listOfProducts>'
        '<listOfModifiers><modifierSpeciesReference species="B"/></listOfModifiers>'
        f'<kineticLaw><math {MATH}><apply><times/><ci>kf</ci><ci>A</ci></apply></math>'
        '<listOfLocalParameters><localParameter id="kf" value="0.3"/></listOfLocalParameters></kineticLaw>'
        "</reaction></listOfReactions>"
        '<listOfEvents><event id="e" useValuesFromTriggerTime="false">'
        f'<trigger initialValue="true" persistent="false"><math {MATH}><apply><gt/>'
        '<csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">time</csymbol><cn>1</cn></apply></math></trigger>'
        f'<priority><math {MATH}><cn>2</cn></math></priority>'
        f'<delay><math {MATH}><cn>0.5</cn></math></delay>'
        f'<listOfEventAssignments><eventAssignment variable="A"><math {MATH}><cn>3</cn></math>'
        "</eventAssignment></listOfEventAssignments></event></listOfEvents>"
    )
    ir = from_sbml(xml)
    r = ir.reactions[0]
    assert r.reversible and r.reactants[0].id == "sr" and r.reactants[0].stoichiometry == 2
    assert r.modifiers[0].species == "B"
    assert r.kinetic_law.local_parameters[0].value == 0.3
    e = ir.events[0]
    assert (e.trigger.initial_value, e.trigger.persistent, e.use_values_from_trigger_time) == (True, False, False)
    assert e.priority.formula and e.delay.formula and e.assignments[0].variable == "A"
    assert sbml_errors(libsbml.readSBMLFromString(model_to_sbml_string(ir))) == []


def test_history_on_a_non_model_element_is_kept_verbatim():
    """L3V2 allows ModelHistory on any SBase (§3.2); the IR models it on the model only."""
    xml = _doc(
        '<listOfParameters><parameter metaid="m1" id="k" value="1" constant="true">'
        '<annotation><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:dcterms="http://purl.org/dc/terms/">'
        '<rdf:Description rdf:about="#m1"><dcterms:created rdf:parseType="Resource">'
        "<dcterms:W3CDTF>2024-01-01T00:00:00Z</dcterms:W3CDTF></dcterms:created>"
        "</rdf:Description></rdf:RDF></annotation></parameter></listOfParameters>"
    )
    p = from_sbml(xml).parameters[0]
    assert "2024-01-01" in p.annotation_xml
