"""
PEtab bundle writer: ODEModel IR → PEtab v1 (default) or v2 bundle.
"""

from __future__ import annotations

import math
import os
import warnings
from typing import Any

import pandas as pd
import petab.v1 as petab

from ..converters.sbml_writer import write_sbml
from ..model import ODEModel


def write_petab(
    ir: ODEModel,
    outdir: str,
    observables: dict[str, dict[str, Any]] | None = None,
    measurements: list[dict[str, Any]] | None = None,
    conditions: list[dict[str, Any]] | None = None,
    parameter_options: dict[str, dict[str, Any]] | None = None,
    *,
    version: str = "1",
    experiments: list[dict[str, Any]] | None = None,
    mapping: dict[str, str] | None = None,
) -> str:
    """
    Generate a PEtab bundle from an :class:`~ode2sbml.model.ODEModel`.

    ``version="1"`` (the default in 0.2; it may change in a later release) writes a
    PEtab v1 bundle; ``version="2"`` writes a PEtab v2 bundle (``format_version:
    2.0.0``), built with :mod:`petab.v2` objects (``pip install ode2sbml[petab2]``).

    Parameters
    ----------
    ir:
        The ODE model IR.
    outdir:
        Output directory for the PEtab bundle.
    observables:
        Dict mapping observable_id to dict with keys
        ``formula``, ``noise_formula``, ``name`` (all optional except formula),
        ``transformation`` (``lin``/``log``/``log10``) and ``noise_distribution``
        (``normal``/``laplace``). In v2, ``log`` gives the ``log-normal`` /
        ``log-laplace`` distribution; ``log10`` has no v2 equivalent.
    measurements:
        List of measurement row dicts (optional), keyed by ``observableId``,
        ``time``, ``measurement`` and, in v1, ``simulationConditionId`` (and
        ``preequilibrationConditionId``). In v2, rows are keyed by ``experimentId``;
        v1-style rows are accepted and turned into experiments exactly as
        ``petab.v2.petab1to2`` does.
    conditions:
        List of condition row dicts (optional), wide format in both versions:
        ``{"conditionId": "c1", "k": 0.5}``. v2 writes them in long format (one
        ``targetId``/``targetValue`` row per change). Model parameters a condition
        sets are left out of the parameter table, as both versions require.
    experiments:
        v2 only. Rows ``{"experimentId", "time", "conditionId"}``; several rows with
        one ``experimentId`` are its periods. Derived from v1-style measurements when
        left out.
    mapping:
        v2 only. ``{petab_id: model_id}`` rows for the mapping table.
    parameter_options:
        Per-parameter overrides ``{parameter_id: {"scale": "lin"|"log"|"log10",
        "lower": float, "upper": float, "estimate": bool}}``. By default the scale is
        ``log10`` for positive nominal values and ``lin`` otherwise, and the bounds
        are ``[1e-5, 1e5]`` widened by a factor 10 around the nominal value (log
        scales) or ``nominal ± max(1e5, 10·|nominal|)`` (lin). Bounds must contain the
        nominal value. In v2 there is no ``scale``; ``"prior": (distribution,
        parameters)``, e.g. ``("log-normal", [mu, sigma])``, sets a v2 prior.

    Returns
    -------
    str
        Path to the generated ``petab_problem.yaml``.
    """
    if version not in ("1", "2"):
        raise ValueError(f"write_petab: unknown PEtab version {version!r} (use '1' or '2')")
    if version == "1":
        for name, given in (("experiments", experiments), ("mapping", mapping)):
            if given:
                raise ValueError(f"write_petab: {name} are PEtab v2 only (version='2')")
    os.makedirs(outdir, exist_ok=True)

    # 1. Write SBML model
    sbml_filename = f"{ir.id}.xml"
    sbml_path = os.path.join(outdir, sbml_filename)
    write_sbml(ir, sbml_path)

    targets = _condition_targets(conditions)
    if version == "2":
        from ._petab_v2 import write_v2

        return write_v2(
            ir, outdir, sbml_filename,
            observables=observables if observables else _default_observables(ir),
            measurements=measurements, conditions=conditions, experiments=experiments,
            mapping=mapping,
            parameters=[
                (p.id, p.value, (parameter_options or {}).get(p.id, {}))
                for p in _free_parameters(ir, targets)
            ],
        )

    # 2. Parameters table
    #    Guard: petab.write_parameter_df rejects an empty DataFrame because
    #    it tries to set 'parameterId' as the index and raises KeyError when
    #    the column does not exist.  Skip entirely when there are no parameters
    #    and pass parameter_file=None to create_problem_yaml below.
    parameters_file: str | None = None
    param_rows = [
        _parameter_row(p.id, p.value, (parameter_options or {}).get(p.id, {}))
        for p in _free_parameters(ir, targets)
    ]
    if param_rows:
        parameters_df = pd.DataFrame(param_rows).set_index(petab.PARAMETER_ID)
        parameters_file = os.path.join(outdir, "parameters.tsv")
        petab.write_parameter_df(parameters_df, parameters_file)

    # 3. Conditions table
    if conditions:
        cond_df = pd.DataFrame(conditions)
        if petab.CONDITION_ID not in cond_df.columns:
            cond_df.insert(
                0, petab.CONDITION_ID, [f"cond_{i}" for i in range(len(cond_df))]
            )
    else:
        cond_df = pd.DataFrame({petab.CONDITION_ID: ["default_condition"]})
    if petab.CONDITION_ID in cond_df.columns:
        cond_df = cond_df.set_index(petab.CONDITION_ID)
    conditions_file = os.path.join(outdir, "conditions.tsv")
    petab.write_condition_df(cond_df, conditions_file)

    # 4. Observables table
    if observables:
        obs_rows = []
        for obs_id, obs_spec in observables.items():
            obs_rows.append(
                {
                    petab.OBSERVABLE_ID: obs_id,
                    petab.OBSERVABLE_NAME: obs_spec.get("name", obs_id),
                    petab.OBSERVABLE_FORMULA: obs_spec.get("formula", obs_id),
                    petab.NOISE_FORMULA: obs_spec.get("noise_formula", "1.0"),
                    petab.OBSERVABLE_TRANSFORMATION: obs_spec.get(
                        "transformation", petab.LIN
                    ),
                }
            )
        obs_df = pd.DataFrame(obs_rows).set_index(petab.OBSERVABLE_ID)
    else:
        obs_rows = [
            {
                petab.OBSERVABLE_ID: obs_id,
                petab.OBSERVABLE_NAME: spec["name"],
                petab.OBSERVABLE_FORMULA: spec["formula"],
                petab.NOISE_FORMULA: spec["noise_formula"],
                petab.OBSERVABLE_TRANSFORMATION: petab.LIN,
            }
            for obs_id, spec in _default_observables(ir).items()
        ]
        obs_df = pd.DataFrame(obs_rows).set_index(petab.OBSERVABLE_ID)
    observables_file = os.path.join(outdir, "observables.tsv")
    petab.write_observable_df(obs_df, observables_file)

    # 5. Measurements table
    if measurements:
        meas_df = pd.DataFrame(measurements)
    else:
        warnings.warn(
            "write_petab: no measurements given; writing an empty measurement table "
            "template. The bundle is not lint-clean until measurements are added.",
            UserWarning,
            stacklevel=2,
        )
        meas_df = pd.DataFrame(
            columns=[
                petab.OBSERVABLE_ID,
                petab.SIMULATION_CONDITION_ID,
                petab.TIME,
                petab.MEASUREMENT,
            ]
        )
    measurements_file = os.path.join(outdir, "measurements.tsv")
    petab.write_measurement_df(meas_df, measurements_file)

    # 6. YAML manifest
    yaml_file = os.path.join(outdir, "petab_problem.yaml")
    petab.create_problem_yaml(
        sbml_files=[sbml_filename],
        condition_files=["conditions.tsv"],
        measurement_files=["measurements.tsv"],
        parameter_file="parameters.tsv" if parameters_file else None,
        observable_files=["observables.tsv"],
        yaml_file=yaml_file,
        relative_paths=False,
    )

    return yaml_file


_SCALES = {"lin": petab.LIN, "log": petab.LOG, "log10": petab.LOG10}


def _condition_targets(conditions: list[dict[str, Any]] | None) -> set[str]:
    return {k for row in conditions or [] for k in row} - {petab.CONDITION_ID, petab.CONDITION_NAME}


def _free_parameters(ir: ODEModel, condition_targets: set[str]):
    # Only constant parameters with a value are free parameters; rule/event targets are
    # model variables, and a parameter a condition sets must not be listed (v1 and v2).
    return [
        p for p in ir.parameters
        if p.constant and p.value is not None and p.id not in condition_targets
    ]


def _default_observables(ir: ODEModel) -> dict[str, dict[str, Any]]:
    """Default: observe every species, noise 1."""
    return {f"obs_{s.id}": {"name": s.id, "formula": s.id, "noise_formula": "1.0"} for s in ir.species}


def _bounds(pid: str, value: float, opts: dict[str, Any], log_scale: bool) -> tuple[float, float]:
    """Default bounds follow the value (fixes D6) and must contain it."""
    if log_scale:
        lower, upper = min(1e-5, value / 10), max(1e5, value * 10)
    else:
        width = max(1e5, 10 * abs(value))
        lower, upper = value - width, value + width
    lower = float(opts.get("lower", lower))
    upper = float(opts.get("upper", upper))
    if not (lower <= value <= upper) or math.isnan(value):
        raise ValueError(
            f"parameter '{pid}': nominal value {value} lies outside [{lower}, {upper}]"
        )
    return lower, upper


def _parameter_row(pid: str, value: float, opts: dict[str, Any]) -> dict[str, Any]:
    """One PEtab parameter-table row; fixes D6 (scale and bounds follow the value)."""
    if "prior" in opts:
        raise ValueError(f"parameter_options['{pid}']: 'prior' is written for PEtab v2 only (version='2')")
    unknown = set(opts) - {"scale", "lower", "upper", "estimate"}
    if unknown:
        raise ValueError(f"parameter_options['{pid}']: unknown keys {sorted(unknown)}")
    scale = opts.get("scale") or ("log10" if value > 0 else "lin")
    if scale not in _SCALES:
        raise ValueError(f"parameter '{pid}': unknown scale '{scale}'")
    if scale != "lin" and value <= 0:
        raise ValueError(
            f"parameter '{pid}': nominal value {value} is not positive, so it cannot "
            f"use scale '{scale}'"
        )
    lower, upper = _bounds(pid, value, opts, log_scale=scale != "lin")
    if scale != "lin" and lower <= 0:
        raise ValueError(f"parameter '{pid}': lower bound must be > 0 on scale '{scale}'")
    return {
        petab.PARAMETER_ID: pid,
        petab.PARAMETER_NAME: pid,
        petab.PARAMETER_SCALE: _SCALES[scale],
        petab.LOWER_BOUND: lower,
        petab.UPPER_BOUND: upper,
        petab.NOMINAL_VALUE: value,
        petab.ESTIMATE: int(bool(opts.get("estimate", True))),
    }
