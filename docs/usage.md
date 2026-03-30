# Usage Guide

## Overview

`ode2sbml` converts Python ODE systems to SBML Level 3 Version 2 and PEtab bundles.

## Input Conventions

### Convention A: scipy-style function

Define your model as a Python function with signature `f(t, y, p)`:

```python
from ode2sbml import from_function, to_sbml

def sir(t, y, p):
    S, I, R = y
    beta, gamma = p
    dS = -beta * S * I
    dI = beta * S * I - gamma * I
    dR = gamma * I
    return [dS, dI, dR]

model = from_function(
    func=sir,
    state_vars=["S", "I", "R"],
    param_names=["beta", "gamma"],
    initial_conditions={"S": 990.0, "I": 10.0, "R": 0.0},
    parameter_values={"beta": 0.3, "gamma": 0.1},
    model_id="sir_model",
    model_name="SIR Epidemic Model",
    notes="Classic SIR compartmental model for infectious disease.",
)

to_sbml(model, "sir_model.xml")
```

### Convention B: dict-of-formulas

```python
from ode2sbml import from_dict, to_sbml

spec = {
    "species":     {"x": 10.0, "y": 5.0},
    "parameters":  {"alpha": 1.1, "beta": 0.4, "delta": 0.1, "gamma": 0.4},
    "odes": {
        "x": "alpha*x - beta*x*y",
        "y": "-gamma*y + delta*x*y",
    },
    "compartments": {"env": 1.0},
    "assignment_rules": {"total": "x + y"},
    "events": [
        {
            "trigger":     "t >= 10",
            "assignments": {"x": "x * 2"},
            "delay":       0.0,
        }
    ],
}

model = from_dict(spec, model_id="lv", model_name="Lotka-Volterra")
to_sbml(model, "lotka_volterra.xml")
```

### Convention C: SymPy symbolic

```python
import sympy as sp
from ode2sbml import from_sympy, to_sbml

x, y, z = sp.symbols("x y z")
sigma, rho, b = sp.symbols("sigma rho b")

model = from_sympy(
    odes={
        x: sigma * (y - x),
        y: x * (rho - z) - y,
        z: x * y - b * z,
    },
    params={sigma: 10.0, rho: 28.0, b: 8.0 / 3.0},
    inits={x: 0.0, y: 1.0, z: 0.0},
    model_id="lorenz",
    model_name="Lorenz Attractor",
)

to_sbml(model, "lorenz.xml")
```

## PEtab Export

```python
from ode2sbml import from_dict, to_petab

model = from_dict(spec, model_id="lv", model_name="Lotka-Volterra")

yaml_path = to_petab(
    model,
    outdir="petab_bundle/",
    observables={
        "obs_x": {"formula": "x", "noise_formula": "sigma_x"},
        "obs_y": {"formula": "y", "noise_formula": "sigma_y"},
    },
)
```

## Validation

```python
from ode2sbml import validate_sbml_file

messages = validate_sbml_file("lotka_volterra.xml", raise_on_error=True)
# Prints any warnings; raises SBMLValidationError on errors.
```

## CLI

```bash
# Auto-detect and convert
ode2sbml convert lotka_volterra.py --output lv.xml --format sbml

# Export PEtab bundle
ode2sbml convert sir_model.py --output sir_petab/ --format petab

# Validate
ode2sbml validate lv.xml
```

The CLI auto-detects the input convention:

1. If the module has a `model` dict with an `odes` key → Convention B.
2. If the module has an `odes` dict with SymPy Symbol keys → Convention C.
3. If the module has a callable named `model` / `ode` / `f` / `rhs`
   plus `state_vars` and (optionally) `param_names` lists → Convention A.

## JSON Serialisation

The `ODEModel` IR is fully serialisable via Pydantic:

```python
import json
from ode2sbml import ODEModel

json_str = model.to_json()       # → str
model2   = ODEModel.from_json(json_str)  # round-trip
```
