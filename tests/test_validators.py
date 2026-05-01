"""Tests for SBML validators."""

import pytest

from ode2sbml.validators.sbml_validator import (
    SBMLValidationError,
    validate_sbml_string,
    validate_sbml_file,
)


_VALID_SBML = """\
<?xml version="1.0" encoding="UTF-8"?>
<sbml xmlns="http://sbml.org/documents/specifications/level-3/version-2/core/" level="3" version="2">
  <model id="m1" name="m1" timeUnits="second" substanceUnits="mole" volumeUnits="litre"
         extentUnits="mole" lengthUnits="metre" areaUnits="dimensionless">
    <listOfUnitDefinitions>
      <unitDefinition id="time"><listOfUnits><unit kind="second" exponent="1" scale="0" multiplier="1"/></listOfUnits></unitDefinition>
      <unitDefinition id="substance"><listOfUnits><unit kind="mole" exponent="1" scale="0" multiplier="1"/></listOfUnits></unitDefinition>
      <unitDefinition id="volume"><listOfUnits><unit kind="litre" exponent="1" scale="0" multiplier="1"/></listOfUnits></unitDefinition>
    </listOfUnitDefinitions>
    <listOfCompartments>
      <compartment id="cell" spatialDimensions="3" size="1" units="volume" constant="true"/>
    </listOfCompartments>
    <listOfSpecies>
      <species id="x" compartment="cell" initialAmount="1" substanceUnits="substance"
               hasOnlySubstanceUnits="true" boundaryCondition="false" constant="false"/>
    </listOfSpecies>
    <listOfParameters>
      <parameter id="k1" value="0.1" units="dimensionless" constant="true"/>
    </listOfParameters>
    <listOfRules>
      <rateRule variable="x">
        <math xmlns="http://www.w3.org/1998/Math/MathML">
          <apply><times/><cn>-1</cn><ci>k1</ci><ci>x</ci></apply>
        </math>
      </rateRule>
    </listOfRules>
  </model>
</sbml>
"""


class TestValidateSBMLString:
    def test_valid_sbml_no_errors(self):
        msgs = validate_sbml_string(_VALID_SBML, raise_on_error=True)
        errors = [m for m in msgs if "[Error]" in m or "[Fatal]" in m]
        assert len(errors) == 0

    def test_invalid_sbml_raises(self):
        bad_xml = "<notsbml/>"
        with pytest.raises(SBMLValidationError):
            validate_sbml_string(bad_xml, raise_on_error=True)

    def test_raises_false_returns_messages(self):
        bad_xml = "<notsbml/>"
        # Should not raise, just return messages
        msgs = validate_sbml_string(bad_xml, raise_on_error=False)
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
        f.write_text("<notsbml/>")
        with pytest.raises(SBMLValidationError):
            validate_sbml_file(str(f), raise_on_error=True)
