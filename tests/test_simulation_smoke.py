"""Optional smoke test (standing order §7): AMICI and pyPESTO import and simulate the PEtab
v1 and v2 bundles ode2sbml writes.

Needs AMICI and pyPESTO, which are not on conda-forge and need a C++ build; the pixi
environment provides them: ``pixi run smoke``. Skipped elsewhere.
"""

from __future__ import annotations

import numpy as np
import pytest

amici = pytest.importorskip("amici")
pypesto_petab = pytest.importorskip("pypesto.petab")
pytest.importorskip("petab.v2")

import petab.v1 as v1  # noqa: E402
import petab.v2 as v2  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402

from ode2sbml.converters.petab_writer import write_petab  # noqa: E402

from .test_petab_lint import CONDS, OBS, _meas  # noqa: E402
from .test_petab_writer import _sir_model  # noqa: E402

pytestmark = pytest.mark.smoke

EXPERIMENTS = [
    {"experimentId": "e_high", "time": 0, "conditionId": "c_high"},
    {"experimentId": "e_low", "time": 0, "conditionId": "c_low"},
]


@pytest.fixture(scope="module")
def bundles(tmp_path_factory):
    root = tmp_path_factory.mktemp("smoke")
    y1 = write_petab(_sir_model(), str(root / "v1"), observables=OBS, measurements=_meas(), conditions=CONDS)
    y2 = write_petab(_sir_model(), str(root / "v2"), observables=OBS, conditions=CONDS,
                     measurements=_meas("experimentId", ("e_high", "e_low")), experiments=EXPERIMENTS,
                     version="2")
    return root, y1, y2


def _sir_I(beta, t):
    """I(t) for the SIR model of _sir_model (gamma 0.1), solved independently with SciPy."""
    def rhs(_, u):
        s, i, _r = u
        return [-beta * s * i, beta * s * i - 0.1 * i, 0.1 * i]

    sol = solve_ivp(rhs, (0, max(t)), [0.99, 0.01, 0.0], t_eval=t, rtol=1e-10, atol=1e-12)
    return sol.y[1]


@pytest.fixture(scope="module")
def v1_result(bundles):
    from amici.importers.petab.v1 import import_petab_problem
    from amici.sim.sundials.petab.v1 import rdatas_to_simulation_df, simulate_petab

    root, y1, _ = bundles
    problem = v1.Problem.from_yaml(y1)
    model = import_petab_problem(problem, root / "amici_v1", model_name="sir_v1")
    ret = simulate_petab(problem, amici_model=model)
    sim = rdatas_to_simulation_df(ret["rdatas"], model, problem.measurement_df)
    return ret["llh"], sim


def test_amici_simulates_the_v1_bundle_correctly(v1_result):
    llh, sim = v1_result
    assert np.isfinite(llh)
    for cond, beta in (("c_high", 0.5), ("c_low", 0.2)):
        rows = sim[sim["simulationConditionId"] == cond].sort_values("time")
        np.testing.assert_allclose(rows["simulation"], _sir_I(beta, rows["time"].to_numpy()), rtol=1e-5)


def test_amici_gives_the_v2_bundle_the_same_likelihood(bundles, v1_result):
    from amici.importers.petab import PetabImporter

    root, _, y2 = bundles
    importer = PetabImporter(v2.Problem.from_yaml(y2), output_dir=root / "amici_v2", module_name="sir_v2")
    result = importer.create_simulator().simulate()
    assert result.llh == pytest.approx(v1_result[0], rel=1e-6)


def test_pypesto_objective_is_the_negative_log_likelihood(bundles, v1_result):
    root, y1, _ = bundles
    petab_problem = v1.Problem.from_yaml(y1)
    importer = pypesto_petab.PetabImporter(petab_problem, output_folder=str(root / "pypesto_v1"),
                                           model_name="sir_pypesto")
    problem = importer.create_problem()
    assert [problem.x_names[i] for i in problem.x_free_indices] == petab_problem.x_free_ids
    x = np.asarray(petab_problem.x_nominal_free_scaled)
    assert problem.objective(x) == pytest.approx(-v1_result[0], rel=1e-6)
