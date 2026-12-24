"""
PEtab v2 bundle writer, built with :mod:`petab.v2` objects (``ode2sbml[petab2]``).

Called by :func:`ode2sbml.converters.petab_writer.write_petab` with ``version="2"``.
"""

from __future__ import annotations

import math
import os
import warnings
from typing import Any

from ..model import ODEModel

_YAML = "petab_problem.yaml"
_PRIOR_KEYS = {"lower", "upper", "estimate", "prior"}


_MIN_PETAB = (0, 10, 0)
_NEEDS = (
    "write_petab(version='2') needs petab >= 0.10 and scipy: "
    "pip install 'ode2sbml[petab2]'"
)


def _petab_version_string() -> str:
    # from the distribution metadata: petab 0.7 deprecates reading `petab.__version__`
    from importlib.metadata import version

    return version("petab")


def _petab_version() -> tuple[int, ...]:
    return tuple(int(p) for p in _petab_version_string().split(".")[:3] if p.isdigit())


def _import_v2():
    if _petab_version() < _MIN_PETAB:  # older petab.v2 cannot write or read empty tables
        raise ImportError(f"{_NEEDS}; petab {_petab_version_string()} is installed")
    try:
        import petab.v2 as v2
        from petab.v2.models.sbml_model import SbmlModel
    except ImportError as exc:  # pragma: no cover - scipy missing
        raise ImportError(f"{_NEEDS} ({exc})") from exc
    return v2, SbmlModel


def _noise_distribution(obs_id: str, spec: dict[str, Any]) -> str:
    """v1 transformation + noise distribution -> v2 noise distribution."""
    base = spec.get("noise_distribution", "normal")
    transformation = spec.get("transformation", "lin")
    if base.startswith("log-"):
        if transformation != "lin":
            raise ValueError(f"observable '{obs_id}': give either transformation or a log- distribution")
        return base
    if base not in ("normal", "laplace"):
        raise ValueError(f"observable '{obs_id}': unknown noise distribution {base!r}")
    if transformation == "lin":
        return base
    if transformation == "log":
        return f"log-{base}"
    if transformation == "log10":
        raise ValueError(
            f"observable '{obs_id}': PEtab v2 has no log10 noise model; use transformation 'log'"
        )
    raise ValueError(f"observable '{obs_id}': unknown transformation {transformation!r}")


class _Experiments:
    """Experiment ids for v1-style (simulation, preequilibration) condition pairs,
    named and timed as ``petab.v2.petab1to2`` does."""

    def __init__(self, changed: set[str]):
        self.changed = changed  # conditions that change something
        self.ids: dict[tuple[str, str], str] = {}
        self.periods: dict[str, list[tuple[float, str]]] = {}

    def id_for(self, sim: str, preeq: str) -> str:
        key = (sim, preeq)
        if key in self.ids:
            return self.ids[key]
        if (not sim and not preeq) or (not preeq and sim not in self.changed):
            exp_id = ""  # nothing for an experiment to describe
        else:
            base = exp_id = f"experiment__{preeq + '_' if preeq else ''}__{sim}"
            i = 0
            while exp_id in self.periods:
                i += 1
                exp_id = f"{base}_{i}"
            periods = [(-math.inf, preeq)] if preeq else []
            self.periods[exp_id] = [*periods, (0.0, sim)]
        self.ids[key] = exp_id
        return exp_id


def write_v2(
    ir: ODEModel,
    outdir: str,
    sbml_filename: str,
    *,
    observables: dict[str, dict[str, Any]],
    measurements: list[dict[str, Any]] | None,
    conditions: list[dict[str, Any]] | None,
    experiments: list[dict[str, Any]] | None,
    mapping: dict[str, str] | None,
    parameters: list[tuple[str, float, dict[str, Any]]],
) -> str:
    v2, SbmlModel = _import_v2()  # noqa: N806
    C = v2.C  # noqa: N806
    problem = v2.Problem()
    problem.model = SbmlModel.from_file(os.path.join(outdir, sbml_filename), model_id=ir.id)
    problem.model.rel_path = sbml_filename

    # Conditions: wide rows in, long format (one change per target) out.
    changed = set()
    for i, row in enumerate(conditions or []):
        row = dict(row)
        cid = row.pop(C.CONDITION_ID, f"cond_{i}")
        row.pop("conditionName", None)  # v2 conditions have no name
        problem.add_condition(cid, **row)
        if row:
            changed.add(cid)

    # Experiments: given, or derived from v1-style measurement rows.
    derived = _Experiments(changed)
    meas_rows = []
    for row in measurements or []:
        row = dict(row)
        sim = row.pop("simulationConditionId", None)
        preeq = row.pop("preequilibrationConditionId", None)
        if sim is not None or preeq is not None:
            if C.EXPERIMENT_ID in row:
                raise ValueError("measurement rows give either experimentId or v1 condition ids, not both")
            if experiments:
                raise ValueError("v1-style measurement rows are converted to experiments; "
                                 "do not pass experiments as well")
            row[C.EXPERIMENT_ID] = derived.id_for(sim or "", preeq or "")
        meas_rows.append(row)
    if experiments:
        grouped: dict[str, list[tuple[float, str]]] = {}
        for row in experiments:
            grouped.setdefault(row[C.EXPERIMENT_ID], []).append(
                (float(row[C.TIME]), row[C.CONDITION_ID])
            )
    else:
        grouped = derived.periods
    for exp_id, periods in grouped.items():
        args = []
        for time, cond in sorted(periods, key=lambda p: p[0]):
            args += [time, cond]
        problem.add_experiment(exp_id, *args)

    for obs_id, spec in observables.items():
        problem.add_observable(
            obs_id,
            spec.get("formula", obs_id),
            noise_formula=spec.get("noise_formula", "1.0"),
            noise_distribution=_noise_distribution(obs_id, spec),
            name=spec.get("name"),
        )

    for row in meas_rows:
        problem.add_measurement(
            row[C.OBSERVABLE_ID],
            time=float(row[C.TIME]),
            measurement=float(row[C.MEASUREMENT]),
            experiment_id=row.get(C.EXPERIMENT_ID) or None,
            observable_parameters=row.get(C.OBSERVABLE_PARAMETERS),
            noise_parameters=row.get(C.NOISE_PARAMETERS),
        )

    for pid, value, opts in parameters:
        _add_parameter(problem, pid, value, opts)

    for petab_id, model_id in (mapping or {}).items():
        problem.add_mapping(petab_id, model_id)

    if not problem.parameter_tables:  # v2 requires a parameter table, even an empty one
        problem.parameter_tables = [v2.ParameterTable([])]
    if not meas_rows:
        warnings.warn(
            "write_petab: no measurements given; writing an empty measurement table "
            "template. The bundle is not lint-clean until measurements are added.",
            UserWarning,
            stacklevel=3,
        )
        problem.measurement_tables = [v2.MeasurementTable([])]

    for tables, name in (
        (problem.condition_tables, "conditions.tsv"),
        (problem.experiment_tables, "experiments.tsv"),
        (problem.observable_tables, "observables.tsv"),
        (problem.measurement_tables, "measurements.tsv"),
        (problem.parameter_tables, "parameters.tsv"),
        (problem.mapping_tables, "mapping.tsv"),
    ):
        for table in tables:
            always = name in ("measurements.tsv", "parameters.tsv")
            table.rel_path = name if (table.elements or always) else None
    problem.config = v2.ProblemConfig(format_version="2.0.0", filepath=_YAML)
    problem.to_files(outdir)
    return os.path.join(outdir, _YAML)


def _add_parameter(problem, pid: str, value: float, opts: dict[str, Any]) -> None:
    from .petab_writer import _bounds

    if "scale" in opts:
        raise ValueError(
            f"parameter_options['{pid}']: PEtab v2 has no parameter scale; set a prior "
            "such as ('log-normal', [mu, sigma]) instead"
        )
    unknown = set(opts) - _PRIOR_KEYS
    if unknown:
        raise ValueError(f"parameter_options['{pid}']: unknown keys {sorted(unknown)}")
    lower, upper = _bounds(pid, value, opts, log_scale=value > 0)
    kwargs: dict[str, Any] = {}
    if "prior" in opts:
        dist, pars = opts["prior"]
        kwargs = {"prior_dist": dist, "prior_pars": list(pars)}
    problem.add_parameter(
        pid,
        estimate=bool(opts.get("estimate", True)),
        nominal_value=value,
        lb=lower,
        ub=upper,
        **kwargs,
    )
