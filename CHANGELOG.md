# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.1.0] - 2024-01-01

### Added
- Initial release of `ode2sbml`.
- Three input conventions for ODE systems:
  - Convention A: scipy-style Python function (`from_function`)
  - Convention B: dict-of-formulas (`from_dict`)
  - Convention C: SymPy symbolic system (`from_sympy`)
- SBML Level 3 Version 2 writer using `python-libsbml`.
- Full MathML conversion pipeline via `sbmlmath` (SymPy ↔ SBML-MathML).
- SBML consistency validation via `libsbml`.
- PEtab v1 bundle export (`to_petab`) including:
  - `model.xml`, `parameters.tsv`, `conditions.tsv`,
    `observables.tsv`, `measurements.tsv`, `petab_problem.yaml`.
- Pydantic v2-based `ODEModel` IR with JSON serialisation.
- Click CLI (`ode2sbml convert` / `ode2sbml validate`) with Rich output.
- Support for `AssignmentRule` (algebraic intermediates).
- Support for `EventTrigger` (pulse dosing, threshold crossings).
- Standard SBML unit definitions (time, substance, volume, concentration, rate).
- pytest test suite covering model IR, SBML writer, MathML utils, and validators.
- GitHub Actions CI on Python 3.9, 3.10, 3.11, 3.12.
