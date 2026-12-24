<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bibymaths/ode2sbml/main/docs/assets/brand/wordmark-dark.svg">
    <img alt="ode2sbml" src="https://raw.githubusercontent.com/bibymaths/ode2sbml/main/docs/assets/brand/wordmark-light.svg" width="620">
  </picture>
</p>

[![CI](https://github.com/bibymaths/ode2sbml/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/bibymaths/ode2sbml/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/ode2sbml.svg)](https://pypi.org/project/ode2sbml/)
[![Python](https://img.shields.io/pypi/pyversions/ode2sbml.svg)](https://pypi.org/project/ode2sbml/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Coverage](https://raw.githubusercontent.com/bibymaths/ode2sbml/main/coverage.svg)](https://github.com/bibymaths/ode2sbml)

<!-- --8<-- [start:body] -->
**Convert Python ODE models to SBML Level 3 Version 2 and PEtab, and read SBML back.**

`ode2sbml` turns models written in Python into valid
[SBML Level 3 Version 2 Core](https://doi.org/10.1515/jib-2019-0021) files and
[PEtab](https://petab.readthedocs.io) v1 or v2 bundles for parameter estimation. A model can be
a SciPy-style right-hand-side function, a dict of formulas, or SymPy expressions. All three become
one Pydantic model (`ODEModel`), which is also what `from_sbml` gives you when it reads SBML.

Documentation: <https://bibymaths.github.io/ode2sbml/>

## Install

```bash
pip install ode2sbml                 # Python >= 3.12
pip install "ode2sbml[petab2]"       # PEtab v2 export
pip install "ode2sbml[benchmark]"    # libroadrunner, to simulate and to run the benchmark
```

## Quick start

```python
import ode2sbml

model = ode2sbml.from_dict({
    "id": "conversion",
    "species": {"S": 10.0, "P": 0.0},
    "parameters": {"k": {"value": 0.1, "units": "per_second"}},
    "reactions": {"R": {"reactants": {"S": 1}, "products": {"P": 1}, "kinetic_law": "k*S"}},
})
ode2sbml.to_sbml(model, "conversion.xml")
ode2sbml.validate_sbml_file("conversion.xml")   # raises SBMLValidationError on any error
again = ode2sbml.from_sbml("conversion.xml")    # back into the same IR
print(ode2sbml.to_python(again))                # as Python source
```

From the command line, with a model in a Python file:

```bash
cat > decay.py <<'EOF'
model = {"species": {"x": 1.0}, "parameters": {"k": {"value": 0.2, "units": "per_second"}}, "odes": {"x": "-k*x"}}
EOF
ode2sbml convert decay.py --output decay.xml
ode2sbml validate decay.xml
ode2sbml convert decay.py --output decay_petab --format petab
```

## SBML L3V2 Core coverage

Each row summarises sections of the [coverage matrix](https://bibymaths.github.io/ode2sbml/reference/spec-coverage/). There,
every construct has its own row and names the tests that cite its spec section.
`tests/test_readme.py` checks that this table agrees with the matrix.

| Feature | Spec | Status |
|---|---|---|
| Data types, identifiers, `name`/`metaid`/`sboTerm`/notes/annotation on every component | §3.1, §3.2, §3.3.1 | ✅ |
| SBML Level 3 packages (`comp`, `fbc`, …) | §3.3.3 | ⛔ Core only; package documents are refused |
| MathML: every L3V2 operator, `time`/`avogadro`/`delay`/`rateOf` csymbols, units on numbers | §3.4 | ✅ |
| Document: level, version, one model; L1/L2/L3V1 input converted on read | §4.1 | ✅ / ⛔ notes and annotations on the `<sbml>` element itself are dropped (reported) |
| Model attributes: units, conversion factor, history | §4.2 | ✅ |
| Function definitions | §4.3 | ✅ |
| Unit definitions | §4.4 | ✅ |
| Compartments, including non-3D | §4.5 | ✅ |
| Species: amounts and concentrations, boundary and constant species, conversion factors | §4.6 | ✅ |
| Parameters | §4.7 | ✅ |
| Initial assignments | §4.8 | ✅ |
| Assignment, rate and algebraic rules; loop and overdetermination checks | §4.9 | ✅ |
| Constraints | §4.10 | ✅ |
| Reactions: kinetic laws, local parameters, modifiers, variable stoichiometry | §4.11 | ✅ |
| Events: trigger flags, delay expressions, priorities | §4.12 | ✅ |
| SBO terms on every class | §5 | ✅ |
| RDF annotations and model history | §6 | ✅ / ⛔ nested annotations are kept verbatim, not modelled |
| The spec's worked examples | §7 | ✅ |
| Recommended practices: ids, `constant`, units, compartment sizes | §8 | ✅ |
| Validation rules; overdetermination | App. A, App. B | ✅ |
| Units with variable stoichiometry | App. C | ✅ |

Beyond the spec:

- **Reading SBML.** `from_sbml` reads any SBML Core document into the IR, and `to_python`
  writes the IR as Python.
- **PEtab v1 and v2.** Both bundles lint clean with libpetab.
- **Validation.** `ode2sbml validate` turns on every libsbml check category, names each rule
  id, and has a `--strict` mode.
- **Benchmark.** Every in-scope case of the [SBML Test Suite](https://github.com/sbmlteam/sbml-test-suite)
  is simulated with libroadrunner before and after a round trip through ode2sbml.
  [Results](https://bibymaths.github.io/ode2sbml/benchmark/).

Upgrading from 0.1? See the [migration note](https://bibymaths.github.io/ode2sbml/migration/).

## References

- M. Hucka et al., *The Systems Biology Markup Language (SBML): Language Specification for Level 3
  Version 2 Core Release 2*, J. Integr. Bioinform. 16(2), 2019.
  [doi:10.1515/jib-2019-0021](https://doi.org/10.1515/jib-2019-0021)
- [libsbml Python API](https://sbml.org/software/libsbml/)
- [sbmlmath documentation](https://sbmlmath.readthedocs.io)
- [PEtab documentation](https://petab.readthedocs.io)

<!-- --8<-- [end:body] -->

## License

MIT — see [LICENSE](https://github.com/bibymaths/ode2sbml/blob/main/LICENSE).
