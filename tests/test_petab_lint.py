"""PEtab v1 bundles pass libpetab-python's linter and round-trip through
``petab.v1.Problem.from_yaml`` (standing order §7). v2: test_petab_v2.py."""

from __future__ import annotations

import petab.v1 as v1
import pytest
import yaml

from ode2sbml.converters.petab_writer import write_petab

from .test_petab_writer import _sir_model

OBS = {"obs_I": {"formula": "I", "noise_formula": "0.1", "name": "infected"}}
CONDS = [{"conditionId": "c_high", "beta": 0.5}, {"conditionId": "c_low", "beta": 0.2}]


def _meas(cond_key="simulationConditionId", conds=("c_high", "c_low")):
    return [
        {"observableId": "obs_I", cond_key: c, "time": t, "measurement": 0.01 + t / 100}
        for c in conds
        for t in (1.0, 2.0)
    ]


def _v1_lint_clean(yaml_path) -> bool:
    return not v1.lint_problem(v1.Problem.from_yaml(yaml_path))


class TestV1:
    def test_bundle_lints_clean(self, tmp_path):
        y = write_petab(_sir_model(), str(tmp_path), observables=OBS, measurements=_meas(),
                        conditions=CONDS)
        assert _v1_lint_clean(y)

    def test_condition_targets_are_not_free_parameters(self, tmp_path):
        """PEtab v1 parameter table: a model parameter a condition sets must not be listed."""
        y = write_petab(_sir_model(), str(tmp_path), observables=OBS, measurements=_meas(),
                        conditions=CONDS)
        p = v1.Problem.from_yaml(y)
        assert "beta" not in p.parameter_df.index and "gamma" in p.parameter_df.index

    def test_round_trips_through_from_yaml(self, tmp_path):
        y = write_petab(_sir_model(), str(tmp_path), observables=OBS, measurements=_meas(),
                        conditions=CONDS)
        p = v1.Problem.from_yaml(y)
        assert len(p.measurement_df) == 4
        assert list(p.condition_df.index) == ["c_high", "c_low"]
        assert list(p.observable_df.index) == ["obs_I"]
        assert p.sbml_model.getId() == "sir"

    def test_default_without_version_is_v1(self, tmp_path):
        y = write_petab(_sir_model(), str(tmp_path), observables=OBS, measurements=_meas(conds=("default_condition",)))
        assert yaml.safe_load(open(y))["format_version"] == 1

    def test_v2_only_options_are_refused(self, tmp_path):
        with pytest.raises(ValueError, match="version='2'"):
            write_petab(_sir_model(), str(tmp_path), experiments=[{"experimentId": "e", "time": 0}])
        with pytest.raises(ValueError, match="version='2'"):
            write_petab(_sir_model(), str(tmp_path), mapping={"x": "beta"})
        with pytest.raises(ValueError, match="prior"):
            write_petab(_sir_model(), str(tmp_path), parameter_options={"gamma": {"prior": ("normal", [0, 1])}})

    def test_unknown_version(self, tmp_path):
        with pytest.raises(ValueError, match="version"):
            write_petab(_sir_model(), str(tmp_path), version="3")


def test_v2_on_an_old_petab_says_what_it_needs(tmp_path, monkeypatch):
    """DEC-021: petab < 0.10 cannot write a v2 bundle that lints; refuse, do not write one."""
    from ode2sbml.converters import _petab_v2

    monkeypatch.setattr(_petab_v2, "_petab_version_string", lambda: "0.9.0")
    with pytest.raises(ImportError, match=r"petab >= 0\.10.*petab 0\.9\.0 is installed"):
        write_petab(_sir_model(), str(tmp_path), version="2", observables=OBS, measurements=_meas())
