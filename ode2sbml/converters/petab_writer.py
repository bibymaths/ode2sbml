"""
PEtab bundle writer: ODEModel IR → PEtab v1 bundle.
"""

from __future__ import annotations

import math
import os
import warnings
from typing import Any, Dict, List, Optional

import pandas as pd
import petab.v1 as petab

from ..model import ODEModel
from ..converters.sbml_writer import write_sbml


def write_petab(
    ir: ODEModel,
    outdir: str,
    observables: Optional[Dict[str, Dict[str, Any]]] = None,
    measurements: Optional[List[Dict[str, Any]]] = None,
    conditions: Optional[List[Dict[str, Any]]] = None,
    parameter_options: Optional[Dict[str, Dict[str, Any]]] = None,
) -> str:
    """
    Generate a PEtab bundle from an :class:`~ode2sbml.model.ODEModel`.

    Parameters
    ----------
    ir:
        The ODE model IR.
    outdir:
        Output directory for the PEtab bundle.
    observables:
        Dict mapping observable_id to dict with keys
        ``formula``, ``noise_formula``, ``name`` (all optional except formula).
    measurements:
        List of measurement row dicts (optional).
    conditions:
        List of condition row dicts (optional).
    parameter_options:
        Per-parameter overrides ``{parameter_id: {"scale": "lin"|"log"|"log10",
        "lower": float, "upper": float, "estimate": bool}}``. By default the scale is
        ``log10`` for positive nominal values and ``lin`` otherwise, and the bounds
        are ``[1e-5, 1e5]`` widened by a factor 10 around the nominal value (log
        scales) or ``nominal ± max(1e5, 10·|nominal|)`` (lin). Bounds must contain the
        nominal value.

    Returns
    -------
    str
        Path to the generated ``petab_problem.yaml``.
    """
    os.makedirs(outdir, exist_ok=True)

    # 1. Write SBML model
    sbml_filename = f"{ir.id}.xml"
    sbml_path = os.path.join(outdir, sbml_filename)
    write_sbml(ir, sbml_path)

    # 2. Parameters table
    #    Guard: petab.write_parameter_df rejects an empty DataFrame because
    #    it tries to set 'parameterId' as the index and raises KeyError when
    #    the column does not exist.  Skip entirely when there are no parameters
    #    and pass parameter_file=None to create_problem_yaml below.
    parameters_file: Optional[str] = None
    param_rows = [
        _parameter_row(p.id, p.value, (parameter_options or {}).get(p.id, {}))
        for p in ir.parameters
        # Only constant parameters with a value are free parameters; rule/event
        # targets are model variables (PEtab parameter table, v1 spec).
        if p.constant and p.value is not None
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
        # Default: observe all species
        obs_rows = [
            {
                petab.OBSERVABLE_ID: f"obs_{s.id}",
                petab.OBSERVABLE_NAME: s.id,
                petab.OBSERVABLE_FORMULA: s.id,
                petab.NOISE_FORMULA: "1.0",
                petab.OBSERVABLE_TRANSFORMATION: petab.LIN,
            }
            for s in ir.species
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


def _parameter_row(pid: str, value: float, opts: Dict[str, Any]) -> Dict[str, Any]:
    """One PEtab parameter-table row; fixes D6 (scale and bounds follow the value)."""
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
    if scale == "lin":
        width = max(1e5, 10 * abs(value))
        lower, upper = value - width, value + width
    else:
        lower, upper = min(1e-5, value / 10), max(1e5, value * 10)
    lower = float(opts.get("lower", lower))
    upper = float(opts.get("upper", upper))
    if not (lower <= value <= upper) or math.isnan(value):
        raise ValueError(
            f"parameter '{pid}': nominal value {value} lies outside [{lower}, {upper}]"
        )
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
