## [0.2.0] - 2026-12-24

### 🚀 Features

- Full SBML L3V2 Core IR, csymbol-aware math layer and complete writer
- Add from_sbml reader for SBML L3V2 Core (Phase 2d)
- *(parser)* Declare every Core construct through Conventions B and C
- *(benchmark)* SBML Test Suite 3.5.0 round-trip benchmark (Phase 3)
- To_python emitter, Convention A time argument, input-conventions reference
- *(validators)* All check categories, strict mode, Appendix B and loop checks, rule ids
- *(benchmark)* Syntactic suite stage, structural equivalence, scheduled CI job
- *(petab)* PEtab v2 export with write_petab(version="2"); v1 condition-target fix
- *(parser)* Implicit compartment gets SBO:0000410; spec-citing tests for §4-§8

### 🐛 Bug Fixes

- Choose PEtab parameter scale and bounds from the nominal value (D6)
- *(math)* Keep constants, rem/quotient and real-valued math exact in round trips
- *(reader)* Keep RDF verbatim unless the IR models all of it
- *(math)* Quotient is integer-valued, so floor(quotient(e, 1)) no longer exhausts evalf
- *(structure)* A concentration depends on its compartment in the algebraic-loop check
- *(benchmark)* Count 'pass (identical SBML)' in the round-trip B/C bar; regenerate report
- *(python_emitter)* Pass validated_data to get_default, as pydantic 2.10 requires
- Optional ids on rules, initial and event assignments; duplicate local ids; empty max/min
- *(ir)* RateOf of an algebraic-rule variable (10224) or of a concentration species with an assigned compartment (10225)
- *(ir)* A model with species but no compartment reports rule 20204
- *(reader)* Refuse max/min with no arguments instead of reading -oo/oo
- *(emitter)* No pydantic deprecation warning from to_python
- *(build)* The sdist and the wheel contain the package; track test fixtures
- *(benchmark)* Seed libroadrunner before loading, so t0 delayed events fire once
- *(petab)* Read the petab version from its metadata, not petab.__version__

### 📚 Documentation

- Update README with revised badges, improved logo, and updated documentation links
- Add standing order, SBML L3V2 Rel 2 spec, coverage matrix and decision log
- Log decisions DEC-006 to DEC-010
- Log DEC-011 to DEC-016 and update STATUS
- Record py3.10 floor test result in STATUS
- Benchmark page in nav, libsbml 15-digit limitation (DEC-017), upstream issue draft
- STATUS for session 3 (2e-2h done)
- Prior art (MOCCASIN, yaml2sbml, sbmlutils, SimpleSBML, Antimony, PySB, Rust crates)
- STATUS for session 4 (Phases 3-5 done)
- STATUS after the Python 3.12+ move
- CITATION.cff and .zenodo.json describe 0.2 and cite verified references; requirements.txt for Python >= 3.12
- *(matrix)* Every L3V2 row done or out of scope, with spec-citing tests
- Tutorials for every Core topic, migration note, README from the matrix
- Zensical site, brand marks, workflows and community files (DEC-025)

### 🎨 Styling

- Pin ruff rule set (py310 target) and apply autofixes

### 📦 Build

- Python >= 3.12; develop, document and benchmark on 3.15 (DEC-022)
- Python-libsbml >= 5.22.0 (DEC-024)

### 🧪 Testing

- Golden tests for the L3V2 Rel 2 worked examples (§7.1-7.14, §8.2.3)
- *(math)* Property tests evaluate in NumPy and avoid SymPy's constant-comparison bug
- *(math)* Deterministic property-test filters; expect the 15-digit written form
- *(math)* Expect large integers at 15 digits; evaluate Mod and floats exactly
- *(petab)* AMICI/pyPESTO smoke test for the v1 and v2 bundles, in a pixi environment
- *(ci)* Publish job matches the PyPI trusted publisher (OIDC, no environment)
- *(benchmark)* Spec semantics by SBML Test Suite tag
- *(benchmark)* Fixed random seed for simulations (DEC-023)

### ⚙️ Miscellaneous Tasks

- Update changelog for version 0.1.3 release
- Test every push/PR on py3.10-3.13 and gate publishing on tests (D8)
- Correct classifiers, refresh and test dependency floors (D7, D9)
- *(benchmark)* Run the SBML Test Suite benchmark on pull requests that touch the code
## [0.1.3] - 2026-05-01

### ⚙️ Miscellaneous Tasks

- Add git-cliff config for changelog generation
- Update coverage badge [skip ci]
- Update release pipeline, improve asset inclusion, and bump version to 0.1.3
## [0.1.2] - 2026-05-01

### 🎨 Styling

- Format code for consistency and readability; add missing newlines

### 🧪 Testing

- Add unit tests for annotations, CLI, MathML utilities, and PEtab writer

### ⚙️ Miscellaneous Tasks

- Update CI workflow, add coverage badge, and bump version to 0.1.2
## [0.1.1] - 2026-03-31

### ⚙️ Miscellaneous Tasks

- Add citation metadata files, PyPI publish workflow, and PyPI badge; bump version to 0.1.1
## [0.1.0] - 2026-03-31

### 🚀 Features

- Implement complete ode2sbml package

### 🐛 Bug Fixes

- Address PR review comments — SId validation, XML escaping, pandas dep, regex _sub, spurious AR filter, Convention A tests

### ⚙️ Miscellaneous Tasks

- Update Python version requirements and CI configuration; add validation script
- Add unit handling for model parameters and species
