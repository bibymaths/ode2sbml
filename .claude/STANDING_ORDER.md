# STANDING ORDER — ode2sbml: finish SBML L3V2 Core coverage, benchmark against the SBML Test Suite, release v0.2.0

> Place this file at `.claude/STANDING_ORDER.md` in `bibymaths/ode2sbml` and add one line to `CLAUDE.md`:
> "Read `.claude/STANDING_ORDER.md` and `STATUS.md` at the start of every session and continue from the first unchecked item."
>
> This order stays in force across sessions until the release in §10 is out, or until the owner (Abhinav Mishra) revokes or changes it.

---

## 0. Mission

`ode2sbml` turns Python ODE systems (Conventions A: scipy-style function, B: dict of formulas, C: SymPy) into **SBML Level 3 Version 2 Core** and **PEtab** bundles. Version 0.1.3 covers only a small part of the spec and has never been benchmarked against the **SBML Test Suite**.

Your job:

1. Cover **every construct in the SBML L3V2 Core Release 2 specification**, end to end. That means the IR, the writer, a new reader, the parsers, validation and the docs.
2. Prove correctness against the **SBML Test Suite** (semantic cases, plus the syntactic cases for the validator).
3. Export **PEtab v1 and PEtab v2** bundles that lint cleanly.
4. Ship **v0.2.0** to PyPI with honest docs and a published benchmark report.

Work in this order: the official spec first. Learn from other repositories only after the spec coverage matrix (§4) is complete, and only to fill gaps the spec leaves open (§8).

---

## 1. Sources of truth, in priority order

When sources disagree, the higher one wins. Record every conflict in `docs/reference/decisions.md`.

1. **SBML L3V2 Core, Release 2 (29 March 2019).** PDF goes at `docs/reference/spec/sbml-l3v2-core-rel2.pdf`. If the file is missing, ask the owner for it or fetch it from https://sbml.org/documents/specifications/level-3/version-2/core/release-2/ (182 pages). The spec has no later release. Also read the **Known Issues** page linked from that page and apply each item.
   Overview page: https://sbml.org/documents/specifications/level-3/version-2/
   Publication: doi:10.1515/jib-2019-0021
2. **Spec Appendix A, the validation rules** (p. 155 onward), as libsbml implements them.
3. **SBML Test Suite**, latest release (3.5.0 at the time of writing; check https://github.com/sbmlteam/sbml-test-suite/releases and pin the version you use).
4. **PEtab specifications**: v1 (https://petab.readthedocs.io/en/latest/v1/documentation_data_format.html) and v2 (`format_version: 2.0.0`, https://petab.readthedocs.io/en/latest/v2/documentation_data_format.html; paper doi:10.1515/jib-2026-0004). Use `libpetab-python` (`petab.v1`, `petab.v2`) as the reference implementation.
5. **Other repositories** (§8). Inspiration only. They never override 1–4.

Every non-trivial implementation choice gets a citation in code comments or docs, in the form `spec §4.6.3 p. 51` or `Appendix A rule 20901`.

---

## 2. Current state (audited 2026-12-24 on `main` @ abf6f40, v0.1.3)

**Layout.** `model.py` (Pydantic IR), `parser.py` (Conventions A/B/C), `converters/sbml_writer.py`, `converters/mathml_utils.py` (SymPy → sbmlmath → libsbml), `converters/petab_writer.py` (v1 only), `validators/sbml_validator.py`, `cli.py`, `annotations.py`. There are 110 tests, all passing, at 92% coverage. Coverage measures lines, not spec features: there is no spec-level or test-suite benchmark.

**IR covers:** Compartment (id, size, units, constant), Species (amount only), Parameter, RateRule, AssignmentRule, EventTrigger (trigger string, assignments, delay as a float), model notes, and a hard-coded set of unit definitions.

**Missing entirely:** Reaction, KineticLaw, SpeciesReference, ModifierSpeciesReference, LocalParameter, stoichiometry, `conversionFactor`, FunctionDefinition (lambda), InitialAssignment, AlgebraicRule, Constraint, Event `id`, `priority`, `useValuesFromTriggerTime`, Trigger `initialValue`/`persistent` (both hard-coded), delay as an expression, `initialConcentration`, `spatialDimensions` (hard-coded to 3), user unit definitions, `name` on components, `metaid`, SBO terms on components, MIRIAM/CVTerms on components (the helpers exist but nothing calls them), ModelHistory, notes on anything except the model, csymbols `time`/`avogadro`/`delay`/`rateOf`, and the L3V2 MathML additions (`max`, `min`, `quotient`, `rem`, `implies`).

**There is no SBML → IR reader.** This blocks test-suite benchmarking and round-trip tests.

### Confirmed defects (reproduced; each one needs a regression test before you fix it)

| # | Defect | Reproduction | Spec reference |
|---|--------|--------------|----------------|
| D1 | An AssignmentRule target is never declared as a Parameter (with `constant=false`). The SBML is invalid. | `from_dict({"species":{"S":1},"parameters":{"k":0.1},"assignment_rules":{"v":"k*S"},"odes":{"S":"-v"}})` → libsbml error **20901** | §4.9.3, rule 20901 |
| D2 | `t` (or `time`) in triggers and formulas becomes `<ci>t</ci>` instead of the time csymbol. The SBML is invalid. | event `"t >= 10"` → libsbml error **10215** | §3.4.6 |
| D3 | `_clean_mathml` strips `sbml:units` from `<cn>`, even though L3 allows it there. This throws away unit information and causes 99505 warnings. | any formula with literals | §3.4.2 |
| D4 | Species are written as amounts with `hasOnlySubstanceUnits=true`. `initialConcentration` and the amount/concentration semantics of §4.6.5 are not supported. | — | §4.6.3–4.6.5 |
| D5 | Event delay is a float, and the trigger's `persistent`/`initialValue` and `useValuesFromTriggerTime` are hard-coded. | — | §4.12 |
| D6 | The PEtab writer always uses log10 scale with bounds [1e-5, 1e5]. A nominal value of 0, a negative value, or one outside the bounds still gets written. An empty measurement table is written as a placeholder. | `parameters={"k":0.0}` | PEtab v1/v2 parameter table |
| D7 | `pyproject.toml` lists a Python 3.9 classifier but sets `requires-python >=3.10`. The README links the Release 1 paper (PMC6167032) instead of Release 2. | — | — |
| D8 | CI runs only on tags and checks out `main` instead of the tag. The publish workflow runs in parallel with the tests and is not gated on them. A tag push also commits a coverage badge to `main`. | `.github/workflows/*.yml` | — |
| D9 | The dependency floors are stale (`petab>=0.4` while the code imports `petab.v1`, and v2 needs a much newer release). Tests pass locally with petab 0.11.0, python-libsbml 5.22.0 and sbmlmath 0.6.0. | — | — |

---

## 3. Working rules

- **Branches.** Work on `feat/l3v2-core-completion` (one branch, or short-lived child branches merged into it). Never commit to `main` directly. Never force-push `main`.
- **TDD.** Write a failing test first, then make it pass. Bugs D1–D9 each get a regression test named after the defect.
- **Conventional commits.** git-cliff generates the changelog from `cliff.toml`, so prefix every commit: `feat:`, `fix:`, `test:`, `docs:`, `ci:`, `refactor:`, `chore:`.
- **Never weaken a test or a tolerance to make it pass.** Never edit test-suite expected results. If a case cannot pass, record why in the benchmark report's exclusions table.
- **Honesty in docs.** The README feature table lists only what the benchmark demonstrates. "Partial" is a valid status. ✅ requires a passing test that cites the spec section.
- **Backward compatibility.** Existing public functions (`from_function`, `from_dict`, `from_sympy`, `to_sbml`, `to_petab`, `write_sbml`, `model_to_sbml_string`, `write_petab`, the validators) keep their signatures; add keyword arguments only. IR JSON written by 0.1.x must still load. Add `schema_version` to `ODEModel` and a migration path.
- **Numerical verification.** "It writes valid XML" is not correctness. A feature is done when (a) the libsbml check reports 0 errors with unit checks on, (b) a reader round trip gives an equivalent IR, and (c) simulating it matches reference results (§6).
- **Decision log.** Record every interpretation call in `docs/reference/decisions.md`: the date, the question, the choice, and the spec reference.
- **Session protocol.** At the start, read `STATUS.md`. At the end, update it with what was done (with commit hashes), the current numbers (tests, coverage, test-suite pass counts), the next item, and any blockers or questions for the owner.

---

## 4. Phase 1 — spec coverage matrix (do this before writing feature code)

Walk the PDF section by section and build `docs/reference/spec-coverage.md`. Use one row per construct and attribute:

`| Spec § (page) | Construct.attribute | Required/optional + default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |`

Cover at least the following:

- **§3.1 primitive types**: SId, UnitSId, SBOTerm, ID (metaid), boolean, double (INF, -INF, NaN), int, positiveInt.
- **§3.2 SBase**: id, name, metaid, sboTerm, notes (XHTML), annotation. This applies to *every* component.
- **§3.3 id/name rules**: a single SId namespace per model, UnitSId namespace kept separate, and the reserved unit names.
- **§3.4 math**: the full MathML subset listed in §3.4.1 (including `max`, `min`, `quotient`, `rem`, `implies` and `piecewise`); `cn` types (`e-notation`, `real`, `integer`, `rational`) and `sbml:units`; csymbols `time`, `avogadro`, `delay`, `rateOf` (§3.4.6–3.4.7); ci semantics for each component type; boolean vs. numeric typing; and simultaneity/units consistency (§3.4.8 onward).
- **§4.1 SBML container**: level, version, and package declarations (core only; no packages).
- **§4.2 Model**: all unit attributes (substance, time, volume, area, length, extent), conversionFactor, and the lists.
- **§4.3 FunctionDefinition** (lambda, bvar, recursion ban).
- **§4.4 UnitDefinition/Unit**: kind, exponent, scale, multiplier, plus the base-unit list.
- **§4.5 Compartment**: spatialDimensions (any double, including 0, 1, 2, 3 and absent), size, units, constant.
- **§4.6 Species**: initialAmount vs. initialConcentration, substanceUnits, hasOnlySubstanceUnits, boundaryCondition, constant, conversionFactor, and the §4.6.5 interpretation table.
- **§4.7 Parameter**.
- **§4.8 InitialAssignment**.
- **§4.9 Rules**: Algebraic, Assignment and Rate; the rules on rule targets; and §4.9.5 (no algebraic loops; the model must not be overdetermined; see Appendix B).
- **§4.10 Constraint** (math and message).
- **§4.11 Reaction**: reversible, compartment, reactants/products (SpeciesReference with stoichiometry and constant), modifiers, KineticLaw with LocalParameter, how reaction rates enter species ODEs (§4.11.7), and conversion factors.
- **§4.12 Event**: id, useValuesFromTriggerTime, Trigger (initialValue, persistent, math), Priority, Delay (math), EventAssignment, and the semantics of execution order and simultaneity.
- **§5 SBO**: sboTerm on each component class, with the recommended SBO branches per class.
- **§6 annotation**: the RDF/MIRIAM format, BQB/BQM qualifiers, ModelHistory (creators, created and modified dates).
- **§7 examples 7.1–7.14**: turn each example into a golden fixture (§5, Phase 2g).
- **§8 recommended practices**: apply them, or record why not.
- **Appendix A**: list every rule ID and mark which ones ode2sbml can violate. For each, either guarantee by construction or test.
- **Appendix B**: an overdetermination check.
- **Appendix C**: unit consistency with variable stoichiometry.

**Exit gate.** Every row has a target status and an owner phase. Commit the matrix. Everything later in this order exists to turn these rows green.

---

## 5. Phase 2 — implementation (in this order; each sub-phase ends with tests green and STATUS.md updated)

**2a. IR (`model.py`).** Add every component and attribute from the matrix. That includes `FunctionDefinition`, `UnitDefinition`/`Unit`, `InitialAssignment`, `AlgebraicRule`, `Constraint`, `Reaction` / `SpeciesReference` / `ModifierSpeciesReference` / `KineticLaw` / `LocalParameter`, a full `Event` (id, priority, delay as an expression, trigger flags, useValuesFromTriggerTime), and the common SBase fields (`name`, `metaid`, `sbo_term`, `notes`, `annotations` as CVTerms). Defaults must follow the spec (L3 has few defaults; leave optional attributes unset rather than inventing values). Extend the model-level validators: one shared SId namespace across *all* components (including reaction ids, event ids and function ids), rule-target uniqueness, and no RateRule on a constant or boundary species where the spec forbids it. Keep the 0.1.x JSON loadable.

**2b. Math (`mathml_utils.py`).**
- Map `time`/`t` to the time csymbol, `avogadro` to the avogadro csymbol, `delay(x, d)` to the delay csymbol, and `rateOf(x)` to the rateOf csymbol. The time-symbol name must be configurable (default `t`, also accept `time`). Error out if a model component already uses that id.
- Support the whole §3.4.1 operator list. Keep `sbml:units` on `cn` (fixes D3). Map SymPy `Max`/`Min`/`Mod`/`floor`/`Piecewise`/`Heaviside` to the right MathML, and document the `rem`/`quotient` mapping.
- Calls to FunctionDefinitions must round-trip.
- Use property-based tests (hypothesis): random expression trees → MathML → libsbml → back, then assert symbolic equality with SymPy (or numerical equality at random points where symbolic equality is undecidable).

**2c. Writer (`sbml_writer.py`).** Emit everything in the IR. Generate unit definitions from what the model actually uses instead of the fixed table; do not declare unused units. Fix D1, D2, D4 and D5. Set `metaid` automatically when annotations or SBO terms need one. Emit notes on any component.

**2d. Reader (new: `converters/sbml_reader.py`, public `from_sbml(path_or_string)`).** Read L3V2 core into the IR. Upconvert L2/L3V1 through libsbml's converter, and report anything lost. Refuse models with packages, with a clear message. This reader is how the test suite gets into the benchmark.

**2e. Optional Python emitter (`to_python(ir, convention="B"|"C")`).** This lets the benchmark exercise the real user path: SBML → IR → Python source → parser → IR → SBML. It is recommended.

**2f. Parsers (A/B/C).** Give users a way to declare each new construct. Extend the Convention B dict schema and Convention C keyword arguments (reactions, initial assignments, function definitions, units, full events, species in concentration form, annotations). Document every key in `docs/reference/input-conventions.md`. Convention A (AST of a function) keeps its current scope plus an explicit `time` argument mapping, and is documented as the restricted path.

**2g. Golden fixtures.** Hand-build spec examples 7.1–7.14 through the public API. Assert that the written SBML is *semantically* equivalent to the spec's XML: compare with libsbml after canonicalising, or simulate both and compare.

**2h. Validation (`sbml_validator.py`).** Run `checkConsistency` with all categories on (including units and modelling practice). Add a `strict` mode in which warnings fail. Add the Appendix B overdetermination check and an algebraic-loop check. Have the CLI report rule IDs.

---

## 6. Phase 3 — SBML Test Suite benchmark

Create `benchmarks/testsuite/` (it is not part of the wheel) with a runner script and a pytest marker `testsuite`. Keep it out of the default test run, but run it in CI on a schedule and before a release.

**Inputs.** Pin a test-suite release and download the semantic and syntactic archives in CI, caching them. Never commit the cases. Each semantic case `NNNNN/` provides `NNNNN-sbml-l3v2.xml`, `-settings.txt` (start, duration, steps, variables, absolute and relative tolerance, amount vs. concentration), `-results.csv`, and `-model.m` (componentTags, testTags, packagesPresent).

**Scope filter.** A case is *in scope* when an L3V2 file exists, `packagesPresent` is empty, and none of its tags fall outside core. Write the exclusion list to the report with the reason for each case, generated from the tags rather than chosen by hand.

**Pipeline for each in-scope case:**
1. Reference: simulate the *original* SBML with libroadrunner, using the case settings. If the reference simulator fails the case, mark it `reference-fail` and do not count it against ode2sbml.
2. Round trip A: `from_sbml` → IR → `write_sbml` → libsbml check (expect 0 errors) → simulate → compare to `results.csv` with the case's own tolerances, using the test suite's comparison rule: `|sim − expected| ≤ atol + rtol·|expected|` at each point.
3. Round trip B (if 2e exists): IR → Python (Convention B and C) → parser → IR → SBML → simulate → compare.
4. Write a JSON row per case: id, tags, stage reached, max absolute error, max relative error, pass/fail, and the failure reason.

**Syntactic suite.** For each case, check that `validate_sbml_*` agrees with the expected validity and rule ID.

**Report.** Write `docs/benchmark.md`, generated, with pass counts overall and per componentTag/testTag; the version pins of test suite, libroadrunner, libsbml, sbmlmath and Python; the exclusions with reasons; and a link to the raw results. Attach the raw JSON/CSV to the GitHub release.

**Bar for release.** Among in-scope cases where the reference passes:
- 100% produce SBML with 0 libsbml errors.
- 100% numerical pass for round trip A. Any exception is listed with its case id, root cause, and a tracking issue. Owner sign-off is needed if there are more than 10 exceptions.
- If round trip B is implemented, its pass count must be at least round trip A's minus the cases that are documented as not expressible in Conventions B/C.

---

## 7. Phase 4 — PEtab v1 and v2

- Keep `write_petab(..., version="1")` as the default for 0.2.0, and add `version="2"`. Release notes say the default may change in a later release.
- **v1:** fix D6. Choose the scale per parameter (`lin` when the nominal value ≤ 0 or the user asks), require bounds to contain the nominal value, make scale/bounds/estimate configurable for each parameter, and never write an empty measurement table without warning. Either require measurements or write a clearly marked template and say that the bundle is not lint-clean.
- **v2:** write `format_version: 2.0.0` YAML with `model_files`, the long-format condition table (target id and value), the experiment table (experimentId, time, conditionId) replacing `simulationConditionId`/`preequilibrationConditionId`, the measurement table keyed by `experimentId`, an optional mapping table, and v2 priors on the parameter table. Build these with `petab.v2` objects where possible, not hand-written TSV.
- **Tests:** both versions pass the libpetab-python linter. Round-trip with `petab.v1.Problem.from_yaml` / `petab.v2.Problem.from_yaml`. If AMICI or pyPESTO is installable in CI, add one smoke test that imports and simulates each bundle; mark it optional.
- Set the `petab` floor to the oldest release that passes these tests, and record it.

---

## 8. Phase 5 — learn from other repositories (only after §4 is complete)

Use them to settle questions the spec leaves to implementations: emission conventions, edge cases, test strategies. Record each lesson in `docs/reference/prior-art.md` with the repo, file, licence, and what you took. Copy code only when the licence is compatible with MIT, and keep its attribution. Candidates:

- `sbmlteam/libsbml` (examples, converters, validators), `sbmlteam/sbml-test-suite` (case semantics, runner comparison logic)
- `dweindl/sbmlmath` (the MathML dependency; push upstream fixes there rather than working around them)
- `matthiaskoenig/sbmlutils` (a Python factory for building SBML; annotation helpers)
- `sys-bio/roadrunner`, `sys-bio/antimony`, `sys-bio/tellurium` (reference simulation; human-readable model forms)
- `AMICI-dev/AMICI` (SBML import semantics, event handling, PEtab v2 import), `PEtab-dev/libpetab-python` (v1→v2 conversion), `PEtab-dev/petab_test_suite`
- `copasi/basico`, `SciML/SBMLToolkit.jl` (independent interpretations and their test-suite logs)
- `pysb/pysb` (its SBML export, the nearest analogue to ode2sbml)

---

## 9. Phase 6 — docs, CI, packaging

- **CI** (fixes D8): run tests on `push` to any branch and on `pull_request`, with a matrix of Python 3.10–3.13 × {pinned lower bounds, latest}, plus ruff. A separate scheduled and pre-release job runs the test-suite benchmark. **Publish runs only after the tests job passes for the tagged commit**, and checks out the tag, not `main`. Stop the badge from being committed to `main` on tag pushes; generate it on `main` pushes instead, or drop it.
- **pyproject**: correct classifiers (3.10–3.13; drop 3.9), refreshed dependency floors (D9), optional extras `[benchmark]` (libroadrunner) and `[petab2]` if needed. Regenerate `uv.lock` and `requirements.txt`.
- **Docs**: an honest README feature table (generated from the coverage matrix, or kept in sync with it, with a status for each row); the Release 2 reference (D7); new tutorials for reactions, events, function definitions, units, annotations, PEtab v2 and `from_sbml`; the benchmark page; a migration note for 0.1 → 0.2. `mkdocs build --strict` must pass.
- Update `CITATION.cff` and `.zenodo.json` with the version and date.

---

## 10. Release v0.2.0

The version is **0.2.0**: there are new features and the API is backward compatible. Use 1.0.0 only if the owner says so.

**Release gates.** Every item must be true, and the evidence must be pasted into the PR description:
1. All matrix rows in §4 are ✅, or are explicitly "out of scope (reason)" with owner-visible justification.
2. Unit tests pass on the whole CI matrix. Coverage is ≥ 90% overall, and every new module is ≥ 85%.
3. The §6 bar is met, and `docs/benchmark.md` is generated from the release commit.
4. PEtab v1 and v2 bundles lint clean in tests.
5. `ruff check` is clean, and `mkdocs build --strict` passes.
6. `uv build` produces a wheel and an sdist. Installing the wheel in a clean venv and running the README quick-start plus `ode2sbml convert` / `validate` works.
7. The CHANGELOG is generated by git-cliff, and the release notes summarise features, fixed defects D1–D9, benchmark numbers and breaking-change notes (if there are none, say so).

**Procedure.** Open a PR from `feat/l3v2-core-completion` to `main` and post the gate evidence. Merge once CI is green. Bump the version in `pyproject.toml`, `CITATION.cff` and `.zenodo.json`. Then tag `v0.2.0` on the merge commit and push the tag. That push triggers the gated publish to PyPI and the GitHub release; attach the benchmark artefacts to it.

**Authorization.** This order authorizes the merge, the tag and the publish **only when all seven gates are green**. If any gate is red, or you would have to weaken a test or tolerance to make it green, do not tag. Write the blocker into `STATUS.md` and stop. Never delete or move a published tag, and never re-upload an existing version number. If a release goes wrong, fix forward with 0.2.1.

---

## 11. When to stop and ask the owner

Stop and ask in these cases:
- The spec is ambiguous and the choice changes simulation results.
- A dependency bug (in libsbml, sbmlmath, libpetab-python or libroadrunner) blocks a gate. In that case, also draft an upstream issue for the owner to file.
- A change would break the public API or old IR JSON.
- There are more than 10 benchmark exceptions.
- Anything would require secrets, new accounts, or changes to repository settings.

Otherwise, make the most reasonable choice, log it in `decisions.md`, and keep going.
