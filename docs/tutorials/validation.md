# Validation workflow

Validation runs libSBML's consistency checks with every check category on, and ode2sbml's own
structural checks: overdetermination (spec Appendix B), algebraic loops (§4.9.5) and
overdetermination at events (§8.2.3). Each message names its rule id.

## CLI validation

```bash
ode2sbml validate model.xml
ode2sbml validate --strict model.xml   # warnings fail too
```

A valid file prints a success message. Diagnostics are shown in a table.

## Python validation

```python
import ode2sbml
from ode2sbml.validators.sbml_validator import validate_sbml_file

ir = ode2sbml.from_dict({
    "species": {"x": 1.0},
    "parameters": {"k": {"value": 0.2, "units": "per_second"}},
    "odes": {"x": "-k*x"},
})
ode2sbml.to_sbml(ir, "model.xml")

messages = validate_sbml_file("model.xml", raise_on_error=False)

if messages:
    print("Diagnostics:")
    for message in messages:
        print(message)
else:
    print("Valid SBML")
```

## Validate in memory

```python
from ode2sbml.converters.sbml_writer import model_to_sbml_string
from ode2sbml.validators.sbml_validator import validate_sbml_string

xml = model_to_sbml_string(ir)
messages = validate_sbml_string(xml, raise_on_error=False)
```

!!! flame "CI gate"
    Add SBML validation to CI. A converter that writes XML but fails consistency checks is not production-ready.

## Typical issues

| Symptom | Likely cause | Fix |
|---|---|---|
| Invalid ID | Species or parameter name is not SBML-safe | Use letters, digits, and underscores only; do not start with a digit. |
| Math parse error | Formula uses syntax outside the formula grammar | Use SymPy/SBML-compatible formula strings; see [input conventions](../reference/input-conventions.md). |
| Unit warning 99505 | A literal or a parameter without units | Give parameters units, and literals `units(value, unit)`; see [Units](units.md). |
| Unit warning 105xx | Units are inconsistent | Fix the units of the expression the message names. |
| Missing parameter file in PEtab | Model has no parameters | Expected behavior. Add parameters if required by downstream tooling. |
