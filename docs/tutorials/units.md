# Units

SBML does not convert units (spec §3.4.13). It records them, so tools can check that
an expression is consistent. ode2sbml declares the units a model uses, and libsbml checks
them when you validate.

## Model units and units on components

```python
import ode2sbml

model = ode2sbml.from_dict({
    "units": {"time": "second", "substance": "mole", "volume": "litre", "extent": "mole"},
    "unit_definitions": {
        "per_minute": [{"kind": "second", "exponent": -1, "multiplier": 60}],
        "nanomolar": [{"kind": "mole", "scale": -9}, {"kind": "litre", "exponent": -1}],
    },
    "compartments": {"cell": {"size": 1e-12, "units": "litre"}},
    "species": {"P": {"initial_concentration": 50.0, "units": "mole"}},
    "parameters": {"k": {"value": 0.2, "units": "per_minute"},
                   "Kd": {"value": 10.0, "units": "nanomolar"}},
    "rate_rules": {"P": "-k*P"},
})
messages = ode2sbml.validate_sbml_string(ode2sbml.model_to_sbml_string(model))
```

A Unit is `(multiplier × 10^scale × kind)^exponent` (spec §4.4.3). `kind` must be one of the
base units of Table 2 (`second`, `mole`, `litre`, `metre`, `item`, `avogadro`, `dimensionless`,
…). Only unit definitions the model uses are written (spec §4.4.4).

## Units on numbers

A literal in a formula has no units, so libsbml cannot check an expression that contains one.
It reports warning 99505 instead. `units(value, unit)` gives the literal units, and it is
written as `<cn sbml:units="…">` (spec §3.4.2):

```python
model = ode2sbml.from_dict({
    "species": {"x": 1.0},
    "parameters": {"k": {"value": 0.1, "units": "per_second"}},
    "rate_rules": {"x": "-k*(x - units(0.5, mole))"},
})
print('sbml:units="mole"' in ode2sbml.model_to_sbml_string(model))  # True
```

A literal that is a factor (`2*k*S`) is written as dimensionless.

## The 0.1 unit names

The names `substance`, `volume`, `time`, `concentration`, `rate`, `per_second` and
`per_mole_per_second` still work. They are written as unit definitions when a model uses them.
