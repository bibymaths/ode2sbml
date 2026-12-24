# Function definitions

A FunctionDefinition names a formula with arguments, which any math in the model can then
call (spec §4.3). Its body may use only its own arguments and other functions. It may not
use model ids, and it may not call itself, directly or through other functions.

```python
import ode2sbml

model = ode2sbml.from_dict({
    "function_definitions": {
        "hill": {"arguments": ["x", "K", "n"], "formula": "x^n/(K^n + x^n)"},
        "activation": {"arguments": ["x"], "formula": "hill(x, 0.5, 2)"},
    },
    "species": {"TF": 1.0, "G": 0.0},
    "parameters": {"vmax": 1.0, "kdeg": 0.1},
    "odes": {"G": "vmax*activation(TF) - kdeg*G"},
})
xml = ode2sbml.model_to_sbml_string(model)
print("<lambda>" in xml)  # True: each body is written as a MathML lambda
```

A call with the wrong number of arguments, a body that uses a model id, and recursion
are refused when the model is built. The error names the rule:

```python
try:
    ode2sbml.from_dict({
        "function_definitions": {"f": {"arguments": ["x"], "formula": "x*kdeg"}},
        "species": {"G": 1.0},
        "parameters": {"kdeg": 0.1},
        "odes": {"G": "-f(G)"},
    })
except ValueError as err:
    print(err)  # ... rule 20304 ...
```

In Convention C, pass `function_definitions=` with the same dict, or a list of
`ode2sbml.FunctionDefinition(id=..., arguments=[...], formula=...)`.
