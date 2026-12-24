"""One test per row of the coverage matrix (docs/reference/spec-coverage.md).

Spec of record: SBML Level 3 Version 2 Core, Release 2 (2019), cited as `§x.y.z (p. N)` with the
PDF's printed page numbers. Each test builds the construct through the IR (or the dict parser),
writes it, requires zero libsbml errors in every consistency category (units included), and reads
it back with ``from_sbml``. Simulation semantics are covered by the SBML Test Suite benchmark
(``benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag``).

``test_matrix_rows_cite_existing_spec_tests`` keeps the matrix honest: a ✅ row must name tests
that exist and that cite the row's section.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import libsbml
import pytest
import sympy as sp

from ode2sbml import from_sbml
from ode2sbml.converters.sbml_writer import model_to_sbml_string
from ode2sbml.model import (
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Constraint,
    CVTerm,
    Delay,
    Event,
    EventAssignment,
    FunctionDefinition,
    InitialAssignment,
    KineticLaw,
    LocalParameter,
    ModifierSpeciesReference,
    ODEModel,
    Parameter,
    Priority,
    RateRule,
    Reaction,
    Species,
    SpeciesReference,
    Trigger,
    Unit,
    UnitDefinition,
)

from .helpers import rule_ids, sbml_errors

ROOT = Path(__file__).resolve().parents[1]
MATHML_NS = "http://www.w3.org/1998/Math/MathML"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _model(**kw) -> ODEModel:
    """A small valid model: compartment c, species S (amount 1), parameter k."""
    kw.setdefault("id", "m")
    kw.setdefault("compartments", [Compartment(id="c", size=1.0)])
    kw.setdefault("species", [Species(id="S", compartment="c", initial_amount=1.0)])
    kw.setdefault("parameters", [Parameter(id="k", value=0.5)])
    return ODEModel(**kw)


_KEEP: list[libsbml.SBMLDocument] = []


def write_read(model: ODEModel) -> tuple[libsbml.Model, ODEModel, str]:
    """Write, require zero libsbml errors (all categories), read back."""
    xml = model_to_sbml_string(model)
    doc = libsbml.readSBMLFromString(xml)
    _KEEP.append(doc)  # libsbml frees the Model with its document: keep the document alive
    assert sbml_errors(doc) == []
    return doc.getModel(), from_sbml(xml), xml


def _formula_of(xml_math: libsbml.ASTNode) -> str:
    return libsbml.formulaToL3String(xml_math)


def _value(model: ODEModel, expr: str) -> float:
    """Evaluate a formula read back from SBML, with each parameter at its value."""
    from ode2sbml.converters.mathml_utils import parse_formula

    e = parse_formula(expr, component_ids=[p.id for p in model.parameters])
    values = {sym: next(p.value for p in model.parameters if p.id == sym.name) for sym in e.free_symbols}
    e = e.subs(values)
    if isinstance(e, sp.logic.boolalg.BooleanAtom):
        return float(bool(e))
    return complex(e.evalf(30)).real


# ---------------------------------------------------------------------------
# §3.1 Primitive data types (pp. 11-14)
# ---------------------------------------------------------------------------


def test_s3_1_2_boolean_attributes_round_trip():
    """§3.1.2 (p. 11): boolean attributes are written as true/false and read back."""
    m = _model(
        compartments=[Compartment(id="c", size=1.0, constant=False)],
        species=[Species(id="S", compartment="c", initial_amount=1.0,
                         has_only_substance_units=False, boundary_condition=True, constant=True)],
        rate_rules=[RateRule(variable="c", formula="0")],
    )
    sm, back, xml = write_read(m)
    s = sm.getSpecies("S")
    assert (s.getHasOnlySubstanceUnits(), s.getBoundaryCondition(), s.getConstant()) == (
        False, True, True)
    assert not sm.getCompartment("c").getConstant()
    assert back.species[0].boundary_condition is True
    assert back.compartments[0].constant is False
    assert 'boundaryCondition="true"' in xml


def test_s3_1_3_int_unit_scale():
    """§3.1.3 (p. 11): `int` is written for Unit.scale, rejected when not an integer."""
    ud = UnitDefinition(id="mM", units=[Unit(kind="mole", scale=-3), Unit(kind="litre", exponent=-1)])
    sm, back, xml = write_read(_model(unit_definitions=[ud]))
    assert sm.getUnitDefinition("mM").getUnit(0).getScale() == -3
    assert back.unit_definitions[0].units[0].scale == -3
    assert 'scale="-3"' in xml
    with pytest.raises(ValueError):
        Unit(kind="mole", scale=1.5)


def test_s3_1_4_positive_integer_level_and_version():
    """§3.1.4 (p. 11): level and version are the positiveIntegers 3 and 2."""
    sm, _, _ = write_read(_model())
    doc = sm.getSBMLDocument()
    assert (doc.getLevel(), doc.getVersion()) == (3, 2)


@pytest.mark.parametrize("value, text", [(math.inf, "INF"), (-math.inf, "-INF"), (math.nan, "NaN")])
def test_s3_1_5_double_special_values(value, text):
    """§3.1.5 (p. 11): doubles include INF, -INF and NaN, written in the spec's spelling."""
    sm, back, xml = write_read(_model(parameters=[Parameter(id="k", value=value)]))
    assert f'value="{text}"' in xml
    got = back.parameters[0].value
    assert (math.isnan(got) and math.isnan(value)) or got == value


def test_s3_1_6_xml_id_metaid():
    """§3.1.6 (p. 12): metaid has XML ID syntax (rule 10309) and is unique (rule 10307)."""
    m = _model(species=[Species(id="S", compartment="c", initial_amount=1.0, metaid="meta_S")])
    sm, back, _ = write_read(m)
    assert sm.getSpecies("S").getMetaId() == "meta_S"
    assert back.species[0].metaid == "meta_S"
    with pytest.raises(ValueError, match="10309"):
        Species(id="S", compartment="c", metaid="1bad")
    with pytest.raises(ValueError, match="10307"):
        _model(parameters=[Parameter(id="k", value=1, metaid="x"), Parameter(id="j", value=1, metaid="x")])


def test_s3_1_7_sid_syntax():
    """§3.1.7 (p. 13): SId is [A-Za-z_][A-Za-z0-9_]* (rule 10310)."""
    write_read(_model(parameters=[Parameter(id="_k9", value=1.0)]))
    for bad in ("9k", "k-1", "k.1", ""):
        with pytest.raises(ValueError):
            Parameter(id=bad, value=1.0)


def test_s3_1_8_sidref_must_resolve():
    """§3.1.8 (p. 13): an SIdRef names an existing component (e.g. rule 20601 for
    Species.compartment, 20901 for a rule variable)."""
    with pytest.raises(ValueError, match="20601"):
        _model(species=[Species(id="S", compartment="nowhere", initial_amount=1.0)])
    with pytest.raises(ValueError, match="21211"):
        _model(events=[Event(trigger=Trigger(formula="t > 1"),
                             assignments=[EventAssignment(variable="missing", formula="1")])])
    # DEC-009: an undeclared assignment-rule variable is declared as a non-constant parameter
    sm, _, _ = write_read(_model(assignment_rules=[AssignmentRule(variable="v", formula="2*k")]))
    assert not sm.getParameter("v").getConstant()


def test_s3_1_9_unit_sid_syntax():
    """§3.1.9 (p. 13): UnitSId uses SId syntax (rule 10311) in its own namespace."""
    write_read(_model(unit_definitions=[UnitDefinition(id="per_s", units=[Unit(kind="second", exponent=-1)])]))
    with pytest.raises(ValueError):
        UnitDefinition(id="per-s", units=[Unit(kind="second", exponent=-1)])


def test_s3_1_10_unit_sidref_base_or_defined():
    """§3.1.10 (p. 13): a UnitSIdRef is a base unit (Table 2) or a UnitDefinition (rule 10313)."""
    ud = UnitDefinition(id="per_s", units=[Unit(kind="second", exponent=-1)])
    sm, back, _ = write_read(_model(unit_definitions=[ud],
                                    parameters=[Parameter(id="k", value=1.0, units="per_s"),
                                                Parameter(id="j", value=1.0, units="metre")]))
    assert sm.getParameter("k").getUnits() == "per_s"
    assert sm.getParameter("j").getUnits() == "metre"
    with pytest.raises(ValueError, match="10313"):
        _model(parameters=[Parameter(id="k", value=1.0, units="furlong")])


def test_s3_1_11_local_sid_scoped_to_kinetic_law():
    """§3.1.11 (p. 14): a LocalSId is scoped to its KineticLaw and may reuse a global id."""
    r = Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                 kinetic_law=KineticLaw(formula="k*S", local_parameters=[LocalParameter(id="k", value=2.0)]))
    sm, back, _ = write_read(_model(reactions=[r]))
    assert sm.getReaction("r").getKineticLaw().getLocalParameter("k").getValue() == 2.0
    assert sm.getParameter("k").getValue() == 0.5
    assert back.reactions[0].kinetic_law.local_parameters[0].id == "k"


def test_s3_1_12_sbo_term_syntax():
    """§3.1.12 (p. 14): SBOTerm is `SBO:` plus seven digits (rule 10308); ints are padded."""
    assert Parameter(id="k", value=1, sbo_term=2).sbo_term == "SBO:0000002"
    sm, back, _ = write_read(_model(parameters=[Parameter(id="k", value=1, sbo_term="SBO:0000002")]))
    assert sm.getParameter("k").getSBOTermID() == "SBO:0000002"
    assert back.parameters[0].sbo_term == "SBO:0000002"
    for bad in ("SBO:12", "sbo:0000002", "0000002"):
        with pytest.raises(ValueError, match="10308"):
            Parameter(id="k", value=1, sbo_term=bad)


# ---------------------------------------------------------------------------
# §3.2 SBase (pp. 14-18)
# ---------------------------------------------------------------------------


def _every_class_model() -> ODEModel:
    """One instance of every SBase-derived class, each with name/metaid/sboTerm/notes/annotation."""
    def sb(tag, sbo):
        return dict(name=f"{tag} name", metaid=f"meta_{tag}", sbo_term=sbo, notes=f"{tag} notes",
                    annotations=[CVTerm(qualifier="BQB_IS", resources=[f"https://identifiers.org/x:{tag}"])])
    return ODEModel(
        id="m", **sb("model", "SBO:0000004"),
        function_definitions=[FunctionDefinition(id="f", arguments=["x"], formula="2*x", **sb("fd", "SBO:0000064"))],
        unit_definitions=[UnitDefinition(id="per_s", units=[Unit(kind="second", exponent=-1, **sb("u", None))],
                                         **sb("ud", None))],
        compartments=[Compartment(id="c", size=1.0, **sb("c", "SBO:0000410"))],
        species=[Species(id="S", compartment="c", initial_amount=1.0, **sb("S", "SBO:0000247")),
                 Species(id="E", compartment="c", initial_amount=1.0, **sb("E", "SBO:0000245"))],
        parameters=[Parameter(id="k", value=1.0, units="per_s", **sb("k", "SBO:0000002")),
                    Parameter(id="p", value=1.0, constant=False, **sb("p", "SBO:0000002")),
                    Parameter(id="q", constant=True, **sb("q", "SBO:0000002"))],
        initial_assignments=[InitialAssignment(symbol="q", formula="f(2)", **sb("ia", "SBO:0000064"))],
        assignment_rules=[AssignmentRule(variable="p", formula="q + 1", **sb("ar", "SBO:0000064"))],
        constraints=[Constraint(formula="S >= 0", message="S must stay non-negative", **sb("con", "SBO:0000064"))],
        reactions=[Reaction(
            id="r", **sb("r", "SBO:0000176"),
            reactants=[SpeciesReference(species="S", stoichiometry=1, **sb("sr", "SBO:0000010"))],
            modifiers=[ModifierSpeciesReference(species="E", **sb("msr", "SBO:0000019"))],
            kinetic_law=KineticLaw(formula="k2*S*E", **sb("kl", "SBO:0000001"),
                                   local_parameters=[LocalParameter(id="k2", value=0.1, **sb("lp", "SBO:0000002"))]),
        )],
        events=[Event(
            id="e", **sb("e", "SBO:0000231"),
            trigger=Trigger(formula="t > 1", **sb("tr", "SBO:0000064")),
            delay=Delay(formula="1", **sb("de", "SBO:0000064")),
            priority=Priority(formula="1", **sb("pr", "SBO:0000064")),
            assignments=[EventAssignment(variable="E", formula="0", **sb("ea", "SBO:0000064"))],
        )],
    )


def _sbases(model: libsbml.Model):
    """Every libsbml element of the model that carries a metaid we set."""
    out = []
    elements = model.getListOfAllElements()
    for i in range(elements.getSize()):
        el = elements.get(i)
        if el.isSetMetaId():
            out.append(el)
    if model.isSetMetaId():
        out.append(model)
    return out


def test_s3_2_every_component_carries_sbase_content():
    """§3.2 (pp. 14-18): name, metaid, sboTerm, notes and annotation are written for every
    component class and read back unchanged."""
    m = _every_class_model()
    sm, back, _ = write_read(m)
    elements = {el.getMetaId(): el for el in _sbases(sm)}
    expected = {"model", "fd", "ud", "u", "c", "S", "E", "k", "p", "q", "ia", "ar", "con", "r", "sr", "msr",
                "kl", "lp", "e", "tr", "de", "pr", "ea"}
    assert {k.removeprefix("meta_") for k in elements} == expected
    for el in elements.values():
        assert el.isSetNotes() and el.isSetAnnotation()
    for a, b in zip(m._all_sbase(), back._all_sbase(), strict=True):
        assert (b.name, b.metaid, b.sbo_term, b.annotations) == (a.name, a.metaid, a.sbo_term, a.annotations)
        assert a.notes in b.notes


def test_s3_2_1_id():
    """§3.2.1 (p. 15): optional ids on rules, initial assignments, constraints, events and event
    assignments are written and read back (and share the SId namespace, §3.3.1)."""
    m = _model(parameters=[Parameter(id="k", value=1.0), Parameter(id="p", constant=False, value=0),
                           Parameter(id="q", constant=True)],
               initial_assignments=[InitialAssignment(id="ia1", symbol="q", formula="2*k")],
               rate_rules=[RateRule(id="rr1", variable="S", formula="-k*S")],
               assignment_rules=[AssignmentRule(id="ar1", variable="p", formula="k")],
               constraints=[Constraint(id="con1", formula="k > 0")],
               events=[Event(id="e1", trigger=Trigger(formula="t > 1"),
                             assignments=[EventAssignment(id="ea1", variable="S", formula="0")])])
    sm, back, _ = write_read(m)
    assert sm.getRuleByVariable("p").getIdAttribute() == "ar1"
    assert back.assignment_rules[0].id == "ar1" and back.rate_rules[0].id == "rr1"
    assert back.initial_assignments[0].id == "ia1"
    assert sm.getInitialAssignment("q").getIdAttribute() == "ia1"
    assert back.constraints[0].id == "con1"
    assert back.events[0].id == "e1" and back.events[0].assignments[0].id == "ea1"


def test_s3_2_2_name():
    """§3.2.2 (p. 15): name is any string, on every component."""
    m = _model(species=[Species(id="S", compartment="c", initial_amount=1.0, name="Glucose (ext) <α>")])
    sm, back, _ = write_read(m)
    assert sm.getSpecies("S").getName() == "Glucose (ext) <α>"
    assert back.species[0].name == "Glucose (ext) <α>"


def test_s3_2_3_metaid_set_automatically_for_annotations():
    """§3.2.3 (p. 15) / §6.3 (p. 101): RDF needs rdf:about="#metaid", so a metaid is generated
    when a component has annotations but none was given."""
    m = _model(species=[Species(id="S", compartment="c", initial_amount=1.0,
                                annotations=[CVTerm(qualifier="BQB_IS",
                                                    resources=["https://identifiers.org/CHEBI:17234"])])])
    sm, back, xml = write_read(m)
    s = sm.getSpecies("S")
    assert s.isSetMetaId()
    assert f'rdf:about="#{s.getMetaId()}"' in xml
    assert back.species[0].annotations[0].resources == ["https://identifiers.org/CHEBI:17234"]


def test_s3_2_4_sbo_term():
    """§3.2.4 (p. 15): sboTerm is written as an attribute and read back."""
    sm, back, _ = write_read(_every_class_model())
    assert sm.getSpecies("S").getSBOTermID() == "SBO:0000247"
    assert back.reactions[0].kinetic_law.sbo_term == "SBO:0000001"


def test_s3_2_5_notes_xhtml():
    """§3.2.5 (p. 15): notes hold XHTML; plain text is wrapped in an XHTML <p>, XHTML is kept."""
    xhtml = '<body xmlns="http://www.w3.org/1999/xhtml"><p>Two <b>words</b></p></body>'
    m = _model(parameters=[Parameter(id="k", value=1, notes="plain text"), Parameter(id="j", value=1, notes=xhtml)])
    sm, back, _ = write_read(m)
    assert "http://www.w3.org/1999/xhtml" in sm.getParameter("k").getNotesString()
    assert "plain text" in sm.getParameter("k").getNotesString()
    assert "<b>words</b>" in sm.getParameter("j").getNotesString()
    assert "<b>words</b>" in back.parameters[1].notes


def test_s3_2_6_annotation_one_element_per_namespace():
    """§3.2.6 (p. 16): annotation content is kept; RDF and other top-level elements live side by
    side, each in its own namespace (rules 10401-10404)."""
    other = '<my:info xmlns:my="http://example.org/my">kept</my:info>'
    m = _model(parameters=[Parameter(id="k", value=1, annotation_xml=other,
                                     annotations=[CVTerm(qualifier="BQB_IS", resources=["https://identifiers.org/x:1"])])])
    sm, back, _ = write_read(m)
    ann = sm.getParameter("k").getAnnotationString()
    assert "http://example.org/my" in ann and "rdf:RDF" in ann
    assert "kept" in back.parameters[0].annotation_xml
    assert back.parameters[0].annotations[0].qualifier == "BQB_IS"


# ---------------------------------------------------------------------------
# §3.3 Identifiers and names (pp. 18-20)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dup", ["function", "reaction", "event", "species_reference", "rule", "constraint"])
def test_s3_3_1_single_sid_namespace(dup):
    """§3.3.1 (p. 18): all SIds share one namespace (rule 10301): function definitions,
    reactions, events, species references, rule and constraint ids included."""
    extra = {
        "function": dict(function_definitions=[FunctionDefinition(id="k", arguments=[], formula="1")]),
        "reaction": dict(reactions=[Reaction(id="k")]),
        "event": dict(events=[Event(id="k", trigger=Trigger(formula="t > 1"),
                                    assignments=[EventAssignment(variable="S", formula="0")])]),
        "species_reference": dict(reactions=[Reaction(id="r", reactants=[SpeciesReference(id="k", species="S")])]),
        "rule": dict(rate_rules=[RateRule(id="k", variable="S", formula="0")]),
        "constraint": dict(constraints=[Constraint(id="k", formula="S > 0")]),
    }[dup]
    with pytest.raises(ValueError, match="10301"):
        _model(**extra)


def test_s3_3_1_local_parameters_shadow_globals():
    """§3.3.1 (p. 18), §4.11.6 (p. 75): inside a KineticLaw a LocalParameter shadows a global id
    of the same name; elsewhere the global is meant."""
    r = Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                 kinetic_law=KineticLaw(formula="k*S", local_parameters=[LocalParameter(id="k", value=3.0)]))
    sm, back, _ = write_read(_model(reactions=[r]))
    law = sm.getReaction("r").getKineticLaw()
    assert law.getLocalParameter("k").getValue() == 3.0 and sm.getParameter("k").getValue() == 0.5
    with pytest.raises(ValueError, match="10303"):
        Reaction(id="r", kinetic_law=KineticLaw(formula="1", local_parameters=[
            LocalParameter(id="a", value=1), LocalParameter(id="a", value=2)]))


def test_s3_3_1_unit_namespace_separate():
    """§3.3.1 (p. 18): UnitSIds live in their own namespace: a unit and a parameter may share
    a name (rule 10302 only forbids duplicate UnitDefinition ids)."""
    ud = UnitDefinition(id="k", units=[Unit(kind="second", exponent=-1)])
    sm, back, _ = write_read(_model(unit_definitions=[ud], parameters=[Parameter(id="k", value=1.0, units="k")]))
    assert sm.getParameter("k").getUnits() == "k"
    with pytest.raises(ValueError, match="10302"):
        _model(unit_definitions=[ud, UnitDefinition(id="k", units=[Unit(kind="metre")])])


@pytest.mark.parametrize("name", ["second", "mole", "dimensionless", "avogadro", "item"])
def test_s4_4_2_table_2_base_units_reserved(name):
    """§4.4.2 Table 2 (p. 44): base-unit names cannot be UnitDefinition ids (rule 20401)."""
    with pytest.raises(ValueError, match="20401"):
        UnitDefinition(id=name, units=[Unit(kind="metre")])


# ---------------------------------------------------------------------------
# §3.4 Mathematics (pp. 20-33)
# ---------------------------------------------------------------------------


def _ia_math(formula: str, **kw) -> tuple[libsbml.ASTNode, ODEModel]:
    """Write `formula` as the initial assignment of q; return the libsbml AST and the read-back IR."""
    params = kw.pop("parameters", [Parameter(id="k", value=0.5), Parameter(id="x", value=2.0)])
    params = params + [Parameter(id="q", constant=True)]
    sm, back, _ = write_read(_model(parameters=params, initial_assignments=[
        InitialAssignment(symbol="q", formula=formula)], **kw))
    return sm.getInitialAssignment("q").getMath(), back


def _operators(ast: libsbml.ASTNode) -> set[str]:
    out = {ast.getName() or libsbml.formulaToL3String(ast) if ast.isFunction() or ast.isOperator()
           or ast.isRelational() or ast.isLogical() else ""}
    out.add(str(ast.getType()))
    for i in range(ast.getNumChildren()):
        out |= _operators(ast.getChild(i))
    return out


def _mathml(ast: libsbml.ASTNode) -> str:
    return libsbml.writeMathMLToString(ast)


def test_s3_4_1_tokens_cn_ci_csymbol():
    """§3.4.1 (p. 20): token elements cn, ci and csymbol are written (sep for e-notation/rational
    is covered by §3.4.2)."""
    ast, _ = _ia_math("k*x + 2.5 + t*0")
    mml = _mathml(ast)
    assert "<cn" in mml and "<ci> k </ci>" in mml.replace("<ci>k</ci>", "<ci> k </ci>")
    ast2, _ = _ia_math("2")
    sm, _, xml = write_read(_model(rate_rules=[RateRule(variable="S", formula="t")]))
    assert "http://www.sbml.org/sbml/symbols/time" in xml


def test_s3_4_1_apply_piecewise():
    """§3.4.1 (p. 20): apply, piecewise/piece/otherwise round-trip."""
    ast, back = _ia_math("piecewise(1, x > 1, 2, x > 0, 3)")
    mml = _mathml(ast)
    assert mml.count("<piece>") == 2 and "<otherwise>" in mml
    assert _value(back, back.initial_assignments[0].formula) == 1.0


def test_s3_4_1_lambda_in_function_definitions():
    """§3.4.1 (p. 20), §4.3.2 (p. 40): lambda with bvar appears only in FunctionDefinitions."""
    fd = FunctionDefinition(id="f", arguments=["a", "b"], formula="a*b + 1")
    sm, back, xml = write_read(_model(function_definitions=[fd], parameters=[Parameter(id="q", constant=True)],
                                      initial_assignments=[InitialAssignment(symbol="q", formula="f(2, 3)")]))
    assert "<lambda>" in xml and xml.count("<bvar>") == 2
    assert sm.getFunctionDefinition("f").getNumArguments() == 2
    assert back.function_definitions[0].arguments == ["a", "b"]


@pytest.mark.parametrize("formula, element, x, expected", [
    ("Eq(x, 2)", "eq", 2.0, True), ("Ne(x, 2)", "neq", 2.0, False), ("x > 1", "gt", 2.0, True),
    ("x < 1", "lt", 2.0, False), ("x >= 2", "geq", 2.0, True), ("x <= 1", "leq", 2.0, False),
])
def test_s3_4_1_relational(formula, element, x, expected):
    """§3.4.1 (p. 21): eq neq gt lt geq leq."""
    ast, back = _ia_math(f"piecewise(1, {formula}, 0)")
    assert f"<{element}/>" in _mathml(ast)
    got = _value(back, back.initial_assignments[0].formula)
    assert got == (1.0 if expected else 0.0)


@pytest.mark.parametrize("formula, element, expected", [
    ("x + 1", "plus", 3), ("x - 1", "minus", 1), ("x*3", "times", 6), ("x/4", "divide", 0.5),
    ("x**3", "power", 8), ("sqrt(x)", "root", math.sqrt(2)), ("root(3, x)", "root", 2 ** (1 / 3)),
    ("abs(-x)", "abs", 2), ("exp(x)", "exp", math.exp(2)), ("ln(x)", "ln", math.log(2)),
    ("log10(x)", "ln", math.log10(2)), ("log(x, 2)", "ln", 1.0), ("floor(x/3)", "floor", 0),
    ("ceiling(x/3)", "ceiling", 1), ("factorial(x + 1)", "factorial", 6),
])
def test_s3_4_1_arithmetic(formula, element, expected):
    """§3.4.1 (p. 21): plus minus times divide power root abs exp ln log floor ceiling factorial.
    A logarithm with a base is written as ln(x)/ln(b) (the reader also takes <log>, next tests)."""
    ast, back = _ia_math(formula)
    assert f"<{element}/>" in _mathml(ast)
    assert _value(back, back.initial_assignments[0].formula) == pytest.approx(expected)


@pytest.mark.parametrize("formula, element, expected", [
    ("quotient(7, x)", "quotient", 3), ("quotient(-7, x)", "quotient", -3), ("rem(7, x)", "rem", 1),
    ("rem(-7, x)", "rem", -1), ("max(x, 3, 1)", "max", 3), ("min(x, 3, 1)", "min", 1),
])
def test_s3_4_1_l3v2_additions(formula, element, expected):
    """§3.4.1 (p. 21): L3V2 adds quotient, rem (truncated division), max and min."""
    ast, back = _ia_math(formula)
    assert f"<{element}/>" in _mathml(ast)
    assert _value(back, back.initial_assignments[0].formula) == pytest.approx(expected)


@pytest.mark.parametrize("formula, element", [
    ("(x > 1) & (k > 1)", "and"), ("(x > 1) | (k > 1)", "or"), ("Xor(x > 1, k > 1)", "xor"),
    ("~((x > 1) & (k > 1))", "not"), ("Implies(x > 1, k > 1)", "implies"),
])
def test_s3_4_1_logical(formula, element):
    """§3.4.1 (p. 21): and or xor not implies."""
    sm, back, xml = write_read(_model(constraints=[Constraint(formula=formula)],
                                      parameters=[Parameter(id="k", value=0.5), Parameter(id="x", value=2.0)]))
    assert f"<{element}/>" in xml
    assert back.constraints[0].formula


def _read_ia(mathml: str, params: str = '<parameter id="x" value="8" constant="true"/>') -> ODEModel:
    """Read a document whose only initial assignment (of q) has the given MathML body."""
    return from_sbml(
        '<?xml version="1.0" encoding="UTF-8"?><sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" '
        f'level="3" version="2"><model id="m"><listOfParameters>{params}<parameter id="q" constant="true"/>'
        f'</listOfParameters><listOfInitialAssignments><initialAssignment symbol="q"><math xmlns="{MATHML_NS}">'
        f'{mathml}</math></initialAssignment></listOfInitialAssignments></model></sbml>')


def test_s3_4_1_qualifiers_degree_bvar_logbase():
    """§3.4.1 (p. 21): degree (root), logbase (log) and bvar (lambda) qualifiers are read with
    their meaning; the writer uses bvar in lambdas and writes roots and based logs as
    equivalent powers and quotients of ln."""
    ir = _read_ia("<apply><plus/><apply><root/><degree><cn>3</cn></degree><ci>x</ci></apply>"
                  "<apply><log/><logbase><cn>2</cn></logbase><ci>x</ci></apply>"
                  "<apply><log/><ci>x</ci></apply></apply>")
    assert _value(ir, ir.initial_assignments[0].formula) == pytest.approx(2 + 3 + math.log10(8))
    write_read(ir)
    _, _, xml = write_read(_model(function_definitions=[FunctionDefinition(id="f", arguments=["a"], formula="a")]))
    assert "<bvar>" in xml


TRIG = ["sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh", "tanh", "sech", "csch", "coth",
        "arcsin", "arccos", "arctan", "arcsec", "arccsc", "arccot", "arcsinh", "arccosh", "arctanh",
        "arcsech", "arccsch", "arccoth"]


@pytest.mark.parametrize("fn", TRIG)
def test_s3_4_1_trigonometric(fn):
    """§3.4.1 (p. 21): the 24 trigonometric and hyperbolic functions and their inverses."""
    arg = {"arccosh": "x", "arccoth": "x", "arcsec": "x", "arccsc": "x",
           "arcsin": "x/4", "arccos": "x/4", "arctanh": "x/4", "arcsech": "x/4"}.get(fn, "x")
    sym = {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "arcsec": "asec", "arccsc": "acsc",
           "arccot": "acot", "arcsinh": "asinh", "arccosh": "acosh", "arctanh": "atanh",
           "arcsech": "asech", "arccsch": "acsch", "arccoth": "acoth"}.get(fn, fn)
    ast, back = _ia_math(f"{sym}({arg})")
    assert f"<{fn}/>" in _mathml(ast)
    import mpmath

    expected = float(getattr(mpmath, {"arcsin": "asin", "arccos": "acos", "arctan": "atan"}.get(fn, sym))(
        eval(arg.replace("x", "2.0"))))
    assert _value(back, back.initial_assignments[0].formula) == pytest.approx(expected)


@pytest.mark.parametrize("formula, element", [
    ("pi", "pi"), ("exponentiale", "exponentiale"), ("oo", "infinity"), ("notanumber", "notanumber"),
])
def test_s3_4_1_constants(formula, element):
    """§3.4.1 (p. 21): constants pi exponentiale infinity notanumber (true/false: next test)."""
    ast, back = _ia_math(formula)
    assert f"<{element}/>" in _mathml(ast)


def test_s3_4_1_boolean_constants():
    """§3.4.1 (p. 21): true and false."""
    _, back, xml = write_read(_model(constraints=[Constraint(formula="true"), Constraint(formula="Eq(k > 1, false)")]))
    assert "<true/>" in xml and "<false/>" in xml


def test_s3_4_1_semantics_and_annotation_are_read_and_ignored():
    """§3.4.1 (p. 21): semantics/annotation/annotation-xml may wrap math; the reader takes the
    content and ignores the rest."""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" '
        'level="3" version="2"><model id="m"><listOfParameters><parameter id="q" constant="true"/>'
        '</listOfParameters><listOfInitialAssignments><initialAssignment symbol="q">'
        f'<math xmlns="{MATHML_NS}"><semantics><cn>4</cn><annotation encoding="text">four</annotation>'
        '</semantics></math></initialAssignment></listOfInitialAssignments></model></sbml>'
    )
    ir = from_sbml(xml)
    assert _value(ir, ir.initial_assignments[0].formula) == 4.0


@pytest.mark.parametrize("op, expected", [("plus", 0.0), ("times", 1.0), ("and", True), ("or", False),
                                          ("xor", False)])
def test_s3_4_1_nary_with_zero_arguments(op, expected):
    """§3.4.1 (p. 21), MathML 2.0 C.2.3: plus/times/and/or/xor with no arguments are their
    identity elements; the reader keeps that meaning."""
    target = "constraint" if isinstance(expected, bool) else "ia"
    body = f'<math xmlns="{MATHML_NS}"><apply><{op}/></apply></math>'
    lists = ('<listOfConstraints><constraint>' + body + '</constraint></listOfConstraints>' if target == "constraint"
             else '<listOfInitialAssignments><initialAssignment symbol="q">' + body
             + '</initialAssignment></listOfInitialAssignments>')
    xml = ('<?xml version="1.0" encoding="UTF-8"?><sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" '
           'level="3" version="2"><model id="m"><listOfParameters><parameter id="q" constant="true"/>'
           f'</listOfParameters>{lists}</model></sbml>')
    ir = from_sbml(xml)
    if target == "ia":
        assert _value(ir, ir.initial_assignments[0].formula) == expected
    else:
        import sympy as sp

        from ode2sbml.converters.mathml_utils import parse_formula

        assert (parse_formula(ir.constraints[0].formula) == sp.true) is expected
    _, _, _ = write_read(ir)


@pytest.mark.parametrize("fn", ["max", "min"])
def test_s3_4_1_max_min_without_arguments_rejected(fn):
    """§3.4.1 (p. 21): max/min with zero arguments are undefined; the IR refuses to write them."""
    with pytest.raises(ValueError):
        model_to_sbml_string(_model(parameters=[Parameter(id="q", constant=True)],
                                    initial_assignments=[InitialAssignment(symbol="q", formula=f"{fn}()")]))


@pytest.mark.parametrize("formula, cn_type", [("2", "integer"), ("2.5", "real"), ("1.5e300", "e-notation"),
                                              ("Rational(1, 3)", "rational")])
def test_s3_4_2_cn_types(formula, cn_type):
    """§3.4.2 (p. 21): cn of type integer, real, e-notation and rational round-trip by value."""
    ast, back = _ia_math(formula)
    got = _value(back, back.initial_assignments[0].formula)
    assert got == pytest.approx(float(eval(formula, {"Rational": lambda a, b: a / b})))
    if cn_type in ("integer", "rational"):
        assert f'type="{cn_type}"' in _mathml(ast)


def test_s3_4_2_cn_sbml_units():
    """§3.4.2 (p. 22): sbml:units on cn is written and read back (D3; rules 10220, 10221)."""
    sm, back, xml = write_read(_model(parameters=[Parameter(id="q", constant=True, units="mole")],
                                      initial_assignments=[InitialAssignment(symbol="q", formula="units(2, mole)")]))
    assert 'sbml:units="mole"' in xml
    assert "units(2, mole)" in back.initial_assignments[0].formula.replace(".0", "")


def test_s3_4_3_ci_semantics_for_each_component_type():
    """§3.4.3 (p. 23): ci may name a species, compartment, parameter, reaction (its rate),
    species reference (its stoichiometry) or, inside a kinetic law, a local parameter."""
    r = Reaction(id="r", reactants=[SpeciesReference(id="sr", species="S", stoichiometry=2, constant=True)],
                 kinetic_law=KineticLaw(formula="kl*S", local_parameters=[LocalParameter(id="kl", value=1)]))
    m = _model(reactions=[r], parameters=[Parameter(id="k", value=0.5), Parameter(id="p", constant=False, value=0)],
               assignment_rules=[AssignmentRule(variable="p", formula="S + c + k + r + sr")])
    sm, back, _ = write_read(m)
    assert back.assignment_rules[0].formula.replace(" ", "") in {"S+c+k+r+sr", "S+c+k+r+sr".replace("+", " + ")} \
        or set(re.findall(r"[A-Za-z_]\w*", back.assignment_rules[0].formula)) == {"S", "c", "k", "r", "sr"}


def test_s3_4_4_booleans_and_numbers_may_swap():
    """§3.4.4 (p. 24): L3V2 lets a number stand in a boolean context (0 is false, anything else
    true) and a boolean in a numeric context (true is 1, false 0). Both are written as given and
    are valid; simulation is checked by the test suite's BoolNumericSwap cases."""
    _, back, _ = write_read(_model(
        parameters=[Parameter(id="k", value=0.5), Parameter(id="q", constant=True, units="dimensionless")],
        events=[Event(trigger=Trigger(formula="k - 0.5"), assignments=[EventAssignment(variable="S", formula="0")])],
        initial_assignments=[InitialAssignment(symbol="q", formula="k > 1")]))
    assert back.events[0].trigger.formula.replace(" ", "") == "k-0.5"
    assert _value(back, back.initial_assignments[0].formula) == 0.0


def test_s3_4_5_whitespace_in_mathml_is_ignored():
    """§3.4.5 (p. 24): whitespace around token content is not significant."""
    xml = ('<?xml version="1.0" encoding="UTF-8"?><sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" '
           'level="3" version="2"><model id="m"><listOfParameters><parameter id="k" value="2" constant="true"/>'
           '<parameter id="q" constant="true"/></listOfParameters><listOfInitialAssignments>'
           f'<initialAssignment symbol="q"><math xmlns="{MATHML_NS}"><apply><times/><ci>\n  k  \n</ci>'
           '<cn>   3   </cn></apply></math></initialAssignment></listOfInitialAssignments></model></sbml>')
    ir = from_sbml(xml)
    assert ir.initial_assignments[0].formula.replace(" ", "") in ("k*3.0", "3.0*k")


@pytest.mark.parametrize("name", ["t", "time"])
def test_s3_4_6_csymbol_time(name):
    """§3.4.6 (p. 25): `t`/`time` (configurable) become the time csymbol (D2, rule 10215)."""
    _, back, xml = write_read(_model(rate_rules=[RateRule(variable="S", formula=f"2*{name}")]))
    assert '<csymbol encoding="text" definitionURL="http://www.sbml.org/sbml/symbols/time">' in xml
    assert "<ci> t </ci>" not in xml and "<ci>t</ci>" not in xml
    m = _model(time_symbols=["tau"], rate_rules=[RateRule(variable="S", formula="tau")])
    assert "symbols/time" in model_to_sbml_string(m)


def test_s3_4_6_time_symbol_clashing_with_a_component_is_refused():
    """§3.4.6 (p. 25): a component called like the time symbol would be ambiguous."""
    with pytest.raises(ValueError):
        _model(parameters=[Parameter(id="t", value=1.0)], rate_rules=[RateRule(variable="S", formula="t")])


def test_s3_4_6_csymbol_avogadro():
    """§3.4.6 (p. 25): `avogadro` becomes the avogadro csymbol."""
    _, back, xml = write_read(_model(parameters=[Parameter(id="q", constant=True, units="dimensionless")],
                                     initial_assignments=[InitialAssignment(symbol="q", formula="2*avogadro")]))
    assert "http://www.sbml.org/sbml/symbols/avogadro" in xml
    assert "avogadro" in back.initial_assignments[0].formula


def test_s3_4_6_csymbol_delay():
    """§3.4.6 (p. 26): delay(x, d) becomes the delay csymbol."""
    _, back, xml = write_read(_model(rate_rules=[RateRule(variable="S", formula="-k*delay(S, 1)")]))
    assert "http://www.sbml.org/sbml/symbols/delay" in xml
    assert "delay(S, 1" in back.rate_rules[0].formula


def test_s3_4_6_csymbol_rate_of():
    """§3.4.6 (p. 26): rateOf(x) (new in L3V2) becomes the rateOf csymbol (rules 10223-10225)."""
    _, back, xml = write_read(_model(
        parameters=[Parameter(id="k", value=0.5), Parameter(id="p", constant=False, value=0)],
        rate_rules=[RateRule(variable="S", formula="-k*S")],
        assignment_rules=[AssignmentRule(variable="p", formula="rateOf(S)")]))
    assert "http://www.sbml.org/sbml/symbols/rateOf" in xml
    assert "rateOf(S)" in back.assignment_rules[0].formula


def test_s3_4_7_time_units():
    """§3.4.7 (p. 27): time is measured in the model's timeUnits."""
    sm, back, _ = write_read(_model(time_units="hour" if False else "second"))
    assert sm.getTimeUnits() == "second" and back.time_units == "second"
    ud = UnitDefinition(id="hour", units=[Unit(kind="second", multiplier=3600)])
    sm, back, _ = write_read(_model(unit_definitions=[ud], time_units="hour"))
    assert sm.getTimeUnits() == "hour" and back.time_units == "hour"


def test_s3_4_8_initial_values_attributes_then_assignments():
    """§3.4.8 (p. 28): at t=0 attribute values are overridden by initial assignments; both
    are written as given (an expression goes to an InitialAssignment, a number to the attribute)."""
    m = _model(parameters=[Parameter(id="k", value=0.5), Parameter(id="q", value=99.0)],
               initial_assignments=[InitialAssignment(symbol="q", formula="2*k")])
    sm, back, _ = write_read(m)
    assert sm.getParameter("q").getValue() == 99.0
    assert sm.getInitialAssignment("q") is not None
    assert back.initial_assignments[0].symbol == "q"


def test_s3_4_9_underdetermined_models_are_allowed():
    """§3.4.9 (p. 29): an underdetermined model (an algebraic rule with two unknowns) is valid;
    only overdetermination is an error (rule 10601)."""
    m = _model(parameters=[Parameter(id="a", value=1, constant=False), Parameter(id="b", value=1, constant=False)],
               algebraic_rules=[AlgebraicRule(formula="a + b - 2")])
    sm, _, _ = write_read(m)
    assert 10601 not in rule_ids(sm.getSBMLDocument())


@pytest.mark.parametrize("kind", ["rule", "event", "reaction"])
def test_s3_4_10_constant_cannot_change(kind):
    """§3.4.10 (p. 30): a quantity declared constant cannot be the target of a rule
    (20903/20904), an event assignment (21212) or a reaction (20611 for species, Table 4).
    Without an explicit `constant`, a target is written constant=false (§8.1.3 p. 147)."""
    implicit = _model(parameters=[Parameter(id="k", value=0.5)], rate_rules=[RateRule(variable="k", formula="1")])
    sm, _, _ = write_read(implicit)
    assert not sm.getParameter("k").getConstant()
    const_k = [Parameter(id="k", value=0.5, constant=True)]
    extra = {
        "rule": dict(parameters=const_k, rate_rules=[RateRule(variable="k", formula="1")]),
        "event": dict(parameters=const_k, events=[Event(trigger=Trigger(formula="t > 1"),
                                    assignments=[EventAssignment(variable="k", formula="1")])]),
        "reaction": dict(species=[Species(id="S", compartment="c", initial_amount=1.0, constant=True)],
                         reactions=[Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                                             kinetic_law=KineticLaw(formula="1"))]),
    }[kind]
    with pytest.raises(ValueError, match="20903|20904|21212|20611"):
        model_to_sbml_string(_model(**extra))


def test_s3_4_11_boolean_contexts():
    """§3.4.11 (p. 30): trigger, constraint and piece conditions are boolean contexts and are
    written as boolean expressions; numeric expressions there are allowed (§3.4.4)."""
    _, back, _ = write_read(_model(
        constraints=[Constraint(formula="S >= 0")],
        events=[Event(trigger=Trigger(formula="S < 0.5"), assignments=[EventAssignment(variable="S", formula="1")])],
        rate_rules=[RateRule(variable="S", formula="piecewise(-k, S > 0, 0)")]))
    # a number where a boolean is expected is allowed in L3V2 (§3.4.4)
    write_read(_model(constraints=[Constraint(formula="S + 1")],
                      rate_rules=[RateRule(variable="S", formula="piecewise(1, S, 0)")]))


def test_s3_4_12_units_consistent_with_no_new_warnings():
    """§3.4.12 (p. 31): units of a declared model are consistent: no 105xx unit warnings, and
    literals with sbml:units remove the 99505 'undeclared units' warning."""
    ud = UnitDefinition(id="per_s", units=[Unit(kind="second", exponent=-1)])
    m = _model(unit_definitions=[ud], parameters=[Parameter(id="k", value=0.5, units="per_s")],
               rate_rules=[RateRule(variable="S", formula="-k*S")])
    sm, _, _ = write_read(m)
    ids = rule_ids(sm.getSBMLDocument())
    assert not [i for i in ids if 10500 <= i < 10600] and 99505 not in ids


def test_s3_4_13_no_implicit_unit_conversion():
    """§3.4.13 (p. 33): values are written as given; units are never converted."""
    ud = UnitDefinition(id="mM", units=[Unit(kind="mole", scale=-3), Unit(kind="litre", exponent=-1)])
    m = _model(unit_definitions=[ud], parameters=[Parameter(id="k", value=7.0, units="mM")])
    sm, back, _ = write_read(m)
    assert sm.getParameter("k").getValue() == 7.0 and back.parameters[0].value == 7.0
