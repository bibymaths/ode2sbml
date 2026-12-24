# Reading SBML: `from_sbml` and `to_python`

`from_sbml` reads an SBML document into the same `ODEModel` the parsers build. You can then
inspect it, change it, write it again, export it to PEtab, or turn it into Python source.

## Read, change, write

```python
import ode2sbml

source = ode2sbml.model_to_sbml_string(ode2sbml.from_dict({
    "species": {"S": 1.0, "P": 0.0},
    "parameters": {"k": 0.3},
    "reactions": {"conv": {"reactants": {"S": 1}, "products": {"P": 1}, "kinetic_law": "k*S"}},
}))

model = ode2sbml.from_sbml(source)          # an XML string or a path
print([s.id for s in model.species])        # ['S', 'P']
model.parameters[0].value = 0.5
ode2sbml.to_sbml(model, "changed.xml")
```

Reading and writing again gives the same document: the SBML Test Suite benchmark does this
for every in-scope case (see [Benchmark](../benchmark.md)).

## Other levels and versions

Documents in Level 1, Level 2 or L3V1 are converted to L3V2 with libsbml's converter. Ask for
the report to see what the conversion changed:

```python
model, report = ode2sbml.from_sbml("changed.xml", return_report=True)
print(report.source_level, report.source_version, report.converted)  # 3 2 False
```

ode2sbml covers SBML Core only. A document that uses a Level 3 package (`comp`, `fbc`, …) is
refused with an `SBMLReadError` that names the package. Notes or annotations on the `<sbml>`
element itself have no place in the IR: they are dropped and listed in `report.messages`.

## From SBML to Python source

`to_python` writes Python that rebuilds the model, in Convention B (a dict for `from_dict`)
or Convention C (SymPy for `from_sympy`). Running the source defines `model`:

```python
code = ode2sbml.to_python(model, convention="B")
namespace = {}
exec(code, namespace)
assert namespace["model"].model_dump() == model.model_dump()
```

The CLI converts such a file back, because a module that defines an `ODEModel` called `model`
is accepted as input:

```bash
python -c "import ode2sbml; print(ode2sbml.to_python(ode2sbml.from_sbml('changed.xml')))" > changed.py
ode2sbml convert changed.py --output again.xml --format sbml
```
