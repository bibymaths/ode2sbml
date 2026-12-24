# Decision log

Every interpretation call made while implementing SBML L3V2 Core coverage
(see `.claude/STANDING_ORDER.md`). Newest entries at the bottom.

Format: **ID — date — question.** Choice. *Reference.*

---

**DEC-001 — 2026-12-24 — Which spec text is authoritative, and are there Known Issues to apply?**
The PDF at `docs/reference/spec/sbml-l3v2-core-rel2.pdf` (182 pp., created 2019-03-29, SHA-256
`2c56069c386299ee8605adabf5166cd0f4f7c51a1a335eb574297e288d6e36f5`, fetched from the COMBINE
specifications repository that sbml.org links to). The sbml.org Known Issues page for Release 2 says
(checked 2026-12-24): "No issues with this specification have been formally identified at this time."
So there are no errata to apply.
*Spec cover page; https://sbml.org/documents/specifications/level-3/version-2/core/release-2/issues*

**DEC-002 — 2026-12-24 — What is the authoritative Appendix A rule list?**
The spec's Appendix A (pp. 155–174) gives the rule IDs, and libsbml 5.22.0's `SBMLError(id, 3, 2)`
gives the message and severity as libsbml implements them. All 246 rule IDs found in the PDF text exist in
libsbml's table. Where libsbml reports a severity of "Not applicable" for L3V2, the matrix records the
rule as not applicable and does not test it.
*Standing order §1 item 2.*

**DEC-003 — 2026-12-24 — What may a FunctionDefinition body reference?**
Only its own `bvar` symbols, plus other FunctionDefinition ids as the head of an `apply`. No csymbols
(`time`, `avogadro`, `delay`, `rateOf`) and no model ids. The IR validator rejects anything else.
*Spec §4.3.2 p. 40; Appendix A rule 20304.*

**DEC-004 — 2026-12-24 — Defaults of IR fields that already existed in 0.1.x.**
The spec gives almost no defaults in L3 (for example, `Compartment.size` and `spatialDimensions` are
optional with no default). But 0.1.x constructors filled in `size=1.0`, `units="litre"`, `constant=True`,
`has_only_substance_units=True`, and the writer always emitted `spatialDimensions="3"`. To keep the public
API backward compatible (standing order §3), fields that already existed keep their 0.1.x constructor
defaults. New optional spec attributes default to `None` (unset), and the writer omits them.
`Compartment.spatial_dimensions` is new, but it defaults to `3.0` so that 0.1.x models serialise exactly
as before. `None` is accepted and means "unset". The SBML reader always passes the exact value from the
file, `None` included, so it never invents values.
*Spec §4.5.2 p. 47, §4.5.3 p. 47; standing order §3 (backward compatibility).*

**DEC-005 — 2026-12-24 — Two constructs declared out of scope for 0.2.0 (owner-visible).**
1. SBase content on the `<sbml>` container itself (id, name, metaid, sboTerm, notes, annotation). The
   reader drops it and logs a warning; the writer never emits it. Nothing in the test suite depends on it,
   and it has no mathematical meaning.
2. Nested RDF annotations (spec §6.5 p. 104, a qualifier carrying a nested `rdf:RDF`). The reader keeps
   the full annotation XML verbatim in `annotation_xml`, so the content round-trips without loss, but the
   nested part is not modelled as CVTerms.
Both are marked ⛔ in `spec-coverage.md` and listed in STATUS.md for owner review.
*Spec §4.1 p. 34, §6.5 p. 104.*

**DEC-006 — 2026-12-24 — Which numeric literals get `sbml:units` (fix for D3)?**
0.1.x stripped every `sbml:units`. sbmlmath's default would mark *every* literal as `dimensionless`,
which is wrong in additive positions: in `S + 1` the literal has the units of `S`. Keeping that default
would replace the 99505 warning ("cannot check") with a false unit-mismatch warning. Choice:
(1) a literal written as `units(v, u)` gets `sbml:units="u"`;
(2) a bare literal gets `dimensionless` only where dimensional analysis forces it: a factor of `times` or
`divide`, either operand of `power`, the argument of `exp`/`ln`/`log`/`root`/`factorial`/trigonometric
functions, or a `logbase`/`degree`. Unary minus, `abs`, `floor` and `ceiling` pass their context through;
(3) anywhere else (`plus`, binary `minus`, relational operators, `min`/`max`, `piecewise` values, the top
level, function-definition calls), no units are written.
The reader drops exactly the `dimensionless` annotations the writer would re-create from context, and turns
every other literal unit into `units(v, u)`, so units round-trip without loss.
*Spec §3.4.2 p. 22, §3.4.12 p. 31.*

**DEC-007 — 2026-12-24 — IR schema versioning and 0.1.x JSON.**
`ODEModel.schema_version = "0.2"`. JSON without `schema_version` is treated as 0.1.x: `EventTrigger`-shaped
events are converted to `Event`, and `Species.initial_value` becomes `initial_amount`. Where a 0.1.x file
says `constant=true` for a component that a rule or event changes (which 0.1.x wrote as invalid SBML), the
flag is migrated to `false` rather than rejected. For new input, an explicit `constant=True` on a rule
target is an error (rules 20903, 20904, 21212), and a default `constant` is switched to `False`.
*Standing order §3 (backward compatibility); spec §3.4.10 p. 30.*

**DEC-008 — 2026-12-24 — Where the dependency floors are tested.** *(Superseded for Python versions and three floors by DEC-022, and for python-libsbml by DEC-024.)*
sbmlmath ≥ 0.6 needs Python ≥ 3.11 and petab ≥ 0.9 needs Python ≥ 3.12, so on Python 3.10 the newest
installable releases are sbmlmath 0.5.0 and petab 0.7.0. The floors are therefore sbmlmath 0.5.0 and
petab 0.7.0. The other floors (python-libsbml 5.20.4, which sbmlmath requires; pydantic 2.10, which
petab 0.7 requires) follow from those. The exact floors are installed from `ci/constraints-lowest.txt`
and tested on Python 3.10 only, because numpy 1.24 and pandas 1.5 have no wheels for 3.12+. "Latest"
runs on 3.10–3.13. PEtab v2 export may need a newer petab (Phase 4 decides).
*Standing order §9, D9.*

**DEC-009 — 2026-12-24 — Where to fix D1 (undeclared assignment-rule targets).**
In the writer, not in the IR. The IR keeps `parameters` as the user declared them (0.1.x callers and tests
rely on `get_parameter_ids()`). `ODEModel.implicit_parameter_ids()` lists assignment-rule targets that are
not declared anywhere, and the writer emits each as `<parameter constant="false"/>` with no value or
units. Those ids still take part in the shared SId namespace check.
*Spec §4.9.3 p. 62; Appendix A rule 20901.*

**DEC-010 — 2026-12-24 — Unknown keyword arguments on IR classes.**
All IR classes use `extra="forbid"`. A misspelt attribute such as `inital_amount` would otherwise be
silently ignored, and the model would differ from the user's intent. 0.1.x keys that changed (for
example `initial_value`, `trigger_formula`) are mapped explicitly before validation.
*Spec §4 (attribute sets per class).*

**DEC-011 — 2026-12-24 — How formula text names constants that a component id shadows.**
In the formula syntax a declared component id always wins over a built-in name, and SBML lets a
model declare ids such as `pi`, `nan` or `True` (test-suite cases 01813, 01815, 01819 do). The
formula printer therefore writes each constant with the first spelling no id in scope shadows:
NaN as `nan`, `NaN`, `notanumber`; infinity as `oo`, `inf`, `infinity`, `INF`; `pi`;
`exponentiale`; `true`/`True`; `false`/`False`. If all spellings are taken it writes
`constant(name)`, which `parse_formula` always reads as the constant, unless a FunctionDefinition
is itself called `constant`. Python keywords used as ids (`lambda`, `in`, ...) are identifiers.
*Spec §3.1.7 p. 14 (SId syntax), §3.4.3 p. 23 (MathML constants).*

**DEC-012 — 2026-12-24 — Complex values and `re`/`im`.**
SBML has no complex numbers, but SymPy produces them in two ways:
- For symbols without a `real` assumption, SymPy rewrites expressions such as `Abs(exp(x))` to
  `exp(re(x))`. Every SBML quantity is real, so the writer replaces `re(a)` with `a` and `im(a)`
  with `0`. This is exact.
- When an expression is built, SymPy folds constant sub-expressions such as `asin(2.0)` or
  `sqrt(-1)` into complex numbers. The writer raises a `ValueError` that names the problem. It does
  not silently emit `<imaginaryi/>`, which libsbml rejects. (`asin(x)` for a variable `x` is
  unaffected.)

*Spec §3.4.1 p. 21 (operator list; no complex numbers).*

**DEC-013 — 2026-12-24 — Benchmark reference and comparison.**
- **Reference.** libroadrunner simulates the original L3V2 file. `reference = pass` means its
  output matches `results.csv`.
- **Settings.** The reference and the round trip use the same integrator settings: CVODE BDF,
  rtol 1e-10, atol 1e-14, fixed output steps, at most 200 000 steps.
- **Comparison.** At every point and column, `|sim − expected| ≤ atol + rtol·|expected|`, with the
  case's `absolute`/`relative` settings. NaN matches NaN, and ±inf matches the same infinity.
- **Output.** Concentration-listed species are selected as `[S]`, everything else by id.
- **Scope.** The filter excludes a case that has no L3V2 file, lists `packagesPresent`, has a
  package-prefixed tag (`comp:`, `fbc:`), or has a testType other than TimeCourse.

*Standing order §6.*

**DEC-014 — 2026-12-24 — Names of csymbols read from SBML.**
`from_sbml` keeps the name the document gives its time (or avogadro) csymbol if that name is a
valid SId and not a model id; otherwise it uses `time`, then `t`, then `time_1`, ... The chosen name
becomes `ODEModel.time_symbols`, so write → read → write is byte-stable.
*Spec §3.4.6 p. 25.*

**DEC-015 — 2026-12-24 — Unknown Convention B keys.**
Unknown keys give a `UserWarning` and are ignored. 0.1.x ignored them silently, so an error would
break existing callers (standing order §3). A warning still catches typos.

**DEC-016 — 2026-12-24 — Untyped `<cn>` literals read back as reals.**
An untyped `<cn>2</cn>` is a real (MathML default), and the reader writes it as `2.0` in formula
text. `<cn type="integer">2</cn>` is written as `2`. Writing back reproduces the original `cn`
type, so integer and real literals round-trip exactly.
*Spec §3.4.2 p. 22.*

**DEC-017 — 2026-12-24 — Written SBML has 15 significant digits (libsbml limitation).**
libsbml formats every double it writes with its compile-time `LIBSBML_FLOAT_FORMAT` (`"%.15g"`,
`LIBSBML_DOUBLE_PRECISION` 15). That applies to attribute values (`value`, `size`,
`initialAmount`, …) and to MathML `<cn>`. A real with an exponent is written as
`<cn type="e-notation">` mantissa/exponent, and it can read back as a neighbouring double
(`6.02214076e23` → `6.0221407600000005e+23`). The IR and formula text keep full double precision,
but a written SBML file holds 15 significant digits.
- Relative change ≤ 5·10⁻¹⁵ per literal, far below any test-suite tolerance, and identical to 0.1.x
  behaviour. Integer literals outside 32 bits are written as reals too, so from 10¹⁵ up they keep
  15 significant digits (`10**15 + 1` reads back as `10**15`).
- Where the math is discontinuous in a literal, that change can move the result by much more:
  `rem(10.999999999999993, y)` is written `rem(11, y)`, and a comparison at exactly a literal's value
  can flip. The property tests (`tests/test_math_properties.py`) therefore compare a round trip with
  the expression at 15 digits, which is what the written file holds.
- Not worked around: rewriting libsbml's XML output ourselves would add more risk than it removes.
- An upstream request is drafted in `docs/reference/upstream-issues.md` for the owner to file.

*Standing order §11 (dependency limitation, does not block a gate).*

**DEC-018 — 2026-12-24 — A comparison of two constants with a complex value can hang SymPy.**
SymPy 1.14 loops until its stack overflows when it builds a `Piecewise` whose condition compares two
constants and one of them is complex-valued. The minimal case is `Piecewise((x, Eq(-1, (-pi/5)**log(4))), (y, True))`:
`_canonical_coeff` turns the condition into `Eq(1, zoo*(...))` and `Piecewise.eval` never returns.
`from_sbml` and `parse_formula` both build such a `Piecewise` (through sbmlmath and SymPy), so a document with that
condition hangs instead of converting.
- Not worked around: the condition is decidable only numerically, and a real model essentially never has one;
  all 1485 reference-pass test-suite cases convert. Rewriting the reader to keep SymPy away from every
  constant subtree is a large change for an input nobody writes.
- The property tests no longer generate comparisons of two constants (`_compares_a_variable`) or constant
  subexpressions SymPy knows to be non-real (`asin(2)`: NaN in SBML, folded as complex by SymPy), so they test
  ode2sbml and not this SymPy bug. The same tests now evaluate entirely in NumPy and keep sample points away
  from float literals (DEC-017), which were test-harness defects.
- Upstream report drafted in `docs/reference/upstream-issues.md`.

*Standing order §11 (dependency limitation, does not block a gate).*

**DEC-019 — 2026-12-24 — Overdetermination at events (§8.2.3) and what counts as an equation.**
§8.2.3 (p. 151) asks that the equations from the rules and the assignments of *each* event not be
overdetermined; libsbml checks only the Appendix B system (rule 10601). `validators.structure`
adds the per-event check, with these readings:
- The per-event system is the assignment rules, the algebraic rules and that event's assignments, matched
  over the Appendix B variables. Rate rules and reactions are left out: an event assignment to a rate-rule
  variable or a reacting species is a reset of its state, not a second equation for it.
- An algebraic rule without math (optional in L3V2) is not an equation; an assignment rule without math still
  fixes its variable. Both as libsbml does (checked: test-suite case 01244 and hand-made documents).
- When there is a conflict, it is reported on the algebraic rule (they are matched last), since they are the
  equations that may choose their variable.
- The validator reports a per-event conflict as a **Warning** under rule 10601: §8 is "recommended practice",
  though its text says "must". `--strict` fails on it.
- Cross-check: on all 1533 in-scope semantic test-suite cases, `overdetermined` agrees with libsbml's 10601 and
  `algebraic_loops` with 20906 (no case reports either; no case is overdetermined at an event).

*Standing order §11 (interpretation that does not change simulation results).*

**DEC-020 — 2026-12-24 — Structural equivalence for test-suite cases no simulator runs.**
libroadrunner raises a RuntimeError on 48 in-scope semantic cases, all tagged `CSymbolDelay`, so the
benchmark cannot check them numerically. For those, and as a second check
on every other case, `benchmarks/testsuite/equivalence.py` compares the written document with the
original. Both are re-serialised by libsbml, then every element and attribute must match, with these
allowances, each of which leaves the model's meaning unchanged:
- the order of `listOfRules` children (L3 gives rule order no meaning; algebraic rules keep their
  relative order);
- `<math>` compared by value. SymPy rebuilds both sides with evaluation on, so operand order, `sbml:units`
  on literals (DEC-006), `<cn type="rational">` against decimals, and constant float arithmetic folded by
  the writer (`2/3` → `0.666666666666667`) are the same. Floats are compared at 14 significant digits
  (libsbml writes 15, DEC-017), or to 1e-13 relative when a value sits on a rounding boundary;
- a number used in a boolean context is the comparison §3.4.4 (p. 24) defines, `x != 0`, so `and(x)`
  equals `and(x != 0)`. `lambda` bodies are read alone, as `from_sbml` reads them, because SymPy folds
  `Lambda(x, And(x))` to `x`.

Everything else, including symbol names, lambda argument order and attribute values, must match exactly.
`tests/test_benchmark_equivalence.py` checks each allowance and nine kinds of change the comparison must
catch. Result: all 1533 in-scope cases are equivalent (48 of 48 that no simulator runs, 1485 of 1485
that it does).

*Standing order §11 (interpretation that does not change simulation results).*

**DEC-021 — 2026-12-24 — PEtab v2 export: inputs, conversions and the petab floor.**
`write_petab(..., version="2")` builds the bundle with `petab.v2` objects (`Problem.add_*`, then
`to_files`); v1 stays the default for 0.2.
- *Inputs are the v1 ones where they can be.* Conditions are given wide (`{"conditionId": "c", "k": 0.5}`)
  in both versions; v2 writes one `targetId`/`targetValue` row per change. Measurement rows keyed by
  `simulationConditionId` / `preequilibrationConditionId` are turned into experiments exactly as
  `petab.v2.petab1to2` does (`experiment__{preeq_}__{sim}`, a preequilibration period at `-inf`, no
  experiment for a condition that changes nothing). A test checks the result against petab's own
  upgrade of the v1 bundle.
- *Observables.* v1's `transformation` becomes the v2 noise distribution: `log` + `normal` →
  `log-normal`, `log` + `laplace` → `log-laplace`. v2 has no `log10` noise model, so `log10` is refused.
- *Parameters.* v2 has no `parameterScale`; `parameter_options[...]["scale"]` is refused with a pointer
  to priors, given as `"prior": (distribution, parameters)`. Default bounds are v1's (for a positive
  value, the log-scale defaults). v2 requires a parameter table even with no rows, so one is always
  written.
- *Both versions:* a model parameter that a condition sets is left out of the parameter table. Both
  linters reject it there. Before this, the v1 writer listed it, and such bundles failed `petab lint`.
- *Mapping table.* `mapping={petab_id: model_id}`, which petab allows only for model ids that are not
  valid PEtab ids, such as a reaction's local parameter `r1.k`.
- *Floors.* The v1 tests pass from petab 0.7.0 (with the pinned floors, pandas 1.5), so the base floor
  stays `petab>=0.7.0`. petab 0.7.0–0.8.0's linter fails on pandas 3's string dtype; that is petab's
  incompatibility. The v2 tests pass from petab 0.10.0. Earlier petab.v2 cannot write or read an empty
  parameter or measurement table. The `[petab2]` extra is
  `petab>=0.10.0` and `scipy>=1.13.1` (petab.v2 imports SciPy and uses it for prior checks; 1.13.1
  is the oldest tested). petab ≥ 0.9 needs Python ≥ 3.12; since DEC-022 so does ode2sbml. On an older petab, `write_petab(version="2")` raises
  `ImportError` saying what it needs, instead of writing a bundle that does not lint.

*Standing order §11 (interpretation that does not change simulation results).*

**DEC-022 — 2026-12-24 — Python ≥ 3.12; development and CI on 3.15.**
The owner asked to move to the latest Python so that nothing breaks, and chose 3.12 as the minimum
(the other option was 3.15 only). The current releases of numpy, scipy, petab, AMICI and pyPESTO
already need Python ≥ 3.12. On 3.10 and 3.11, PEtab v2 export could not work at all (DEC-021).
- `requires-python = ">=3.12"`; classifiers and the CI test matrix are 3.12, 3.13, 3.14 and 3.15
  (`test_D7_classifiers_match_requires_python` keeps the two equal and without gaps). The
  oldest-dependency job runs on 3.12.
- Development (`.python-version`), docs, the coverage badge, the benchmark workflow and the pixi
  smoke environment run on 3.15 (3.15.2 checked: full suite, benchmark release bar 6/6, docs build,
  property-test seeds).
- Floors that had to move to install on 3.12 (DEC-008 chose them for 3.10): numpy 1.24 → 1.26.0,
  pandas 1.5 → 2.1.1, pyyaml 6.0 → 6.0.1. These are the oldest releases with 3.12 wheels; the
  rest are unchanged. The floors suite passes on 3.12: 303 passed, 3 skipped (v2 and roadrunner
  paths).
- `uv.lock` was upgraded to current releases: the old pins (numpy 2.4.4, pandas 3.0.1,
  rpds-py 0.30.0, …) have no 3.15 wheels.
- libroadrunner 2.12.0 from PyPI is an abi3 wheel (cp310-abi3) and runs on 3.15. The roadrunner
  `develop` builds the owner pointed to (matthiaskoenig/roadrunner-wheels, `2.12.0.post0.dev793`)
  have the same tags, so they add nothing for 3.15 and are not used. The benchmark's reference
  simulator stays a released version.

*Standing order §11: a change to supported Python versions, decided by the owner.*

**DEC-023 — 2026-12-24 — A fixed random seed for benchmark simulations.**
Spec §4.12.7 (p. 90) leaves the order of simultaneous events with equal priority to chance, and
libroadrunner draws it at random. Sixteen test-suite cases carry the tag `RandomEventExecution`.
One of them, 00966, checks the randomness itself with a χ² test that the suite says fails about once
in 50 000 runs. Without a seed, one audit run of 00966 failed the Convention C round trip and five
reruns of the same code passed. The benchmark is a release gate and `benchmark.md` must come from
the release commit, so a run has to be repeatable. `runner.SEED = 20190329` (the date of Release 2)
is set on every RoadRunner instance, and the seed is recorded in `results.json` and
`benchmark.md`. With this seed, every in-scope `RandomEventExecution` case whose reference passes
also passes all three round trips. 01592 and 01593 use `delay`, which libroadrunner cannot
simulate, and are already listed as equivalence cases. Test:
`tests/test_benchmark_runner.py::test_simulations_with_random_event_order_are_reproducible`.

*Amended the same day:* the seed was first set with `rr.setSeed(SEED)` on the loaded model. In
libroadrunner 2.12 that call resets the model so that a delayed event firing at t0 runs twice. Case
01757 then gave P = 625 instead of 25, and its reference went from pass to fail (1485 → 1484). The
seed is now set with `roadrunner.Config.setValue(Config.RANDOM_SEED, SEED)` before the model is
loaded. This keeps 01757 correct and 00966 repeatable. Test:
`tests/test_benchmark_runner.py::test_seeding_keeps_events_that_fire_at_t0_correct`.

*Benchmark method; it changes no tolerance and no expected result.*

**DEC-024 — 2026-12-24 — python-libsbml ≥ 5.22.0.**
Spec §3.2.2 (p. 15) makes `name` an optional string with no syntax rules. python-libsbml 5.20.4 up to
5.21.2 returns `LIBSBML_INVALID_ATTRIBUTE_VALUE` from `setName` on a SpeciesReference or
ModifierSpeciesReference whose name is not a valid SId (for example "sr name"). Those releases
read such a name but cannot write it. 5.22.0 (2026-12-02) accepts it. The IR has names on species
references since 0.2, and the floors job on Python 3.12 failed `test_s3_2_every_component_carries_sbase_content`,
`test_s3_2_4_sbo_term` and `test_s5_2_3_table_6_sbo_on_every_class`. The owner chose to raise the floor
rather than add a version-specific error or an XML patch. The floor is python-libsbml 5.22.0 in
`pyproject.toml` and `ci/constraints-lowest.txt`. sbmlmath (≥ 5.20.4) and petab (≥ 5.17) allow it, and
the pixi env already resolves 5.22.0. The bug is fixed upstream, so no upstream issue was filed.

*Standing order §11: a dependency floor change, decided by the owner.*

**DEC-025 — 2026-12-24 — Documentation built with Zensical, in the style of the owner's other projects.**
The owner asked for Zensical docs with the logos, favicon, workflows and community files of their other
repositories (ptmweave, chronosptm). The site is configured in `zensical.toml`: the "modern" variant, the
shared navy/copper/teal palette (`docs/stylesheets/brand.css`), and a home page that is the hero wordmark
plus the README body. The API pages come from mkdocstrings, which reads the docstrings statically. CI
installs the pinned `docs` dependency group: `zensical==0.1.8`, `mkdocstrings-python==2.0.12`. The `docs`
and `all` extras, which 0.1.3 published, now install Zensical instead of MkDocs. The site is deployed by
`docs-deploy.yml` through GitHub Pages from Actions; the owner switched the Pages source. Release gate 5
"`mkdocs build --strict` passes" is therefore checked as `zensical build --strict`. That build runs the
same strict link, reference and snippet checks, so the gate is not weakened. Material-only syntax was
replaced with standard admonitions: the custom "flame" box became `note`, and the grid cards on the old
home page were dropped. The brand marks are generated by `scripts/build_brand.py`.

*Owner request; standing order §9 and §10 gate 5.*

**DEC-026 — 2026-12-24 — The version bump goes into the release pull request.**
The standing order lists the release steps in this order: open the PR, merge it, then bump the
version in pyproject, CITATION.cff and .zenodo.json and tag v0.2.0 on the merge commit. Its other
rules also forbid committing to `main` directly. To keep both, the version bump, the CHANGELOG
(git-cliff, `--tag v0.2.0`), the release notes (`release-notes/v0.2.0.md`, used as the body of the
GitHub release) and the regenerated `docs/benchmark.md` are committed to the feature branch before
the merge. The tag then goes on the merge commit, which `publish.yml` checks against the pyproject
version. `tests/test_release_metadata.py` keeps the three version fields, the release date, the
first CHANGELOG heading and the release notes consistent. If the merge lands on a later day, the
date is updated in the PR before the merge.

*Release procedure; standing order §10.*
