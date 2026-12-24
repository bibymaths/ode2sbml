# Prior art

ode2sbml turns ODE models written in Python into SBML Level 3 Version 2 Core and PEtab v1/v2
bundles, and reads SBML back into its model (`from_sbml`) and into Python source (`to_python`).
This page lists the tools closest to that job, what they do differently, and which of them
ode2sbml builds on. Facts are as of the 0.2.0 review (December 2026); each project's own
documentation is the reference.

## Tools ode2sbml builds on

| Project | What it is | How ode2sbml uses it |
|---|---|---|
| [libSBML](https://sbml.org/software/libsbml/) | The SBML reference library (C++, Python bindings) | Writing, reading, consistency checks (all categories), unit checks, L2/L3V1 → L3V2 conversion |
| [sbmlmath](https://github.com/dweindl/sbmlmath) | SymPy ↔ SBML MathML | Reading `<math>` into SymPy |
| [SymPy](https://www.sympy.org) | Computer algebra | The math layer: formulas, canonical forms, printing |
| [libpetab-python](https://github.com/PEtab-dev/libpetab-python) (`petab`) | PEtab reading, writing and linting | v1 tables, and v2 bundles built from `petab.v2` objects; its linter is the test oracle, and its `petab1to2` upgrade defines how v1-style inputs become v2 experiments (DEC-021) |
| [libRoadRunner](https://libroadrunner.org) | SBML simulator | Benchmark only (`[benchmark]` extra): the reference and round-trip simulations |
| [SBML Test Suite](https://github.com/sbmlteam/sbml-test-suite) | Semantic and syntactic test cases | The benchmark ([results](../benchmark.md)) |

## Producing SBML from ODE descriptions

| Project | Input | Output | Difference from ode2sbml |
|---|---|---|---|
| [MOCCASIN](https://github.com/sbmlteam/moccasin) (Gómez et al., *Bioinformatics* 32(12), 2016, [PMC4908318](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4908318/)) | One MATLAB file that defines the ODE function and calls an `odeNN` solver | SBML | MATLAB input; ode2sbml takes Python (a dict, SymPy equations, or a Python function) |
| [yaml2sbml](https://github.com/yaml2sbml-dev/yaml2sbml) ([JOSS, doi:10.21105/joss.03215](https://doi.org/10.21105/joss.03215)) | ODE model in YAML | SBML and PEtab | The closest project in purpose. Input is a YAML file, not Python objects; ode2sbml also reads SBML back and covers events, reactions, units and the rest of L3V2 Core, checked against the test suite |
| [sbmlutils](https://github.com/matthiaskoenig/sbmlutils) | Python objects that mirror SBML components | SBML (with comp, fbc, distrib, layout) | SBML-first: you describe species, reactions and rules. ode2sbml is ODE-first: you write the right-hand sides and it builds the SBML. sbmlutils covers SBML packages; ode2sbml is Core only |
| [SimpleSBML](https://simplesbml.readthedocs.io) ([arXiv:2009.01969](https://arxiv.org/abs/2009.01969)) | Python calls (`addSpecies`, `addReaction`, …) | SBML | A simpler libSBML API, reaction-centred; no ODE-level input, no PEtab |
| [Antimony](https://tellurium.readthedocs.io) / Tellurium | Antimony text language | SBML (and back) | A modelling language with its own syntax; ode2sbml keeps the model in Python |
| [PySB](https://pysb.org) | Rule-based models in Python | SBML, among others | Rule-based (reaction networks generated from rules); ode2sbml takes the ODEs directly |

## Reading SBML into code

libRoadRunner, [AMICI](https://github.com/AMICI-dev/AMICI) (SBML/PEtab to compiled C++ with
sensitivities) and SBMLtoODEjax (SBML to JAX) turn SBML into something to simulate. ode2sbml's
`from_sbml` and `to_python` go the other way to theirs: SBML back into the editable Python model
the user started from. That is mainly how the benchmark checks the writer against the whole test
suite (round trips A, B and C).

## SBML in Rust

The project owner pointed to three Rust crates as possible ways to make the benchmark harness
faster. Our review found:

| Crate | What it is | Status |
|---|---|---|
| [libsbmlsim/sbml-rs](https://github.com/libsbmlsim/sbml-rs) | A partial SBML parser and simulator | No activity since 2021; tested on 24 test-suite cases |
| [carrascomj/rust_sbml](https://github.com/carrascomj/rust_sbml) | A serde-based SBML parser | Aimed at constraint-based (FBC/COBRA) models |
| [EnzymeML/libsbml-rs](https://github.com/EnzymeML/libsbml-rs) | Rust bindings to libSBML's C++ library (LGPL) | Bindings, not a new implementation |

None of them runs the full SBML Test Suite or simulates the whole of L3V2 Core. Most of the
harness's time goes to simulation, not parsing: the whole semantic and syntactic benchmark ran in
about 35 s with 47 worker processes. So the harness keeps libSBML and libRoadRunner.

## What ode2sbml adds

- Three Python input conventions (a dict, SymPy equations, a Python function), all compiling to one
  model of the whole L3V2 Core ([coverage matrix](spec-coverage.md)).
- The reverse path (`from_sbml`, `to_python`), so every test-suite model can be checked by a
  write–simulate round trip, not only by validation.
- Checks libSBML does not make: overdetermination at each event (§8.2.3) and algebraic loops as
  explicit dependency cycles (`validators.structure`), cross-checked against libSBML's 10601/20906
  on every test-suite case.
- PEtab v1 and v2 export from the same model, with both linters as the test oracle.
