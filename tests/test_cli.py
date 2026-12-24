"""Tests for CLI commands using Click test runner."""

from __future__ import annotations

import os
import textwrap

import pytest
from click.testing import CliRunner

from ode2sbml.cli import cli

_VALID_SBML = """<?xml version="1.0" encoding="UTF-8"?>
<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">
  <model id="m">
    <listOfCompartments>
      <compartment id="c1" size="1" constant="true"/>
    </listOfCompartments>
  </model>
</sbml>"""


def _assert_cli_success(result):
    assert result.exit_code == 0, (
        f"exit_code={result.exit_code}\n"
        f"output:\n{result.output}\n"
        f"exception={result.exception!r}"
    )


@pytest.fixture()
def runner():
    return CliRunner()


@pytest.fixture()
def dict_model_file(tmp_path):
    content = textwrap.dedent("""
    model = {
        "id": "sir",
        "name": "SIR",
        "odes": {"S": "-beta*S*I", "I": "beta*S*I - gamma*I", "R": "gamma*I"},
        "parameters": {"beta": 0.3, "gamma": 0.1},
        "initial_conditions": {"S": 0.99, "I": 0.01, "R": 0.0},
        "compartments": {"c1": 1.0},
    }
    """)
    f = tmp_path / "sir_model.py"
    f.write_text(content)
    return str(f)


@pytest.fixture()
def valid_sbml_file(tmp_path):
    f = tmp_path / "valid.xml"
    f.write_text(_VALID_SBML)
    return str(f)


class TestCLIHelp:
    def test_root_help(self, runner):
        result = runner.invoke(cli, ["--help"])
        _assert_cli_success(result)
        assert "convert" in result.output
        assert "validate" in result.output

    def test_convert_help(self, runner):
        result = runner.invoke(cli, ["convert", "--help"])
        _assert_cli_success(result)
        assert "--output" in result.output or "-o" in result.output

    def test_validate_help(self, runner):
        result = runner.invoke(cli, ["validate", "--help"])
        _assert_cli_success(result)


class TestConvertCommand:
    def test_convert_to_sbml(self, runner, dict_model_file, tmp_path):
        out = str(tmp_path / "out.xml")
        result = runner.invoke(
            cli, ["convert", dict_model_file, "-o", out, "-f", "sbml"]
        )
        _assert_cli_success(result)
        assert os.path.isfile(out)

    def test_convert_default_format_is_sbml(self, runner, dict_model_file, tmp_path):
        out = str(tmp_path / "out.xml")
        result = runner.invoke(cli, ["convert", dict_model_file, "-o", out])
        _assert_cli_success(result)
        assert os.path.isfile(out)

    def test_convert_no_detectable_model_exits_nonzero(self, runner, tmp_path):
        bad = tmp_path / "no_model.py"
        bad.write_text("x = 42\n")
        out = str(tmp_path / "out.xml")
        result = runner.invoke(cli, ["convert", str(bad), "-o", out])
        assert result.exit_code != 0

    def test_convert_convention_a_function(self, runner, tmp_path):
        content = textwrap.dedent("""
        state_vars = ["x", "y"]
        param_names = ["a", "b"]
        initial_conditions = {"x": 1.0, "y": 1.0}
        parameter_values = {"a": 0.5, "b": 0.1}

        def model(t, y, a, b):
            x, y_ = y
            dxdt = a * x
            dydt = -b * y_
            return [dxdt, dydt]
        """)
        f = tmp_path / "conv_a.py"
        f.write_text(content)
        out = str(tmp_path / "out.xml")
        result = runner.invoke(cli, ["convert", str(f), "-o", out, "-f", "sbml"])
        _assert_cli_success(result)


class TestValidateCommand:
    def test_validate_valid_file(self, runner, valid_sbml_file):
        result = runner.invoke(cli, ["validate", valid_sbml_file])
        _assert_cli_success(result)
        assert "valid" in result.output.lower() or "0 issues" in result.output

    def test_validate_invalid_file(self, runner, tmp_path):
        f = tmp_path / "bad.xml"
        f.write_text("<not_sbml/>")
        result = runner.invoke(cli, ["validate", str(f)])
        assert result.exit_code == 1

    def test_validate_file_with_warnings(self, runner, valid_sbml_file):
        result = runner.invoke(cli, ["validate", valid_sbml_file])
        _assert_cli_success(result)


_WARNING_ONLY_SBML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">'
    '<model id="m" timeUnits="second"><listOfParameters>'
    '<parameter id="k" value="1" constant="true"/>'  # no units: modelling-practice warning 80701
    "</listOfParameters></model></sbml>"
)


class TestValidateRuleIdsAndStrict:
    """Phase 2h: the CLI names each finding's validation rule and has a strict mode."""

    def test_findings_show_their_rule_id(self, runner, tmp_path):
        f = tmp_path / "w.xml"
        f.write_text(_WARNING_ONLY_SBML)
        result = runner.invoke(cli, ["validate", str(f)])
        _assert_cli_success(result)
        assert "80701" in result.output

    def test_strict_fails_on_warnings(self, runner, tmp_path):
        f = tmp_path / "w.xml"
        f.write_text(_WARNING_ONLY_SBML)
        result = runner.invoke(cli, ["validate", "--strict", str(f)])
        assert result.exit_code == 1
        assert "80701" in result.output

    def test_strict_passes_a_clean_file(self, runner, tmp_path):
        f = tmp_path / "ok.xml"
        f.write_text(_WARNING_ONLY_SBML.replace('constant="true"/>', 'units="second" constant="true"/>'))
        result = runner.invoke(cli, ["validate", "--strict", str(f)])
        _assert_cli_success(result)


class TestConvertNewInputs:
    def test_reactions_only_dict_is_detected(self, runner, tmp_path):
        src = tmp_path / "rxn.py"
        src.write_text(
            "model = {\n"
            "    'species': {'A': 1.0, 'B': 0.0},\n"
            "    'parameters': {'k': 0.2},\n"
            "    'reactions': {'r': {'reactants': {'A': 1}, 'products': {'B': 1}, 'kinetic_law': 'k*A*cell'}},\n"
            "}\n"
        )
        out = tmp_path / "rxn.xml"
        result = runner.invoke(cli, ["convert", str(src), "-o", str(out)])
        _assert_cli_success(result)
        assert "<reaction" in out.read_text()

    def test_to_python_output_converts(self, runner, tmp_path):
        import ode2sbml

        ir = ode2sbml.from_dict({"species": {"x": 1.0}, "parameters": {"a": 2.0}, "odes": {"x": "-a*x"}})
        for conv in ("B", "C"):
            src = tmp_path / f"gen_{conv}.py"
            src.write_text(ode2sbml.to_python(ir, convention=conv))
            out = tmp_path / f"gen_{conv}.xml"
            result = runner.invoke(cli, ["convert", str(src), "-o", str(out)])
            _assert_cli_success(result)
            assert 'id="x"' in out.read_text()


class TestConvertPetabVersion:
    def test_default_is_v1(self, runner, dict_model_file, tmp_path):
        import yaml

        out = tmp_path / "bundle"
        r = runner.invoke(cli, ["convert", dict_model_file, "-o", str(out), "-f", "petab"])
        assert r.exit_code == 0, r.output
        assert yaml.safe_load(open(out / "petab_problem.yaml"))["format_version"] == 1

    def test_petab_version_2(self, runner, dict_model_file, tmp_path):
        pytest.importorskip("petab.v2")
        from ode2sbml.converters._petab_v2 import _MIN_PETAB, _petab_version

        if _petab_version() < _MIN_PETAB:
            pytest.skip("needs petab >= 0.10")
        import yaml

        out = tmp_path / "bundle"
        r = runner.invoke(cli, ["convert", dict_model_file, "-o", str(out), "-f", "petab", "--petab-version", "2"])
        assert r.exit_code == 0, r.output
        assert yaml.safe_load(open(out / "petab_problem.yaml"))["format_version"] == "2.0.0"

    def test_petab_version_needs_petab_format(self, runner, dict_model_file, tmp_path):
        r = runner.invoke(cli, ["convert", dict_model_file, "-o", str(tmp_path / "o.xml"), "--petab-version", "2"])
        assert r.exit_code != 0 and "--petab-version applies to --format petab" in r.output
