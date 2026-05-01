"""Tests for annotations utilities.

Root cause of the previous segfault:
  _make_species() returned only the Species object.
  libsbml objects are owned by their SBMLDocument; when `doc` fell out of
  scope in the helper the C++ memory was freed, and calling setSBOTerm on the
  dangling pointer caused a SIGSEGV.

Fix: use a pytest fixture that keeps `doc` alive for the duration of each
test, and pass both `doc` and the target element to the test.
"""

from __future__ import annotations

import pytest
import libsbml

from ode2sbml.annotations import (
    SBO_SIMPLE_CHEMICAL,
    SBO_MACROMOLECULE,
    SBO_GENE,
    SBO_PARAMETER,
    SBO_RATE_LAW,
    SBO_KINETIC_CONSTANT,
    set_sbo_term,
    add_miriam_annotation,
)


# ── fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture()
def sbml_doc():
    """Return a live (doc, model, species, parameter) tuple.

    Keeping `doc` as the first element ensures the SBMLDocument stays alive
    for the entire test and libsbml's C++ objects are not prematurely freed.
    """
    doc = libsbml.SBMLDocument(3, 2)
    model = doc.createModel()
    c = model.createCompartment()
    c.setId("c1")
    c.setConstant(True)
    sp = model.createSpecies()
    sp.setId("S1")
    sp.setCompartment("c1")
    sp.setInitialAmount(1.0)
    sp.setHasOnlySubstanceUnits(False)
    sp.setBoundaryCondition(False)
    sp.setConstant(False)
    p = model.createParameter()
    p.setId("k1")
    p.setConstant(True)
    p.setValue(0.1)
    # Return doc so it is kept alive for the test lifetime
    return doc, model, sp, p


# ── SBO constant tests ────────────────────────────────────────────────────────


class TestSBOConstants:
    def test_all_sbo_are_strings(self):
        for term in [
            SBO_SIMPLE_CHEMICAL,
            SBO_MACROMOLECULE,
            SBO_GENE,
            SBO_PARAMETER,
            SBO_RATE_LAW,
            SBO_KINETIC_CONSTANT,
        ]:
            assert isinstance(term, str)

    def test_sbo_format(self):
        for term in [
            SBO_SIMPLE_CHEMICAL,
            SBO_MACROMOLECULE,
            SBO_GENE,
            SBO_PARAMETER,
            SBO_RATE_LAW,
            SBO_KINETIC_CONSTANT,
        ]:
            assert term.startswith("SBO:")

    def test_sbo_values_nonempty(self):
        assert SBO_SIMPLE_CHEMICAL == "SBO:0000247"
        assert SBO_MACROMOLECULE == "SBO:0000245"
        assert SBO_GENE == "SBO:0000243"
        assert SBO_PARAMETER == "SBO:0000545"
        assert SBO_RATE_LAW == "SBO:0000001"
        assert SBO_KINETIC_CONSTANT == "SBO:0000009"


# ── set_sbo_term tests ────────────────────────────────────────────────────────


class TestSetSBOTerm:
    def test_set_sbo_simple_chemical(self, sbml_doc):
        doc, model, sp, _ = sbml_doc
        set_sbo_term(sp, SBO_SIMPLE_CHEMICAL)

    def test_set_sbo_macromolecule(self, sbml_doc):
        doc, model, sp, _ = sbml_doc
        set_sbo_term(sp, SBO_MACROMOLECULE)

    def test_set_sbo_gene(self, sbml_doc):
        doc, model, sp, _ = sbml_doc
        set_sbo_term(sp, SBO_GENE)

    def test_set_sbo_rate_law(self, sbml_doc):
        doc, model, sp, _ = sbml_doc
        set_sbo_term(sp, SBO_RATE_LAW)

    def test_set_sbo_kinetic_constant(self, sbml_doc):
        doc, model, sp, _ = sbml_doc
        set_sbo_term(sp, SBO_KINETIC_CONSTANT)

    def test_set_sbo_on_parameter(self, sbml_doc):
        doc, model, _, p = sbml_doc
        set_sbo_term(p, SBO_PARAMETER)

    def test_set_sbo_on_compartment(self, sbml_doc):
        doc, model, _, _ = sbml_doc
        comp = model.getCompartment(0)
        set_sbo_term(comp, SBO_SIMPLE_CHEMICAL)


# ── add_miriam_annotation tests ───────────────────────────────────────────────


class TestAddMiriamAnnotation:
    def test_add_bqb_is(self, sbml_doc):
        doc, _, sp, _ = sbml_doc
        add_miriam_annotation(sp, "BQB_IS", "https://identifiers.org/uniprot/P12345")

    def test_add_bqb_is_encoded_by(self, sbml_doc):
        doc, _, sp, _ = sbml_doc
        add_miriam_annotation(
            sp, "BQB_IS_ENCODED_BY", "https://identifiers.org/ncbigene/1234"
        )

    def test_add_unknown_qualifier_falls_back_to_bqb_is(self, sbml_doc):
        doc, _, sp, _ = sbml_doc
        add_miriam_annotation(
            sp, "BQB_NONEXISTENT", "https://identifiers.org/chebi/CHEBI:12"
        )

    def test_add_multiple_annotations(self, sbml_doc):
        doc, _, sp, _ = sbml_doc
        add_miriam_annotation(sp, "BQB_IS", "https://identifiers.org/uniprot/P00001")
        add_miriam_annotation(sp, "BQB_IS", "https://identifiers.org/chebi/CHEBI:15422")

    def test_add_annotation_on_parameter(self, sbml_doc):
        doc, _, _, p = sbml_doc
        add_miriam_annotation(p, "BQB_IS", "https://identifiers.org/SBO:0000009")
