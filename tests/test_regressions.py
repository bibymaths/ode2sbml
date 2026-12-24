"""Regression tests for the defects D1-D9 found in the v0.1.3 audit.

Each test is named after its defect (see .claude/STANDING_ORDER.md §2).
"""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import libsbml
import pandas as pd
import pytest
import yaml

import ode2sbml
from ode2sbml.converters.mathml_utils import astnode_to_formula, formula_to_astnode
from ode2sbml.converters.sbml_writer import model_to_sbml_doc, model_to_sbml_string
from ode2sbml.model import Compartment, EventTrigger, ODEModel, Parameter, RateRule, Species
from tests.helpers import rule_ids, sbml_errors

ROOT = Path(__file__).resolve().parents[1]


def _pyproject() -> dict:
    tomllib = pytest.importorskip("tomllib")  # stdlib from Python 3.11
    return tomllib.loads((ROOT / "pyproject.toml").read_text())


def _find_ast(node: libsbml.ASTNode, ast_type: int) -> bool:
    if node.getType() == ast_type:
        return True
    return any(_find_ast(node.getChild(i), ast_type) for i in range(node.getNumChildren()))


# ---------------------------------------------------------------------------
# D1 — assignment-rule targets must be declared (spec §4.9.3, rule 20901)
# ---------------------------------------------------------------------------


def test_D1_assignment_rule_target_is_declared_parameter():
    """D1, spec §4.9.3 (p. 62) and §4.7.4 (p. 55): an assignment-rule target is declared as a non-constant parameter."""
    m = ode2sbml.from_dict(
        {
            "species": {"S": 1},
            "parameters": {"k": 0.1},
            "assignment_rules": {"v": "k*S"},
            "odes": {"S": "-v"},
        }
    )
    doc = model_to_sbml_doc(m)
    assert sbml_errors(doc) == []
    p = doc.getModel().getParameter("v")
    assert p is not None
    assert p.getConstant() is False
    assert not p.isSetValue()  # value comes from the rule, never invented


def test_D1_rule_target_parameter_left_at_default_constant_becomes_variable():
    m = ODEModel(
        id="m",
        name="m",
        compartments=[Compartment(id="c")],
        species=[Species(id="S", compartment="c", initial_value=1.0)],
        parameters=[Parameter(id="k", value=0.1), Parameter(id="v", value=0.0)],
        rate_rules=[RateRule(variable="S", formula="-v")],
        assignment_rules=[ode2sbml.AssignmentRule(variable="v", formula="k*S")],
    )
    doc = model_to_sbml_doc(m)
    assert sbml_errors(doc) == []
    assert doc.getModel().getParameter("v").getConstant() is False


def test_D1_explicitly_constant_rule_target_is_rejected():
    with pytest.raises(ValueError, match="20903|constant"):
        ODEModel(
            id="m",
            name="m",
            compartments=[Compartment(id="c")],
            species=[],
            parameters=[Parameter(id="v", value=1.0, constant=True)],
            rate_rules=[],
            assignment_rules=[ode2sbml.AssignmentRule(variable="v", formula="2")],
        )


# ---------------------------------------------------------------------------
# D2 — `t` / `time` must become the time csymbol (spec §3.4.6 p. 25, rule 10215)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("tsym", ["t", "time"])
def test_D2_time_symbol_in_event_trigger_is_csymbol(tsym):
    m = ode2sbml.from_dict(
        {
            "species": {"S": 1},
            "parameters": {"k": 0.1},
            "odes": {"S": "-k*S"},
            "events": [{"trigger": f"{tsym} >= 10", "assignments": {"S": "1"}}],
        }
    )
    doc = model_to_sbml_doc(m)
    assert sbml_errors(doc) == []
    trig = doc.getModel().getEvent(0).getTrigger().getMath()
    assert _find_ast(trig, libsbml.AST_NAME_TIME)


def test_D2_time_symbol_in_rate_formula_is_csymbol():
    node = formula_to_astnode("-k*S*t")
    assert _find_ast(node, libsbml.AST_NAME_TIME)
    assert "<ci> t </ci>" not in libsbml.writeMathMLToString(node)


def test_D2_component_named_like_time_symbol_is_rejected():
    with pytest.raises(ValueError, match="time"):
        ode2sbml.from_dict({"species": {"t": 1}, "parameters": {}, "odes": {"t": "1"}})


# ---------------------------------------------------------------------------
# D3 — keep sbml:units on <cn> (spec §3.4.2 p. 22)
# ---------------------------------------------------------------------------


def test_D3_multiplicative_literal_keeps_dimensionless_units():
    """D3, spec §3.4.2 (p. 22): sbml:units on cn is kept; a factor literal is dimensionless."""
    node = formula_to_astnode("2*k*S")
    xml = libsbml.writeMathMLToString(node)
    assert re.search(r'<cn[^>]*sbml:units="dimensionless"[^>]*>\s*2\s*</cn>', xml)


def test_D3_additive_literal_gets_no_invented_units():
    # In `S + 1` the literal carries the units of S, not dimensionless (spec §3.4.12).
    node = formula_to_astnode("S + 1")
    xml = libsbml.writeMathMLToString(node)
    assert "sbml:units" not in xml


def test_D3_no_undeclared_units_warning_for_fully_declared_model():
    """D3, spec §3.4.12 (p. 31): a fully declared model gets no undeclared-units warning (99505)."""
    m = ode2sbml.from_dict(
        {
            "species": {"S": 1.0},
            "parameters": {"k": 0.1},
            "parameter_units": {"k": "per_second"},
            "odes": {"S": "-2*k*S"},
        }
    )
    ids = rule_ids(model_to_sbml_doc(m))
    assert 99505 not in ids


# ---------------------------------------------------------------------------
# D4 — initialConcentration / hasOnlySubstanceUnits semantics (spec §4.6.4-4.6.5 pp. 50-51)
# ---------------------------------------------------------------------------


def test_D4_species_initial_concentration_is_written():
    """D4, spec §4.6.4 (p. 50): initialConcentration is written as such."""
    m = ODEModel(
        id="m",
        name="m",
        compartments=[Compartment(id="c", size=2.0)],
        species=[
            Species(
                id="S",
                compartment="c",
                initial_concentration=0.5,
                has_only_substance_units=False,
            )
        ],
        parameters=[],
        rate_rules=[],
    )
    s = model_to_sbml_doc(m).getModel().getSpecies("S")
    assert s.isSetInitialConcentration() and s.getInitialConcentration() == 0.5
    assert not s.isSetInitialAmount()
    assert s.getHasOnlySubstanceUnits() is False


def test_D4_amount_and_concentration_are_mutually_exclusive():
    with pytest.raises(ValueError, match="20609|initial_amount|initial_concentration"):
        Species(id="S", compartment="c", initial_amount=1.0, initial_concentration=1.0)


def test_D4_convention_b_concentration_species():
    m = ode2sbml.from_dict(
        {
            "species": {"S": {"initial_concentration": 0.5}},
            "parameters": {"k": 0.1},
            "odes": {"S": "-k*S"},
        }
    )
    sp = m.species[0]
    assert sp.initial_concentration == 0.5
    assert sp.has_only_substance_units is False
    assert sbml_errors(model_to_sbml_doc(m)) == []


def test_D4_legacy_initial_value_still_means_amount():
    s = Species(id="S", compartment="c", initial_value=3.0)
    assert s.initial_amount == 3.0
    assert s.initial_value == 3.0


# ---------------------------------------------------------------------------
# D5 — event delay expression and trigger flags (spec §4.12 pp. 79-91)
# ---------------------------------------------------------------------------


def _event_model(ev) -> ODEModel:
    return ODEModel(
        id="m",
        name="m",
        compartments=[Compartment(id="c")],
        species=[Species(id="S", compartment="c", initial_value=1.0)],
        parameters=[Parameter(id="k", value=0.1)],
        rate_rules=[RateRule(variable="S", formula="-k*S")],
        events=[ev],
    )


def test_D5_event_flags_and_delay_expression_are_written():
    """D5, spec §4.12.1-§4.12.4 (pp. 81-84): trigger flags (§4.12.2), useValuesFromTriggerTime and a delay expression are written."""
    ev = ode2sbml.Event(
        id="e1",
        trigger=ode2sbml.Trigger(formula="S < 0.5", persistent=False, initial_value=True),
        delay="2*k",
        priority="1",
        use_values_from_trigger_time=False,
        assignments={"S": "1"},
    )
    doc = model_to_sbml_doc(_event_model(ev))
    assert sbml_errors(doc) == []
    e = doc.getModel().getEvent("e1")
    assert e.getUseValuesFromTriggerTime() is False
    assert e.getTrigger().getPersistent() is False
    assert e.getTrigger().getInitialValue() is True
    assert astnode_to_formula(e.getDelay().getMath()).replace(" ", "") == "2*k"
    assert e.isSetPriority()


def test_D5_legacy_event_trigger_float_delay_still_works():
    """D5, spec §4.12.4 (p. 84): the 0.1 EventTrigger float delay is still accepted."""
    ev = EventTrigger(trigger_formula="t >= 1", assignments={"S": "0"}, delay=2.5)
    doc = model_to_sbml_doc(_event_model(ev))
    assert sbml_errors(doc) == []
    e = doc.getModel().getEvent(0)
    assert libsbml.formulaToL3String(e.getDelay().getMath()) == "2.5"
    # 0.1.x hard-coded values are kept as the defaults
    assert e.getTrigger().getPersistent() is True
    assert e.getTrigger().getInitialValue() is False
    assert e.getUseValuesFromTriggerTime() is True


# ---------------------------------------------------------------------------
# D6 — PEtab parameter scale/bounds; empty measurement table (PEtab v1 parameter table)
# ---------------------------------------------------------------------------


def _petab_model(value: float) -> ODEModel:
    return ODEModel(
        id="m",
        name="m",
        compartments=[Compartment(id="c")],
        species=[Species(id="S", compartment="c", initial_value=1.0)],
        parameters=[Parameter(id="k", value=value)],
        rate_rules=[RateRule(variable="S", formula="-k*S")],
    )


@pytest.mark.parametrize("value", [0.0, -1.0, 1e7])
def test_D6_parameter_scale_and_bounds_contain_nominal(tmp_path, value):
    meas = [{"observableId": "obs_S", "simulationConditionId": "default_condition",
             "time": 1.0, "measurement": 0.5}]
    ode2sbml.write_petab(_petab_model(value), str(tmp_path), measurements=meas)
    df = pd.read_csv(tmp_path / "parameters.tsv", sep="\t").set_index("parameterId")
    row = df.loc["k"]
    assert row["lowerBound"] <= value <= row["upperBound"]
    if value <= 0:
        assert row["parameterScale"] == "lin"


def test_D6_empty_measurement_table_warns(tmp_path):
    with pytest.warns(UserWarning, match="measurement"):
        ode2sbml.write_petab(_petab_model(0.1), str(tmp_path))


# ---------------------------------------------------------------------------
# D7 — packaging metadata and spec references
# ---------------------------------------------------------------------------


def test_D7_classifiers_match_requires_python():
    """Classifiers run without gaps from the requires-python floor (3.12, DEC-022), and CI
    tests exactly those versions."""
    meta = _pyproject()["project"]
    assert meta["requires-python"] == ">=3.12"
    versions = [c.rsplit(":: ", 1)[1] for c in meta["classifiers"]
                if re.match(r"Programming Language :: Python :: 3\.\d+$", c)]
    minors = [int(v.split(".")[1]) for v in versions]
    assert versions[0] == "3.12" and minors == list(range(minors[0], minors[-1] + 1))
    matrix = _wf("ci.yml")["jobs"]["tests"]["strategy"]["matrix"]
    assert matrix["python-version"] == versions


def test_D7_readme_cites_release_2():
    readme = (ROOT / "README.md").read_text()
    assert "PMC6167032" not in readme
    assert "10.1515/jib-2019-0021" in readme


# ---------------------------------------------------------------------------
# D8 — CI triggers and publish gating
# ---------------------------------------------------------------------------


def _wf(name: str) -> dict:
    data = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
    data["on"] = data.pop(True, data.get("on"))  # PyYAML reads `on:` as True
    return data


def test_D8_ci_runs_on_every_push_and_pull_request():
    on = _wf("ci.yml")["on"]
    assert "pull_request" in on
    assert "push" in on and "tags" not in (on["push"] or {})


def test_D8_ci_does_not_checkout_main_or_push_badges():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "ref: main" not in text
    assert "git push" not in text


def test_D8_publish_is_gated_on_tests_for_the_tag():
    wf = _wf("publish.yml")
    jobs = wf["jobs"]
    publish = next(j for j in jobs.values() if any(
        "pypi-publish" in str(s.get("uses", "")) for s in j.get("steps", [])))
    needs = publish.get("needs", [])
    needs = [needs] if isinstance(needs, str) else needs
    assert any("test" in n for n in needs)
    for job in jobs.values():
        for step in job.get("steps", []):
            if "actions/checkout" in str(step.get("uses", "")):
                assert step.get("with", {}).get("ref", "${{ github.ref }}") != "main"


def test_publish_matches_the_pypi_trusted_publisher():
    """PyPI trusts this repository's publish.yml with no GitHub environment (the owner's setting):
    the upload job must run in publish.yml itself, mint an OIDC token, name no environment, and
    also wait for the benchmark."""
    publish = _wf("publish.yml")["jobs"]["publish"]
    assert any("pypa/gh-action-pypi-publish" in str(s.get("uses", "")) for s in publish["steps"])
    assert publish["permissions"]["id-token"] == "write"
    assert "environment" not in publish
    assert set(publish["needs"]) == {"tests", "benchmark"}
    assert not any("password" in s.get("with", {}) for s in publish["steps"])  # OIDC, no API token

# ---------------------------------------------------------------------------
# D9 — dependency floors are real (tested in CI with a lowest-versions constraints file)
# ---------------------------------------------------------------------------


def _floors() -> dict:
    deps = _pyproject()["project"]["dependencies"]
    out = {}
    for d in deps:
        m = re.match(r"([A-Za-z0-9_.-]+)\s*>=\s*([0-9][0-9.]*)", d)
        assert m, f"dependency without a floor: {d}"
        out[m.group(1).lower()] = m.group(2)
    return out


def test_D9_floors_match_lowest_constraints_file():
    path = ROOT / "ci" / "constraints-lowest.txt"
    pins = {}
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            name, ver = line.split("==")
            pins[name.strip().lower()] = ver.strip()
    assert pins == _floors()


def test_no_warning_noise_from_regression_models():
    # The models above must not raise Python warnings during SBML generation.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        model_to_sbml_string(_petab_model(0.1))
