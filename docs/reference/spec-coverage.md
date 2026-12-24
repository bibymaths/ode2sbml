# SBML L3V2 Core coverage matrix

Source: SBML Level 3 Version 2 Core, Release 2 (29 March 2019), `docs/reference/spec/sbml-l3v2-core-rel2.pdf`.
Page numbers are the PDF's printed page numbers. The validation rules (Appendix A) have their own generated
table: [spec-coverage-appendix-a.md](spec-coverage-appendix-a.md).

This matrix is the contract for v0.2.0 (`.claude/STANDING_ORDER.md` §4). A row may be marked ✅ only when a
passing test that cites the spec section exists. The README feature table is derived from this file.

**Status legend:** ✅ done (passing spec-citing test) · 🟡 partial · ❌ missing · ⛔ out of scope (reason given) · — not applicable.
**Columns:** *Req/default* gives the spec's `use` and default. *IR field* is the attribute on the Pydantic IR
(`ode2sbml/model.py`); names in *italics* are planned. *Writer/Reader/Parser* give the current support
(✅/🟡/❌). *Target* is the status required for the release; *Phase* is the standing-order phase that owns it.

Baseline: `main` @ abf6f40 (v0.1.3), audited 2026-12-24. No reader exists yet, so every Reader cell starts ❌.

---

## §3.1 Primitive data types (pp. 11–14)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §3.1.2 (11) | boolean | `true`/`false`/`1`/`0` | Python `bool` | ✅ | ❌ | ✅/✅/✅ | 20516, 20620–20622 … | — | 🟡 | ✅ | 2a |
| §3.1.3 (11) | int | 32-bit signed | Python `int` (Unit.scale) | ❌ | ❌ | ❌ | 20417 | — | ❌ | ✅ | 2a |
| §3.1.4 (11) | positiveInteger | > 0 | — (only `level`/`version`, set by libsbml) | ✅ | — | — | 20105, 20106 | — | ✅ by construction | ✅ | 2c |
| §3.1.5 (11) | double incl. `INF`, `-INF`, `NaN` | IEEE 754 | `float` (allow `inf`/`nan`) | 🟡 (no test for INF/NaN) | ❌ | 🟡 | 20515, 20618, 20703 … | — | 🟡 | ✅ | 2a/2c |
| §3.1.6 (12) | ID (metaid) | XML ID | *`metaid`* on every SBase | ❌ | ❌ | ❌ | 10307, 10309 | — | ❌ | ✅ | 2a |
| §3.1.7 (13) | SId | `[A-Za-z_][A-Za-z0-9_]*` | `id` (regex in `_validate_sbml_id`) | ✅ | ❌ | ✅ | 10310 | `test_model.py` (id checks) | 🟡 | ✅ | 2a |
| §3.1.8 (13) | SIdRef | refers to an SId | references in IR (compartment, variable, …) | 🟡 (not checked) | ❌ | 🟡 | 20601, 20901 … | — | 🟡 | ✅ | 2a |
| §3.1.9 (13) | UnitSId | SId syntax; own namespace | *`UnitDefinition.id`* | ❌ | ❌ | ❌ | 10311, 10302 | — | ❌ | ✅ | 2a |
| §3.1.10 (13) | UnitSIdRef | base unit or UnitDefinition | `units` fields | 🟡 (fixed table only) | ❌ | 🟡 | 10313 | — | 🟡 | ✅ | 2a/2c |
| §3.1.11 (14) | LocalSId | scoped to KineticLaw | *`LocalParameter.id`* | ❌ | ❌ | ❌ | 10303 | — | ❌ | ✅ | 2a |
| §3.1.12 (14) | SBOTerm | `SBO:` + 7 digits | *`sbo_term`* | ❌ (helper only) | ❌ | ❌ | 10308 | `test_annotations.py` (helper only) | ❌ | ✅ | 2a |

## §3.2 SBase (pp. 14–18) — applies to every component below

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §3.2.1 (15) | SBase.id | optional (required on some classes) | `id` | 🟡 (only C/S/P/model) | ❌ | 🟡 | 10301, 10310 | — | 🟡 | ✅ | 2a/2c |
| §3.2.2 (15) | SBase.name | optional string | *`name`* (Model has `name`) | 🟡 (model only) | ❌ | 🟡 | 10312 | — | 🟡 | ✅ | 2a/2c |
| §3.2.3 (15) | SBase.metaid | optional ID; auto-set when annotations need it | *`metaid`* | ❌ | ❌ | ❌ | 10307, 10309 | — | ❌ | ✅ | 2a/2c |
| §3.2.4 (15) | SBase.sboTerm | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10308, 107xx | — | ❌ | ✅ | 2a/2c |
| §3.2.5 (15) | SBase.notes | optional XHTML | *`notes`* (Model has `notes` as plain text) | 🟡 (model, plain text) | ❌ | 🟡 | 10801–10805 | `test_sbml_writer.py` (model notes) | 🟡 | ✅ | 2a/2c |
| §3.2.6 (16) | SBase.annotation | optional XML; one element per namespace | *`annotations`* (CVTerms) + *`annotation_xml`* | ❌ (helper only) | ❌ | ❌ | 10401–10404 | `test_annotations.py` (helper only) | ❌ | ✅ | 2a/2c |

## §3.3 Identifiers and names (pp. 18–20)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §3.3.1 (18) | single SId namespace per model (all classes incl. reactions, events, function definitions, species references, rules/IA/constraint ids) | — | `ODEModel` validator | 🟡 (C/S/P only) | ❌ | — | 10301 | `test_model.py::…duplicate…` | 🟡 | ✅ | 2a |
| §3.3.1 (18) | LocalSId scoping (local parameters shadow global ids inside their KineticLaw) | — | *`KineticLaw.local_parameters`* | ❌ | ❌ | ❌ | 10303 | — | ❌ | ✅ | 2a/2b |
| §3.3.1 (18) | UnitSId namespace separate from SId | — | *`ODEModel.unit_definitions`* | ❌ | ❌ | ❌ | 10302 | — | ❌ | ✅ | 2a |
| §4.4.2 Table 2 (44) | reserved base-unit names cannot be UnitDefinition ids | — | IR validator | ❌ | ❌ | ❌ | 20401 | — | ❌ | ✅ | 2a |
| §3.3.3 (19) | L3V1 package interplay | — | — | — | — | — | — | — | ⛔ core only, no packages | ⛔ | — |

## §3.4 Mathematics (pp. 20–33)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §3.4.1 (20) | tokens `cn`, `ci`, `csymbol`, `sep` | — | formula strings | 🟡 (`csymbol` missing) | ❌ | 🟡 | 10202 | `test_mathml_utils.py` | 🟡 | ✅ | 2b |
| §3.4.1 (20) | `apply`, `piecewise`/`piece`/`otherwise` | — | SymPy `Piecewise` | 🟡 | ❌ | 🟡 | 10202 | `test_mathml_utils.py` (Heaviside) | 🟡 | ✅ | 2b |
| §3.4.1 (20) | `lambda` (FunctionDefinition only) | — | *`FunctionDefinition`* | ❌ | ❌ | ❌ | 10208 (n/a), 20301 | — | ❌ | ✅ | 2b/2c |
| §3.4.1 (21) | relational `eq neq gt lt geq leq` | — | SymPy relationals | 🟡 (`eq`/`neq` via `Eq`/`Ne` untested) | ❌ | 🟡 | 10202 | — | 🟡 | ✅ | 2b |
| §3.4.1 (21) | arithmetic `plus minus times divide power root abs exp ln log floor ceiling factorial` | — | SymPy | 🟡 (untested for most) | ❌ | 🟡 | 10202 | `test_mathml_utils.py` (some) | 🟡 | ✅ | 2b |
| §3.4.1 (21) | L3V2 additions `quotient max min rem` | — | *SymPy `Max`/`Min`/`floor`/`Mod` mapping* | ❌ | ❌ | ❌ | 10202 | — | ❌ | ✅ | 2b |
| §3.4.1 (21) | logical `and or xor not implies` | — | SymPy `And`/`Or`/`Xor`/`Not`/`Implies` | 🟡 (`implies` missing) | ❌ | 🟡 | 10202 | — | 🟡 | ✅ | 2b |
| §3.4.1 (21) | qualifiers `degree bvar logbase` | — | `root(x, n)`, `log(x, b)`, lambda | 🟡 | ❌ | 🟡 | 10202, 20308 | — | 🟡 | ✅ | 2b |
| §3.4.1 (21) | trigonometric (24 functions) | — | SymPy trig/hyperbolic | 🟡 (untested) | ❌ | 🟡 | 10202 | — | 🟡 | ✅ | 2b |
| §3.4.1 (21) | constants `true false notanumber pi infinity exponentiale` | — | SymPy `true`/`nan`/`pi`/`oo`/`E` | 🟡 (untested) | ❌ | 🟡 | 10202 | — | 🟡 | ✅ | 2b |
| §3.4.1 (21) | `semantics`, `annotation`, `annotation-xml` | — | — | — | ❌ (reader must accept and ignore) | — | 10202 | — | ❌ | ✅ (read) | 2d |
| §3.4.1 (21) | N-ary semantics of `plus times and or xor` with 0/1 args | MathML C.2.3 | — | — | ❌ | — | — | — | ❌ | ✅ (read) | 2b/2d |
| §3.4.1 (21) | `min`/`max` with zero args | undefined; discouraged | — | never written | — | — | — | — | ❌ | ✅ (reject) | 2b |
| §3.4.2 (21) | `cn` `type` = `real` (default) / `integer` / `e-notation` / `rational` | `real` | SymPy `Float`/`Integer`/`Rational` | 🟡 (rational untested) | ❌ | 🟡 | 10206, 10207 | — | 🟡 | ✅ | 2b |
| §3.4.2 (22) | `cn` `sbml:units` | optional | *unit annotation on literals* | ❌ (stripped: **D3**) | ❌ | ❌ | 10220, 10221 | — | ❌ | ✅ | 2b |
| §3.4.3 (23) | `ci` semantics: species → amount or concentration per hasOnlySubstanceUnits; compartment → size; parameter → value; reaction id → rate; species reference id → stoichiometry; local parameter → local value | — | IR + reader | 🟡 (no reactions/srefs) | ❌ | 🟡 | 10215 | — | 🟡 | ✅ | 2b/2d |
| §3.4.4 (24) | boolean interpretation (`true`/`false`; no implicit numeric ↔ boolean) | — | — | 🟡 | ❌ | 🟡 | 10209 (n/a in L3V2) | — | 🟡 | ✅ | 2b |
| §3.4.5 (24) | whitespace in MathML | — | — | ✅ (libsbml) | ❌ | — | — | — | 🟡 | ✅ | 2d |
| §3.4.6 (25) | csymbol `time` (`http://www.sbml.org/sbml/symbols/time`) | — | *configurable time symbol (default `t`, also `time`)* | ❌ (**D2**: `<ci>t</ci>`) | ❌ | ❌ | 10205, 10215 | — | ❌ | ✅ | 2b |
| §3.4.6 (25) | csymbol `avogadro` | — | *symbol `avogadro`* | ❌ | ❌ | ❌ | 10205 | — | ❌ | ✅ | 2b |
| §3.4.6 (26) | csymbol `delay(x, d)` | — | *`delay(x, d)`* | ❌ | ❌ | ❌ | 10205 | — | ❌ | ✅ | 2b |
| §3.4.6 (26) | csymbol `rateOf(x)` (new in L3V2) | — | *`rateOf(x)`* | ❌ | ❌ | ❌ | 10205, 10223–10225 | — | ❌ | ✅ | 2b |
| §3.4.7 (27) | simulation time starts at 0; units = model timeUnits | — | `time_units` | 🟡 | ❌ | — | — | — | 🟡 | ✅ | 2c |
| §3.4.8 (28) | initial conditions: evaluation order (attributes → IA → assignment rules), t=0 semantics | — | IR + writer | 🟡 | ❌ | — | — | — | 🟡 | ✅ | 2c/3 |
| §3.4.9 (29) | underdetermined models (allowed; must not be overdetermined) | — | — | — | — | — | 10601 | `test_structure.py`, `test_validators.py` | ✅ | ✅ | 2h |
| §3.4.10 (30) | `constant` semantics (constant ⇒ no rule/event/reaction changes) | — | `constant` fields | 🟡 (not checked) | ❌ | 🟡 | 20903, 20904, 21212 | — | 🟡 | ✅ | 2a |
| §3.4.11 (30) | MathML data types (boolean vs numeric contexts: trigger/constraint/piece condition are boolean) | — | IR validator | 🟡 | ❌ | 🟡 | 10209–10213, 10217 (n/a in L3V2) | — | 🟡 | ✅ | 2b |
| §3.4.12 (31) | units consistency; unspecified units | — | units fields | 🟡 (D3 causes 99505) | ❌ | 🟡 | 105xx | — | 🟡 | ✅ (no new warnings) | 2c/2h |
| §3.4.13 (33) | no implicit unit conversions | — | — | ✅ (none done) | — | — | — | — | 🟡 | ✅ | 2c |

## §4.1 SBML container (pp. 34–35)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.1 (34) | `sbml` xmlns, `level=3`, `version=2` | required, fixed | — | ✅ | ❌ | — | 20101–20108 | `test_sbml_writer.py` (level/version) | 🟡 | ✅ | 2c/2d |
| §4.1.2 (34) | one `model` (0..1) | optional | — | ✅ | ❌ | — | 20201 (n/a) | — | 🟡 | ✅ | 2d |
| §4.1.3 (35) | package declarations (`required`) | — | — | none written | ❌ (must refuse with a clear message) | — | 20104 | — | ❌ | ✅ (refuse) | 2d |
| §4.1 / §3.2 | SBML container id, name, metaid, sboTerm, notes, annotation | optional | — | ❌ | ❌ | — | 10719 | — | ❌ | ⛔ read-and-drop, logged | 2d |
| — | L1/L2/L3V1 input upconversion | — | — | — | ❌ (libsbml converter; report losses) | — | — | — | ❌ | ✅ | 2d |

## §4.2 Model (pp. 36–40)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.2 (36) | Model.id | optional SId | `id` (currently required) | ✅ | ❌ | ✅/✅/✅ | 10310 | `test_model.py` | 🟡 | ✅ | 2a |
| §4.2 (36) | Model.name | optional | `name` | ✅ | ❌ | ✅/✅/✅ | — | `test_sbml_writer.py` | 🟡 | ✅ | 2d |
| §4.2.1 (38) | Model.sboTerm | optional; branch SBO:0000231 or SBO:0000004 | *`sbo_term`* | ❌ | ❌ | ❌ | 10701 | — | ❌ | ✅ | 2a/2c |
| §4.2.2 (38) | Model.substanceUnits | optional, no default | *`substance_units`* (hard-coded `substance`) | 🟡 | ❌ | ❌ | 20233 | — | 🟡 | ✅ | 2a/2c |
| §4.2.3 (38) | Model.timeUnits | optional | `time_units` (written as `time` UD regardless) | 🟡 | ❌ | ❌ | 20217 | — | 🟡 | ✅ | 2c |
| §4.2.4 (38) | Model.volumeUnits / areaUnits / lengthUnits | optional | *`volume_units`/`area_units`/`length_units`* (hard-coded) | 🟡 | ❌ | ❌ | 20218–20220 | — | 🟡 | ✅ | 2a/2c |
| §4.2.5 (39) | Model.extentUnits | optional | *`extent_units`* (hard-coded) | 🟡 | ❌ | ❌ | 20221 | — | 🟡 | ✅ | 2a/2c |
| §4.2.6 (39) | Model.conversionFactor | optional SIdRef → constant Parameter | *`conversion_factor`* | ❌ | ❌ | ❌ | 20216, 20705 | — | ❌ | ✅ | 2a/2c |
| §4.2.7 (39) | ListOf* containers (may be empty in L3V2) | optional | lists on `ODEModel` | ✅ (libsbml) | ❌ | — | 20203 (n/a), 20205–20232 | — | 🟡 | ✅ | 2c |
| §6.6 (105) | Model history (creators, created, modified) | optional; requires metaid | *`history`* | ❌ | ❌ | ❌ | — | — | ❌ | ✅ | 2a/2c |

## §4.3 FunctionDefinition (pp. 40–42)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.3.1 (40) | FunctionDefinition.id | required SId | *`FunctionDefinition.id`* | ❌ | ❌ | ❌ | 10301 | — | ❌ | ✅ | 2a |
| §4.3.2 (40) | math: one `lambda` with 0..n `bvar` + body | optional (0..1) | *`arguments`, `formula`* | ❌ | ❌ | ❌ | 20301, 20304–20308 | — | ❌ | ✅ | 2a/2b/2c |
| §4.3.2 (40) | body may reference only its bvars and (as call heads) other FunctionDefinitions; **no** csymbols (`time`, `avogadro`, `delay`, `rateOf`) | — | IR validator | ❌ | ❌ | ❌ | 20304 | — | ❌ | ✅ | 2a |
| §4.3.2 (41) | no recursion (direct or indirect) | — | IR validator | ❌ | ❌ | ❌ | 20303 | — | ❌ | ✅ | 2a |
| §4.3.3 (41) | sboTerm (SBO:0000064 branch) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10702 | — | ❌ | ✅ | 2c |
| §4.3.4 (41) | calls: arity must match | — | formula calls | ❌ | ❌ | ❌ | 10214, 10219 | — | ❌ | ✅ | 2b |
| §4.3.5 / §7.9 (41, 133) | examples | — | golden fixture | ✅ | ✅ | — | — | `test_spec_examples.py` | ✅ | ✅ | 2g |

## §4.4 UnitDefinition and Unit (pp. 42–46)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.4.1 (42) | UnitDefinition.id | required UnitSId, not a base unit | *`UnitDefinition.id`* | 🟡 (fixed table of 7) | ❌ | ❌ | 10302, 10311, 20401 | — | 🟡 | ✅ | 2a |
| §4.4.1 (43) | listOfUnits may be empty (= undefined unit) | optional | *`UnitDefinition.units`* | ❌ | ❌ | ❌ | 20413 (n/a) | — | ❌ | ✅ | 2a/2c |
| §4.4.2 (43) | Unit.kind (Table 2 base units, incl. `avogadro`, `dimensionless`, `item`) | required | *`Unit.kind`* | 🟡 (fixed) | ❌ | ❌ | 20421 | — | 🟡 | ✅ | 2a |
| §4.4.2 (44) | Unit.exponent (double) | required | *`Unit.exponent`* | 🟡 | ❌ | ❌ | 20416 | — | 🟡 | ✅ | 2a |
| §4.4.2 (44) | Unit.scale (int) | required | *`Unit.scale`* | 🟡 | ❌ | ❌ | 20417 | — | 🟡 | ✅ | 2a |
| §4.4.2 (44) | Unit.multiplier (double) | required | *`Unit.multiplier`* | 🟡 | ❌ | ❌ | 20418 | — | 🟡 | ✅ | 2a |
| §4.4.3 (44) | semantics: `(multiplier·10^scale·kind)^exponent` | — | — | — | — | — | — | — | ❌ | ✅ (reader + units check) | 2d/2h |
| §4.4.4 (45) | only declared/used units are written | — | writer | ❌ (always writes 7 fixed defs) | — | — | — | — | ❌ | ✅ | 2c |
| — | legacy 0.1 unit names (`substance`, `volume`, `time`, `concentration`, `rate`, `per_second`, `per_mole_per_second`) keep resolving | — | writer | ✅ | — | ✅ | — | `test_validators.py` | 🟡 | ✅ (emit only if used) | 2c |

## §4.5 Compartment (pp. 46–49)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.5.1 (46) | id | required | `id` | ✅ | ❌ | ✅/✅/✅ | 10301 | `test_model.py` | 🟡 | ✅ | 2d |
| §4.5.2 (47) | spatialDimensions: any double (0, 1, 2, 3, non-integer) or unset | optional, no default | *`spatial_dimensions`* (hard-coded 3) | 🟡 | ❌ | ❌ | 20514 | — | 🟡 | ✅ | 2a/2c |
| §4.5.3 (47) | size | optional, no default | `size` (default 1.0 in IR) | 🟡 (never unset) | ❌ | ✅/✅/✅ | 20515 | — | 🟡 | ✅ | 2a/2c |
| §4.5.4 (48) | units (default from model volume/area/length units by dimension) | optional | `units` (default `litre`; writer ignores it and writes `volume`) | 🟡 (bug: ignores IR value) | ❌ | ❌ | 20507–20513, 20518 | — | 🟡 | ✅ | 2c |
| §4.5.5 (48) | constant | required | `constant` | ✅ | ❌ | ❌ | 20516 | — | 🟡 | ✅ | 2d/2f |
| §4.5.6 (49) | sboTerm (SBO:0000236 branch; SBO:0000410 = default compartment, §8.2.2) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10712 | — | ❌ | ✅ | 2c |
| §4.5.7 / §7.12 (49, 137) | non-3D compartments; examples | — | golden fixture | ✅ | ✅ | — | — | `test_spec_examples.py` | ✅ | ✅ | 2g |

## §4.6 Species (pp. 49–53)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.6.1 (49) | id | required | `id` | ✅ | ❌ | ✅/✅/✅ | 10301 | `test_model.py` | 🟡 | ✅ | 2d |
| §4.6.2 (49) | sboTerm (SBO:0000236 branch) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10713 | — | ❌ | ✅ | 2c |
| §4.6.3 (50) | compartment | required SIdRef | `compartment` | ✅ | ❌ | 🟡 (single default compartment) | 20601, 20614 | — | 🟡 | ✅ | 2a/2f |
| §4.6.4 (50) | initialAmount | optional; exclusive with initialConcentration | *`initial_amount`* (`initial_value` legacy) | 🟡 (**D4**) | ❌ | ✅/✅/✅ | 20609, 20618 | — | 🟡 | ✅ | 2a/2c |
| §4.6.4 (50) | initialConcentration | optional | *`initial_concentration`* | ❌ (**D4**) | ❌ | ❌ | 20609, 20619 | — | ❌ | ✅ | 2a/2c/2f |
| §4.6.4 (50) | substanceUnits (default: model substanceUnits) | optional | `units` | 🟡 (`mole` → `substance` remap) | ❌ | 🟡 | 20608, 20616 | — | 🟡 | ✅ | 2c |
| §4.6.5 (51) | hasOnlySubstanceUnits: `ci` means amount (true) or concentration (false) | required | `has_only_substance_units` (default True) | 🟡 (always true from parsers) | ❌ | ❌ | 20620 | — | 🟡 | ✅ | 2a/2c/2f |
| §4.6.5 (51) | interpretation table (Table 5: amount/conc × hOSU) incl. rate rules on concentration species | — | writer + reader | ❌ | ❌ | ❌ | — | — | ❌ | ✅ (simulation test) | 2c/3 |
| §4.6.6 (51) | boundaryCondition | required | `boundary_condition` | ✅ | ❌ | ❌ | 20621 | — | 🟡 | ✅ | 2d/2f |
| §4.6.6 (51) | constant | required | `constant` | ✅ | ❌ | ❌ | 20622 | — | 🟡 | ✅ | 2d/2f |
| §4.6.6 (52) | Table 4: boundary × constant × reactions/rules | — | IR validator | ❌ | ❌ | ❌ | 20610, 20611 | — | ❌ | ✅ | 2a |
| §4.6.7 (52) | conversionFactor | optional SIdRef → constant Parameter | *`conversion_factor`* | ❌ | ❌ | ❌ | 20617, 20705 | — | ❌ | ✅ | 2a/2c |
| §4.6.8 (53) | numerical value with variable compartment size | — | semantics | ❌ | ❌ | — | — | — | ❌ | ✅ (simulation test) | 3 |

## §4.7 Parameter (pp. 53–56)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.7.1 (54) | id | required | `id` | ✅ | ❌ | ✅/✅/✅ | 10301 | `test_model.py` | 🟡 | ✅ | 2d |
| §4.7.2 (54) | value | optional, no default | `value` (required in IR) | 🟡 | ❌ | ✅/✅/✅ | 20703 | — | 🟡 | ✅ | 2a |
| §4.7.3 (55) | units | optional | `units` (default `dimensionless`) | ✅ | ❌ | 🟡 | 20701, 20702, 10313 | — | 🟡 | ✅ | 2c |
| §4.7.4 (55) | constant | required | `constant` | ✅ | ❌ | ❌ (AR targets missing: **D1**) | 20704, 20901 | — | 🟡 | ✅ | 2a/2f |
| §4.7.5 (55) | sboTerm (SBO:0000545 branch) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10703 | — | ❌ | ✅ | 2c |

## §4.8 InitialAssignment (pp. 56–59)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.8.1 (56) | id | optional SId | *`InitialAssignment.id`* | ❌ | ❌ | ❌ | 10301 | — | ❌ | ✅ | 2a |
| §4.8.2 (56) | symbol: compartment/species/species ref/parameter (not reaction) | required | *`symbol`* | ❌ | ❌ | ❌ | 20801, 20802 | — | ❌ | ✅ | 2a |
| §4.8.3 (57) | math | optional (0..1) | *`formula`* | ❌ | ❌ | ❌ | 20804 | — | ❌ | ✅ | 2a/2c |
| §4.8.4 (57) | sboTerm (SBO:0000064) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10704 | — | ❌ | ✅ | 2c |
| §4.8.5 (57) | semantics: overrides attribute value; species value per hOSU; no IA + AR on same symbol | — | IR validator | ❌ | ❌ | ❌ | 20803 | — | ❌ | ✅ | 2a/3 |

## §4.9 Rules (pp. 59–66)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.9.1 (60) | Rule.math | optional (0..1) | `formula` | ✅ | ❌ | ✅/✅/✅ | 20907 | `test_sbml_writer.py` | 🟡 | ✅ | 2d |
| §4.9.1 (60) | Rule id/name/sboTerm (SBO:0000064) | optional | *SBase fields* | ❌ | ❌ | ❌ | 10705 | — | ❌ | ✅ | 2a/2c |
| §4.9.2 (61) | AlgebraicRule (`0 = f(x)`) | — | *`AlgebraicRule`* | ❌ | ❌ | ❌ | 10601 | — | ❌ | ✅ | 2a/2c |
| §4.9.3 (62) | AssignmentRule.variable: compartment/species/species ref/parameter, constant=false | required | `AssignmentRule.variable` | 🟡 (**D1**: target not declared) | ❌ | 🟡 | 20901, 20903 | — | 🟡 | ✅ | 2a/2c |
| §4.9.4 (63) | RateRule.variable: same classes, constant=false | required | `RateRule.variable` | ✅ | ❌ | ✅/✅/✅ | 20902, 20904 | `test_sbml_writer.py` | 🟡 | ✅ | 2a |
| §4.9.5 (64) | one rule per variable; no AR+RR on same variable | — | IR validator | ❌ | ❌ | ❌ | 10304 | — | ❌ | ✅ | 2a |
| §4.9.5 (64) | no algebraic loops among assignment rules (and reaction rates) | — | `structure.algebraic_loops` | — | — | — | 20906 | `test_structure.py`, `test_validators.py` | ✅ | ✅ | 2h |
| §4.9.5 (65) / App. B | model must not be overdetermined | — | `structure.overdetermined` | — | — | — | 10601 | `test_structure.py`, `test_validators.py` | ✅ | ✅ | 2h |
| §4.9.6 / §7.5–7.6 (65, 124–128) | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py` | ✅ | ✅ | 2g |

## §4.10 Constraint (pp. 66–68)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.10.1 (66) | math (boolean) | optional (0..1) | *`Constraint.formula`* | ❌ | ❌ | ❌ | 21001 (n/a), 21007 | — | ❌ | ✅ | 2a/2c |
| §4.10.2 (67) | message (XHTML) | optional | *`Constraint.message`* | ❌ | ❌ | ❌ | 21004, 21005, 21008 | — | ❌ | ✅ | 2a/2c |
| §4.10.3 (67) | semantics: simulation stops/flags when false (tool-defined) | — | docs | — | — | — | — | — | ❌ | ✅ (documented) | 6 |
| §4.10 / Table 6 | id/name/sboTerm (SBO:0000064) | optional | *SBase fields* | ❌ | ❌ | ❌ | 10706 | — | ❌ | ✅ | 2c |

## §4.11 Reaction (pp. 68–79)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.11.1 (69) | Reaction.id | required | *`Reaction.id`* | ❌ | ❌ | ❌ | 10301 | — | ❌ | ✅ | 2a |
| §4.11.1 (69) | Reaction.reversible | required | *`reversible`* | ❌ | ❌ | ❌ | 21108 | — | ❌ | ✅ | 2a |
| §4.11.1 (69) | Reaction.compartment | optional SIdRef | *`compartment`* | ❌ | ❌ | ❌ | 21107 | — | ❌ | ✅ | 2a |
| §4.11.1 (69) | reactants / products / modifiers lists (may all be empty in L3V2) | optional | *`reactants`, `products`, `modifiers`* | ❌ | ❌ | ❌ | 21101 (n/a), 21104, 21105 | — | ❌ | ✅ | 2a |
| §4.11.1 (69) | sboTerm (SBO:0000231 branch) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10707 | — | ❌ | ✅ | 2c |
| §4.11.2 (70) | SimpleSpeciesReference.species | required | *`SpeciesReference.species`* | ❌ | ❌ | ❌ | 21111 | — | ❌ | ✅ | 2a |
| §4.11.2 (70) | SimpleSpeciesReference.id (usable in math as stoichiometry) | optional SId | *`SpeciesReference.id`* | ❌ | ❌ | ❌ | 10301 | — | ❌ | ✅ | 2a |
| §4.11.3 (71) | SpeciesReference.stoichiometry | optional, no default | *`stoichiometry`* | ❌ | ❌ | ❌ | 21114 | — | ❌ | ✅ | 2a |
| §4.11.3 (71) | SpeciesReference.constant (variable stoichiometry via rules/IA/events) | required | *`constant`* | ❌ | ❌ | ❌ | 21115, 20903 | — | ❌ | ✅ | 2a |
| §4.11.3 (72) | sboTerm (SBO:0000003 branch) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10708 | — | ❌ | ✅ | 2c |
| §4.11.4 (73) | ModifierSpeciesReference.species | required | *`ModifierSpeciesReference.species`* | ❌ | ❌ | ❌ | 21111 | — | ❌ | ✅ | 2a |
| §4.11.5 (74) | KineticLaw.math (substance/time = extent/time) | optional (0..1) | *`KineticLaw.formula`* | ❌ | ❌ | ❌ | 21130, 10541 | — | ❌ | ✅ | 2a/2c |
| §4.11.5 (75) | KineticLaw sboTerm (SBO:0000001) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10709 | — | ❌ | ✅ | 2c |
| §4.11.6 (75) | LocalParameter.id (LocalSId, shadows globals) | required | *`LocalParameter.id`* | ❌ | ❌ | ❌ | 10303 | — | ❌ | ✅ | 2a/2b |
| §4.11.6 (76) | LocalParameter.value / units | optional | *`value`, `units`* | ❌ | ❌ | ❌ | 21171, 21174 | — | ❌ | ✅ | 2a |
| §4.11.6 (76) | LocalParameter has no `constant` (always constant; cannot be a rule/event target) | — | — | ❌ | ❌ | ❌ | 21172, 21173 | — | ❌ | ✅ | 2a |
| §4.11.7 (77) | species ODE: `dn/dt = Σ stoich · rate · conversionFactor` (+ boundary/constant exclusions) | — | writer/reader; *`ODEModel.species_odes()`* | ❌ | ❌ | ❌ | — | — | ❌ | ✅ (simulation test) | 2c/3 |
| §4.11.7 (78) | conversion factors (species-level overrides model-level) | — | *`conversion_factor`* | ❌ | ❌ | ❌ | 20216, 20617 | — | ❌ | ✅ | 2c/3 |
| §4.11.8 (79) | reaction id in math = reaction rate | — | formula symbols | ❌ | ❌ | ❌ | 10215 | — | ❌ | ✅ | 2b |
| App. C (178) | unit consistency with variable stoichiometry | — | docs + reader | ❌ | ❌ | ❌ | 10514 | — | ❌ | ✅ (documented) | 2h/6 |
| §7.1–7.4, 7.7, 7.8, 7.13 | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py` | ✅ | ✅ | 2g |

## §4.12 Event (pp. 79–91)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4.12.1 (81) | Event.id / name | optional | *`id`, `name`* | ❌ | ❌ | ❌ | 10301 | — | ❌ | ✅ | 2a |
| §4.12.1 (81) | Event.useValuesFromTriggerTime | required | *`use_values_from_trigger_time`* (hard-coded true) | 🟡 (**D5**) | ❌ | ❌ | 21208 | — | 🟡 | ✅ | 2a/2c |
| §4.12.1 (81) | Event sboTerm (SBO:0000231) | optional | *`sbo_term`* | ❌ | ❌ | ❌ | 10710 | — | ❌ | ✅ | 2c |
| §4.12.2 (81) | Trigger (0..1 in L3V2) math (boolean) | optional | `trigger_formula` | ✅ | ❌ | ❌/✅/✅ | 21201 (n/a), 21209 | `test_sbml_writer.py` | 🟡 | ✅ | 2a |
| §4.12.2 (82) | Trigger.initialValue | required | *`trigger.initial_value`* (hard-coded false) | 🟡 (**D5**) | ❌ | ❌ | 21229 | — | 🟡 | ✅ | 2a/2c |
| §4.12.2 (82) | Trigger.persistent | required | *`trigger.persistent`* (hard-coded true) | 🟡 (**D5**) | ❌ | ❌ | 21228 | — | 🟡 | ✅ | 2a/2c |
| §4.12.2 | Trigger sboTerm / SBase | optional | *SBase fields on Trigger* | ❌ | ❌ | ❌ | 10716 | — | ❌ | ✅ | 2c |
| §4.12.3 (83) | Priority (0..1), math numeric | optional | *`priority`* | ❌ | ❌ | ❌ | 21230, 21231, 10565 | — | ❌ | ✅ | 2a/2c |
| §4.12.4 (84) | Delay (0..1), math expression in time units | optional | `delay` (float only) | 🟡 (**D5**) | ❌ | ❌/🟡/❌ | 21210, 21221, 10551, 10717 | — | 🟡 | ✅ | 2a/2c |
| §4.12.5 (86) | EventAssignment.variable: compartment/species/species ref/parameter, constant=false | required | `assignments` keys | 🟡 (not checked) | ❌ | ❌/✅/✅ | 21211, 21212, 10305, 10306 | — | 🟡 | ✅ | 2a |
| §4.12.5 (86) | EventAssignment.math (species value per hOSU) | optional (0..1) | `assignments` values | ✅ | ❌ | ❌/✅/✅ | 21213 | — | 🟡 | ✅ | 2d |
| §4.12.5 | EventAssignment sboTerm / SBase | optional | *SBase fields* | ❌ | ❌ | ❌ | 10711 | — | ❌ | ✅ | 2c |
| §4.12.7 (89) | execution semantics: trigger transition false→true, delay, persistence, priority ordering, simultaneity, useValuesFromTriggerTime, t=0 with initialValue | — | semantics (delegated to simulator) | ❌ | ❌ | — | — | — | ❌ | ✅ (test-suite cases pass) | 3 |
| §7.11, §7.14 (135, 143) | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py` | ✅ | ✅ | 2g |

## §5 SBO (pp. 91–99)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §5.2.3 Table 6 (98) | sboTerm on every class; branch per class (Model 231/004, FunctionDefinition 064, Compartment 236, Species 236, Reaction 231, Parameter 545, SpeciesReference 003, Modifier 003, KineticLaw 001, LocalParameter 545, IA/rules/constraint/trigger/priority/delay/EA 064, Event 231) | optional | *`sbo_term`* on every IR class | ❌ | ❌ | ❌ | 10701–10719 | — | ❌ | ✅ (written, read, branch reported by validator) | 2a/2c/2h |
| §5.3 (97) | SBO in sboTerm, not in annotation | — | — | — | — | — | — | — | ❌ | ✅ | 2c |

## §6 Annotations (pp. 100–112)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status | Target | Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §6.2–6.3 (100–101) | RDF annotation in `rdf:RDF` with `rdf:about="#metaid"` | — | *`annotations`* | ❌ (helper unused) | ❌ | ❌ | 10401, 10402 | `test_annotations.py` (helper only) | ❌ | ✅ | 2a/2c |
| §6.4 (102) | URIs (identifiers.org recommended, §8.1.4) | — | *`CVTerm.resources`* | ❌ | ❌ | ❌ | — | — | ❌ | ✅ | 2c |
| §6.5 (103) | relation elements: BQB_* (biological) and BQM_* (model) qualifiers | — | *`CVTerm.qualifier`* | 🟡 (BQB only, helper) | ❌ | ❌ | — | `test_annotations.py` | 🟡 | ✅ | 2a/2c |
| §6.5 (104) | nested annotations (`bqbiol:*` with nested RDF) | — | — | — | — | — | — | — | ⛔ not supported in 0.2 (rare); reader keeps raw XML | ⛔ | 2d |
| §6.6 (105) | ModelHistory: creators (vCard4 family/given/email/organisation), created, modified (W3CDTF) | optional | *`ODEModel.history`* | ❌ | ❌ | ❌ | — | — | ❌ | ✅ | 2a/2c |
| §3.2.6 (16) | non-RDF annotation XML preserved | optional | *`annotation_xml`* | ❌ | ❌ | ❌ | 10401–10404 | — | ❌ | ✅ | 2c/2d |

## §7 Examples (pp. 113–145) — golden fixtures (Phase 2g)

Each example is built by hand through the IR and must give the spec's own XML back (`tests/test_spec_examples.py`), and `from_sbml` → writer must give the same document. Both sides are normalised by a libsbml read and write; math is compared up to the order of operands of `+` and `*`, with literals (and their `sbml:units`) and identifiers compared exactly. Two PDF typos are fixed in the fixtures (see `tests/fixtures/spec_examples/README.md`).

| Spec § (page) | Example | Constructs exercised | Fixture | Status | Target | Phase |
|---|---|---|---|---|---|---|
| §7.1 (113) | Simple enzyme reaction | reactions, kinetic laws, units | `example_7_01.xml` | ✅ | ✅ | 2g |
| §7.2 (115) | conversionFactor | conversion factors, multi-compartment | `example_7_02.xml` | ✅ | ✅ | 2g |
| §7.3 (118) | conversionFactor alternative | same, via rates | `example_7_03.xml` | ✅ | ✅ | 2g |
| §7.4 (120) | Discrete dimerization | item units, avogadro | `example_7_04.xml` | ✅ | ✅ | 2g |
| §7.5 (124) | Assignment rules | assignment rules + reactions | `example_7_05.xml` | ✅ | ✅ | 2g |
| §7.6 (126) | Algebraic rules | algebraic rule | `example_7_06.xml` | ✅ | ✅ | 2g |
| §7.7 (128) | boundaryCondition × constant | Table 4 combinations | `example_7_07.xml` | ✅ | ✅ | 2g |
| §7.8 (130) | Multi-compartment → ODEs | compartment volumes in rates | `example_7_08.xml` | ✅ | ✅ | 2g |
| §7.9 (133) | Function definitions | lambda | `example_7_09.xml` | ✅ | ✅ | 2g |
| §7.10 (134) | Delay functions | delay csymbol | `example_7_10.xml` | ✅ | ✅ | 2g |
| §7.11 (135) | Events | events, delays | `example_7_11.xml` | ✅ | ✅ | 2g |
| §7.12 (137) | Two-dimensional compartments | spatialDimensions 2 | `example_7_12.xml` | ✅ | ✅ | 2g |
| §7.13 (141) | Reaction at a membrane | reaction compartment, mixed dims | `example_7_13.xml` | ✅ | ✅ | 2g |
| §7.14 (143) | Non-persistent trigger + delay | persistent=false, delay | `example_7_14.xml` | ✅ | ✅ | 2g |
| §8.2.3 (151) | Fully determined model with an algebraic rule | algebraic rule, event | `section_8_2_3.xml` | ✅ | ✅ | 2g |

## §8 Recommended practices (pp. 146–154)

| Spec § (page) | Practice | Applies to ode2sbml as | Status | Target | Phase |
|---|---|---|---|---|---|
| §8.1.1 (146) | Readable generated ids; `name` shown when present | ids come from user names; never auto-generate ids except metaids | 🟡 | ✅ | 2c |
| §8.1.2 (146) | Prefer attribute values to InitialAssignment for plain numbers | writer uses attributes when the value is a number; IA only for expressions | ❌ | ✅ | 2c/2f |
| §8.1.3 (147) | `constant=true` unless changed; species usually `constant=false` | writer sets `constant=false` only for rule/event/reaction targets (D1) | 🟡 | ✅ | 2a/2c |
| §8.1.4 (147) | identifiers.org URIs; annotate the specific element | docs + examples use identifiers.org; per-component annotations | ❌ | ✅ | 2c/6 |
| §8.2.1 (148) | Declare units of all quantities; Table 9 recommended kinds | units declared from what is used; validator reports Table 9 deviations | 🟡 | ✅ | 2c/2h |
| §8.2.2 (150) | Always set compartment size; SBO:0000410 for a default compartment | parsers set size; default compartment created by parsers gets SBO:0000410 | 🟡 | ✅ | 2f |
| §8.2.3 (151) | Prefer AssignmentRule to AlgebraicRule; check both equation sets with events | `structure.overdetermined_at_events` (DEC-019); validator Warning 10601; `test_structure.py` | ✅ | ✅ | 2h/6 |
| §8.2.4 (153) | Kinetic laws in amount/time (multiply by volume) | docs for Convention B/C reactions; tutorial | ❌ | ✅ | 2f/6 |
| §8.2.5 (153) | Undefined event ordering; simultaneity caveats | docs (events tutorial) | ❌ | ✅ | 6 |

## Appendices B and C

| Spec § (page) | Construct | Target behaviour | Status | Target | Phase |
|---|---|---|---|---|---|
| App. A (155) | Validation rules | see [spec-coverage-appendix-a.md](spec-coverage-appendix-a.md) | 🟡 | ✅ | 2a–2h |
| App. B (175) | Overdetermination: bipartite graph of equations × variables, maximal matching; every equation matched | `structure.overdetermined` (bipartite matching), agrees with libsbml 10601 on all 1533 in-scope test-suite cases; Appendix B's own example (p. 176) is a fixture; `test_structure.py` | ✅ | ✅ | 2h |
| App. C (178) | Unit consistency in kinetic laws with variable stoichiometry | documented; reader preserves stoichiometry math; validator reports 10514 | ❌ | ✅ (documented + tested) | 2h/6 |

---

## Cross-cutting items (not spec rows, but required by the standing order)

| Item | Where | Status | Target | Phase |
|---|---|---|---|---|
| `schema_version` on `ODEModel`; 0.1.x JSON loads | `model.py` | ❌ | ✅ | 2a |
| `from_sbml(path_or_string)` reader | `converters/sbml_reader.py` | ❌ | ✅ | 2d |
| `to_python(ir, convention="B"/"C")` emitter | `converters/python_emitter.py` | ❌ | ✅ (recommended) | 2e |
| SBML Test Suite benchmark (semantic + syntactic) | `benchmarks/testsuite/` | ❌ | ✅ | 3 |
| PEtab v1 (D6 fixed) and v2 export | `converters/petab_writer.py` | 🟡 (v1 with D6) | ✅ | 4 |
| CI / packaging (D7, D8, D9) | `.github/`, `pyproject.toml` | ❌ | ✅ | 6 |
