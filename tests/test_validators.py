"""Tests for SBML validators."""

from __future__ import annotations

import pytest
import libsbml

from ode2sbml.validators.sbml_validator import (
    SBMLValidationError,
    validate_sbml_doc,
    validate_sbml_string,
    validate_sbml_file,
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
