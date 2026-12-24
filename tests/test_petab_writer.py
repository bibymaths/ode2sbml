"""Tests for PEtab bundle writer."""

from __future__ import annotations

import os

from ode2sbml.converters.petab_writer import write_petab
from ode2sbml.model import Compartment, ODEModel, Parameter, RateRule, Species


def _sir_model():
    return ODEModel(
        id="sir",
        name="SIR Model",
        compartments=[Compartment(id="c1")],
        species=[
            Species(id="S", compartment="c1", initial_value=0.99),
            Species(id="I", compartment="c1", initial_value=0.01),
            Species(id="R", compartment="c1", initial_value=0.0),
        ],
        parameters=[
            Parameter(id="beta", value=0.3),
            Parameter(id="gamma", value=0.1),
        ],
        rate_rules=[
            RateRule(variable="S", formula="-beta*S*I"),
            RateRule(variable="I", formula="beta*S*I - gamma*I"),
            RateRule(variable="R", formula="gamma*I"),
        ],
    )


class TestWritePetab:
    def test_creates_yaml(self, tmp_path):
        yaml_path = write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(yaml_path)
        assert yaml_path.endswith(".yaml")

    def test_creates_sbml_file(self, tmp_path):
        write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(os.path.join(str(tmp_path), "sir.xml"))

    def test_creates_parameters_tsv(self, tmp_path):
        write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(os.path.join(str(tmp_path), "parameters.tsv"))

    def test_creates_conditions_tsv(self, tmp_path):
        write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(os.path.join(str(tmp_path), "conditions.tsv"))

    def test_creates_observables_tsv(self, tmp_path):
        write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(os.path.join(str(tmp_path), "observables.tsv"))

    def test_creates_measurements_tsv(self, tmp_path):
        write_petab(_sir_model(), str(tmp_path))
        assert os.path.isfile(os.path.join(str(tmp_path), "measurements.tsv"))

    def test_custom_observables(self, tmp_path):
        obs = {
            "obs_S": {"formula": "S", "noise_formula": "0.1", "name": "Susceptible"},
            "obs_I": {"formula": "I", "noise_formula": "0.1"},
        }
        yaml_path = write_petab(_sir_model(), str(tmp_path), observables=obs)
        assert os.path.isfile(yaml_path)

    def test_custom_measurements(self, tmp_path):
        import petab.v1 as petab

        meas = [
            {
                petab.OBSERVABLE_ID: "obs_S",
                petab.SIMULATION_CONDITION_ID: "c1",
                petab.TIME: 0.0,
                petab.MEASUREMENT: 0.99,
            }
        ]
        yaml_path = write_petab(_sir_model(), str(tmp_path), measurements=meas)
        assert os.path.isfile(yaml_path)

    def test_custom_conditions_with_id_col(self, tmp_path):
        import petab.v1 as petab

        conds = [{petab.CONDITION_ID: "cond1", "S": 0.5}]
        yaml_path = write_petab(_sir_model(), str(tmp_path), conditions=conds)
        assert os.path.isfile(yaml_path)

    def test_custom_conditions_without_id_col(self, tmp_path):
        conds = [{"S": 0.5, "I": 0.5}]
        yaml_path = write_petab(_sir_model(), str(tmp_path), conditions=conds)
        assert os.path.isfile(yaml_path)

    def test_model_no_parameters(self, tmp_path):
        ir = ODEModel(
            id="trivial",
            name="Trivial",
            compartments=[Compartment(id="c1")],
            species=[Species(id="X", compartment="c1", initial_value=1.0)],
            parameters=[],
            rate_rules=[RateRule(variable="X", formula="-X")],
        )
        yaml_path = write_petab(ir, str(tmp_path))
        assert os.path.isfile(yaml_path)

    def test_outdir_created_if_missing(self, tmp_path):
        new_dir = str(tmp_path / "new_subdir")
        yaml_path = write_petab(_sir_model(), new_dir)
        assert os.path.isdir(new_dir)
        assert os.path.isfile(yaml_path)


def test_petab_version_check_uses_no_deprecated_api():
    """petab 0.7.0 (the v1 floor, DEC-021) deprecates reading `petab.__version__`."""
    import warnings

    from ode2sbml.converters import _petab_v2

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert len(_petab_v2._petab_version()) == 3
