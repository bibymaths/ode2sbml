"""
ode2sbml — Convert Python ODE systems to SBML (Level 3 Version 2).

Public API
----------
from_function(func, state_vars, param_names, initial_conditions,
              parameter_values, ...)
from_dict(model_dict, ...)
from_sympy(odes, params, inits, ...)
to_sbml(model, filepath)
to_petab(model, outdir, observables, ...)
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

from .converters.petab_writer import write_petab
from .converters.python_emitter import to_python
from .converters.sbml_reader import SBMLReadError, from_sbml
from .converters.sbml_writer import model_to_sbml_string, write_sbml
from .model import (
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Constraint,
    Creator,
    CVTerm,
    Delay,
    Event,
    EventAssignment,
    EventTrigger,
    FunctionDefinition,
    InitialAssignment,
    KineticLaw,
    LocalParameter,
    ModelHistory,
    ModifierSpeciesReference,
    ODEModel,
    Parameter,
    Priority,
    RateRule,
    Reaction,
    Species,
    SpeciesReference,
    Trigger,
    Unit,
    UnitDefinition,
)
from .parser import from_dict, from_function, from_sympy
from .validators.sbml_validator import (
    SBMLValidationError,
    validate_sbml_doc,
    validate_sbml_file,
    validate_sbml_string,
)


def to_sbml(model: ODEModel, filepath: str) -> None:
    """
    Export *model* to an SBML Level 3 Version 2 XML file.

    Parameters
    ----------
    model:
        The :class:`ODEModel` to export.
    filepath:
        Destination path for the SBML ``.xml`` file.
    """
    write_sbml(model, filepath)


def to_petab(
    model: ODEModel,
    outdir: str,
    observables=None,
    measurements=None,
    conditions=None,
    *,
    version: str = "1",
    parameter_options=None,
    experiments=None,
    mapping=None,
) -> str:
    """
    Export *model* as a PEtab bundle to *outdir*.

    ``version="1"`` (default) or ``"2"``; the other keywords are those of
    :func:`ode2sbml.converters.petab_writer.write_petab`.
    Returns the path to the generated ``petab_problem.yaml``.
    """
    return write_petab(
        model,
        outdir,
        observables=observables,
        measurements=measurements,
        conditions=conditions,
        parameter_options=parameter_options,
        version=version,
        experiments=experiments,
        mapping=mapping,
    )


try:
    __version__ = _version("ode2sbml")
except PackageNotFoundError:  # pragma: no cover - running from a source tree
    __version__ = "0+unknown"

__all__ = [
    "__version__",
    # IR classes
    "ODEModel",
    "Compartment",
    "Species",
    "Parameter",
    "RateRule",
    "AssignmentRule",
    "EventTrigger",
    "Event",
    "Trigger",
    "Delay",
    "Priority",
    "EventAssignment",
    "AlgebraicRule",
    "InitialAssignment",
    "Constraint",
    "FunctionDefinition",
    "Unit",
    "UnitDefinition",
    "Reaction",
    "SpeciesReference",
    "ModifierSpeciesReference",
    "KineticLaw",
    "LocalParameter",
    "CVTerm",
    "Creator",
    "ModelHistory",
    # Parsers
    "from_function",
    "from_dict",
    "from_sympy",
    # Reader / emitter
    "from_sbml",
    "to_python",
    "SBMLReadError",
    # Exporters
    "to_sbml",
    "to_petab",
    "write_sbml",
    "model_to_sbml_string",
    "write_petab",
    # Validators
    "validate_sbml_doc",
    "validate_sbml_file",
    "validate_sbml_string",
    "SBMLValidationError",
]
