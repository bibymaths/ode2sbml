<p align="center">
  <img src="https://raw.githubusercontent.com/bibymaths/ode2sbml/main/docs/assets/logo.png" width="300" alt="ode2sbml logo">
</p>

**Convert Python ODE systems to SBML (Level 3 Version 2) and PEtab bundles.**

[![CI](https://github.com/bibymaths/ode2sbml/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/bibymaths/ode2sbml/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/ode2sbml.svg)](https://pypi.org/project/ode2sbml/)
[![Python](https://img.shields.io/pypi/pyversions/ode2sbml.svg)](https://pypi.org/project/ode2sbml/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Coverage](https://raw.githubusercontent.com/bibymaths/ode2sbml/main/coverage.svg)](https://github.com/bibymaths/ode2sbml)

`ode2sbml` is a Python package that converts ordinary differential equation (ODE) systems
written in Python into valid [SBML Level 3 Version 2](https://doi.org/10.1515/jib-2019-0021)
files and optionally [PEtab](https://petab.readthedocs.io) bundles for parameter estimation.

---

## [Documentation](https://bibymaths.github.io/ode2sbml/)

---


## Supported SBML Features

| Feature                   | Supported |
|---------------------------|-----------|
| SBML Level 3 Version 2    | ✅        |
| Compartments              | ✅        |
| Species (state variables) | ✅        |
| Parameters                | ✅        |
| Rate rules (ODEs)         | ✅        |
| Assignment rules          | ✅        |
| Events (with triggers)    | ✅        |
| Unit definitions          | ✅        |
| Model notes               | ✅        |
| MathML via sbmlmath       | ✅        |
| libsbml consistency check | ✅        |
| PEtab bundle export       | ✅        |
| JSON serialization (IR)   | ✅        |
| Reactions / stoichiometry | ❌ (use RateRules) |
| Spatial SBML              | ❌        |

---

## References

- [SBML Level 3 Version 2 Core, Release 2 specification](https://doi.org/10.1515/jib-2019-0021)
- [libsbml Python API](https://sbml.org/software/libsbml/)
- [sbmlmath documentation](https://sbmlmath.readthedocs.io)
- [PEtab documentation](https://petab.readthedocs.io)

---

## License

MIT — see [LICENSE](LICENSE).