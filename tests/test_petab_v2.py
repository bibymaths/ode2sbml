"""PEtab v2 bundles (``write_petab(version="2")``) pass libpetab-python's linter and
round-trip through ``petab.v2.Problem.from_yaml`` (standing order §7). Needs the
``[petab2]`` extra (petab >= 0.10, scipy)."""

from __future__ import annotations

import warnings

import pandas as pd
import pytest
import yaml

from ode2sbml.converters.petab_writer import write_petab
from ode2sbml.model import (
    Compartment,
    KineticLaw,
    LocalParameter,
    ODEModel,
    Reaction,
    Species,
    SpeciesReference,
)

from .test_petab_lint import CONDS, OBS, _meas
from .test_petab_writer import _sir_model

v2 = pytest.importorskip("petab.v2")


def _v2(tmp_path, **kw):
    kw.setdefault("observables", OBS)
    kw.setdefault("conditions", CONDS)
    kw.setdefault("measurements", _meas("experimentId", ("e_high", "e_low")))
    kw.setdefault("experiments", [
        {"experimentId": "e_high", "time": 0, "conditionId": "c_high"},
        {"experimentId": "e_low", "time": 0, "conditionId": "c_low"},
    ])
    y = write_petab(_sir_model(), str(tmp_path), version="2", **kw)
    return y, v2.Problem.from_yaml(y)


def _local_parameter_model():
    return ODEModel(
        id="m",
        compartments=[Compartment(id="c", size=1.0)],
        species=[Species(id="A", compartment="c", initial_value=1.0)],
        reactions=[Reaction(
            id="r1", reactants=[SpeciesReference(species="A", stoichiometry=1.0)],
            kinetic_law=KineticLaw(formula="k*A", local_parameters=[LocalParameter(id="k", value=0.5)]),
        )],
    )


def _lint(y):
    return [str(r) for r in v2.lint_problem(y)]


class TestV2:
    def test_yaml_is_format_2_with_model_files(self, tmp_path):
        y, _ = _v2(tmp_path)
        cfg = yaml.safe_load(open(y))
        assert cfg["format_version"] == "2.0.0"
        assert cfg["model_files"] == {"sir": {"location": "sir.xml", "language": "sbml"}}

    def test_bundle_lints_clean(self, tmp_path):
        y, _ = _v2(tmp_path)
        assert _lint(y) == []

    def test_condition_table_is_long_format(self, tmp_path):
        y, p = _v2(tmp_path)
        df = pd.read_csv(tmp_path / "conditions.tsv", sep="\t")
        assert list(df.columns[:3]) == ["conditionId", "targetId", "targetValue"]
        assert {(c.id, ch.target_id, float(ch.target_value)) for c in p.conditions for ch in c.changes} == {
            ("c_high", "beta", 0.5), ("c_low", "beta", 0.2)}

    def test_experiments_and_measurements_keyed_by_experiment(self, tmp_path):
        y, p = _v2(tmp_path)
        assert {e.id: [(float(per.time), per.condition_ids) for per in e.periods] for e in p.experiments} == {
            "e_high": [(0.0, ["c_high"])], "e_low": [(0.0, ["c_low"])]}
        assert sorted({m.experiment_id for m in p.measurements}) == ["e_high", "e_low"]
        assert "simulationConditionId" not in pd.read_csv(tmp_path / "measurements.tsv", sep="\t").columns

    def test_condition_targets_are_not_free_parameters(self, tmp_path):
        _, p = _v2(tmp_path)
        assert [x.id for x in p.parameters] == ["gamma"]

    def test_v1_style_measurements_become_experiments(self, tmp_path):
        """simulationConditionId / preequilibrationConditionId pairs become experiments,
        named and timed as petab.v2.petab1to2 does (preequilibration period at -inf)."""
        meas = _meas()
        meas[0]["preequilibrationConditionId"] = "c_low"
        y, p = _v2(tmp_path, measurements=meas, experiments=None)
        periods = {e.id: [(float(per.time), per.condition_ids) for per in e.periods] for e in p.experiments}
        assert periods == {
            "experiment____c_high": [(0.0, ["c_high"])],
            "experiment____c_low": [(0.0, ["c_low"])],
            "experiment__c_low___c_high": [(float("-inf"), ["c_low"]), (0.0, ["c_high"])],
        }
        assert sorted(m.experiment_id for m in p.measurements) == [
            "experiment____c_high", "experiment____c_low", "experiment____c_low", "experiment__c_low___c_high"]
        assert _lint(y) == []

    def test_matches_petabs_own_v1_to_v2_upgrade(self, tmp_path):
        from petab.v2.petab1to2 import petab1to2

        meas = _meas()
        meas[0]["preequilibrationConditionId"] = "c_low"
        y1 = write_petab(_sir_model(), str(tmp_path / "v1"), observables=OBS, measurements=meas, conditions=CONDS)
        petab1to2(y1, tmp_path / "up")
        up = v2.Problem.from_yaml(tmp_path / "up" / "petab_problem.yaml")
        _, ours = _v2(tmp_path / "v2", measurements=meas, experiments=None)

        def key(p):
            return (
                {e.id: [(float(q.time), q.condition_ids) for q in e.periods] for e in p.experiments},
                {(c.id, ch.target_id, float(ch.target_value)) for c in p.conditions for ch in c.changes},
                sorted((m.observable_id, m.experiment_id, float(m.time), float(m.measurement)) for m in p.measurements),
            )

        assert key(ours) == key(up)

    def test_without_conditions_measurements_need_no_experiment(self, tmp_path):
        y, p = _v2(tmp_path, conditions=None, experiments=None,
                   measurements=[{"observableId": "obs_I", "time": 1.0, "measurement": 0.02}])
        assert p.conditions == [] and p.experiments == []
        assert _lint(y) == []

    def test_noise_distribution_from_v1_transformation(self, tmp_path):
        obs = {"obs_I": {"formula": "I", "noise_formula": "0.1", "transformation": "log"},
               "obs_S": {"formula": "S", "noise_formula": "0.1", "noise_distribution": "laplace"}}
        meas = _meas("experimentId", ("e_high",)) + [
            {"observableId": "obs_S", "experimentId": "e_high", "time": 1.0, "measurement": 0.9}]
        y, p = _v2(tmp_path, observables=obs, measurements=meas)
        assert {o.id: o.noise_distribution.value for o in p.observables} == {"obs_I": "log-normal",
                                                                             "obs_S": "laplace"}
        with pytest.raises(ValueError, match="log10"):
            _v2(tmp_path / "x", observables={"o": {"formula": "I", "transformation": "log10"}})

    def test_priors(self, tmp_path):
        pytest.importorskip("scipy")  # petab validates prior parameters with scipy
        y, p = _v2(tmp_path, parameter_options={"gamma": {"prior": ("log-normal", [-2.3, 1.0]),
                                                          "lower": 1e-3, "upper": 10}})
        (gamma,) = p.parameters
        assert str(getattr(gamma.prior_distribution, "value", gamma.prior_distribution)) == "log-normal"
        assert [float(v) for v in gamma.prior_parameters] == [-2.3, 1.0]
        assert (float(gamma.lb), float(gamma.ub), float(gamma.nominal_value)) == (1e-3, 10.0, 0.1)
        assert _lint(y) == []

    def test_scale_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match="no parameter scale"):
            _v2(tmp_path, parameter_options={"gamma": {"scale": "log10"}})

    def test_mapping_table(self, tmp_path):
        """The mapping table names model entities whose ids are not PEtab ids, such as a
        reaction's local parameter (petab refuses to alias a valid id)."""
        y = write_petab(_local_parameter_model(), str(tmp_path), version="2",
                        observables={"o": {"formula": "A", "noise_formula": "0.1"}},
                        measurements=[{"observableId": "o", "time": 1.0, "measurement": 0.5}],
                        mapping={"r1_k": "r1.k"})
        p = v2.Problem.from_yaml(y)
        assert [(m.petab_id, m.model_id) for m in p.mappings] == [("r1_k", "r1.k")]
        assert yaml.safe_load(open(y))["mapping_files"] == ["mapping.tsv"]
        assert _lint(y) == []

    def test_model_without_free_parameters_has_an_empty_parameter_table(self, tmp_path):
        """v2 requires a parameter table even when it has no rows."""
        y = write_petab(_local_parameter_model(), str(tmp_path), version="2",
                        observables={"o": {"formula": "A", "noise_formula": "0.1"}},
                        measurements=[{"observableId": "o", "time": 1.0, "measurement": 0.5}])
        assert yaml.safe_load(open(y))["parameter_files"] == ["parameters.tsv"]
        assert v2.Problem.from_yaml(y).parameters == []
        assert _lint(y) == []

    def test_empty_measurements_warn_and_write_a_template(self, tmp_path):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            y = write_petab(_sir_model(), str(tmp_path), version="2")
        assert any("not lint-clean" in str(x.message) for x in w)
        df = pd.read_csv(tmp_path / "measurements.tsv", sep="\t")
        assert df.empty and {"observableId", "experimentId", "time", "measurement"} <= set(df.columns)
        assert yaml.safe_load(open(y))["format_version"] == "2.0.0"


def test_to_petab_passes_the_version_and_v2_options(tmp_path):
    from ode2sbml import to_petab

    y = to_petab(_sir_model(), str(tmp_path), observables=OBS, measurements=_meas(), conditions=CONDS,
                 version="2", parameter_options={"gamma": {"lower": 1e-3, "upper": 10}})
    p = v2.Problem.from_yaml(y)
    assert yaml.safe_load(open(y))["format_version"] == "2.0.0"
    assert [(x.id, float(x.lb)) for x in p.parameters] == [("gamma", 1e-3)]
    assert _lint(y) == []


def test_tutorial_examples_lint_clean(tmp_path, monkeypatch):
    """docs/tutorials/petab.md: both Python examples run and pass the linters."""
    import re
    from pathlib import Path

    import petab.v1 as v1

    text = (Path(__file__).parents[1] / "docs" / "tutorials" / "petab.md").read_text()
    blocks = re.findall(r"```python\n(.*?)```", text, re.S)
    monkeypatch.chdir(tmp_path)
    ns: dict = {}
    exec(blocks[0], ns)  # noqa: S102 - the repository's own documentation
    assert not v1.lint_problem(v1.Problem.from_yaml(ns["yaml_path"]))
    exec(blocks[1], ns)  # noqa: S102
    assert _lint(ns["yaml_path"]) == []
