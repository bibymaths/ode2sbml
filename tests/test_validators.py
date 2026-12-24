"""Tests for SBML validators."""

from __future__ import annotations

import libsbml
import pytest

from ode2sbml.validators.sbml_validator import (
    SBMLValidationError,
    validate_sbml_doc,
    validate_sbml_file,
    validate_sbml_string,
)

# Proper L3V2 SBML with full namespace declaration
_VALID_SBML = """<?xml version="1.0" encoding="UTF-8"?>
<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">
  <model id="test_model" name="Test Model">
    <listOfCompartments>
      <compartment id="c1" size="1" constant="true"/>
    </listOfCompartments>
    <listOfSpecies>
      <species id="S1" compartment="c1" initialAmount="1.0"
               hasOnlySubstanceUnits="false"
               boundaryCondition="false" constant="false"/>
    </listOfSpecies>
  </model>
</sbml>"""

_INVALID_SBML = "<not_sbml/>"


class TestValidateSBMLDoc:
    def _make_doc(self):
        reader = libsbml.SBMLReader()
        return reader.readSBMLFromString(_VALID_SBML)

    def test_valid_doc_no_raise(self):
        doc = self._make_doc()
        msgs = validate_sbml_doc(doc, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_returns_list(self):
        doc = self._make_doc()
        result = validate_sbml_doc(doc, raise_on_error=False)
        assert isinstance(result, list)

    def test_invalid_doc_raises(self):
        reader = libsbml.SBMLReader()
        doc = reader.readSBMLFromString(_INVALID_SBML)
        with pytest.raises(SBMLValidationError):
            validate_sbml_doc(doc, raise_on_error=True)

    def test_invalid_doc_no_raise_returns_messages(self):
        reader = libsbml.SBMLReader()
        doc = reader.readSBMLFromString(_INVALID_SBML)
        msgs = validate_sbml_doc(doc, raise_on_error=False)
        assert isinstance(msgs, list)
        assert len(msgs) > 0


class TestValidateSBMLString:
    def test_valid_sbml_no_errors(self):
        msgs = validate_sbml_string(_VALID_SBML, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_invalid_sbml_raises(self):
        with pytest.raises(SBMLValidationError):
            validate_sbml_string(_INVALID_SBML, raise_on_error=True)

    def test_raises_false_returns_messages(self):
        msgs = validate_sbml_string(_INVALID_SBML, raise_on_error=False)
        assert isinstance(msgs, list)
        assert len(msgs) > 0

    def test_returns_list_on_valid(self):
        msgs = validate_sbml_string(_VALID_SBML, raise_on_error=False)
        assert isinstance(msgs, list)


class TestValidateSBMLFile:
    def test_validate_file(self, tmp_path):
        f = tmp_path / "valid.xml"
        f.write_text(_VALID_SBML)
        msgs = validate_sbml_file(str(f), raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_invalid_file_raises(self, tmp_path):
        f = tmp_path / "bad.xml"
        f.write_text(_INVALID_SBML)
        with pytest.raises(SBMLValidationError):
            validate_sbml_file(str(f), raise_on_error=True)

    def test_invalid_file_no_raise(self, tmp_path):
        f = tmp_path / "bad.xml"
        f.write_text(_INVALID_SBML)
        msgs = validate_sbml_file(str(f), raise_on_error=False)
        assert isinstance(msgs, list)

    def test_valid_file_no_raise(self, tmp_path):
        f = tmp_path / "valid.xml"
        f.write_text(_VALID_SBML)
        msgs = validate_sbml_file(str(f), raise_on_error=False)
        assert isinstance(msgs, list)


# ---------------------------------------------------------------------------
# Phase 2h: every check category, strict mode, Appendix B, algebraic loops, rule ids
# ---------------------------------------------------------------------------

from pathlib import Path  # noqa: E402

from ode2sbml.validators.sbml_validator import Diagnostic, diagnose_sbml_doc  # noqa: E402

_SPEC_EXAMPLES = Path(__file__).parent / "fixtures" / "spec_examples"


def _doc(body: str, units: str = 'timeUnits="second" substanceUnits="mole" extentUnits="mole" volumeUnits="litre"'):
    return libsbml.readSBMLFromString(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">'
        f'<model id="m" {units}>{body}</model></sbml>'
    )


def _rule_ids(diags):
    return {d.rule_id for d in diags}


_M = 'xmlns="http://www.w3.org/1998/Math/MathML"'
_PARAMS_XY = (
    "<listOfParameters>"
    '<parameter id="x" value="1" units="dimensionless" constant="false"/>'
    '<parameter id="y" value="1" units="dimensionless" constant="false"/>'
    "</listOfParameters>"
)


class TestCheckCategories:
    def test_diagnostics_carry_rule_id_severity_category_and_line(self):
        diags = diagnose_sbml_doc(libsbml.readSBMLFromString(_INVALID_SBML))
        assert diags and all(isinstance(d, Diagnostic) for d in diags)
        d = diags[0]
        assert isinstance(d.rule_id, int) and d.rule_id > 0
        assert d.severity in {"Info", "Warning", "Error", "Fatal"}
        assert d.category and isinstance(d.line, int) and d.message

    def test_algebraic_loop_is_reported(self):
        """Spec §4.9.5 (p. 64): no algebraic loops; rule 20906 (Appendix A, p. 170)."""
        doc = _doc(
            _PARAMS_XY + "<listOfRules>"
            f'<assignmentRule variable="x"><math {_M}><ci>y</ci></math></assignmentRule>'
            f'<assignmentRule variable="y"><math {_M}><ci>x</ci></math></assignmentRule>'
            "</listOfRules>"
        )
        assert 20906 in _rule_ids(diagnose_sbml_doc(doc))

    def test_overdetermined_model_is_reported(self):
        """Appendix B (p. 175): x is fixed by an assignment rule and an algebraic rule too (10601)."""
        doc = _doc(
            _PARAMS_XY + "<listOfRules>"
            f'<assignmentRule variable="x"><math {_M}><cn>1</cn></math></assignmentRule>'
            f'<algebraicRule><math {_M}><apply><minus/><ci>x</ci><cn>2</cn></apply></math></algebraicRule>'
            "</listOfRules>"
        )
        assert 10601 in _rule_ids(diagnose_sbml_doc(doc))

    def test_spec_fully_determined_example_is_not_overdetermined(self):
        """§8.2.3 (p. 151) is the spec's own fully determined model."""
        doc = libsbml.readSBMLFromFile(str(_SPEC_EXAMPLES / "section_8_2_3.xml"))
        assert 10601 not in _rule_ids(diagnose_sbml_doc(doc))

    def test_unit_consistency_is_checked(self):
        """§3.4.12 (p. 31): second + mole has inconsistent units (rule 10501)."""
        doc = _doc(
            "<listOfParameters>"
            '<parameter id="a" value="1" units="second" constant="true"/>'
            '<parameter id="b" value="1" units="mole" constant="true"/>'
            '<parameter id="c" units="second" constant="false"/>'
            "</listOfParameters><listOfRules>"
            f'<assignmentRule variable="c"><math {_M}><apply><plus/><ci>a</ci><ci>b</ci></apply></math></assignmentRule>'
            "</listOfRules>"
        )
        assert 10501 in _rule_ids(diagnose_sbml_doc(doc))

    def test_modelling_practice_is_checked(self):
        """Modelling-practice category: a parameter without units (80701)."""
        doc = _doc('<listOfParameters><parameter id="k" value="1" constant="true"/></listOfParameters>')
        assert 80701 in _rule_ids(diagnose_sbml_doc(doc))


def test_categories_switched_off_on_the_document_are_switched_back_on():
    """A caller's document may have checks turned off; validation still runs all of them."""
    doc = _doc('<listOfParameters><parameter id="k" value="1" constant="true"/></listOfParameters>')
    for cat in (libsbml.LIBSBML_CAT_MODELING_PRACTICE, libsbml.LIBSBML_CAT_UNITS_CONSISTENCY):
        doc.setConsistencyChecks(cat, False)
    assert 80701 in _rule_ids(diagnose_sbml_doc(doc))


class TestStrictMode:
    _WARNING_ONLY = '<listOfParameters><parameter id="k" value="1" constant="true"/></listOfParameters>'

    def test_warnings_pass_by_default(self):
        msgs = validate_sbml_doc(_doc(self._WARNING_ONLY), raise_on_error=True)
        assert any("80701" in m for m in msgs)

    def test_strict_mode_fails_on_warnings(self):
        with pytest.raises(SBMLValidationError, match="80701"):
            validate_sbml_doc(_doc(self._WARNING_ONLY), raise_on_error=True, strict=True)

    def test_strict_mode_passes_a_clean_document(self):
        clean = '<listOfParameters><parameter id="k" value="1" units="second" constant="true"/></listOfParameters>'
        validate_sbml_doc(_doc(clean), raise_on_error=True, strict=True)

    def test_strict_keyword_on_string_and_file(self, tmp_path):
        xml = libsbml.writeSBMLToString(_doc(self._WARNING_ONLY))
        with pytest.raises(SBMLValidationError):
            validate_sbml_string(xml, strict=True)
        f = tmp_path / "w.xml"
        f.write_text(xml)
        with pytest.raises(SBMLValidationError):
            validate_sbml_file(str(f), strict=True)

    def test_messages_name_the_rule(self):
        msgs = validate_sbml_doc(_doc(self._WARNING_ONLY), raise_on_error=False)
        assert any(m.startswith("[Warning] 80701 ") for m in msgs)
