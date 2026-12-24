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

from ode2sbml import from_dict, from_sbml
from ode2sbml.converters.sbml_writer import model_to_sbml_string
from ode2sbml.model import (
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Constraint,
    Creator,
    CVTerm,
    Delay,
    Event,
    EventAssignment,
    FunctionDefinition,
    InitialAssignment,
    KineticLaw,
    LocalParameter,
    ModelHistory,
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
def test_s3_4_1_reader_refuses_max_min_without_arguments(fn):
    """§3.4.1 (p. 21): max/min with zero arguments are undefined; the reader refuses them
    instead of reading SymPy's -oo/oo."""
    from ode2sbml import SBMLReadError

    with pytest.raises(SBMLReadError, match=fn):
        _read_ia(f"<apply><{fn}/></apply>")


@pytest.mark.parametrize("fn", ["max", "min"])
def test_s3_4_1_max_min_without_arguments_rejected(fn):
    """§3.4.1 (p. 21): max/min with zero arguments are undefined; the IR refuses to write them."""
    with pytest.raises(ValueError):
        model_to_sbml_string(_model(parameters=[Parameter(id="q", constant=True)],
                                    initial_assignments=[InitialAssignment(symbol="q", formula=f"{fn}()")]))


@pytest.mark.parametrize("formula, cn_type", [("2", "integer"), ("2.5", "real"), ("1.5e300", "e-notation"),
                                              ("Rational(1, 3)", "rational")])
def test_s3_4_2_cn_types(formula, cn_type):
    """§3.4.2 (p. 21): cn of type integer, real, e-notation and rational round-trip by value;
    a rational uses the §3.4.1 (p. 20) sep token."""
    ast, back = _ia_math(formula)
    got = _value(back, back.initial_assignments[0].formula)
    assert got == pytest.approx(float(eval(formula, {"Rational": lambda a, b: a / b})))
    if cn_type in ("integer", "rational"):
        assert f'type="{cn_type}"' in _mathml(ast)
    if cn_type == "rational":  # §3.4.1 (p. 20): the sep token separates numerator and denominator
        assert "<sep/>" in _mathml(ast)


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


# ---------------------------------------------------------------------------
# §4.1 SBML container (pp. 34-35)
# ---------------------------------------------------------------------------

L3V2_NS = 'xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2"'


def test_s4_1_level_version_namespace():
    """§4.1 (p. 34): the sbml element has the L3V2 core namespace, level=3, version=2."""
    _, _, xml = write_read(_model())
    assert 'xmlns="http://www.sbml.org/sbml/level3/version2/core"' in xml
    assert 'level="3"' in xml and 'version="2"' in xml


def test_s4_1_2_one_optional_model():
    """§4.1.2 (p. 34): exactly zero or one model; the writer always writes one, the reader
    refuses a document without one (there is nothing to convert)."""
    _, _, xml = write_read(_model())
    assert xml.count("<model ") == 1
    from ode2sbml import SBMLReadError

    with pytest.raises(SBMLReadError):
        from_sbml(f'<?xml version="1.0" encoding="UTF-8"?><sbml {L3V2_NS}/>')


def test_s4_1_3_package_documents_refused():
    """§4.1.3 (p. 35): ode2sbml is core only; a document declaring a package is refused with a
    message naming the package."""
    from ode2sbml import SBMLReadError

    xml = (f'<?xml version="1.0" encoding="UTF-8"?><sbml {L3V2_NS} '
           'xmlns:fbc="http://www.sbml.org/sbml/level3/version1/fbc/version2" fbc:required="false">'
           '<model id="m"/></sbml>')
    with pytest.raises(SBMLReadError, match="fbc"):
        from_sbml(xml)
    _, _, out = write_read(_model())
    assert "required=" not in out


def test_s4_1_container_sbase_content_is_reported():
    """§4.1 / §3.2 (p. 34): SBase content on the sbml element itself has no IR home; the
    reader drops it and says so in the report (DEC-005)."""
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><sbml {L3V2_NS} metaid="doc" sboTerm="SBO:0000004">'
           '<notes><body xmlns="http://www.w3.org/1999/xhtml"><p>doc notes</p></body></notes>'
           '<model id="m"/></sbml>')
    with pytest.warns(UserWarning):
        ir, report = from_sbml(xml, return_report=True)
    assert any("sbml" in m.lower() for m in report.messages)


def test_s4_1_lower_levels_are_upconverted_with_report():
    """§4.1 (p. 34): L2 input is converted to L3V2 by libsbml; the report says so."""
    xml = ('<?xml version="1.0" encoding="UTF-8"?><sbml xmlns="http://www.sbml.org/sbml/level2/version4" '
           'level="2" version="4"><model id="m"><listOfCompartments><compartment id="c" size="1"/>'
           '</listOfCompartments><listOfSpecies><species id="S" compartment="c" initialAmount="2"/>'
           '</listOfSpecies></model></sbml>')
    ir, report = from_sbml(xml, return_report=True)
    assert report.converted and (report.source_level, report.source_version) == (2, 4)
    assert ir.species[0].initial_amount == 2.0
    write_read(ir)


# ---------------------------------------------------------------------------
# §4.2 Model (pp. 36-40)
# ---------------------------------------------------------------------------


def test_s4_2_model_id_optional():
    """§4.2 (p. 36): Model.id is an optional SId."""
    sm, back, _ = write_read(_model(id=None))
    assert not sm.isSetId() and back.id is None
    sm, back, _ = write_read(_model(id="my_model"))
    assert sm.getId() == "my_model"
    with pytest.raises(ValueError):
        _model(id="1model")


def test_s4_2_model_name():
    """§4.2 (p. 36): Model.name is optional free text."""
    sm, back, _ = write_read(_model(name="A model"))
    assert sm.getName() == "A model" and back.name == "A model"


def test_s4_2_1_model_sbo_term():
    """§4.2.1 (p. 38): Model.sboTerm (SBO:0000004 modelling framework branch, or 231)."""
    sm, back, _ = write_read(_model(sbo_term="SBO:0000062"))
    assert sm.getSBOTermID() == "SBO:0000062" and back.sbo_term == "SBO:0000062"


@pytest.mark.parametrize("attr, value, getter", [
    ("substance_units", "item", "getSubstanceUnits"), ("time_units", "second", "getTimeUnits"),
    ("volume_units", "litre", "getVolumeUnits"), ("area_units", "metre_sq", "getAreaUnits"),
    ("length_units", "metre", "getLengthUnits"), ("extent_units", "item", "getExtentUnits"),
])
def test_s4_2_2_to_4_2_5_model_unit_attributes(attr, value, getter):
    """§4.2.2 substanceUnits, §4.2.3 timeUnits, §4.2.4 volumeUnits/areaUnits/lengthUnits and
    §4.2.5 extentUnits (pp. 38-39) are written as given, or left unset, and read back."""
    uds = [UnitDefinition(id="metre_sq", units=[Unit(kind="metre", exponent=2)])]
    sm, back, _ = write_read(_model(unit_definitions=uds, **{attr: value}))
    assert getattr(sm, getter)() == value and getattr(back, attr) == value
    sm, back, _ = write_read(_model(species=[], **{attr: None}))
    assert getattr(sm, getter)() == "" and getattr(back, attr) is None


def test_s4_2_6_model_conversion_factor():
    """§4.2.6 (p. 39): Model.conversionFactor names a constant parameter (rules 20216, 20705)."""
    m = _model(conversion_factor="cf", parameters=[Parameter(id="k", value=0.5), Parameter(id="cf", value=2.0)])
    sm, back, _ = write_read(m)
    assert sm.getConversionFactor() == "cf" and back.conversion_factor == "cf"
    with pytest.raises(ValueError, match="20216"):
        _model(conversion_factor="nope")
    with pytest.raises(ValueError, match="20705"):
        _model(conversion_factor="cf", parameters=[Parameter(id="cf", value=2.0, constant=False)],
               rate_rules=[RateRule(variable="cf", formula="0")])


def test_s4_2_7_empty_model_and_lists():
    """§4.2.7 (p. 39): every ListOf is optional; an empty model is valid and empty lists are not
    written."""
    sm, back, xml = write_read(ODEModel(id="empty"))
    assert "<listOf" not in xml
    assert back.compartments == [] and back.species == []


def test_s6_6_model_history():
    """§6.6 (p. 105): ModelHistory with creators (vCard4), created and modified dates (W3CDTF)
    needs a metaid and round-trips."""
    h = ModelHistory(creators=[Creator(family_name="Doe", given_name="Jo", email="jo@example.org",
                                       organisation="Lab")],
                     created="2026-01-02T03:04:05Z", modified=["2026-02-03T04:05:06Z"])
    sm, back, xml = write_read(_model(history=h))
    assert sm.isSetModelHistory() and sm.isSetMetaId()
    assert "vCard4" in xml or "vcard" in xml.lower()
    assert back.history.creators[0].family_name == "Doe"
    assert back.history.created == "2026-01-02T03:04:05Z"
    assert back.history.modified == ["2026-02-03T04:05:06Z"]


# ---------------------------------------------------------------------------
# §4.3 FunctionDefinition (pp. 40-42)
# ---------------------------------------------------------------------------


def _fd_model(*fds, formula="f(2, 3)") -> ODEModel:
    return _model(function_definitions=list(fds), parameters=[Parameter(id="q", constant=True)],
                  initial_assignments=[InitialAssignment(symbol="q", formula=formula)])


def test_s4_3_1_function_definition_id():
    """§4.3.1 (p. 40): FunctionDefinition.id is a required SId in the model namespace."""
    sm, back, _ = write_read(_fd_model(FunctionDefinition(id="f", arguments=["a", "b"], formula="a + b")))
    assert sm.getFunctionDefinition("f") is not None and back.function_definitions[0].id == "f"
    with pytest.raises(ValueError):
        FunctionDefinition(id="2f", arguments=[], formula="1")


def test_s4_3_2_lambda_with_bvars_and_body():
    """§4.3.2 (p. 40): math is one lambda with 0..n bvars and a body; the call evaluates the
    body with the arguments bound."""
    sm, back, _ = write_read(_fd_model(FunctionDefinition(id="f", arguments=["a", "b"], formula="a*b - 1"),
                                       FunctionDefinition(id="g", arguments=[], formula="4")))
    fd = sm.getFunctionDefinition("f")
    assert fd.getNumArguments() == 2 and fd.getArgument(0).getName() == "a"
    assert sm.getFunctionDefinition("g").getNumArguments() == 0
    assert back.function_definitions[1].formula == "4"


@pytest.mark.parametrize("body", ["a*k", "a*t", "avogadro*a", "delay(a, 1)", "rateOf(a)"])
def test_s4_3_2_body_only_its_arguments(body):
    """§4.3.2 (p. 40): the body may use only its bvars and other function definitions: no model
    ids and no csymbols time, avogadro, delay, rateOf (rules 20304, 20305)."""
    with pytest.raises(ValueError):
        _fd_model(FunctionDefinition(id="f", arguments=["a"], formula=body), formula="f(1)")


def test_s4_3_2_body_may_call_other_functions():
    """§4.3.2 (p. 40): a body may call earlier function definitions."""
    sm, back, _ = write_read(_fd_model(FunctionDefinition(id="g", arguments=["x"], formula="2*x"),
                                       FunctionDefinition(id="f", arguments=["a", "b"], formula="g(a) + b")))
    assert back.function_definitions[1].formula.replace(" ", "") in ("g(a)+b", "b+g(a)")


@pytest.mark.parametrize("fds", [
    [FunctionDefinition(id="f", arguments=["a"], formula="f(a)")],
    [FunctionDefinition(id="f", arguments=["a"], formula="g(a)"),
     FunctionDefinition(id="g", arguments=["a"], formula="f(a)")],
])
def test_s4_3_2_no_recursion(fds):
    """§4.3.2 (p. 41): no direct or indirect recursion (rule 20303)."""
    with pytest.raises(ValueError, match="20303"):
        _fd_model(*fds, formula="f(1)")


def test_s4_3_3_function_definition_sbo_term():
    """§4.3.3 (p. 41): FunctionDefinition.sboTerm (SBO:0000064 branch)."""
    sm, back, _ = write_read(_fd_model(FunctionDefinition(id="f", arguments=["a", "b"], formula="a",
                                                          sbo_term="SBO:0000064")))
    assert sm.getFunctionDefinition("f").getSBOTermID() == "SBO:0000064"
    assert back.function_definitions[0].sbo_term == "SBO:0000064"


def test_s4_3_4_call_arity_must_match():
    """§4.3.4 (p. 41): a call passes as many arguments as the lambda has bvars (rule 10214)."""
    with pytest.raises(ValueError):
        _fd_model(FunctionDefinition(id="f", arguments=["a", "b"], formula="a + b"), formula="f(1)")


# ---------------------------------------------------------------------------
# §4.4 UnitDefinition and Unit (pp. 42-46)
# ---------------------------------------------------------------------------


def test_s4_4_1_unit_definition_id():
    """§4.4.1 (p. 42): UnitDefinition.id is a required UnitSId, not a base unit (20401)."""
    ud = UnitDefinition(id="mmol_per_l", name="mM", units=[Unit(kind="mole", scale=-3),
                                                         Unit(kind="litre", exponent=-1)])
    sm, back, _ = write_read(_model(unit_definitions=[ud], parameters=[Parameter(id="k", value=1, units="mmol_per_l")]))
    assert sm.getUnitDefinition("mmol_per_l").getName() == "mM"
    assert back.unit_definitions[0].id == "mmol_per_l"


def test_s4_4_1_empty_unit_definition():
    """§4.4.1 (p. 43): a UnitDefinition with no units is allowed in L3V2 (an undefined unit)."""
    sm, back, _ = write_read(_model(unit_definitions=[UnitDefinition(id="arbitrary")],
                                    parameters=[Parameter(id="k", value=1, units="arbitrary")]))
    assert sm.getUnitDefinition("arbitrary").getNumUnits() == 0
    assert back.unit_definitions[0].units == []


@pytest.mark.parametrize("kind", ["ampere", "avogadro", "becquerel", "candela", "coulomb", "dimensionless",
                                  "farad", "gram", "gray", "henry", "hertz", "item", "joule", "katal",
                                  "kelvin", "kilogram", "litre", "lumen", "lux", "metre", "mole", "newton",
                                  "ohm", "pascal", "radian", "second", "siemens", "sievert", "steradian",
                                  "tesla", "volt", "watt", "weber"])
def test_s4_4_2_unit_kind_table_2(kind):
    """§4.4.2 Table 2 (p. 44): every base unit kind, including avogadro, dimensionless and item."""
    ud = UnitDefinition(id="u", units=[Unit(kind=kind)])
    sm, back, _ = write_read(_model(unit_definitions=[ud], parameters=[Parameter(id="k", value=1, units="u")]))
    assert libsbml.UnitKind_toString(sm.getUnitDefinition("u").getUnit(0).getKind()) == kind
    assert back.unit_definitions[0].units[0].kind == kind


def test_s4_4_2_unit_kind_must_be_a_base_unit():
    """§4.4.2 (p. 43): Unit.kind must be a Table 2 base unit (rule 20421)."""
    with pytest.raises(ValueError):
        Unit(kind="furlong")


def test_s4_4_2_exponent_scale_multiplier():
    """§4.4.2 (p. 44): exponent (double), scale (int) and multiplier (double) are all required
    in L3 and are written explicitly."""
    ud = UnitDefinition(id="u", units=[Unit(kind="metre", exponent=1.5, scale=-2, multiplier=2.54)])
    sm, back, xml = write_read(_model(unit_definitions=[ud], parameters=[Parameter(id="k", value=1, units="u")]))
    u = sm.getUnitDefinition("u").getUnit(0)
    assert (u.getExponentAsDouble(), u.getScale(), u.getMultiplier()) == (1.5, -2, 2.54)
    assert back.unit_definitions[0].units[0] == ud.units[0]
    plain = UnitDefinition(id="v", units=[Unit(kind="second")])
    _, _, xml = write_read(_model(unit_definitions=[plain], parameters=[Parameter(id="k", value=1, units="v")]))
    assert 'exponent="1"' in xml and 'scale="0"' in xml and 'multiplier="1"' in xml


def test_s4_4_3_unit_semantics_checked_by_unit_consistency():
    """§4.4.3 (p. 44): a unit is (multiplier · 10^scale · kind)^exponent. A rate in mmol/s
    for a species in mmol is unit-consistent (no 105xx); a rate in metre/s is not. (libsbml
    compares kinds and exponents, not scales, so a wrong scale alone is not reported.)"""
    uds = [UnitDefinition(id="mmol", units=[Unit(kind="mole", scale=-3)]),
           UnitDefinition(id="mmol_per_s", units=[Unit(kind="mole", scale=-3), Unit(kind="second", exponent=-1)]),
           UnitDefinition(id="mol_per_s", units=[Unit(kind="mole"), Unit(kind="second", exponent=-1)])]
    good = _model(unit_definitions=uds, substance_units="mmol", extent_units="mmol",
                  species=[Species(id="S", compartment="c", initial_amount=1.0, units="mmol")],
                  parameters=[Parameter(id="v", value=1.0, units="mmol_per_s")],
                  rate_rules=[RateRule(variable="S", formula="-v")])
    sm, _, _ = write_read(good)
    assert not [i for i in rule_ids(sm.getSBMLDocument()) if 10500 <= i < 10600]
    uds_bad = uds + [UnitDefinition(id="m_per_s", units=[Unit(kind="metre"), Unit(kind="second", exponent=-1)])]
    bad = _model(unit_definitions=uds_bad, substance_units="mmol", extent_units="mmol",
                 species=[Species(id="S", compartment="c", initial_amount=1.0, units="mmol")],
                 parameters=[Parameter(id="v", value=1.0, units="m_per_s")],
                 rate_rules=[RateRule(variable="S", formula="-v")])
    doc = libsbml.readSBMLFromString(model_to_sbml_string(bad))
    assert [i for i in rule_ids(doc) if 10500 <= i < 10600]


def test_s4_4_4_only_used_units_are_written():
    """§4.4.4 (p. 45): the writer declares the unit definitions the model uses (user-defined or
    legacy 0.1 names), not a fixed table."""
    _, _, xml = write_read(_model())
    assert "<listOfUnitDefinitions>" not in xml
    m = _model(parameters=[Parameter(id="k", value=1, units="per_second")])
    sm, _, xml = write_read(m)
    assert sm.getNumUnitDefinitions() == 1 and sm.getUnitDefinition("per_second") is not None


def test_s4_4_legacy_unit_names_still_resolve():
    """§4.4 (p. 42), 0.1 compatibility: substance, volume, time, concentration, rate,
    per_second and per_mole_per_second keep resolving, and are declared only when used."""
    from ode2sbml.model import LEGACY_UNITS

    for name in LEGACY_UNITS:
        sm, _, _ = write_read(_model(parameters=[Parameter(id="k", value=1, units=name)]))
        assert sm.getUnitDefinition(name) is not None and sm.getNumUnitDefinitions() == 1


# ---------------------------------------------------------------------------
# §4.5 Compartment (pp. 46-49)
# ---------------------------------------------------------------------------


def test_s4_5_1_compartment_id():
    """§4.5.1 (p. 46): Compartment.id is a required SId."""
    sm, back, _ = write_read(_model(compartments=[Compartment(id="cyto", size=2.0)], species=[]))
    assert sm.getCompartment("cyto").getSize() == 2.0 and back.compartments[0].id == "cyto"
    with pytest.raises(ValueError):
        Compartment(id="a b")


@pytest.mark.parametrize("dims", [0.0, 1.0, 2.0, 3.0, 2.5, None])
def test_s4_5_2_spatial_dimensions(dims):
    """§4.5.2 (p. 47): spatialDimensions is any double (0, 1, 2, 3, non-integer) or unset."""
    c = Compartment(id="c", spatial_dimensions=dims, size=1.0 if dims != 0 else None, units=None)
    sm, back, _ = write_read(_model(compartments=[c], species=[]))
    comp = sm.getCompartment("c")
    assert comp.isSetSpatialDimensions() == (dims is not None)
    if dims is not None:
        assert comp.getSpatialDimensionsAsDouble() == dims
    assert back.compartments[0].spatial_dimensions == dims


def test_s4_5_3_size_optional():
    """§4.5.3 (p. 47): size is optional with no default; unset stays unset."""
    sm, back, _ = write_read(_model(compartments=[Compartment(id="c", size=None)], species=[]))
    assert not sm.getCompartment("c").isSetSize() and back.compartments[0].size is None
    sm, back, _ = write_read(_model(compartments=[Compartment(id="c", size=0.25)], species=[]))
    assert sm.getCompartment("c").getSize() == 0.25


@pytest.mark.parametrize("dims, model_attr, unit", [(3.0, "volume_units", "litre"), (2.0, "area_units", "metre_sq"),
                                                   (1.0, "length_units", "metre")])
def test_s4_5_4_compartment_units(dims, model_attr, unit):
    """§4.5.4 (p. 48): units are written as given; when unset they default to the model's
    volume/area/length units by dimension, so an unset value is kept unset."""
    uds = [UnitDefinition(id="metre_sq", units=[Unit(kind="metre", exponent=2)])]
    c = Compartment(id="c", spatial_dimensions=dims, size=1.0, units=unit)
    sm, back, _ = write_read(_model(compartments=[c], species=[], unit_definitions=uds))
    assert sm.getCompartment("c").getUnits() == unit and back.compartments[0].units == unit
    c2 = Compartment(id="c", spatial_dimensions=dims, size=1.0, units=None)
    sm, back, _ = write_read(_model(compartments=[c2], species=[], unit_definitions=uds, **{model_attr: unit}))
    assert not sm.getCompartment("c").isSetUnits() and back.compartments[0].units is None
    derived = libsbml.UnitDefinition.printUnits(sm.getCompartment("c").getDerivedUnitDefinition())
    assert "metre" in derived or "litre" in derived


def test_s4_5_5_compartment_constant():
    """§4.5.5 (p. 48): constant is required; a non-constant compartment may change by a rule."""
    m = _model(compartments=[Compartment(id="c", size=1.0, constant=False)],
               rate_rules=[RateRule(variable="c", formula="0.1")])
    sm, back, _ = write_read(m)
    assert not sm.getCompartment("c").getConstant() and back.compartments[0].constant is False


def test_s4_5_6_compartment_sbo_term():
    """§4.5.6 (p. 49): Compartment.sboTerm (SBO:0000236 branch; SBO:0000410 implicit compartment)."""
    sm, back, _ = write_read(_model(compartments=[Compartment(id="c", size=1, sbo_term="SBO:0000410")]))
    assert sm.getCompartment("c").getSBOTermID() == "SBO:0000410"


# ---------------------------------------------------------------------------
# §4.6 Species (pp. 49-53)
# ---------------------------------------------------------------------------


def test_s4_6_1_species_id():
    """§4.6.1 (p. 49): Species.id is a required SId."""
    sm, back, _ = write_read(_model(species=[Species(id="ATP", compartment="c", initial_amount=1)]))
    assert sm.getSpecies("ATP") is not None and back.species[0].id == "ATP"
    with pytest.raises(ValueError):
        Species(id="", compartment="c")


def test_s4_6_2_species_sbo_term():
    """§4.6.2 (p. 49): Species.sboTerm (SBO:0000236 branch)."""
    sm, back, _ = write_read(_model(species=[Species(id="S", compartment="c", initial_amount=1,
                                                     sbo_term="SBO:0000247")]))
    assert sm.getSpecies("S").getSBOTermID() == "SBO:0000247" and back.species[0].sbo_term == "SBO:0000247"


def test_s4_6_3_species_compartment():
    """§4.6.3 (p. 50): Species.compartment is a required reference to a compartment (20601)."""
    m = _model(compartments=[Compartment(id="a", size=1), Compartment(id="b", size=2)],
               species=[Species(id="S", compartment="b", initial_amount=1)])
    sm, back, _ = write_read(m)
    assert sm.getSpecies("S").getCompartment() == "b" and back.species[0].compartment == "b"
    with pytest.raises(ValueError, match="20601"):
        _model(species=[Species(id="S", compartment="zz", initial_amount=1)])


def test_s4_6_4_initial_amount_or_concentration():
    """§4.6.4 (p. 50): initialAmount and initialConcentration are exclusive (rule 20609); either
    may be unset (then an initial assignment or rule gives the value)."""
    m = _model(species=[Species(id="A", compartment="c", initial_amount=2.0),
                        Species(id="B", compartment="c", initial_concentration=0.5, has_only_substance_units=False),
                        Species(id="C", compartment="c")],
               initial_assignments=[InitialAssignment(symbol="C", formula="3")])
    sm, back, _ = write_read(m)
    a, b, c = (sm.getSpecies(x) for x in "ABC")
    assert a.getInitialAmount() == 2.0 and not a.isSetInitialConcentration()
    assert b.getInitialConcentration() == 0.5 and not b.isSetInitialAmount()
    assert not c.isSetInitialAmount() and not c.isSetInitialConcentration()
    assert (back.species[1].initial_concentration, back.species[1].initial_amount) == (0.5, None)
    with pytest.raises(ValueError, match="20609"):
        Species(id="S", compartment="c", initial_amount=1, initial_concentration=1)


def test_s4_6_4_substance_units():
    """§4.6.4 (p. 50): substanceUnits is written as given (default: model substanceUnits when
    unset); `mole` is no longer remapped."""
    m = _model(species=[Species(id="A", compartment="c", initial_amount=1, units="item"),
                        Species(id="B", compartment="c", initial_amount=1, units="mole"),
                        Species(id="C", compartment="c", initial_amount=1, units=None)])
    sm, back, _ = write_read(m)
    assert [sm.getSpecies(x).getSubstanceUnits() for x in "ABC"] == ["item", "mole", ""]
    assert [s.units for s in back.species] == ["item", "mole", None]


def test_s4_6_5_has_only_substance_units():
    """§4.6.5 (p. 51): hasOnlySubstanceUnits decides whether the species id means an amount
    (true) or a concentration (false); both are written and read back."""
    m = _model(species=[Species(id="A", compartment="c", initial_amount=1, has_only_substance_units=True),
                        Species(id="B", compartment="c", initial_amount=1, has_only_substance_units=False)])
    sm, back, _ = write_read(m)
    assert sm.getSpecies("A").getHasOnlySubstanceUnits() and not sm.getSpecies("B").getHasOnlySubstanceUnits()
    assert [s.has_only_substance_units for s in back.species] == [True, False]


def test_s4_6_5_concentration_species_from_dict():
    """§4.6.5 (p. 51): the dict parser declares a species in concentration form."""
    ir = from_dict({"species": {"S": {"initial_concentration": 2.0, "has_only_substance_units": False}},
                    "odes": {"S": "-k*S"}, "parameters": {"k": 0.1}})
    sm, back, _ = write_read(ir)
    s = sm.getSpecies("S")
    assert s.getInitialConcentration() == 2.0 and not s.getHasOnlySubstanceUnits()


@pytest.mark.parametrize("bc, const", [(False, False), (True, False), (False, True), (True, True)])
def test_s4_6_6_boundary_condition_and_constant(bc, const):
    """§4.6.6 (p. 51): boundaryCondition and constant are required booleans; all four
    combinations are written and read back."""
    s = Species(id="S", compartment="c", initial_amount=1, boundary_condition=bc, constant=const)
    sm, back, _ = write_read(_model(species=[s]))
    assert (sm.getSpecies("S").getBoundaryCondition(), sm.getSpecies("S").getConstant()) == (bc, const)
    assert (back.species[0].boundary_condition, back.species[0].constant) == (bc, const)


def _rx(species="S"):
    return Reaction(id="r", reactants=[SpeciesReference(species=species, stoichiometry=1)],
                    kinetic_law=KineticLaw(formula="k*S"))


@pytest.mark.parametrize("bc, const, rule, reaction, error", [
    (False, False, True, True, "10304|20610|rule"),   # rule and reaction on a non-boundary species
    (False, True, False, True, "20611"),             # constant, non-boundary: no reactions
    (True, True, True, False, "20904|20903|constant"),  # constant: no rules
])
def test_s4_6_6_table_4(bc, const, rule, reaction, error):
    """§4.6.6 Table 4 (p. 52): a non-boundary species cannot be changed by both a rule and a
    reaction (20610); a constant non-boundary species cannot be a reactant (20611); a constant
    species cannot be a rule target."""
    kw = dict(species=[Species(id="S", compartment="c", initial_amount=1, boundary_condition=bc, constant=const)])
    if rule:
        kw["rate_rules"] = [RateRule(variable="S", formula="0")]
    if reaction:
        kw["reactions"] = [_rx()]
    with pytest.raises(ValueError, match=error):
        model_to_sbml_string(_model(**kw))


def test_s4_6_6_table_4_allowed_combinations():
    """§4.6.6 Table 4 (p. 52): a boundary species may have a rule *and* be a reactant; a
    constant boundary species may be a reactant."""
    a = Species(id="A", compartment="c", initial_amount=1, boundary_condition=True)
    b = Species(id="B", compartment="c", initial_amount=1, boundary_condition=True, constant=True)
    r = Reaction(id="r", reactants=[SpeciesReference(species="A", stoichiometry=1),
                                    SpeciesReference(species="B", stoichiometry=1)],
                 kinetic_law=KineticLaw(formula="k*A*B"))
    write_read(_model(species=[a, b], reactions=[r], rate_rules=[RateRule(variable="A", formula="0.1")]))


def test_s4_6_7_species_conversion_factor():
    """§4.6.7 (p. 52): Species.conversionFactor names a constant parameter (20617, 20705)."""
    m = _model(species=[Species(id="S", compartment="c", initial_amount=1, conversion_factor="cf")],
               parameters=[Parameter(id="k", value=0.5), Parameter(id="cf", value=2.0)])
    sm, back, _ = write_read(m)
    assert sm.getSpecies("S").getConversionFactor() == "cf" and back.species[0].conversion_factor == "cf"
    with pytest.raises(ValueError, match="20617|20216"):
        _model(species=[Species(id="S", compartment="c", initial_amount=1, conversion_factor="nope")])


# ---------------------------------------------------------------------------
# §4.7 Parameter (pp. 53-56)
# ---------------------------------------------------------------------------


def test_s4_7_1_parameter_id():
    """§4.7.1 (p. 54): Parameter.id is a required SId."""
    sm, back, _ = write_read(_model(parameters=[Parameter(id="Km", value=1.0)]))
    assert sm.getParameter("Km").getValue() == 1.0 and back.parameters[0].id == "Km"


def test_s4_7_2_parameter_value_optional():
    """§4.7.2 (p. 54): value is optional with no default."""
    m = _model(parameters=[Parameter(id="k", value=None, constant=True)],
               initial_assignments=[InitialAssignment(symbol="k", formula="2")])
    sm, back, _ = write_read(m)
    assert not sm.getParameter("k").isSetValue() and back.parameters[0].value is None


def test_s4_7_3_parameter_units():
    """§4.7.3 (p. 55): units are optional; written as given (or unset) and read back."""
    m = _model(parameters=[Parameter(id="a", value=1, units="second"), Parameter(id="b", value=1, units=None)])
    sm, back, _ = write_read(m)
    assert sm.getParameter("a").getUnits() == "second" and not sm.getParameter("b").isSetUnits()
    assert [p.units for p in back.parameters] == ["second", None]


def test_s4_7_4_parameter_constant():
    """§4.7.4 (p. 55): constant is required; rule targets are written constant=false (D1)."""
    ir = from_dict({"species": {"S": 1}, "parameters": {"k": 0.1}, "assignment_rules": {"v": "k*S"},
                    "odes": {"S": "-v"}})
    sm, back, _ = write_read(ir)
    assert sm.getParameter("k").getConstant() and not sm.getParameter("v").getConstant()


def test_s4_7_5_parameter_sbo_term():
    """§4.7.5 (p. 55): Parameter.sboTerm (SBO:0000545 branch)."""
    sm, back, _ = write_read(_model(parameters=[Parameter(id="k", value=1, sbo_term="SBO:0000027")]))
    assert sm.getParameter("k").getSBOTermID() == "SBO:0000027" and back.parameters[0].sbo_term == "SBO:0000027"


# ---------------------------------------------------------------------------
# §4.8 InitialAssignment (pp. 56-59)
# ---------------------------------------------------------------------------


def test_s4_8_1_initial_assignment_id():
    """§4.8.1 (p. 56): InitialAssignment.id is an optional SId."""
    m = _model(parameters=[Parameter(id="k", value=1), Parameter(id="q", constant=True)],
               initial_assignments=[InitialAssignment(id="ia_q", symbol="q", formula="k")])
    sm, back, _ = write_read(m)
    assert sm.getInitialAssignment("q").getIdAttribute() == "ia_q" and back.initial_assignments[0].id == "ia_q"


@pytest.mark.parametrize("target", ["c", "S", "k", "sr"])
def test_s4_8_2_symbol_kinds(target):
    """§4.8.2 (p. 56): symbol is a compartment, species, species reference or parameter."""
    r = Reaction(id="r", reactants=[SpeciesReference(id="sr", species="S", stoichiometry=1, constant=True)],
                 kinetic_law=KineticLaw(formula="0.1*S"))
    m = _model(reactions=[r], initial_assignments=[InitialAssignment(symbol=target, formula="2")])
    sm, back, _ = write_read(m)
    assert back.initial_assignments[0].symbol == target


def test_s4_8_2_symbol_cannot_be_a_reaction():
    """§4.8.2 (p. 56): a reaction id is not a valid symbol (rule 20801); neither is a missing id;
    two initial assignments cannot share a symbol (20802)."""
    with pytest.raises(ValueError, match="20801"):
        _model(reactions=[_rx()], initial_assignments=[InitialAssignment(symbol="r", formula="1")])
    with pytest.raises(ValueError, match="20802"):
        _model(initial_assignments=[InitialAssignment(symbol="k", formula="1"),
                                    InitialAssignment(symbol="k", formula="2")])


def test_s4_8_3_initial_assignment_math():
    """§4.8.3 (p. 57): math is optional (0..1)."""
    m = _model(parameters=[Parameter(id="k", value=1)], initial_assignments=[InitialAssignment(symbol="k")])
    sm, back, _ = write_read(m)
    assert not sm.getInitialAssignment("k").isSetMath() and back.initial_assignments[0].formula is None


def test_s4_8_4_initial_assignment_sbo_term():
    """§4.8.4 (p. 57): InitialAssignment.sboTerm (SBO:0000064 branch)."""
    m = _model(initial_assignments=[InitialAssignment(symbol="k", formula="1", sbo_term="SBO:0000064")])
    sm, back, _ = write_read(m)
    assert sm.getInitialAssignment("k").getSBOTermID() == "SBO:0000064"


def test_s4_8_5_no_initial_and_assignment_rule_on_same_symbol():
    """§4.8.5 (p. 57): a symbol cannot have both an initial assignment and an assignment rule
    (rule 20803); for a species the assigned value is an amount or a concentration per
    hasOnlySubstanceUnits."""
    with pytest.raises(ValueError, match="20803"):
        _model(parameters=[Parameter(id="k", value=1), Parameter(id="p", constant=False)],
               initial_assignments=[InitialAssignment(symbol="p", formula="1")],
               assignment_rules=[AssignmentRule(variable="p", formula="k")])
    m = _model(species=[Species(id="S", compartment="c", has_only_substance_units=False)],
               initial_assignments=[InitialAssignment(symbol="S", formula="2")])
    write_read(m)


# ---------------------------------------------------------------------------
# §4.9 Rules (pp. 59-66)
# ---------------------------------------------------------------------------


def test_s4_9_1_rule_math_optional():
    """§4.9.1 (p. 60): Rule.math is optional (0..1)."""
    m = _model(parameters=[Parameter(id="p", constant=False, value=1)],
               assignment_rules=[AssignmentRule(variable="p", formula=None)])
    sm, back, _ = write_read(m)
    assert not sm.getRule(0).isSetMath() and back.assignment_rules[0].formula is None


def test_s4_9_1_rule_sbase():
    """§4.9.1 (p. 60): rules carry id, name and sboTerm (SBO:0000064 branch)."""
    m = _model(rate_rules=[RateRule(id="rr", name="decay", variable="S", formula="-k*S", sbo_term="SBO:0000064")])
    sm, back, _ = write_read(m)
    r = sm.getRule(0)
    assert (r.getIdAttribute(), r.getName(), r.getSBOTermID()) == ("rr", "decay", "SBO:0000064")
    assert (back.rate_rules[0].id, back.rate_rules[0].name) == ("rr", "decay")


def test_s4_9_2_algebraic_rule():
    """§4.9.2 (p. 61): AlgebraicRule `0 = f(x)` determines a non-constant variable."""
    m = _model(parameters=[Parameter(id="k", value=1), Parameter(id="x", value=1, constant=False)],
               algebraic_rules=[AlgebraicRule(formula="x - 2*k")])
    sm, back, _ = write_read(m)
    assert sm.getRule(0).isAlgebraic() and back.algebraic_rules[0].formula.replace(" ", "") == "-2*k+x" or \
        back.algebraic_rules[0].formula.replace(" ", "") in ("x-2*k", "-2*k+x")
    assert 10601 not in rule_ids(sm.getSBMLDocument())


def test_s4_9_3_assignment_rule_variable():
    """§4.9.3 (p. 62): an assignment rule's variable is a non-constant compartment, species,
    species reference or parameter (20901, 20903); an undeclared one becomes a parameter (D1)."""
    r = Reaction(id="r", reactants=[SpeciesReference(id="sr", species="S", constant=False)],
                 kinetic_law=KineticLaw(formula="0.1*S"))
    m = _model(compartments=[Compartment(id="c", size=1, constant=False)], reactions=[r],
               species=[Species(id="S", compartment="c", initial_amount=1), Species(id="B", compartment="c",
                                                                                   boundary_condition=True)],
               assignment_rules=[AssignmentRule(variable=v, formula="1") for v in ("c", "B", "sr", "new")])
    sm, back, _ = write_read(m)
    assert {r.variable for r in back.assignment_rules} == {"c", "B", "sr", "new"}
    assert not sm.getParameter("new").getConstant()


def test_s4_9_4_rate_rule_variable():
    """§4.9.4 (p. 63): a rate rule's variable is a non-constant compartment, species, species
    reference or parameter (20902, 20904)."""
    r = Reaction(id="r", reactants=[SpeciesReference(id="sr", species="S", constant=False, stoichiometry=1)],
                 kinetic_law=KineticLaw(formula="0.1*S"))
    m = _model(compartments=[Compartment(id="c", size=1, constant=False)], reactions=[r],
               species=[Species(id="S", compartment="c", initial_amount=1),
                        Species(id="B", compartment="c", initial_amount=1, boundary_condition=True)],
               parameters=[Parameter(id="k", value=1, constant=False)],
               rate_rules=[RateRule(variable=v, formula="0.1") for v in ("c", "B", "sr", "k")])
    sm, back, _ = write_read(m)
    assert {r.variable for r in back.rate_rules} == {"c", "B", "sr", "k"}
    with pytest.raises(ValueError, match="20902"):
        _model(rate_rules=[RateRule(variable="r_none", formula="1")])


@pytest.mark.parametrize("rules", [
    dict(rate_rules=[RateRule(variable="S", formula="1"), RateRule(variable="S", formula="2")]),
    dict(rate_rules=[RateRule(variable="S", formula="1")], assignment_rules=[AssignmentRule(variable="S", formula="2")]),
])
def test_s4_9_5_one_rule_per_variable(rules):
    """§4.9.5 (p. 64): at most one rate or assignment rule per variable (rule 10304)."""
    with pytest.raises(ValueError, match="10304"):
        _model(**rules)


def test_s4_9_5_no_algebraic_loops():
    """§4.9.5 (p. 64): assignment rules must not form a loop (rule 20906)."""
    from ode2sbml.validators.structure import algebraic_loops

    m = _model(parameters=[Parameter(id="a", constant=False), Parameter(id="b", constant=False)],
               assignment_rules=[AssignmentRule(variable="a", formula="b + 1"),
                                 AssignmentRule(variable="b", formula="a + 1")])
    doc = libsbml.readSBMLFromString(model_to_sbml_string(m))
    _KEEP.append(doc)
    assert algebraic_loops(doc.getModel())
    assert 20906 in rule_ids(doc)


def test_s4_9_5_not_overdetermined():
    """§4.9.5 (p. 65), Appendix B (p. 175): the model must not be overdetermined (10601)."""
    from ode2sbml.validators.structure import overdetermined

    m = _model(parameters=[Parameter(id="x", value=1, constant=False)],
               assignment_rules=[AssignmentRule(variable="x", formula="2")],
               algebraic_rules=[AlgebraicRule(formula="x - 2")])
    doc = libsbml.readSBMLFromString(model_to_sbml_string(m))
    _KEEP.append(doc)
    assert overdetermined(doc.getModel())
    assert 10601 in rule_ids(doc)


# ---------------------------------------------------------------------------
# §4.10 Constraint (pp. 66-68)
# ---------------------------------------------------------------------------


def test_s4_10_1_constraint_math():
    """§4.10.1 (p. 66): Constraint.math is an optional boolean expression."""
    m = _model(constraints=[Constraint(formula="S >= 0"), Constraint()])
    sm, back, _ = write_read(m)
    assert sm.getConstraint(0).isSetMath() and not sm.getConstraint(1).isSetMath()
    assert back.constraints[0].formula.replace(" ", "") == "S>=0" and back.constraints[1].formula is None


def test_s4_10_2_constraint_message_xhtml():
    """§4.10.2 (p. 67): message is XHTML (rules 21004, 21005); plain text is wrapped."""
    m = _model(constraints=[Constraint(formula="S >= 0", message="S went negative")])
    sm, back, _ = write_read(m)
    msg = sm.getConstraint(0).getMessageString()
    assert "http://www.w3.org/1999/xhtml" in msg and "S went negative" in msg
    assert "S went negative" in back.constraints[0].message


def test_s4_10_3_constraint_semantics_documented():
    """§4.10.3 (p. 67): what a simulator does when a constraint fails is tool-defined; the
    docs say ode2sbml writes constraints and does not evaluate them."""
    text = (ROOT / "docs" / "reference" / "input-conventions.md").read_text()
    assert "§4.10.3" in text


def test_s4_10_constraint_sbase():
    """§4.10 Table 6 (p. 98): Constraint id, name and sboTerm (SBO:0000064)."""
    m = _model(constraints=[Constraint(id="pos", name="positive", formula="S >= 0", sbo_term="SBO:0000064")])
    sm, back, _ = write_read(m)
    c = sm.getConstraint(0)
    assert (c.getIdAttribute(), c.getName(), c.getSBOTermID()) == ("pos", "positive", "SBO:0000064")


# ---------------------------------------------------------------------------
# §4.11 Reaction (pp. 68-79)
# ---------------------------------------------------------------------------


def _reaction_model(**rkw) -> ODEModel:
    rkw.setdefault("id", "r")
    rkw.setdefault("reactants", [SpeciesReference(species="A", stoichiometry=1)])
    rkw.setdefault("products", [SpeciesReference(species="B", stoichiometry=2)])
    rkw.setdefault("kinetic_law", KineticLaw(formula="k*A"))
    return _model(species=[Species(id="A", compartment="c", initial_amount=1),
                           Species(id="B", compartment="c", initial_amount=0),
                           Species(id="E", compartment="c", initial_amount=1)],
                  reactions=[Reaction(**rkw)])


def test_s4_11_1_reaction_id():
    """§4.11.1 (p. 69): Reaction.id is a required SId."""
    sm, back, _ = write_read(_reaction_model(id="conv"))
    assert sm.getReaction("conv") is not None and back.reactions[0].id == "conv"
    with pytest.raises(ValueError):
        Reaction(id="9r")


@pytest.mark.parametrize("rev", [True, False])
def test_s4_11_1_reversible(rev):
    """§4.11.1 (p. 69): reversible is a required boolean."""
    sm, back, _ = write_read(_reaction_model(reversible=rev))
    assert sm.getReaction("r").getReversible() is rev and back.reactions[0].reversible is rev


def test_s4_11_1_reaction_compartment():
    """§4.11.1 (p. 69): compartment is an optional reference to a compartment (rule 21107)."""
    sm, back, _ = write_read(_reaction_model(compartment="c"))
    assert sm.getReaction("r").getCompartment() == "c" and back.reactions[0].compartment == "c"
    sm, back, _ = write_read(_reaction_model())
    assert not sm.getReaction("r").isSetCompartment()
    with pytest.raises(ValueError, match="21107"):
        _reaction_model(compartment="nowhere")


def test_s4_11_1_lists_may_be_empty():
    """§4.11.1 (p. 69): in L3V2 a reaction may have no reactants, products or modifiers."""
    sm, back, xml = write_read(_reaction_model(reactants=[], products=[], kinetic_law=KineticLaw(formula="k")))
    r = sm.getReaction("r")
    assert (r.getNumReactants(), r.getNumProducts(), r.getNumModifiers()) == (0, 0, 0)
    assert back.reactions[0].reactants == []


def test_s4_11_1_reaction_sbo_term():
    """§4.11.1 (p. 69): Reaction.sboTerm (SBO:0000231 branch)."""
    sm, back, _ = write_read(_reaction_model(sbo_term="SBO:0000176"))
    assert sm.getReaction("r").getSBOTermID() == "SBO:0000176" and back.reactions[0].sbo_term == "SBO:0000176"


def test_s4_11_2_species_reference_species():
    """§4.11.2 (p. 70): SpeciesReference.species is a required reference to a species (21111)."""
    sm, back, _ = write_read(_reaction_model())
    assert sm.getReaction("r").getReactant(0).getSpecies() == "A"
    with pytest.raises(ValueError, match="21111"):
        _reaction_model(reactants=[SpeciesReference(species="Z", stoichiometry=1)])


def test_s4_11_2_species_reference_id_in_math():
    """§4.11.2 (p. 70): a SpeciesReference id may be used in math, meaning its stoichiometry."""
    m = _reaction_model(products=[SpeciesReference(id="sB", species="B", stoichiometry=2, constant=True)])
    m = m.model_copy(update={"parameters": [Parameter(id="k", value=0.5), Parameter(id="q", constant=True)],
                             "initial_assignments": [InitialAssignment(symbol="q", formula="sB*3")]})
    m = ODEModel(**m.model_dump(exclude={"schema_version"}) | {"schema_version": m.schema_version})
    sm, back, _ = write_read(m)
    assert sm.getReaction("r").getProduct(0).getId() == "sB"
    assert back.reactions[0].products[0].id == "sB"


def test_s4_11_3_stoichiometry_optional():
    """§4.11.3 (p. 71): stoichiometry is optional with no default; unset stays unset."""
    sm, back, _ = write_read(_reaction_model(reactants=[SpeciesReference(species="A", stoichiometry=None,
                                                                         constant=False)]))
    sr = sm.getReaction("r").getReactant(0)
    assert not sr.isSetStoichiometry() and back.reactions[0].reactants[0].stoichiometry is None
    sm, _, _ = write_read(_reaction_model(reactants=[SpeciesReference(species="A", stoichiometry=0.5)]))
    assert sm.getReaction("r").getReactant(0).getStoichiometry() == 0.5


def test_s4_11_3_variable_stoichiometry():
    """§4.11.3 (p. 71): a non-constant SpeciesReference may be changed by a rule, initial
    assignment or event; a constant one may not (20903)."""
    m = _reaction_model(products=[SpeciesReference(id="sB", species="B", constant=False, stoichiometry=1)])
    m = ODEModel(**m.model_dump() | {"rate_rules": [RateRule(variable="sB", formula="0.1")]})
    sm, back, _ = write_read(m)
    assert not sm.getReaction("r").getProduct(0).getConstant()
    bad = _reaction_model(products=[SpeciesReference(id="sB", species="B", constant=True, stoichiometry=1)])
    with pytest.raises(ValueError, match="20903|20904"):
        model_to_sbml_string(ODEModel(**bad.model_dump() | {"rate_rules": [RateRule(variable="sB", formula="0.1")]}))


def test_s4_11_3_species_reference_sbo_term():
    """§4.11.3 (p. 72): SpeciesReference.sboTerm (SBO:0000003 branch)."""
    sm, back, _ = write_read(_reaction_model(reactants=[SpeciesReference(species="A", stoichiometry=1,
                                                                         sbo_term="SBO:0000010")]))
    assert sm.getReaction("r").getReactant(0).getSBOTermID() == "SBO:0000010"


def test_s4_11_4_modifier_species_reference():
    """§4.11.4 (p. 73): ModifierSpeciesReference.species names a species (21111)."""
    sm, back, _ = write_read(_reaction_model(modifiers=[ModifierSpeciesReference(species="E", sbo_term="SBO:0000013")],
                                             kinetic_law=KineticLaw(formula="k*A*E")))
    mod = sm.getReaction("r").getModifier(0)
    assert mod.getSpecies() == "E" and mod.getSBOTermID() == "SBO:0000013"
    assert back.reactions[0].modifiers[0].species == "E"
    with pytest.raises(ValueError, match="21111"):
        _reaction_model(modifiers=[ModifierSpeciesReference(species="nope")])


def test_s4_11_5_kinetic_law_math():
    """§4.11.5 (p. 74): KineticLaw.math is optional and gives the rate in extent/time; the
    kinetic law itself is optional."""
    sm, back, _ = write_read(_reaction_model())
    assert sm.getReaction("r").getKineticLaw().isSetMath()
    sm, back, _ = write_read(_reaction_model(kinetic_law=KineticLaw()))
    assert not sm.getReaction("r").getKineticLaw().isSetMath()
    sm, back, _ = write_read(_reaction_model(kinetic_law=None))
    assert not sm.getReaction("r").isSetKineticLaw() and back.reactions[0].kinetic_law is None


def test_s4_11_5_kinetic_law_sbo_term():
    """§4.11.5 (p. 75): KineticLaw.sboTerm (SBO:0000001 branch)."""
    sm, back, _ = write_read(_reaction_model(kinetic_law=KineticLaw(formula="k*A", sbo_term="SBO:0000049")))
    assert sm.getReaction("r").getKineticLaw().getSBOTermID() == "SBO:0000049"
    assert back.reactions[0].kinetic_law.sbo_term == "SBO:0000049"


def test_s4_11_6_local_parameter_id_and_value():
    """§4.11.6 (pp. 75-76): LocalParameter id (a LocalSId that shadows globals), optional value
    and units."""
    lps = [LocalParameter(id="k", value=2.0, units="dimensionless"), LocalParameter(id="h")]
    sm, back, _ = write_read(_reaction_model(kinetic_law=KineticLaw(formula="k*h*A", local_parameters=lps)))
    law = sm.getReaction("r").getKineticLaw()
    assert law.getLocalParameter("k").getValue() == 2.0 and law.getLocalParameter("k").getUnits() == "dimensionless"
    assert not law.getLocalParameter("h").isSetValue()
    assert back.reactions[0].kinetic_law.local_parameters == lps


def test_s4_11_6_local_parameters_are_constant():
    """§4.11.6 (p. 76): a LocalParameter has no `constant` and cannot be a rule or event
    target (rules 21172, 21173): a rule on its name targets nothing in the model."""
    assert "constant" not in LocalParameter.model_fields
    r = Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                 kinetic_law=KineticLaw(formula="kl*S", local_parameters=[LocalParameter(id="kl", value=1)]))
    with pytest.raises(ValueError, match="2090"):
        _model(reactions=[r], rate_rules=[RateRule(variable="kl", formula="0")])


def test_s4_11_7_reaction_rates_enter_species_odes():
    """§4.11.7 (p. 77): reactions change their non-boundary species by stoichiometry × rate;
    the writer leaves that to the simulator, so the written reaction keeps the stoichiometry,
    rate and boundary flags (simulation: test-suite cases tagged Reaction)."""
    m = _model(species=[Species(id="A", compartment="c", initial_amount=1),
                        Species(id="B", compartment="c", initial_amount=0, boundary_condition=True)],
               reactions=[Reaction(id="r", reactants=[SpeciesReference(species="A", stoichiometry=2)],
                                   products=[SpeciesReference(species="B", stoichiometry=1)],
                                   kinetic_law=KineticLaw(formula="k*A"))])
    sm, back, _ = write_read(m)
    assert sm.getNumRules() == 0  # no rate rules invented for reaction species
    assert sm.getReaction("r").getReactant(0).getStoichiometry() == 2
    keep = {"kinetic_law"}
    assert back.reactions[0].model_dump(exclude=keep) == m.reactions[0].model_dump(exclude=keep)
    assert back.reactions[0].kinetic_law.formula.replace(" ", "") in ("k*A", "A*k")


def test_s4_11_7_conversion_factors_species_over_model():
    """§4.11.7 (p. 78): a species' conversionFactor overrides the model's; both are written."""
    m = _model(conversion_factor="cfm", species=[Species(id="A", compartment="c", initial_amount=1,
                                                       conversion_factor="cfs"),
                                               Species(id="B", compartment="c", initial_amount=1)],
               parameters=[Parameter(id="k", value=1), Parameter(id="cfm", value=2), Parameter(id="cfs", value=3)],
               reactions=[Reaction(id="r", reactants=[SpeciesReference(species="A", stoichiometry=1)],
                                   products=[SpeciesReference(species="B", stoichiometry=1)],
                                   kinetic_law=KineticLaw(formula="k*A"))])
    sm, back, _ = write_read(m)
    assert sm.getConversionFactor() == "cfm" and sm.getSpecies("A").getConversionFactor() == "cfs"
    assert not sm.getSpecies("B").isSetConversionFactor()


def test_s4_11_8_reaction_id_in_math_is_its_rate():
    """§4.11.8 (p. 79): a reaction id in math means the reaction's rate."""
    m = _reaction_model()
    m = ODEModel(**m.model_dump() | {"parameters": [Parameter(id="k", value=1), Parameter(id="v", constant=False)],
                                     "assignment_rules": [AssignmentRule(variable="v", formula="2*r")]})
    sm, back, _ = write_read(m)
    assert "r" in back.assignment_rules[0].formula


def test_appendix_c_variable_stoichiometry_units():
    """Appendix C (p. 178): with variable stoichiometry, unit consistency of the species ODE is
    the modeller's to check; the writer keeps the stoichiometry math as given and libsbml's
    unit checks (10513/10514) run on it."""
    m = _reaction_model(products=[SpeciesReference(id="sB", species="B", constant=False)])
    m = ODEModel(**m.model_dump() | {"assignment_rules": [AssignmentRule(variable="sB", formula="2 + 0*time")]})
    sm, back, _ = write_read(m)
    assert sm.getRuleByVariable("sB") is not None
    assert back.reactions[0].products[0].constant is False
    text = (ROOT / "docs" / "reference" / "input-conventions.md").read_text()
    assert "Appendix C" in text


# ---------------------------------------------------------------------------
# §4.12 Event (pp. 79-91)
# ---------------------------------------------------------------------------


def _event_model(**ekw) -> ODEModel:
    ekw.setdefault("trigger", Trigger(formula="t > 1"))
    ekw.setdefault("assignments", [EventAssignment(variable="S", formula="0")])
    return _model(events=[Event(**ekw)])


def test_s4_12_1_event_id_and_name():
    """§4.12.1 (p. 81): Event id and name are optional."""
    sm, back, _ = write_read(_event_model(id="reset", name="reset S"))
    e = sm.getEvent(0)
    assert (e.getId(), e.getName()) == ("reset", "reset S") and back.events[0].id == "reset"
    sm, back, _ = write_read(_event_model())
    assert not sm.getEvent(0).isSetId()


@pytest.mark.parametrize("flag", [True, False])
def test_s4_12_1_use_values_from_trigger_time(flag):
    """§4.12.1 (p. 81): useValuesFromTriggerTime is required and written as given (D5)."""
    sm, back, _ = write_read(_event_model(use_values_from_trigger_time=flag, delay=Delay(formula="1")))
    assert sm.getEvent(0).getUseValuesFromTriggerTime() is flag
    assert back.events[0].use_values_from_trigger_time is flag


def test_s4_12_1_event_sbo_term():
    """§4.12.1 (p. 81): Event.sboTerm (SBO:0000231 branch)."""
    sm, back, _ = write_read(_event_model(sbo_term="SBO:0000231"))
    assert sm.getEvent(0).getSBOTermID() == "SBO:0000231" and back.events[0].sbo_term == "SBO:0000231"


def test_s4_12_2_trigger_math():
    """§4.12.2 (p. 81): Trigger is 0..1 in L3V2 and its math 0..1; written as given."""
    sm, back, _ = write_read(_event_model(trigger=Trigger(formula="S < 0.5")))
    assert sm.getEvent(0).getTrigger().isSetMath()
    sm, back, _ = write_read(_event_model(trigger=None))
    assert not sm.getEvent(0).isSetTrigger() and back.events[0].trigger is None


@pytest.mark.parametrize("initial_value, persistent", [(True, True), (True, False), (False, True), (False, False)])
def test_s4_12_2_trigger_initial_value_and_persistent(initial_value, persistent):
    """§4.12.2 (p. 82): Trigger.initialValue and Trigger.persistent are required and written
    as given (D5)."""
    sm, back, _ = write_read(_event_model(trigger=Trigger(formula="t > 1", initial_value=initial_value,
                                                          persistent=persistent)))
    t = sm.getEvent(0).getTrigger()
    assert (t.getInitialValue(), t.getPersistent()) == (initial_value, persistent)
    assert (back.events[0].trigger.initial_value, back.events[0].trigger.persistent) == (initial_value, persistent)


def test_s4_12_2_trigger_sbase():
    """§4.12.2 (p. 81): Trigger carries SBase content (sboTerm SBO:0000064, notes)."""
    sm, back, _ = write_read(_event_model(trigger=Trigger(formula="t > 1", sbo_term="SBO:0000064", notes="when")))
    t = sm.getEvent(0).getTrigger()
    assert t.getSBOTermID() == "SBO:0000064" and "when" in t.getNotesString()


def test_s4_12_3_priority():
    """§4.12.3 (p. 83): Priority is optional; its math is a numeric expression."""
    sm, back, _ = write_read(_event_model(priority=Priority(formula="2*k")))
    assert sm.getEvent(0).isSetPriority()
    assert back.events[0].priority.formula.replace(" ", "") == "2*k"
    sm, _, _ = write_read(_event_model())
    assert not sm.getEvent(0).isSetPriority()


def test_s4_12_4_delay_expression():
    """§4.12.4 (p. 84): Delay is optional; its math is an expression in time units (D5)."""
    sm, back, _ = write_read(_event_model(delay=Delay(formula="k + 1")))
    assert sm.getEvent(0).isSetDelay()
    assert back.events[0].delay.formula.replace(" ", "") in ("k+1", "1+k")


@pytest.mark.parametrize("target", ["c", "S", "k", "sr"])
def test_s4_12_5_event_assignment_variable(target):
    """§4.12.5 (p. 86): an event assignment targets a non-constant compartment, species,
    species reference or parameter (21211, 21212); one variable once per event (10305)."""
    r = Reaction(id="r", reactants=[SpeciesReference(id="sr", species="S", stoichiometry=1, constant=False)],
                 kinetic_law=KineticLaw(formula="0.1*S"))
    m = _model(compartments=[Compartment(id="c", size=1, constant=False)], reactions=[r],
               events=[Event(trigger=Trigger(formula="t > 1"), assignments=[EventAssignment(variable=target, formula="2")])])
    sm, back, _ = write_read(m)
    assert sm.getEvent(0).getEventAssignment(0).getVariable() == target
    with pytest.raises(ValueError, match="10305"):
        _event_model(assignments=[EventAssignment(variable="S", formula="0"), EventAssignment(variable="S", formula="1")])


def test_s4_12_5_event_assignment_math():
    """§4.12.5 (p. 86): EventAssignment.math is optional (0..1); for a species the value is an
    amount or a concentration per hasOnlySubstanceUnits."""
    sm, back, _ = write_read(_event_model(assignments=[EventAssignment(variable="S", formula="S/2"),
                                                       EventAssignment(variable="k")]))
    eas = sm.getEvent(0)
    assert eas.getEventAssignment(0).isSetMath() and not eas.getEventAssignment(1).isSetMath()
    assert back.events[0].assignments[1].formula is None


def test_s4_12_5_event_assignment_sbase():
    """§4.12.5 (p. 86): EventAssignment id, name and sboTerm (SBO:0000064)."""
    sm, back, _ = write_read(_event_model(assignments=[EventAssignment(id="ea", name="zero", variable="S",
                                                                       formula="0", sbo_term="SBO:0000064")]))
    ea = sm.getEvent(0).getEventAssignment(0)
    assert (ea.getIdAttribute(), ea.getName(), ea.getSBOTermID()) == ("ea", "zero", "SBO:0000064")


def test_s4_12_7_execution_semantics_are_the_simulators():
    """§4.12.7 (p. 89): firing, delays, persistence, priority, simultaneity and t=0 behaviour
    are executed by the simulator; the writer passes every input to them unchanged (checked by
    the test-suite Event* cases, see test_spec_semantics_by_tag)."""
    e = Event(id="e", use_values_from_trigger_time=False,
              trigger=Trigger(formula="S < 0.5", initial_value=False, persistent=False),
              priority=Priority(formula="1"), delay=Delay(formula="0.5"),
              assignments=[EventAssignment(variable="S", formula="1")])
    sm, back, _ = write_read(_model(events=[e]))
    assert back.events[0] == e


# ---------------------------------------------------------------------------
# §5 SBO (pp. 91-99)
# ---------------------------------------------------------------------------


def test_s5_2_3_table_6_sbo_on_every_class():
    """§5.2.3 Table 6 (p. 98): every class takes an sboTerm from its branch; with the
    recommended branches libsbml's SBO checks (107xx) report nothing."""
    sm, back, _ = write_read(_every_class_model())
    assert not [i for i in rule_ids(sm.getSBMLDocument()) if 10700 <= i < 10800]
    for a, b in zip(_every_class_model()._all_sbase(), back._all_sbase(), strict=True):
        assert a.sbo_term == b.sbo_term


def test_s5_2_3_wrong_sbo_branch_is_reported():
    """§5.2.3 Table 6 (p. 98): an SBO term from the wrong branch is a libsbml warning (10713
    for a species); validate_sbml_string reports it with the rule id."""
    from ode2sbml.validators.sbml_validator import validate_sbml_string

    m = _model(species=[Species(id="S", compartment="c", initial_amount=1, sbo_term="SBO:0000001")])
    with pytest.warns(UserWarning, match="10713"):
        result = validate_sbml_string(model_to_sbml_string(m))
    assert "10713" in str(result)


def test_s5_3_sbo_goes_in_sbo_term_not_annotation():
    """§5.3 (p. 97): SBO terms are written to the sboTerm attribute, not as annotation."""
    _, _, xml = write_read(_model(parameters=[Parameter(id="k", value=1, sbo_term="SBO:0000027")]))
    assert 'sboTerm="SBO:0000027"' in xml and "biomodels.net/SBO" not in xml and "SBO:0000027<" not in xml


# ---------------------------------------------------------------------------
# §6 Annotations (pp. 100-112)
# ---------------------------------------------------------------------------


def test_s6_2_rdf_about_metaid():
    """§6.2-6.3 (pp. 100-101): MIRIAM annotation is rdf:RDF with rdf:Description
    rdf:about="#<metaid>" of the annotated element."""
    m = _model(species=[Species(id="S", compartment="c", initial_amount=1, metaid="mS",
                                annotations=[CVTerm(qualifier="BQB_IS", resources=["https://identifiers.org/CHEBI:15422"])])])
    sm, back, xml = write_read(m)
    assert 'rdf:about="#mS"' in xml and "<rdf:RDF" in xml
    cv = sm.getSpecies("S").getCVTerm(0)
    assert cv.getResourceURI(0) == "https://identifiers.org/CHEBI:15422"


def test_s6_4_resource_uris_kept_verbatim():
    """§6.4 (p. 102): resources are URIs (identifiers.org recommended, §8.1.4); kept verbatim."""
    uris = ["https://identifiers.org/uniprot:P12345", "urn:miriam:obo.go:GO%3A0005737"]
    m = _model(parameters=[Parameter(id="k", value=1, annotations=[CVTerm(qualifier="BQB_IS_VERSION_OF", resources=uris)])])
    _, back, _ = write_read(m)
    assert back.parameters[0].annotations[0].resources == uris


@pytest.mark.parametrize("qualifier", ["BQB_IS", "BQB_HAS_PART", "BQB_IS_PART_OF", "BQB_IS_VERSION_OF",
                                       "BQB_HAS_VERSION", "BQB_IS_HOMOLOG_TO", "BQB_IS_DESCRIBED_BY",
                                       "BQB_IS_ENCODED_BY", "BQB_ENCODES", "BQB_OCCURS_IN", "BQB_HAS_PROPERTY",
                                       "BQB_IS_PROPERTY_OF", "BQB_HAS_TAXON",
                                       "BQM_IS", "BQM_IS_DESCRIBED_BY", "BQM_IS_DERIVED_FROM",
                                       "BQM_IS_INSTANCE_OF", "BQM_HAS_INSTANCE"])
def test_s6_5_qualifiers(qualifier):
    """§6.5 (p. 103): biological (bqbiol) and model (bqmodel) qualifiers round-trip."""
    m = _model(annotations=[CVTerm(qualifier=qualifier, resources=["https://identifiers.org/x:1"])])
    _, back, xml = write_read(m)
    assert back.annotations[0].qualifier == qualifier
    assert ("bqmodel:" if qualifier.startswith("BQM") else "bqbiol:") in xml


def test_s6_5_nested_annotations_kept_verbatim():
    """§6.5 (p. 104): nested RDF inside a qualifier's Bag (syntax of §6.3 p. 101) is not
    modelled; the reader keeps the whole annotation verbatim so the writer reproduces it
    (DEC-005)."""
    nested = ('<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
              'xmlns:bqbiol="http://biomodels.net/biology-qualifiers/"><rdf:Description rdf:about="#mS">'
              '<bqbiol:is><rdf:Bag><rdf:li rdf:resource="https://identifiers.org/x:1"/>'
              '<bqbiol:isDescribedBy><rdf:Bag><rdf:li rdf:resource="https://identifiers.org/pubmed:1"/>'
              '</rdf:Bag></bqbiol:isDescribedBy></rdf:Bag></bqbiol:is></rdf:Description></rdf:RDF>')
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><sbml {L3V2_NS}><model id="m"><listOfCompartments>'
           '<compartment id="c" constant="true"/></listOfCompartments><listOfSpecies>'
           '<species id="S" metaid="mS" compartment="c" hasOnlySubstanceUnits="true" boundaryCondition="false" '
           f'constant="false"><annotation>{nested}</annotation></species></listOfSpecies></model></sbml>')
    ir = from_sbml(xml)
    _, _, out = write_read(ir)
    assert "pubmed:1" in out


def test_s3_2_6_non_rdf_annotation_preserved():
    """§3.2.6 (p. 16): annotation elements other than MIRIAM RDF are kept verbatim."""
    other = '<tool:layout xmlns:tool="http://example.org/tool" x="1" y="2"/>'
    m = _model(compartments=[Compartment(id="c", size=1, annotation_xml=other)])
    sm, back, _ = write_read(m)
    assert "http://example.org/tool" in sm.getCompartment("c").getAnnotationString()
    assert 'x="1"' in back.compartments[0].annotation_xml


def test_s6_6_model_history_requires_metaid():
    """§6.6 (p. 105): ModelHistory is RDF on the model, so the model gets a metaid; dates use
    W3CDTF and are validated."""
    sm, _, _ = write_read(_model(history=ModelHistory(creators=[Creator(family_name="Doe", given_name="Jo")],
                                                       created="2026-01-02T03:04:05Z")))
    assert sm.isSetMetaId()
    with pytest.raises(ValueError):
        ModelHistory(created="yesterday")


# ---------------------------------------------------------------------------
# §8 Recommended practices (pp. 146-154)
# ---------------------------------------------------------------------------


def test_s8_1_1_ids_come_from_the_user():
    """§8.1.1 (p. 146): ids are the user's names; the writer invents none except metaids."""
    ir = from_dict({"species": {"glucose": 1.0}, "parameters": {"k_uptake": 0.1}, "odes": {"glucose": "-k_uptake*glucose"}})
    sm, _, _ = write_read(ir)
    ids = {sm.getSpecies(i).getId() for i in range(sm.getNumSpecies())} | {
        sm.getParameter(i).getId() for i in range(sm.getNumParameters())}
    assert ids == {"glucose", "k_uptake"}


def test_s8_1_2_numbers_go_to_attributes():
    """§8.1.2 (p. 146): a plain number is written as the attribute value, an expression as an
    InitialAssignment."""
    ir = from_dict({"species": {"S": 1.0}, "parameters": {"k": 0.1, "j": 0.2},
                    "initial_assignments": {"j": "2*k"}, "odes": {"S": "-k*S"}})
    sm, _, _ = write_read(ir)
    assert sm.getSpecies("S").getInitialAmount() == 1.0
    assert sm.getNumInitialAssignments() == 1 and sm.getInitialAssignment("j") is not None


def test_s8_1_3_constant_unless_changed():
    """§8.1.3 (p. 147): constant=true unless the quantity changes; rule, event and reaction
    targets are written constant=false."""
    ir = from_dict({"species": {"S": 1.0}, "parameters": {"k": 0.1, "p": 0.0},
                    "events": [{"trigger": "t > 1", "assignments": {"p": "1"}}], "odes": {"S": "-k*S"}})
    sm, _, _ = write_read(ir)
    assert sm.getParameter("k").getConstant() and not sm.getParameter("p").getConstant()
    assert not sm.getSpecies("S").getConstant()


def test_s8_1_4_identifiers_org_in_docs():
    """§8.1.4 (p. 147): docs and examples use identifiers.org URIs on the annotated element."""
    text = (ROOT / "docs" / "reference" / "input-conventions.md").read_text()
    assert "identifiers.org" in text


def test_s8_2_1_units_declared_from_use():
    """§8.2.1 (p. 148): units are declared for what the model uses; the dict parser's defaults
    give a model with no undeclared-unit warnings for its quantities."""
    ir = from_dict({"species": {"S": 1.0}, "parameters": {"k": 0.1}, "parameter_units": {"k": "per_second"},
                    "odes": {"S": "-k*S"}})
    sm, _, _ = write_read(ir)
    assert sm.getUnitDefinition("per_second") is not None
    assert sm.getParameter("k").getUnits() == "per_second"


def _rhs(t, y, p):
    return [-p[0] * y[0]]


def test_s8_2_2_compartment_size_always_set():
    """§8.2.2 (p. 150): parsers always set the compartment size; a compartment the parser
    creates because the user named none carries SBO:0000410 (implicit compartment), one the
    user declares does not."""
    import ode2sbml

    x = sp.Symbol("x")
    made = [from_dict({"species": {"S": 1.0}, "odes": {"S": "-S"}}),
            ode2sbml.from_function(_rhs, ["x"], ["k"], {"x": 1.0}, {"k": 0.1}),
            ode2sbml.from_sympy({x: -x}, {}, {x: 1.0})]
    for ir in made:
        sm, _, _ = write_read(ir)
        c = sm.getCompartment(0)
        assert c.isSetSize() and c.getSBOTermID() == "SBO:0000410"
    declared = from_dict({"compartments": {"cyto": 2.0}, "species": {"S": 1.0}, "odes": {"S": "-S"}})
    sm, _, _ = write_read(declared)
    assert not sm.getCompartment("cyto").isSetSBOTerm()


def test_s8_2_4_kinetic_laws_in_amount_per_time_documented():
    """§8.2.4 (p. 153): kinetic laws are in substance/time (multiply concentrations by the
    volume); the input-conventions docs say so."""
    text = (ROOT / "docs" / "reference" / "input-conventions.md").read_text()
    assert "§8.2.4" in text


def test_s8_2_5_event_ordering_documented():
    """§8.2.5 (p. 153): simultaneous events without priorities have no defined order; the docs
    say so."""
    text = (ROOT / "docs" / "reference" / "input-conventions.md").read_text()
    assert "§8.2.5" in text


# ---------------------------------------------------------------------------
# Appendix A (pp. 155-174): rules the IR validator guarantees, not covered above
# ---------------------------------------------------------------------------

_APPENDIX_A_IR_CASES = {
    "10214": dict(parameters=[Parameter(id="q")],
                  initial_assignments=[InitialAssignment(symbol="q", formula="g(1)")]),
    "10215": dict(parameters=[Parameter(id="q")],
                  initial_assignments=[InitialAssignment(symbol="q", formula="zz + 1")]),
    "10219": dict(function_definitions=[FunctionDefinition(id="f", arguments=["a", "b"], formula="a")],
                  parameters=[Parameter(id="q")], initial_assignments=[InitialAssignment(symbol="q", formula="f(1)")]),
    "10223": dict(parameters=[Parameter(id="q", constant=False)],
                  assignment_rules=[AssignmentRule(variable="q", formula="rateOf(S + 1)")]),
    "10224": dict(parameters=[Parameter(id="p", constant=False), Parameter(id="q", constant=False)],
                  assignment_rules=[AssignmentRule(variable="p", formula="1"),
                                    AssignmentRule(variable="q", formula="rateOf(p)")]),
    "10306": dict(parameters=[Parameter(id="p", constant=False)],
                  assignment_rules=[AssignmentRule(variable="p", formula="1")],
                  events=[Event(trigger=Trigger(formula="t > 1"), assignments=[EventAssignment(variable="p", formula="2")])]),
    "20304": dict(function_definitions=[FunctionDefinition(id="f", arguments=["a"], formula="a*t")]),
    "20610": dict(rate_rules=[RateRule(variable="S", formula="0")],
                  reactions=[Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                                      kinetic_law=KineticLaw(formula="k*S"))]),
    "20901": dict(assignment_rules=[AssignmentRule(variable="r", formula="1")],
                  reactions=[Reaction(id="r", reactants=[SpeciesReference(species="S", stoichiometry=1)],
                                      kinetic_law=KineticLaw(formula="k*S"))]),
}


@pytest.mark.parametrize("rule", list(_APPENDIX_A_IR_CASES))
def test_appendix_a_ir_validator_rules(rule):
    """Appendix A (pp. 155-174): rules guaranteed by the IR validator are refused before any
    SBML is written, with the rule id in the message."""
    with pytest.raises(ValueError, match=rule):
        model_to_sbml_string(_model(**_APPENDIX_A_IR_CASES[rule]))


def test_appendix_a_20204_species_need_a_compartment():
    """Appendix A rule 20204 (p. 160): a model with species must define a compartment."""
    with pytest.raises(ValueError, match="20204"):
        _model(compartments=[], species=[Species(id="S", compartment="c", initial_amount=1)])


def test_appendix_a_10224_rate_of_an_algebraic_variable():
    """Appendix A rule 10224 (p. 157), spec §3.4.6 (p. 26): the target of rateOf must not be
    determined by an algebraic rule."""
    with pytest.raises(ValueError, match="10224"):
        model_to_sbml_string(_model(
            parameters=[Parameter(id="x", constant=False, value=1), Parameter(id="q", constant=False)],
            algebraic_rules=[AlgebraicRule(formula="x - 1")],
            assignment_rules=[AssignmentRule(variable="q", formula="rateOf(x)")]))


@pytest.mark.parametrize("how", ["assignment", "algebraic"])
def test_appendix_a_10225_rate_of_a_concentration_with_assigned_compartment(how):
    """Appendix A rule 10225 (p. 157), spec §3.4.6 (p. 26): for rateOf of a concentration
    species, its compartment must not be an assignment-rule variable nor determined by an
    algebraic rule."""
    kw = dict(compartments=[Compartment(id="c", size=1.0, constant=False)],
              species=[Species(id="S", compartment="c", initial_concentration=1.0, has_only_substance_units=False)],
              parameters=[Parameter(id="q", constant=False)],
              assignment_rules=[AssignmentRule(variable="q", formula="rateOf(S)")])
    if how == "assignment":
        kw["assignment_rules"] = kw["assignment_rules"] + [AssignmentRule(variable="c", formula="2")]
    else:
        kw["algebraic_rules"] = [AlgebraicRule(formula="c - 2")]
    with pytest.raises(ValueError, match="10225"):
        model_to_sbml_string(_model(**kw))
    amount = dict(kw, species=[Species(id="S", compartment="c", initial_amount=1.0)])
    write_read(_model(**amount))  # an amount species: its compartment does not matter


def test_appendix_a_ir_validator_rules_all_have_tests():
    """Appendix A (pp. 155-174): every rule docs/reference/spec-coverage-appendix-a.md marks
    'IR validator' has a test that triggers it and matches its rule id."""
    import runpy

    table = runpy.run_path(str(ROOT / "scripts" / "gen_appendix_a.py"), run_name="appendix_a")["G"]
    irv = {rule for rule, (guarantee, _, _) in table.items() if guarantee == "IR validator"}
    sources = "\n".join(p.read_text() for p in (ROOT / "tests").glob("test_*.py"))
    matched = {rid for m in re.finditer(r'match=r?"([^"]*)"', sources) for rid in re.findall(r"\d{5}", m.group(1))}
    matched |= set(_APPENDIX_A_IR_CASES)
    assert sorted(irv - matched) == []
