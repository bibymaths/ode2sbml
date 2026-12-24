"""
Phase 2g: golden tests against the worked examples of the SBML L3V2 Core
Release 2 specification (``docs/reference/spec/sbml-l3v2-core-rel2.pdf``).

Each example is built by hand through the public IR, written with ode2sbml and
compared with the spec's own XML (``tests/fixtures/spec_examples``, see the
README there). Both documents are first read and re-written by libsbml, so number
and MathML formatting is the same on both sides. The element trees must then match
exactly: every element, every attribute, every math node. Only whitespace inside
text (notes, MathML tokens) is normalised. Page numbers are printed pages.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import libsbml
import pytest

from ode2sbml import (
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Delay,
    Event,
    EventAssignment,
    FunctionDefinition,
    KineticLaw,
    LocalParameter,
    ModifierSpeciesReference,
    ODEModel,
    Parameter,
    RateRule,
    Reaction,
    Species,
    SpeciesReference,
    Trigger,
    Unit,
    UnitDefinition,
    from_sbml,
)
from ode2sbml.converters.sbml_writer import model_to_sbml_string

FIXTURES = Path(__file__).parent / "fixtures" / "spec_examples"


# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------


def _canonical(xml: str) -> ET.Element:
    doc = libsbml.readSBMLFromString(xml)
    assert doc.getNumErrors(libsbml.LIBSBML_SEV_ERROR) == 0, doc.getErrorLog().toString()
    return ET.fromstring(libsbml.writeSBMLToString(doc).encode())


def _text(t: str | None) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


_MATHML = "{http://www.w3.org/1998/Math/MathML}"


def _math_key(m: ET.Element):
    """A MathML block, up to the order of operands of commutative operators.

    The writer goes through SymPy, which sorts the operands of ``+`` and ``*``
    (``kon*E*S`` is written ``E*S*kon``). Two blocks are taken as equal when their
    SymPy forms are equal and they hold the same literals (with their ``sbml:units``)
    and the same identifiers.
    """
    from ode2sbml.converters.mathml_utils import astnode_to_sympy

    node = libsbml.readMathMLFromString(ET.tostring(m, encoding="unicode"))
    assert node is not None
    tokens = sorted(
        (e.tag, _text(e.text), tuple(sorted(e.attrib.items())))
        for e in m.iter()
        if e.tag in (_MATHML + "cn", _MATHML + "ci", _MATHML + "csymbol")
    )
    return _evaluated(astnode_to_sympy(node)), tokens


def _evaluated(e):
    """Rebuild bottom-up with evaluation on: flattens and sorts ``+`` and ``*``."""
    return e.func(*(_evaluated(a) for a in e.args)) if e.args else e


def _diff(a: ET.Element, b: ET.Element, path: str = "") -> list[str]:
    here = f"{path}/{a.tag.split('}')[-1]}"
    out = []
    if a.tag != b.tag:
        return [f"{here}: tag {a.tag} != {b.tag}"]
    if a.tag == _MATHML + "math":
        ka, kb = _math_key(a), _math_key(b)
        return [] if ka == kb else [f"{here}: math {ka} != {kb}"]
    if a.attrib != b.attrib:
        out.append(f"{here}: attributes {a.attrib} != {b.attrib}")
    if _text(a.text) != _text(b.text):
        out.append(f"{here}: text {_text(a.text)!r} != {_text(b.text)!r}")
    if _text(a.tail) != _text(b.tail):
        out.append(f"{here}: tail {_text(a.tail)!r} != {_text(b.tail)!r}")
    ca, cb = list(a), list(b)
    if [c.tag for c in ca] != [c.tag for c in cb]:
        out.append(f"{here}: children {[c.tag.split('}')[-1] for c in ca]} != {[c.tag.split('}')[-1] for c in cb]}")
        return out
    for i, (x, y) in enumerate(zip(ca, cb, strict=True)):  # same tags, checked above
        out += _diff(x, y, f"{here}[{i}]")
    return out


def assert_same_as_spec(model: ODEModel, fixture: str) -> None:
    ours = _canonical(model_to_sbml_string(model))
    spec = _canonical((FIXTURES / fixture).read_text())
    problems = _diff(ours, spec)
    assert not problems, "\n".join(problems[:20])


# ---------------------------------------------------------------------------
# helpers for the examples
# ---------------------------------------------------------------------------


def _ud(id_: str, *units: tuple) -> UnitDefinition:
    """``_ud("per_second", ("second", -1))``; a unit is (kind, exponent[, scale[, multiplier]])."""
    out = []
    for kind, exponent, scale, multiplier in ((*u, 0, 1.0)[:4] if len(u) == 2 else (*u, 1.0)[:4] for u in units):
        out.append(Unit(kind=kind, exponent=exponent, scale=scale, multiplier=multiplier))
    return UnitDefinition(id=id_, units=out)


def _ref(species: str, stoichiometry: float = 1.0) -> SpeciesReference:
    return SpeciesReference(species=species, stoichiometry=stoichiometry, constant=True)


def _l3_model(**kw) -> ODEModel:
    """An ODEModel with no model-wide units set; examples name the ones they use."""
    units = dict(
        time_units=None,
        substance_units=None,
        volume_units=None,
        area_units=None,
        length_units=None,
        extent_units=None,
    )
    return ODEModel(**{**units, **kw})


def _species(id_, comp, *, amount=None, conc=None, hosu=False, bc=False, const=False, units=None, **kw):
    return Species(
        id=id_,
        compartment=comp,
        initial_amount=amount,
        initial_concentration=conc,
        has_only_substance_units=hosu,
        boundary_condition=bc,
        constant=const,
        units=units,
        **kw,
    )


# ---------------------------------------------------------------------------
# §7.1 A simple example application of SBML (p. 113)
# ---------------------------------------------------------------------------


def example_7_01() -> ODEModel:
    """Spec §7.1 (p. 113): simple enzyme reaction."""
    return _l3_model(
        time_units="second",
        extent_units="mole",
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("litre_per_mole_second", ("mole", -1), ("litre", 1), ("second", -1)),
        ],
        compartments=[Compartment(id="comp", size=1e-14, spatial_dimensions=3, units="litre", constant=True)],
        species=[
            _species("E", "comp", amount=5e-21, units="mole"),
            _species("S", "comp", amount=1e-20, units="mole"),
            _species("P", "comp", amount=0, units="mole"),
            _species("ES", "comp", amount=0, units="mole"),
        ],
        reactions=[
            Reaction(
                id="veq",
                reversible=True,
                reactants=[_ref("E"), _ref("S")],
                products=[_ref("ES")],
                kinetic_law=KineticLaw(
                    formula="comp*(kon*E*S - koff*ES)",
                    local_parameters=[
                        LocalParameter(id="kon", value=1000000, units="litre_per_mole_second"),
                        LocalParameter(id="koff", value=0.2, units="per_second"),
                    ],
                ),
            ),
            Reaction(
                id="vcat",
                reversible=False,
                reactants=[_ref("ES")],
                products=[_ref("E"), _ref("P")],
                kinetic_law=KineticLaw(
                    formula="comp*kcat*ES",
                    local_parameters=[LocalParameter(id="kcat", value=0.1, units="per_second")],
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.2 A simple example using the conversionFactor attribute (p. 115)
# ---------------------------------------------------------------------------


def _conversion_units() -> list[UnitDefinition]:
    return [
        _ud("millimole", ("mole", 1, -3)),
        _ud("gram_per_mole", ("gram", 1), ("mole", -1)),
    ]


def _conversion_species() -> list[Species]:
    return [
        _species("ES", "comp", amount=0, units="millimole"),
        _species("P", "comp", amount=0, units="gram", conversion_factor="convertToGram"),
        _species("S", "comp", amount=1e-17, units="millimole"),
        _species("E", "comp", amount=5e-18, units="millimole"),
    ]


def _conversion_parameters() -> list[Parameter]:
    return [
        Parameter(id="convertToMilliMole", value=1000, units="millimole_per_mole", constant=True),
        Parameter(id="convertToGram", value=180, units="gram_per_mole", constant=True),
    ]


def _michaelis_menten(veq: str, vcat: str, kon, koff, kcat) -> list[Reaction]:
    return [
        Reaction(
            id="veq",
            reversible=True,
            reactants=[_ref("E"), _ref("S")],
            products=[_ref("ES")],
            kinetic_law=KineticLaw(formula=veq, local_parameters=[kon, koff]),
        ),
        Reaction(
            id="vcat",
            reversible=False,
            reactants=[_ref("ES")],
            products=[_ref("E"), _ref("P")],
            kinetic_law=KineticLaw(formula=vcat, local_parameters=[kcat]),
        ),
    ]


def example_7_02() -> ODEModel:
    """Spec §7.2 (p. 115): conversion factors."""
    units = _conversion_units()
    return _l3_model(
        time_units="second",
        extent_units="mole",
        conversion_factor="convertToMilliMole",
        unit_definitions=[
            _ud("mole_per_millimole_second", ("mole", 1), ("mole", -1, -3), ("second", -1)),
            _ud(
                "mole_litre_per_millimole_sq_second",
                ("mole", 1),
                ("litre", 1),
                ("mole", -2, -3),
                ("second", -1),
            ),
            *units,
            _ud("millimole_per_mole", ("mole", 1, -3), ("mole", -1)),
        ],
        compartments=[Compartment(id="comp", size=1e-14, spatial_dimensions=3, units="litre", constant=True)],
        species=_conversion_species(),
        parameters=_conversion_parameters(),
        reactions=_michaelis_menten(
            "comp*(kon*E*S - koff*ES)",
            "comp*kcat*ES",
            LocalParameter(id="kon", value=1, units="mole_litre_per_millimole_sq_second"),
            LocalParameter(id="koff", value=0.0002, units="mole_per_millimole_second"),
            LocalParameter(id="kcat", value=0.0001, units="mole_per_millimole_second"),
        ),
    )


# ---------------------------------------------------------------------------
# §7.3 An alternative formulation of the conversionFactor example (p. 118)
# ---------------------------------------------------------------------------


def example_7_03() -> ODEModel:
    """Spec §7.3 (p. 118): conversion factors, alternative formulation."""
    return _l3_model(
        time_units="second",
        extent_units="mole",
        conversion_factor="convertToMilliMole",
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("litre_per_mole_second", ("mole", -1), ("litre", 1), ("second", -1)),
            *_conversion_units(),
            _ud("mole_per_millimole", ("mole", 1), ("mole", -1, -3)),
            _ud("millimole_per_mole", ("mole", 1, -3), ("mole", -1)),
        ],
        compartments=[Compartment(id="comp", size=1e-14, spatial_dimensions=3, units="litre", constant=True)],
        species=_conversion_species(),
        parameters=[
            *_conversion_parameters(),
            *(
                Parameter(id=c, value=0.001, units="mole_per_millimole", constant=True)
                for c in ("c_e", "c_s", "c_es")
            ),
        ],
        reactions=_michaelis_menten(
            "comp*(kon*E*c_e*S*c_s - koff*ES*c_es)",
            "comp*kcat*ES*c_es",
            LocalParameter(id="kon", value=1000000, units="litre_per_mole_second"),
            LocalParameter(id="koff", value=0.2, units="per_second"),
            LocalParameter(id="kcat", value=0.1, units="per_second"),
        ),
    )


# ---------------------------------------------------------------------------
# §7.4 Example of a discrete version of a simple dimerization reaction (p. 120)
# ---------------------------------------------------------------------------


def example_7_04() -> ODEModel:
    """Spec §7.4 (p. 120): discrete dimerization."""
    def sref(species, stoichiometry, sbo):
        return SpeciesReference(species=species, stoichiometry=stoichiometry, constant=True, sbo_term=sbo)

    return _l3_model(
        id="dimerization",
        substance_units="item",
        time_units="second",
        volume_units="litre",
        extent_units="item",
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("per_item_per_second", ("item", -1), ("second", -1)),
        ],
        compartments=[
            Compartment(id="Cell", size=1e-15, spatial_dimensions=3, units=None, constant=True, sbo_term="SBO:0000290")
        ],
        species=[
            _species("P", "Cell", amount=301, hosu=True, sbo_term="SBO:0000252"),
            _species("P2", "Cell", amount=0, hosu=True, sbo_term="SBO:0000420"),
        ],
        reactions=[
            Reaction(
                id="Dimerization",
                reversible=False,
                sbo_term="SBO:0000177",
                reactants=[sref("P", 2, "SBO:0000010")],
                products=[sref("P2", 1, "SBO:0000011")],
                kinetic_law=KineticLaw(
                    sbo_term="SBO:0000142",
                    formula="c1*P*(P - units(1, item))/units(2, dimensionless)",
                    local_parameters=[
                        LocalParameter(id="c1", value=0.00166, units="per_item_per_second", sbo_term="SBO:0000067")
                    ],
                ),
            ),
            Reaction(
                id="Dissociation",
                reversible=False,
                sbo_term="SBO:0000180",
                reactants=[sref("P2", 1, "SBO:0000010")],
                products=[sref("P", 2, "SBO:0000011")],
                kinetic_law=KineticLaw(
                    sbo_term="SBO:0000141",
                    formula="c2*P",  # sic: the spec's rate law uses P, not P2
                    local_parameters=[
                        LocalParameter(id="c2", value=0.2, units="per_second", sbo_term="SBO:0000066")
                    ],
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.5 Example involving assignment rules (p. 124)
# ---------------------------------------------------------------------------

_STANDARD_UNITS = dict(time_units="second", substance_units="mole", volume_units="litre", extent_units="mole")


def example_7_05() -> ODEModel:
    """Spec §7.5 (p. 124): assignment rules."""
    return _l3_model(
        **_STANDARD_UNITS,
        unit_definitions=[_ud("per_second", ("second", -1))],
        compartments=[Compartment(id="cell", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[_species(s, "cell", conc=c) for s, c in (("X0", 1), ("X1", 0), ("T", 0), ("S1", 0), ("S2", 0))],
        parameters=[Parameter(id="Keq", value=2.5, units="dimensionless", constant=True)],
        assignment_rules=[
            # the spec's <cn> has no type attribute, so it is a real: 1.0
            AssignmentRule(variable="S1", formula="T/(units(1.0, dimensionless) + Keq)"),
            AssignmentRule(variable="S2", formula="Keq*S1"),
        ],
        reactions=[
            Reaction(
                id="in",
                reactants=[_ref("X0")],
                products=[_ref("T")],
                kinetic_law=KineticLaw(
                    formula="k1*X0*cell", local_parameters=[LocalParameter(id="k1", value=0.1, units="per_second")]
                ),
            ),
            Reaction(
                id="out",
                reactants=[_ref("T")],
                products=[_ref("X1")],
                modifiers=[ModifierSpeciesReference(species="S2")],
                kinetic_law=KineticLaw(
                    formula="k2*S2*cell", local_parameters=[LocalParameter(id="k2", value=0.15, units="per_second")]
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.6 Example involving algebraic rules (p. 126)
# ---------------------------------------------------------------------------


def example_7_06() -> ODEModel:
    """Spec §7.6 (p. 126): algebraic rules."""
    return _l3_model(
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("mole_per_litre", ("mole", 1), ("litre", -1)),
            _ud("litre_per_mole_per_second", ("litre", 1), ("mole", -1), ("second", -1)),
        ],
        compartments=[Compartment(id="cell", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[
            _species("E", "cell", conc=0.5, bc=True),
            _species("S", "cell", conc=1),
            _species("ES", "cell", conc=0.5, bc=True),
            _species("P", "cell", conc=0),
            _species("E_total", "cell", conc=1, bc=True, const=True),
        ],
        parameters=[
            Parameter(id="k1_on", value=1, units="litre_per_mole_per_second", constant=True),
            Parameter(id="k1_off", value=0.5, units="per_second", constant=True),
            Parameter(id="k2", value=0.5, units="per_second", constant=True),
        ],
        algebraic_rules=[
            AlgebraicRule(formula="k1_on*E*S - (k1_off + k2)*ES"),
            AlgebraicRule(formula="E + ES - E_total"),
        ],
        reactions=[
            Reaction(
                id="r1",
                reversible=True,
                reactants=[_ref("E"), _ref("S")],
                products=[_ref("ES")],
                kinetic_law=KineticLaw(formula="cell*(k1_on*E*S - k1_off*ES)"),
            ),
            Reaction(
                id="r2",
                reactants=[_ref("ES")],
                products=[_ref("E"), _ref("P")],
                kinetic_law=KineticLaw(formula="cell*k2*ES"),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.7 boundaryCondition and constant values on Species with RateRule objects (p. 128)
# ---------------------------------------------------------------------------


def example_7_07() -> ODEModel:
    """Spec §7.7 (p. 128): boundaryCondition × constant (Table 4)."""
    return _l3_model(
        id="BoundaryCondExampleModel",
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("mole_per_litre_per_second", ("mole", 1), ("litre", -1), ("second", -1)),
            _ud("litre_sq_per_mole_sq_per_second", ("mole", -2), ("litre", 2), ("second", -1)),
        ],
        compartments=[Compartment(id="compartmentOne", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[
            _species("S1", "compartmentOne", conc=0, bc=True),
            _species("S2", "compartmentOne", conc=1, bc=True),
            _species("S3", "compartmentOne", conc=3),
            _species("S4", "compartmentOne", conc=0),
        ],
        parameters=[
            Parameter(id="k1", value=0.5, units="litre_sq_per_mole_sq_per_second", constant=True),
            Parameter(id="k2", value=0.1, units="mole_per_litre_per_second", constant=True),
        ],
        rate_rules=[RateRule(variable="S1", formula="k2")],
        reactions=[
            Reaction(
                id="reaction_1",
                reactants=[_ref("S1"), _ref("S2")],
                products=[_ref("S4")],
                modifiers=[ModifierSpeciesReference(species="S3")],
                kinetic_law=KineticLaw(formula="k1*S1*S2*S3*compartmentOne"),
            )
        ],
    )


# ---------------------------------------------------------------------------
# §7.8 Example of translation from a multi-compartmental model to ODEs (p. 130)
# ---------------------------------------------------------------------------


def example_7_08() -> ODEModel:
    """Spec §7.8 (p. 130): multi-compartment model."""
    return _l3_model(
        name="LotkaVolterra_tranport",  # sic
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("litre_per_mole_per_second", ("mole", -1), ("litre", 1), ("second", -1)),
        ],
        compartments=[
            Compartment(id="cytoplasm", size=5, spatial_dimensions=3, units=None, constant=True),
            Compartment(id="nucleus", size=1, spatial_dimensions=3, units=None, constant=True),
        ],
        species=[
            _species("X", "nucleus", amount=1, bc=True),
            _species("Y1n", "nucleus", amount=1),
            _species("Y1c", "cytoplasm", amount=0),
            _species("Y2", "cytoplasm", amount=1),
        ],
        parameters=[
            Parameter(id="k1", value=2500, units="litre_per_mole_per_second", constant=True),
            Parameter(id="k2", value=2500, units="litre_per_mole_per_second", constant=True),
            Parameter(id="KT", value=25000, units="per_second", constant=True),
            Parameter(id="k3", value=2500, units="per_second", constant=True),
        ],
        reactions=[
            Reaction(
                id="production",
                reactants=[_ref("X"), _ref("Y1n")],
                products=[_ref("Y1n"), _ref("Y1n")],  # the spec lists Y1n twice
                kinetic_law=KineticLaw(formula="nucleus*k1*X*Y1n"),
            ),
            Reaction(
                id="transport",
                reversible=True,
                reactants=[_ref("Y1n")],
                products=[_ref("Y1c")],
                kinetic_law=KineticLaw(formula="cytoplasm*KT*(Y1n - Y1c)"),
            ),
            Reaction(
                id="transformation",
                reactants=[_ref("Y1c"), _ref("Y2")],
                products=[_ref("Y2", 2)],
                kinetic_law=KineticLaw(formula="cytoplasm*k2*Y1c*Y2"),
            ),
            Reaction(
                id="degradation",
                reactants=[_ref("Y2")],
                kinetic_law=KineticLaw(formula="cytoplasm*k3*Y2"),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.9 Example involving function definitions (p. 133)
# ---------------------------------------------------------------------------


def example_7_09() -> ODEModel:
    """Spec §7.9 (p. 133): function definitions."""
    return _l3_model(
        id="Example",
        **_STANDARD_UNITS,
        # The spec declares a parameter named t (§7.9 p. 133); "time" stays the time symbol.
        time_symbols=["time"],
        unit_definitions=[_ud("conc", ("mole", 1), ("litre", -1))],
        function_definitions=[
            FunctionDefinition(id="f", arguments=["x"], formula="x*units(2.0, dimensionless)")  # untyped <cn>: a real
        ],
        compartments=[Compartment(id="compartmentOne", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[_species("S1", "compartmentOne", conc=1), _species("S2", "compartmentOne", conc=0)],
        # a parameter named t: in a formula, a component id wins over the time symbol
        parameters=[Parameter(id="t", value=1, units=None, constant=True)],
        reactions=[
            Reaction(
                id="reaction_1",
                reactants=[_ref("S1")],
                products=[_ref("S2")],
                kinetic_law=KineticLaw(formula="f(S1)*compartmentOne/t"),
            )
        ],
    )


# ---------------------------------------------------------------------------
# §7.10 Example involving delay functions (p. 134)
# ---------------------------------------------------------------------------


def example_7_10() -> ODEModel:
    """Spec §7.10 (p. 134): delay functions."""
    return _l3_model(
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("conc", ("mole", 1), ("litre", -1)),
            _ud("conc_sq", ("mole", 2), ("litre", -2)),
        ],
        compartments=[Compartment(id="cell", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[_species("P", "cell", conc=0)],
        parameters=[
            Parameter(id="tau", value=1, units="second", constant=True),
            Parameter(id="m", value=0.5, units="dimensionless", constant=True),
            Parameter(id="q", value=1, units="dimensionless", constant=True),
            Parameter(id="delta_t", value=1, units="second", constant=True),
        ],
        rate_rules=[
            RateRule(
                variable="P",
                formula="(units(1.0, conc_sq)/(units(1.0, conc) + m*delay(P, delta_t)**q) - P)/tau",
            )
        ],
    )


# ---------------------------------------------------------------------------
# §7.11 Example involving events (p. 135)
# ---------------------------------------------------------------------------


def example_7_11() -> ODEModel:
    """Spec §7.11 (p. 135): events."""
    def switch(trigger, value):
        return Event(
            use_values_from_trigger_time=True,
            trigger=Trigger(formula=trigger, persistent=False, initial_value=True),
            assignments=[EventAssignment(variable="G2", formula=f"units({value}, concentration)")],
        )

    return _l3_model(
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("per_second", ("second", -1)),
            _ud("concentration", ("mole", 1), ("litre", -1)),
        ],
        compartments=[Compartment(id="cell", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[_species("P1", "cell", conc=0), _species("P2", "cell", conc=0)],
        parameters=[
            Parameter(id="k1", value=1, units="per_second", constant=True),
            Parameter(id="k2", value=1, units="per_second", constant=True),
            Parameter(id="tau", value=0.25, units="concentration", constant=True),
            Parameter(id="G1", value=1, units="concentration", constant=False),
            Parameter(id="G2", value=0, units="concentration", constant=False),
        ],
        rate_rules=[
            RateRule(variable="P1", formula="k1*(G1 - P1)"),
            RateRule(variable="P2", formula="k2*(G2 - P2)"),
        ],
        events=[switch("P1 > tau", "1.0"), switch("P1 <= tau", "0.0")]  # untyped <cn>,
    )


# ---------------------------------------------------------------------------
# §7.12 Example involving two-dimensional compartments (p. 137)
# ---------------------------------------------------------------------------


def _xhtml(text: str) -> str:
    return f'<p xmlns="http://www.w3.org/1999/xhtml">{text}</p>'


def example_7_12() -> ODEModel:
    """Spec §7.12 (p. 137): two-dimensional compartments."""
    def law(formula, notes, *local):
        return KineticLaw(
            formula=formula,
            notes=_xhtml(notes),
            local_parameters=[LocalParameter(id=i, value=v, units=u) for i, v, u in local],
        )

    def comp(id_, dims):
        return Compartment(id=id_, size=1, spatial_dimensions=dims, units=None, constant=True)

    return _l3_model(
        id="facilitated_ca_diffusion",
        substance_units="substance",
        time_units="second",
        volume_units="litre",
        area_units="area",
        extent_units="substance",
        unit_definitions=[
            _ud("substance", ("mole", 1, -6)),
            _ud("area", ("metre", 2, -6)),
            _ud("per_second", ("second", -1)),
            _ud("litre_per_mole_per_second", ("mole", -1, -6), ("litre", 1), ("second", -1)),
            _ud("subs_per_vol", ("mole", 1, -6), ("litre", -1)),
        ],
        compartments=[comp("Extracellular", 3), comp("PlasmaMembrane", 2), comp("Cytosol", 3)],
        species=[
            _species("CaBPB_C", "Cytosol", conc=47.17),
            _species("B_C", "Cytosol", conc=396.04),
            _species("CaB_C", "Cytosol", conc=3.96),
            _species("Ca_C", "Cytosol", conc=0.1, name="Ca"),
            _species("Ca_EC", "Extracellular", conc=1000, name="Ca"),
            _species("CaCh_PM", "PlasmaMembrane", conc=1),
            _species("CaPump_PM", "PlasmaMembrane", conc=1),
            _species("CaBP_C", "Cytosol", conc=202.83),
        ],
        reactions=[
            Reaction(
                id="CalciumCalbindin_gt_BoundCytosol",
                reversible=True,
                reactants=[_ref("CaBP_C"), _ref("Ca_C")],
                products=[_ref("CaBPB_C")],
                kinetic_law=law(
                    "Cytosol*(Kf_CalciumCalbindin_BoundCytosol*CaBP_C*Ca_C"
                    " - Kr_CalciumCalbindin_BoundCytosol*CaBPB_C)",
                    "(((Kf_CalciumCalbindin_BoundCytosol * CaBP_C) * Ca_C) -"
                    " (Kr_CalciumCalbindin_BoundCytosol * CaBPB_C))",
                    ("Kf_CalciumCalbindin_BoundCytosol", 20, "litre_per_mole_per_second"),
                    ("Kr_CalciumCalbindin_BoundCytosol", 8.6, "per_second"),
                ),
            ),
            Reaction(
                id="CalciumBuffer_gt_BoundCytosol",
                reversible=True,
                reactants=[_ref("Ca_C"), _ref("B_C")],
                products=[_ref("CaB_C")],
                kinetic_law=law(
                    "Cytosol*(Kf_CalciumBuffer_BoundCytosol*Ca_C*B_C - Kr_CalciumBuffer_BoundCytosol*CaB_C)",
                    "(((Kf_CalciumBuffer_BoundCytosol * Ca_C) * B_C) - (Kr_CalciumBuffer_BoundCytosol * CaB_C))",
                    ("Kf_CalciumBuffer_BoundCytosol", 0.1, "litre_per_mole_per_second"),
                    ("Kr_CalciumBuffer_BoundCytosol", 1, "per_second"),
                ),
            ),
            Reaction(
                id="Ca_Pump",
                reversible=True,
                reactants=[_ref("Ca_C")],
                products=[_ref("Ca_EC")],
                modifiers=[ModifierSpeciesReference(species="CaPump_PM")],
                kinetic_law=law(
                    "PlasmaMembrane*(Vmax*kP*CaPump_PM*(Ca_C - Ca_Rest)/((Ca_C + kP)*(Ca_Rest + kP)))",
                    "((Vmax * kP * ((Ca_C - Ca_Rest) / (Ca_C + kP)) / (Ca_Rest + kP)) * CaPump_PM)",
                    ("Vmax", 4000, "per_second"),
                    ("kP", 0.25, "subs_per_vol"),
                    ("Ca_Rest", 0.1, "subs_per_vol"),
                ),
            ),
            Reaction(
                id="Ca_channel",
                reversible=True,
                reactants=[_ref("Ca_EC")],
                products=[_ref("Ca_C")],
                modifiers=[ModifierSpeciesReference(species="CaCh_PM")],
                kinetic_law=law(
                    "PlasmaMembrane*(CaCh_PM*J0*Kc*(Ca_EC - Ca_C)/(Kc + Ca_C))",
                    "(J0 * Kc * (Ca_EC - Ca_C) / (Kc + Ca_C) * CaCh_PM)",
                    ("J0", 0.014, "litre_per_mole_per_second"),
                    ("Kc", 0.5, "subs_per_vol"),
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# §7.13 Example of a reaction located at a membrane (p. 141)
# ---------------------------------------------------------------------------


def example_7_13() -> ODEModel:
    """Spec §7.13 (p. 141): reaction at a membrane."""
    return _l3_model(
        id="Model_1",
        name="Reaction on membrane",
        substance_units="micromole",
        time_units="minute",
        extent_units="micromole",
        function_definitions=[
            FunctionDefinition(
                id="MM_enzyme",
                name="MM_enzyme",
                arguments=["size", "k", "enz", "subs", "Km"],
                formula="size*k*enz*subs/(Km + subs)",
            )
        ],
        unit_definitions=[
            _ud("minute", ("second", 1, 0, 60)),
            _ud("per_minute", ("second", -1, 0, 60)),
            _ud("micromole", ("mole", 1, -6)),
            _ud("micromole_per_l", ("mole", 1, -6), ("litre", -1)),
            _ud("sqrmicrometre", ("metre", 2, -6)),
        ],
        compartments=[
            Compartment(id="cyt", name="Cytosol", size=1e-15, spatial_dimensions=3, units="litre", constant=True),
            Compartment(id="mem", name="Membrane", size=1, spatial_dimensions=2, units="sqrmicrometre", constant=True),
        ],
        species=[
            _species("species_1", "cyt", conc=1, name="substrate"),
            _species("species_2", "cyt", conc=1, name="product"),
            _species("species_3", "mem", conc=1, name="enzyme"),
        ],
        reactions=[
            Reaction(
                id="reaction_1",
                name="Reaction",
                reversible=False,
                compartment="mem",
                reactants=[_ref("species_1")],
                products=[_ref("species_2")],
                modifiers=[ModifierSpeciesReference(species="species_3")],
                kinetic_law=KineticLaw(
                    formula="MM_enzyme(mem, k, species_3, species_1, Km)",
                    local_parameters=[
                        LocalParameter(id="k", value=0.1, units="per_minute"),
                        LocalParameter(id="Km", value=0.1, units="micromole_per_l"),
                    ],
                ),
            )
        ],
    )


# ---------------------------------------------------------------------------
# §7.14 Example using an event with a non-persistent trigger and a delay (p. 143)
# ---------------------------------------------------------------------------


def example_7_14() -> ODEModel:
    """Spec §7.14 (p. 143): non-persistent trigger with a delay."""
    def sp(id_, conc, **kw):
        return _species(id_, "compartment", conc=conc, units="mole", **kw)

    return _l3_model(
        id="PersistentEvent",
        time_units="second",
        unit_definitions=[
            _ud("mol_per_l", ("mole", 1), ("litre", -1)),
            _ud("l_per_s", ("litre", 1), ("second", -1)),
        ],
        compartments=[Compartment(id="compartment", size=1, spatial_dimensions=3, units="litre", constant=True)],
        species=[sp("d", 0, bc=True), sp("a", 2), sp("b", 0), sp("c", 0), sp("e", 0)],
        parameters=[Parameter(id="k1", value=0.2, units="l_per_s", constant=True)],
        assignment_rules=[AssignmentRule(variable="e", formula="units(1, mol_per_l)")],
        reactions=[
            Reaction(id="_J0", reactants=[_ref("a")], products=[_ref("d")], kinetic_law=KineticLaw(formula="k1*a"))
        ],
        events=[
            Event(
                use_values_from_trigger_time=True,
                trigger=Trigger(formula="(a <= 1.001) & (a >= 0.999)", persistent=False, initial_value=True),
                delay=Delay(formula="units(3, second)"),
                assignments=[EventAssignment(variable="c", formula="units(6, mol_per_l)")],
            )
        ],
    )


# ---------------------------------------------------------------------------
# §8.2.3 the fully determined example of Appendix B's discussion (p. 151)
# ---------------------------------------------------------------------------


def section_8_2_3() -> ODEModel:
    """Spec §8.2.3 (p. 151): fully determined model with an algebraic rule and an event."""
    return _l3_model(
        id="example",
        **_STANDARD_UNITS,
        unit_definitions=[
            _ud("conc", ("mole", 1), ("litre", -1)),
            _ud("per_second", ("second", -1)),
        ],
        compartments=[Compartment(id="C", size=1, spatial_dimensions=3, units=None, constant=True)],
        species=[_species("S1", "C", conc=1), _species("S2", "C", conc=0), _species("S3", "C", conc=0)],
        parameters=[
            Parameter(id="p1", value=1, units="conc", constant=True),
            Parameter(id="p2", value=1.5, units="conc", constant=True),
        ],
        algebraic_rules=[AlgebraicRule(formula="S1 - S3")],
        reactions=[
            Reaction(
                id="R",
                reversible=True,
                reactants=[_ref("S1")],
                products=[_ref("S2")],
                kinetic_law=KineticLaw(
                    formula="C*k1*S1", local_parameters=[LocalParameter(id="k1", value=0.1, units="per_second")]
                ),
            )
        ],
        events=[
            Event(
                use_values_from_trigger_time=True,
                trigger=Trigger(formula="S2 > p1", persistent=False, initial_value=True),
                assignments=[
                    EventAssignment(variable="S1", formula="p1"),
                    EventAssignment(variable="S2", formula="p2"),
                ],
            )
        ],
    )


EXAMPLES = {
    "example_7_01.xml": example_7_01,
    "example_7_02.xml": example_7_02,
    "example_7_03.xml": example_7_03,
    "example_7_04.xml": example_7_04,
    "example_7_05.xml": example_7_05,
    "example_7_06.xml": example_7_06,
    "example_7_07.xml": example_7_07,
    "example_7_08.xml": example_7_08,
    "example_7_09.xml": example_7_09,
    "example_7_10.xml": example_7_10,
    "example_7_11.xml": example_7_11,
    "example_7_12.xml": example_7_12,
    "example_7_13.xml": example_7_13,
    "example_7_14.xml": example_7_14,
    "section_8_2_3.xml": section_8_2_3,
}


@pytest.mark.parametrize("fixture", sorted(EXAMPLES))
def test_hand_built_model_matches_spec_example(fixture):
    assert_same_as_spec(EXAMPLES[fixture](), fixture)


@pytest.mark.parametrize("fixture", sorted(EXAMPLES))
def test_spec_example_survives_read_and_write(fixture):
    """Spec §7 (pp. 113-145): from_sbml then the writer give the spec's document back."""
    assert_same_as_spec(from_sbml((FIXTURES / fixture).read_text()), fixture)
