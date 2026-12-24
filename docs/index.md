# ode2sbml

`ode2sbml` converts Python-defined ordinary differential equation systems into standards-compliant SBML and PEtab artifacts.

The package is centered on a small intermediate representation, `ODEModel`, and exposes converters for:

<div class="grid cards" markdown>

-   :material-function-variant: **Python ODE functions**

    Parse scipy-style RHS functions into an SBML-ready model IR.

-   :material-code-json: **Dict-of-formulas models**

    Define species, parameters, ODE formulas, assignment rules, and events as Python dictionaries.

-   :material-sigma: **SymPy symbolic systems**

    Convert symbolic ODE maps directly into SBML rate rules.

-   :material-file-tree: **PEtab bundles**

    Generate SBML, condition, observable, measurement, parameter, and YAML files.

</div>

!!! flame "Core idea"
    Keep scientific model definition in Python, but export interoperable artifacts for simulation, validation, parameter estimation, and exchange.

## Main capabilities

- SBML Level 3 Version 2 XML generation.
- Every SBML L3V2 Core construct: reactions, events, function definitions, units,
  constraints, initial assignments, algebraic rules, notes, annotations and SBO terms
  ([coverage matrix](reference/spec-coverage.md)).
- Reading SBML back (`from_sbml`) and writing it as Python (`to_python`).
- PEtab v1 and v2 bundle generation.
- A benchmark against the SBML Test Suite ([results](benchmark.md)).
- libSBML-based validation.
- SymPy to SBML MathML conversion.
- CLI auto-detection for three Python model conventions.
- Pydantic model IR with JSON round-trip support.

## Installation

```bash
pip install ode2sbml
```

For local development:

```bash
git clone https://github.com/bibymaths/ode2sbml.git
cd ode2sbml
uv sync --extra dev --extra docs
```

!!! tip "Documentation dependencies"
    For this documentation setup, install `mkdocs-material`, `mkdocstrings[python]`, and `mkdocs-autorefs`.

```bash
pip install mkdocs-material "mkdocstrings[python]" mkdocs-autorefs
mkdocs serve
```

## Minimal CLI example

```bash
ode2sbml convert examples/lv.py --output build/lv.xml --format sbml
ode2sbml validate build/lv.xml
```

## Minimal Python example

```python
from ode2sbml import from_dict, to_sbml

model = {
    "species": {"x": 1.0},
    "parameters": {"k": 0.2},
    "odes": {"x": "-k*x"},
}

ir = from_dict(model, model_id="decay", model_name="Exponential decay")
to_sbml(ir, "decay.xml")
```

## Documentation map

Start with [Architecture](architecture.md), then use [CLI](cli.md) for command-line workflows or [Usage](usage.md) for Python API workflows.
