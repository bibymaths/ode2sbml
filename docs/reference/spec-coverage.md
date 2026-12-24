# SBML L3V2 Core coverage matrix

Source: SBML Level 3 Version 2 Core, Release 2 (29 March 2019), `docs/reference/spec/sbml-l3v2-core-rel2.pdf`.
Page numbers are the PDF's printed page numbers. The validation rules (Appendix A) have their own generated
table: [spec-coverage-appendix-a.md](spec-coverage-appendix-a.md).

This matrix is the contract for v0.2.0 (`.claude/STANDING_ORDER.md` §4). A row is ✅ only when a passing test
that cites the spec section exists; `tests/test_coverage_matrix.py` checks that every ✅ row names tests that
exist and cite the row's section, that every ⛔ row gives a reason, and that no row is open. The README
feature table is derived from this file.

**Status legend:** ✅ done (passing spec-citing test) · ⛔ out of scope (reason given) · — not applicable.
**Columns:** *IR field* is the attribute on the Pydantic IR (`ode2sbml/model.py`). *Writer* is
`to_sbml`/`model_to_sbml_string`, *Reader* is `from_sbml`. *Parser A/B/C* are `from_function` (restricted by
design to species, parameters, rate and assignment rules: `—` there), `from_dict` and `from_sympy`.
Test references without a directory are in `tests/`; `test_spec_coverage.py` holds one test per row.
Simulation semantics are checked on the SBML Test Suite 3.5.0 by
`benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[…]`, which requires every in-scope case
with the listed tags to pass (or, where libroadrunner cannot simulate, to be written structurally equivalent).

Audit: 2026-12-24 on `feat/l3v2-core-completion` (the Phase 1 baseline was `main` @ abf6f40, v0.1.3).

---

## §3.1 Primitive data types (pp. 11–14)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §3.1.2 (11) | boolean | `true`/`false`/`1`/`0` | Python `bool` | ✅ | ✅ | ✅/✅/✅ | 20516, 20620–20622 | `test_spec_coverage.py::test_s3_1_2_boolean_attributes_round_trip` | ✅ |
| §3.1.3 (11) | int | 32-bit signed | `Unit.scale: int` | ✅ | ✅ | —/✅/✅ | 20417 | `test_spec_coverage.py::test_s3_1_3_int_unit_scale` | ✅ |
| §3.1.4 (11) | positiveInteger | > 0 | — (`level`/`version`, set by libsbml) | ✅ | ✅ | — | 20105, 20106 | `test_spec_coverage.py::test_s3_1_4_positive_integer_level_and_version` | ✅ |
| §3.1.5 (11) | double incl. `INF`, `-INF`, `NaN` | IEEE 754 | `float` | ✅ | ✅ | ✅/✅/✅ | 20515, 20618, 20703 | `test_spec_coverage.py::test_s3_1_5_double_special_values` | ✅ |
| §3.1.6 (12) | ID (metaid) | XML ID | `SBase.metaid` | ✅ | ✅ | —/✅/✅ | 10307, 10309 | `test_spec_coverage.py::test_s3_1_6_xml_id_metaid` | ✅ |
| §3.1.7 (13) | SId | `[A-Za-z_][A-Za-z0-9_]*` | `id` (`_validate_sbml_id`) | ✅ | ✅ | ✅/✅/✅ | 10310 | `test_spec_coverage.py::test_s3_1_7_sid_syntax` | ✅ |
| §3.1.8 (13) | SIdRef | refers to an SId | references in IR | ✅ | ✅ | ✅/✅/✅ | 20601, 20901, 21211 … | `test_spec_coverage.py::test_s3_1_8_sidref_must_resolve` | ✅ |
| §3.1.9 (13) | UnitSId | SId syntax; own namespace | `UnitDefinition.id` | ✅ | ✅ | —/✅/✅ | 10311, 10302 | `test_spec_coverage.py::test_s3_1_9_unit_sid_syntax` | ✅ |
| §3.1.10 (13) | UnitSIdRef | base unit or UnitDefinition | `units` fields | ✅ | ✅ | ✅/✅/✅ | 10313 | `test_spec_coverage.py::test_s3_1_10_unit_sidref_base_or_defined` | ✅ |
| §3.1.11 (14) | LocalSId | scoped to KineticLaw | `LocalParameter.id` | ✅ | ✅ | —/✅/✅ | 10303 | `test_spec_coverage.py::test_s3_1_11_local_sid_scoped_to_kinetic_law` | ✅ |
| §3.1.12 (14) | SBOTerm | `SBO:` + 7 digits | `SBase.sbo_term` (int accepted) | ✅ | ✅ | —/✅/✅ | 10308 | `test_spec_coverage.py::test_s3_1_12_sbo_term_syntax` | ✅ |

## §3.2 SBase (pp. 14–18) — applies to every component below

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §3.2 (14) | SBase content on every class (model, function, unit, compartment, species, parameter, IA, rules, constraint, reaction, species refs, kinetic law, local parameter, event, trigger, delay, priority, EA) | optional | `SBase` base class | ✅ | ✅ | —/✅/✅ | 10401–10404, 10801–10805 | `test_spec_coverage.py::test_s3_2_every_component_carries_sbase_content` | ✅ |
| §3.2.1 (15) | SBase.id | optional (required on some classes) | `id` | ✅ | ✅ | ✅/✅/✅ | 10301, 10310 | `test_spec_coverage.py::test_s3_2_1_id` | ✅ |
| §3.2.2 (15) | SBase.name | optional string | `SBase.name` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s3_2_2_name` | ✅ |
| §3.2.3 (15) | SBase.metaid | optional ID; set automatically when annotations need it | `SBase.metaid` | ✅ | ✅ | —/✅/✅ | 10307, 10309 | `test_spec_coverage.py::test_s3_2_3_metaid_set_automatically_for_annotations` | ✅ |
| §3.2.4 (15) | SBase.sboTerm | optional | `SBase.sbo_term` | ✅ | ✅ | —/✅/✅ | 10308, 107xx | `test_spec_coverage.py::test_s3_2_4_sbo_term` | ✅ |
| §3.2.5 (15) | SBase.notes | optional XHTML | `SBase.notes` (text or XHTML) | ✅ | ✅ | ✅/✅/✅ | 10801–10805 | `test_spec_coverage.py::test_s3_2_5_notes_xhtml` | ✅ |
| §3.2.6 (16) | SBase.annotation | optional XML; one element per namespace | `annotations` (CVTerms) + `annotation_xml` | ✅ | ✅ | —/✅/✅ | 10401–10404 | `test_spec_coverage.py::test_s3_2_6_annotation_one_element_per_namespace` | ✅ |

## §3.3 Identifiers and names (pp. 18–20)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §3.3.1 (18) | single SId namespace per model (functions, reactions, events, species references, rule/IA/constraint ids included) | — | `ODEModel._check_namespaces` | ✅ | ✅ | ✅/✅/✅ | 10301 | `test_spec_coverage.py::test_s3_3_1_single_sid_namespace` | ✅ |
| §3.3.1 (18) | LocalSId scoping (local parameters shadow global ids inside their KineticLaw) | — | `KineticLaw.local_parameters` | ✅ | ✅ | —/✅/✅ | 10303 | `test_spec_coverage.py::test_s3_3_1_local_parameters_shadow_globals` | ✅ |
| §3.3.1 (18) | UnitSId namespace separate from SId | — | `ODEModel.unit_definitions` | ✅ | ✅ | —/✅/✅ | 10302 | `test_spec_coverage.py::test_s3_3_1_unit_namespace_separate` | ✅ |
| §4.4.2 Table 2 (44) | reserved base-unit names cannot be UnitDefinition ids | — | `UnitDefinition` validator | ✅ | ✅ | —/✅/✅ | 20401 | `test_spec_coverage.py::test_s4_4_2_table_2_base_units_reserved` | ✅ |
| §3.3.3 (19) | L3 package interplay | — | — | — | — | — | — | — | ⛔ core only; packages are refused (§4.1.3, DEC-005) |

## §3.4 Mathematics (pp. 20–33)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §3.4.1 (20) | tokens `cn`, `ci`, `csymbol`, `sep` | — | formula strings | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_tokens_cn_ci_csymbol`, `test_spec_coverage.py::test_s3_4_2_cn_types` | ✅ |
| §3.4.1 (20) | `apply`, `piecewise`/`piece`/`otherwise` | — | SymPy `Piecewise`, `piecewise(…)` | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_apply_piecewise` | ✅ |
| §3.4.1 (20) | `lambda` (FunctionDefinition only) | — | `FunctionDefinition` | ✅ | ✅ | —/✅/✅ | 20301 | `test_spec_coverage.py::test_s3_4_1_lambda_in_function_definitions` | ✅ |
| §3.4.1 (21) | relational `eq neq gt lt geq leq` | — | SymPy relationals | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_relational` | ✅ |
| §3.4.1 (21) | arithmetic `plus minus times divide power root abs exp ln log floor ceiling factorial` | — | SymPy (`log(x, b)` written as `ln(x)/ln(b)`) | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_arithmetic` | ✅ |
| §3.4.1 (21) | L3V2 additions `quotient max min rem` | — | `quotient`, `rem`, `Max`, `Min` | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_l3v2_additions`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.1]` | ✅ |
| §3.4.1 (21) | logical `and or xor not implies` | — | SymPy `And`/`Or`/`Xor`/`Not`/`Implies` | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_logical` | ✅ |
| §3.4.1 (21) | qualifiers `degree bvar logbase` | — | `root(n, x)`, `log(x, b)`, lambda | ✅ | ✅ | ✅/✅/✅ | 10202, 20308 | `test_spec_coverage.py::test_s3_4_1_qualifiers_degree_bvar_logbase` | ✅ |
| §3.4.1 (21) | trigonometric (24 functions) | — | SymPy trig/hyperbolic | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_trigonometric` | ✅ |
| §3.4.1 (21) | constants `true false notanumber pi infinity exponentiale` | — | SymPy `true`/`nan`/`pi`/`oo`/`E` | ✅ | ✅ | ✅/✅/✅ | 10202 | `test_spec_coverage.py::test_s3_4_1_constants`, `test_spec_coverage.py::test_s3_4_1_boolean_constants` | ✅ |
| §3.4.1 (21) | `semantics`, `annotation`, `annotation-xml` | — | — | not written | ✅ (content read, rest ignored) | — | 10202 | `test_spec_coverage.py::test_s3_4_1_semantics_and_annotation_are_read_and_ignored` | ✅ |
| §3.4.1 (21) | n-ary `plus times and or xor` with 0 arguments (MathML C.2.3) | identity element | — | — | ✅ | — | — | `test_spec_coverage.py::test_s3_4_1_nary_with_zero_arguments` | ✅ |
| §3.4.1 (21) | `min`/`max` with zero arguments | undefined | — | refused | refused | refused | — | `test_spec_coverage.py::test_s3_4_1_max_min_without_arguments_rejected`, `test_spec_coverage.py::test_s3_4_1_reader_refuses_max_min_without_arguments` | ✅ |
| §3.4.1 (20) | random expression trees survive SymPy → MathML → libsbml → SymPy | — | `mathml_utils` | ✅ | ✅ | — | 10201–10207 | `test_math_properties.py::test_sympy_mathml_libsbml_round_trip`, `test_math_properties.py::test_boolean_round_trip` | ✅ |
| §3.4.2 (21) | `cn` `type` = `real` / `integer` / `e-notation` / `rational` | `real` | SymPy `Float`/`Integer`/`Rational` | ✅ | ✅ | ✅/✅/✅ | 10206, 10207 | `test_spec_coverage.py::test_s3_4_2_cn_types` | ✅ |
| §3.4.2 (22) | `cn` `sbml:units` | optional | `units(value, unit)` in formulas | ✅ (D3) | ✅ | —/✅/✅ | 10220, 10221 | `test_spec_coverage.py::test_s3_4_2_cn_sbml_units`, `test_regressions.py::test_D3_multiplicative_literal_keeps_dimensionless_units` | ✅ |
| §3.4.3 (23) | `ci` meaning per component type (species, compartment, parameter, reaction → rate, species reference → stoichiometry, local parameter) | — | formula symbols | ✅ | ✅ | ✅/✅/✅ | 10215 | `test_spec_coverage.py::test_s3_4_3_ci_semantics_for_each_component_type` | ✅ |
| §3.4.4 (24) | booleans and numbers may stand for each other (true = 1, 0 = false) | — | formulas, unchanged | ✅ | ✅ | ✅/✅/✅ | — | `test_spec_coverage.py::test_s3_4_4_booleans_and_numbers_may_swap`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.4]` | ✅ |
| §3.4.5 (24) | whitespace in MathML | — | — | ✅ (libsbml) | ✅ | — | — | `test_spec_coverage.py::test_s3_4_5_whitespace_in_mathml_is_ignored` | ✅ |
| §3.4.6 (25) | csymbol `time` | — | `ODEModel.time_symbols` (default `t`, `time`) | ✅ (D2) | ✅ | ✅/✅/✅ | 10205, 10215 | `test_spec_coverage.py::test_s3_4_6_csymbol_time`, `test_spec_coverage.py::test_s3_4_6_time_symbol_clashing_with_a_component_is_refused`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.6-time]` | ✅ |
| §3.4.6 (25) | csymbol `avogadro` | — | `ODEModel.avogadro_symbol` | ✅ | ✅ | ✅/✅/✅ | 10205 | `test_spec_coverage.py::test_s3_4_6_csymbol_avogadro`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.6-avogadro]` | ✅ |
| §3.4.6 (26) | csymbol `delay(x, d)` | — | `delay(x, d)` | ✅ | ✅ | ✅/✅/✅ | 10205 | `test_spec_coverage.py::test_s3_4_6_csymbol_delay`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.6-delay]` | ✅ |
| §3.4.6 (26) | csymbol `rateOf(x)` (new in L3V2) | — | `rateOf(x)` | ✅ | ✅ | ✅/✅/✅ | 10205, 10223–10225 | `test_spec_coverage.py::test_s3_4_6_csymbol_rate_of`, `test_spec_coverage.py::test_appendix_a_10224_rate_of_an_algebraic_variable`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.6-rateOf]` | ✅ |
| §3.4.7 (27) | simulation time starts at 0; units = model timeUnits | — | `time_units` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s3_4_7_time_units` | ✅ |
| §3.4.8 (28) | initial conditions: attributes, then initial assignments and assignment rules at t = 0 | — | IR + writer | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s3_4_8_initial_values_attributes_then_assignments`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§3.4.8]` | ✅ |
| §3.4.9 (29) | underdetermined models allowed; overdetermined not | — | `structure.overdetermined` | ✅ | ✅ | — | 10601 | `test_spec_coverage.py::test_s3_4_9_underdetermined_models_are_allowed`, `test_structure.py::test_algebraic_rule_may_take_any_free_variable` | ✅ |
| §3.4.10 (30) | `constant` semantics (constant ⇒ no rule/event/reaction changes it) | — | `constant` fields | ✅ | ✅ | ✅/✅/✅ | 20903, 20904, 21212, 20611 | `test_spec_coverage.py::test_s3_4_10_constant_cannot_change` | ✅ |
| §3.4.11 (30) | boolean contexts (trigger, constraint, piece condition) | — | formulas | ✅ | ✅ | ✅/✅/✅ | — | `test_spec_coverage.py::test_s3_4_11_boolean_contexts` | ✅ |
| §3.4.12 (31) | units consistency; declared literals add no 99505 warnings | — | units fields | ✅ | ✅ | ✅/✅/✅ | 105xx, 99505 | `test_spec_coverage.py::test_s3_4_12_units_consistent_with_no_new_warnings`, `test_regressions.py::test_D3_no_undeclared_units_warning_for_fully_declared_model` | ✅ |
| §3.4.13 (33) | no implicit unit conversions | — | — | ✅ (none done) | ✅ | — | — | `test_spec_coverage.py::test_s3_4_13_no_implicit_unit_conversion` | ✅ |

## §4.1 SBML container (pp. 34–35)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.1 (34) | `sbml` xmlns, `level=3`, `version=2` | required, fixed | — | ✅ | ✅ | — | 20101–20108 | `test_spec_coverage.py::test_s4_1_level_version_namespace` | ✅ |
| §4.1.2 (34) | one `model` (0..1) | optional | — | ✅ | ✅ (refuses a document without one) | — | — | `test_spec_coverage.py::test_s4_1_2_one_optional_model` | ✅ |
| §4.1.3 (35) | package declarations | — | — | none written | refused, naming the package | — | 20104 | `test_spec_coverage.py::test_s4_1_3_package_documents_refused` | ✅ |
| §4.1 (34) | SBML container id, name, metaid, sboTerm, notes, annotation | optional | — | — | read and dropped, reported | — | — | `test_spec_coverage.py::test_s4_1_container_sbase_content_is_reported` | ⛔ no IR home; dropped with a report entry (DEC-005) |
| §4.1 (34) | L1/L2/L3V1 input upconverted to L3V2 | — | — | — | ✅ (libsbml converter; report) | — | — | `test_spec_coverage.py::test_s4_1_lower_levels_are_upconverted_with_report` | ✅ |

## §4.2 Model (pp. 36–40)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.2 (36) | Model.id | optional SId | `id` | ✅ | ✅ | ✅/✅/✅ | 10310 | `test_spec_coverage.py::test_s4_2_model_id_optional` | ✅ |
| §4.2 (36) | Model.name | optional | `name` | ✅ | ✅ | ✅/✅/✅ | — | `test_spec_coverage.py::test_s4_2_model_name` | ✅ |
| §4.2.1 (38) | Model.sboTerm | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10701 | `test_spec_coverage.py::test_s4_2_1_model_sbo_term` | ✅ |
| §4.2.2 (38) | Model.substanceUnits | optional, no default | `substance_units` | ✅ | ✅ | —/✅/✅ | 20233 | `test_spec_coverage.py::test_s4_2_2_to_4_2_5_model_unit_attributes` | ✅ |
| §4.2.3 (38) | Model.timeUnits | optional | `time_units` | ✅ | ✅ | —/✅/✅ | 20217 | `test_spec_coverage.py::test_s4_2_2_to_4_2_5_model_unit_attributes` | ✅ |
| §4.2.4 (38) | Model.volumeUnits / areaUnits / lengthUnits | optional | `volume_units`/`area_units`/`length_units` | ✅ | ✅ | —/✅/✅ | 20218–20220 | `test_spec_coverage.py::test_s4_2_2_to_4_2_5_model_unit_attributes` | ✅ |
| §4.2.5 (39) | Model.extentUnits | optional | `extent_units` | ✅ | ✅ | —/✅/✅ | 20221 | `test_spec_coverage.py::test_s4_2_2_to_4_2_5_model_unit_attributes` | ✅ |
| §4.2.6 (39) | Model.conversionFactor | optional SIdRef → constant Parameter | `conversion_factor` | ✅ | ✅ | —/✅/✅ | 20216, 20705 | `test_spec_coverage.py::test_s4_2_6_model_conversion_factor` | ✅ |
| §4.2.7 (39) | ListOf* containers (may be empty in L3V2) | optional | lists on `ODEModel` | ✅ (empty lists not written) | ✅ | — | 20205–20232 | `test_spec_coverage.py::test_s4_2_7_empty_model_and_lists` | ✅ |
| §6.6 (105) | Model history (creators, created, modified) | optional; requires metaid | `history` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s6_6_model_history` | ✅ |

## §4.3 FunctionDefinition (pp. 40–42)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.3.1 (40) | FunctionDefinition.id | required SId | `FunctionDefinition.id` | ✅ | ✅ | —/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_3_1_function_definition_id` | ✅ |
| §4.3.2 (40) | math: one `lambda` with 0..n `bvar` + body | optional (0..1) | `arguments`, `formula` | ✅ | ✅ | —/✅/✅ | 20301, 20305–20308 | `test_spec_coverage.py::test_s4_3_2_lambda_with_bvars_and_body`, `test_spec_coverage.py::test_s4_3_2_body_may_call_other_functions` | ✅ |
| §4.3 (40) | function calls simulate as their bodies | — | — | ✅ | ✅ | — | — | `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.3]` | ✅ |
| §4.3.2 (40) | body uses only its bvars and other functions: no model ids, no csymbols | — | IR validator | ✅ | ✅ | —/✅/✅ | 20304 | `test_spec_coverage.py::test_s4_3_2_body_only_its_arguments` | ✅ |
| §4.3.2 (41) | no recursion (direct or indirect) | — | IR validator | ✅ | ✅ | —/✅/✅ | 20303 | `test_spec_coverage.py::test_s4_3_2_no_recursion` | ✅ |
| §4.3.3 (41) | sboTerm (SBO:0000064 branch) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10702 | `test_spec_coverage.py::test_s4_3_3_function_definition_sbo_term` | ✅ |
| §4.3.4 (41) | calls: arity must match | — | formula calls | ✅ | ✅ | —/✅/✅ | 10214, 10219 | `test_spec_coverage.py::test_s4_3_4_call_arity_must_match` | ✅ |
| §4.3.5 / §7.9 (41, 133) | examples | — | golden fixture | ✅ | ✅ | — | — | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_09.xml]` | ✅ |

## §4.4 UnitDefinition and Unit (pp. 42–46)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.4.1 (42) | UnitDefinition.id | required UnitSId, not a base unit | `UnitDefinition.id` | ✅ | ✅ | —/✅/✅ | 10302, 10311, 20401 | `test_spec_coverage.py::test_s4_4_1_unit_definition_id` | ✅ |
| §4.4.1 (43) | listOfUnits may be empty (= undefined unit) | optional | `UnitDefinition.units` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s4_4_1_empty_unit_definition` | ✅ |
| §4.4.2 (43) | Unit.kind (Table 2 base units, incl. `avogadro`, `dimensionless`, `item`) | required | `Unit.kind` | ✅ | ✅ | —/✅/✅ | 20421 | `test_spec_coverage.py::test_s4_4_2_unit_kind_table_2`, `test_spec_coverage.py::test_s4_4_2_unit_kind_must_be_a_base_unit` | ✅ |
| §4.4.2 (44) | Unit.exponent (double), Unit.scale (int), Unit.multiplier (double) | required | `exponent`, `scale`, `multiplier` | ✅ | ✅ | —/✅/✅ | 20416–20418 | `test_spec_coverage.py::test_s4_4_2_exponent_scale_multiplier` | ✅ |
| §4.4.3 (44) | semantics: `(multiplier·10^scale·kind)^exponent` | — | — | ✅ | ✅ | — | 105xx | `test_spec_coverage.py::test_s4_4_3_unit_semantics_checked_by_unit_consistency` | ✅ |
| §4.4.4 (45) | only declared/used units are written | — | writer | ✅ | — | — | — | `test_spec_coverage.py::test_s4_4_4_only_used_units_are_written` | ✅ |
| §4.4 (42) | legacy 0.1 unit names (`substance`, `volume`, `time`, `concentration`, `rate`, `per_second`, `per_mole_per_second`) keep resolving, declared only when used | — | `LEGACY_UNITS` | ✅ | — | ✅/✅/✅ | — | `test_spec_coverage.py::test_s4_4_legacy_unit_names_still_resolve` | ✅ |

## §4.5 Compartment (pp. 46–49)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.5.1 (46) | id | required | `id` | ✅ | ✅ | ✅/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_5_1_compartment_id` | ✅ |
| §4.5.2 (47) | spatialDimensions: any double (0, 1, 2, 3, non-integer) or unset | optional, no default | `spatial_dimensions` (default 3) | ✅ | ✅ | —/✅/✅ | 20514 | `test_spec_coverage.py::test_s4_5_2_spatial_dimensions` | ✅ |
| §4.5.3 (47) | size | optional, no default | `size` | ✅ | ✅ | ✅/✅/✅ | 20515 | `test_spec_coverage.py::test_s4_5_3_size_optional` | ✅ |
| §4.5.4 (48) | units (default from model volume/area/length units by dimension) | optional | `units` | ✅ | ✅ | —/✅/✅ | 20507–20513, 20518 | `test_spec_coverage.py::test_s4_5_4_compartment_units` | ✅ |
| §4.5.5 (48) | constant | required | `constant` | ✅ | ✅ | —/✅/✅ | 20516 | `test_spec_coverage.py::test_s4_5_5_compartment_constant` | ✅ |
| §4.5 (46) | 0-D, non-unity, non-constant and multiple compartments simulate correctly | — | — | ✅ | ✅ | — | — | `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.5]` | ✅ |
| §4.5.6 (49) | sboTerm (SBO:0000236 branch; SBO:0000410 implicit compartment) | optional | `sbo_term` | ✅ | ✅ | ✅/✅/✅ | 10712 | `test_spec_coverage.py::test_s4_5_6_compartment_sbo_term` | ✅ |
| §4.5.7 / §7.12 (49, 137) | non-3D compartments; examples | — | golden fixture | ✅ | ✅ | — | — | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_12.xml]` | ✅ |

## §4.6 Species (pp. 49–53)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.6.1 (49) | id | required | `id` | ✅ | ✅ | ✅/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_6_1_species_id` | ✅ |
| §4.6.2 (49) | sboTerm (SBO:0000236 branch) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10713 | `test_spec_coverage.py::test_s4_6_2_species_sbo_term` | ✅ |
| §4.6.3 (50) | compartment | required SIdRef | `compartment` | ✅ | ✅ | ✅/✅/✅ | 20601, 20204 | `test_spec_coverage.py::test_s4_6_3_species_compartment` | ✅ |
| §4.6.4 (50) | initialAmount / initialConcentration | optional; exclusive | `initial_amount` (`initial_value` legacy), `initial_concentration` | ✅ (D4) | ✅ | ✅/✅/✅ | 20609, 20618, 20619 | `test_spec_coverage.py::test_s4_6_4_initial_amount_or_concentration`, `test_regressions.py::test_D4_species_initial_concentration_is_written` | ✅ |
| §4.6.4 (50) | substanceUnits (default: model substanceUnits) | optional | `units` | ✅ | ✅ | ✅/✅/✅ | 20608, 20616 | `test_spec_coverage.py::test_s4_6_4_substance_units` | ✅ |
| §4.6.5 (51) | hasOnlySubstanceUnits: `ci` means amount (true) or concentration (false) | required | `has_only_substance_units` | ✅ | ✅ | —/✅/✅ | 20620 | `test_spec_coverage.py::test_s4_6_5_has_only_substance_units`, `test_spec_coverage.py::test_s4_6_5_concentration_species_from_dict` | ✅ |
| §4.6.5 (51) | interpretation table (Table 5: amount/concentration × hOSU), rate rules on concentration species | — | writer + reader | ✅ | ✅ | — | — | `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.6.5]` | ✅ |
| §4.6.6 (51) | boundaryCondition, constant | required | `boundary_condition`, `constant` | ✅ | ✅ | —/✅/✅ | 20621, 20622 | `test_spec_coverage.py::test_s4_6_6_boundary_condition_and_constant` | ✅ |
| §4.6.6 (52) | Table 4: boundary × constant × reactions/rules | — | IR validator | ✅ | ✅ | —/✅/✅ | 20610, 20611 | `test_spec_coverage.py::test_s4_6_6_table_4`, `test_spec_coverage.py::test_s4_6_6_table_4_allowed_combinations`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.6.6]` | ✅ |
| §4.6.7 (52) | conversionFactor | optional SIdRef → constant Parameter | `conversion_factor` | ✅ | ✅ | —/✅/✅ | 20617, 20705 | `test_spec_coverage.py::test_s4_6_7_species_conversion_factor` | ✅ |
| §4.6.8 (53) | numerical value with variable compartment size | — | semantics | ✅ | ✅ | — | — | `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.6.8]` | ✅ |

## §4.7 Parameter (pp. 53–56)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.7.1 (54) | id | required | `id` | ✅ | ✅ | ✅/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_7_1_parameter_id` | ✅ |
| §4.7.2 (54) | value | optional, no default | `value` | ✅ | ✅ | ✅/✅/✅ | 20703 | `test_spec_coverage.py::test_s4_7_2_parameter_value_optional` | ✅ |
| §4.7.3 (55) | units | optional | `units` | ✅ | ✅ | ✅/✅/✅ | 20701, 20702, 10313 | `test_spec_coverage.py::test_s4_7_3_parameter_units` | ✅ |
| §4.7.4 (55) | constant | required | `constant` | ✅ (D1) | ✅ | ✅/✅/✅ | 20704, 20901 | `test_spec_coverage.py::test_s4_7_4_parameter_constant`, `test_regressions.py::test_D1_assignment_rule_target_is_declared_parameter` | ✅ |
| §4.7.5 (55) | sboTerm (SBO:0000545 branch) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10703 | `test_spec_coverage.py::test_s4_7_5_parameter_sbo_term` | ✅ |

## §4.8 InitialAssignment (pp. 56–59)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.8.1 (56) | id | optional SId | `InitialAssignment.id` | ✅ | ✅ | —/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_8_1_initial_assignment_id` | ✅ |
| §4.8.2 (56) | symbol: compartment/species/species reference/parameter (not reaction) | required | `symbol` | ✅ | ✅ | —/✅/✅ | 20801, 20802 | `test_spec_coverage.py::test_s4_8_2_symbol_kinds`, `test_spec_coverage.py::test_s4_8_2_symbol_cannot_be_a_reaction` | ✅ |
| §4.8.3 (57) | math | optional (0..1) | `formula` | ✅ | ✅ | —/✅/✅ | 20804 | `test_spec_coverage.py::test_s4_8_3_initial_assignment_math` | ✅ |
| §4.8.4 (57) | sboTerm (SBO:0000064) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10704 | `test_spec_coverage.py::test_s4_8_4_initial_assignment_sbo_term` | ✅ |
| §4.8.5 (57) | semantics: overrides the attribute; species value per hOSU; no IA + assignment rule on one symbol | — | IR validator | ✅ | ✅ | —/✅/✅ | 20803 | `test_spec_coverage.py::test_s4_8_5_no_initial_and_assignment_rule_on_same_symbol` | ✅ |

## §4.9 Rules (pp. 59–66)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.9.1 (60) | Rule.math | optional (0..1) | `formula` | ✅ | ✅ | ✅/✅/✅ | 20907 | `test_spec_coverage.py::test_s4_9_1_rule_math_optional` | ✅ |
| §4.9.1 (60) | Rule id/name/sboTerm (SBO:0000064) | optional | SBase fields | ✅ | ✅ | —/✅/✅ | 10705 | `test_spec_coverage.py::test_s4_9_1_rule_sbase` | ✅ |
| §4.9.2 (61) | AlgebraicRule (`0 = f(x)`) | — | `AlgebraicRule` | ✅ | ✅ | —/✅/✅ | 10601 | `test_spec_coverage.py::test_s4_9_2_algebraic_rule`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.9.2]` | ✅ |
| §4.9.3 (62) | AssignmentRule.variable: compartment/species/species ref/parameter, constant=false | required | `AssignmentRule.variable` | ✅ (D1) | ✅ | ✅/✅/✅ | 20901, 20903 | `test_spec_coverage.py::test_s4_9_3_assignment_rule_variable`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.9.3]` | ✅ |
| §4.9.4 (63) | RateRule.variable: same classes, constant=false | required | `RateRule.variable` | ✅ | ✅ | ✅/✅/✅ | 20902, 20904 | `test_spec_coverage.py::test_s4_9_4_rate_rule_variable`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.9.4]` | ✅ |
| §4.9.5 (64) | one rule per variable | — | IR validator | ✅ | ✅ | ✅/✅/✅ | 10304 | `test_spec_coverage.py::test_s4_9_5_one_rule_per_variable` | ✅ |
| §4.9.5 (64) | no algebraic loops among assignment rules (and reaction rates) | — | `structure.algebraic_loops` | — | — | — | 20906 | `test_spec_coverage.py::test_s4_9_5_no_algebraic_loops`, `test_structure.py::test_loop_through_a_kinetic_law` | ✅ |
| §4.9.5 (65) / App. B | model must not be overdetermined | — | `structure.overdetermined` | — | — | — | 10601 | `test_spec_coverage.py::test_s4_9_5_not_overdetermined`, `test_structure.py::test_appendix_b_example_is_overdetermined` | ✅ |
| §4.9.6 / §7.5–7.6 (65, 124–128) | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_05.xml]`, `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_06.xml]` | ✅ |

## §4.10 Constraint (pp. 66–68)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.10.1 (66) | math (boolean) | optional (0..1) | `Constraint.formula` | ✅ | ✅ | —/✅/✅ | 21007 | `test_spec_coverage.py::test_s4_10_1_constraint_math` | ✅ |
| §4.10.2 (67) | message (XHTML) | optional | `Constraint.message` | ✅ | ✅ | —/✅/✅ | 21004, 21005, 21008 | `test_spec_coverage.py::test_s4_10_2_constraint_message_xhtml` | ✅ |
| §4.10.3 (67) | semantics when false (tool-defined) | — | docs | — | — | — | — | `test_spec_coverage.py::test_s4_10_3_constraint_semantics_documented` | ✅ |
| §4.10 (66) | id/name/sboTerm (SBO:0000064) | optional | SBase fields | ✅ | ✅ | —/✅/✅ | 10706 | `test_spec_coverage.py::test_s4_10_constraint_sbase` | ✅ |

## §4.11 Reaction (pp. 68–79)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.11.1 (69) | Reaction.id | required | `Reaction.id` | ✅ | ✅ | —/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_11_1_reaction_id` | ✅ |
| §4.11.1 (69) | Reaction.reversible | required | `reversible` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s4_11_1_reversible` | ✅ |
| §4.11.1 (69) | Reaction.compartment | optional SIdRef | `compartment` | ✅ | ✅ | —/✅/✅ | 21107 | `test_spec_coverage.py::test_s4_11_1_reaction_compartment` | ✅ |
| §4.11.1 (69) | reactants / products / modifiers lists (may all be empty in L3V2) | optional | `reactants`, `products`, `modifiers` | ✅ | ✅ | —/✅/✅ | 21104, 21105 | `test_spec_coverage.py::test_s4_11_1_lists_may_be_empty` | ✅ |
| §4.11.1 (69) | sboTerm (SBO:0000231 branch) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10707 | `test_spec_coverage.py::test_s4_11_1_reaction_sbo_term` | ✅ |
| §4.11.2 (70) | SimpleSpeciesReference.species | required | `SpeciesReference.species` | ✅ | ✅ | —/✅/✅ | 21111 | `test_spec_coverage.py::test_s4_11_2_species_reference_species` | ✅ |
| §4.11.2 (70) | SimpleSpeciesReference.id (usable in math as stoichiometry) | optional SId | `SpeciesReference.id` | ✅ | ✅ | —/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_11_2_species_reference_id_in_math` | ✅ |
| §4.11.3 (71) | SpeciesReference.stoichiometry | optional, no default | `stoichiometry` | ✅ | ✅ | —/✅/✅ | 21114 | `test_spec_coverage.py::test_s4_11_3_stoichiometry_optional` | ✅ |
| §4.11.3 (71) | SpeciesReference.constant (variable stoichiometry via rules/IA/events) | required | `constant` | ✅ | ✅ | —/✅/✅ | 21115, 20903 | `test_spec_coverage.py::test_s4_11_3_variable_stoichiometry`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.11.3]` | ✅ |
| §4.11.3 (72) | sboTerm (SBO:0000003 branch) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10708 | `test_spec_coverage.py::test_s4_11_3_species_reference_sbo_term` | ✅ |
| §4.11.4 (73) | ModifierSpeciesReference.species | required | `ModifierSpeciesReference.species` | ✅ | ✅ | —/✅/✅ | 21111 | `test_spec_coverage.py::test_s4_11_4_modifier_species_reference` | ✅ |
| §4.11.5 (74) | KineticLaw.math (extent/time) | optional (0..1) | `KineticLaw.formula` | ✅ | ✅ | —/✅/✅ | 21130 | `test_spec_coverage.py::test_s4_11_5_kinetic_law_math` | ✅ |
| §4.11.5 (75) | KineticLaw sboTerm (SBO:0000001) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10709 | `test_spec_coverage.py::test_s4_11_5_kinetic_law_sbo_term` | ✅ |
| §4.11.6 (75) | LocalParameter id (LocalSId, shadows globals), value, units | id required | `LocalParameter.id`, `value`, `units` | ✅ | ✅ | —/✅/✅ | 10303, 21171, 21174 | `test_spec_coverage.py::test_s4_11_6_local_parameter_id_and_value`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.11.6]` | ✅ |
| §4.11.6 (76) | LocalParameter has no `constant` (always constant; never a rule/event target) | — | — | ✅ | ✅ | — | 21172, 21173 | `test_spec_coverage.py::test_s4_11_6_local_parameters_are_constant` | ✅ |
| §4.11.7 (77) | species ODE: `dn/dt = Σ stoich · rate · conversionFactor` (boundary/constant excluded) | — | semantics (simulator) | ✅ | ✅ | — | — | `test_spec_coverage.py::test_s4_11_7_reaction_rates_enter_species_odes`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.11.7-rates]` | ✅ |
| §4.11.7 (78) | conversion factors (species-level overrides model-level) | — | `conversion_factor` | ✅ | ✅ | —/✅/✅ | 20216, 20617 | `test_spec_coverage.py::test_s4_11_7_conversion_factors_species_over_model`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.11.7-conversion]` | ✅ |
| §4.11.8 (79) | reaction id in math = reaction rate | — | formula symbols | ✅ | ✅ | —/✅/✅ | 10215 | `test_spec_coverage.py::test_s4_11_8_reaction_id_in_math_is_its_rate` | ✅ |
| App. C (178) | unit consistency with variable stoichiometry | — | docs; stoichiometry math kept | ✅ | ✅ | — | 10513, 10514 | `test_spec_coverage.py::test_appendix_c_variable_stoichiometry_units` | ✅ |
| §7.1–7.4, 7.7, 7.8, 7.13 | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_01.xml]`, `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_13.xml]` | ✅ |

## §4.12 Event (pp. 79–91)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §4.12.1 (81) | Event.id / name | optional | `id`, `name` | ✅ | ✅ | —/✅/✅ | 10301 | `test_spec_coverage.py::test_s4_12_1_event_id_and_name` | ✅ |
| §4.12.1 (81) | Event.useValuesFromTriggerTime | required | `use_values_from_trigger_time` | ✅ (D5) | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s4_12_1_use_values_from_trigger_time` | ✅ |
| §4.12.1 (81) | Event sboTerm (SBO:0000231) | optional | `sbo_term` | ✅ | ✅ | —/✅/✅ | 10710 | `test_spec_coverage.py::test_s4_12_1_event_sbo_term` | ✅ |
| §4.12.2 (81) | Trigger (0..1 in L3V2) math | optional | `trigger` | ✅ | ✅ | —/✅/✅ | 21209 | `test_spec_coverage.py::test_s4_12_2_trigger_math` | ✅ |
| §4.12.2 (82) | Trigger.initialValue, Trigger.persistent | required | `trigger.initial_value`, `trigger.persistent` | ✅ (D5) | ✅ | —/✅/✅ | 21228, 21229 | `test_spec_coverage.py::test_s4_12_2_trigger_initial_value_and_persistent`, `test_regressions.py::test_D5_event_flags_and_delay_expression_are_written` | ✅ |
| §4.12.2 (81) | Trigger sboTerm / SBase | optional | SBase fields on `Trigger` | ✅ | ✅ | —/✅/✅ | 10716 | `test_spec_coverage.py::test_s4_12_2_trigger_sbase` | ✅ |
| §4.12.3 (83) | Priority (0..1), numeric math | optional | `priority` | ✅ | ✅ | —/✅/✅ | 21230, 21231 | `test_spec_coverage.py::test_s4_12_3_priority` | ✅ |
| §4.12.4 (84) | Delay (0..1), expression in time units | optional | `delay` (`Delay.formula`; 0.1 float accepted) | ✅ (D5) | ✅ | —/✅/✅ | 21210, 21221 | `test_spec_coverage.py::test_s4_12_4_delay_expression`, `test_regressions.py::test_D5_legacy_event_trigger_float_delay_still_works` | ✅ |
| §4.12.5 (86) | EventAssignment.variable: non-constant compartment/species/species ref/parameter; once per event | required | `EventAssignment.variable` | ✅ | ✅ | —/✅/✅ | 21211, 21212, 10305, 10306 | `test_spec_coverage.py::test_s4_12_5_event_assignment_variable` | ✅ |
| §4.12.5 (86) | EventAssignment.math (species value per hOSU) | optional (0..1) | `EventAssignment.formula` | ✅ | ✅ | —/✅/✅ | 21213 | `test_spec_coverage.py::test_s4_12_5_event_assignment_math` | ✅ |
| §4.12.5 (86) | EventAssignment id/name/sboTerm | optional | SBase fields | ✅ | ✅ | —/✅/✅ | 10711 | `test_spec_coverage.py::test_s4_12_5_event_assignment_sbase` | ✅ |
| §4.12.7 (89) | execution: trigger transitions, delay, persistence, priority, simultaneity, useValuesFromTriggerTime, t = 0 with initialValue | — | semantics (simulator) | ✅ | ✅ | — | — | `test_spec_coverage.py::test_s4_12_7_execution_semantics_are_the_simulators`, `benchmarks/testsuite/test_testsuite.py::test_spec_semantics_by_tag[§4.12.7]` | ✅ |
| §7.11, §7.14 (135, 143) | examples | — | golden fixtures | ✅ | ✅ | — | — | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_11.xml]`, `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_14.xml]` | ✅ |

## §5 SBO (pp. 91–99)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §5.2.3 Table 6 (98) | sboTerm on every class, from its recommended branch | optional | `sbo_term` on every IR class | ✅ | ✅ | —/✅/✅ | 10701–10719 | `test_spec_coverage.py::test_s5_2_3_table_6_sbo_on_every_class` | ✅ |
| §5.2.3 Table 6 (98) | wrong branch reported by the validator with its rule id | — | `validate_sbml_*` | — | — | — | 10701–10719 | `test_spec_coverage.py::test_s5_2_3_wrong_sbo_branch_is_reported` | ✅ |
| §5.3 (97) | SBO in sboTerm, not in annotation | — | — | ✅ | ✅ | — | — | `test_spec_coverage.py::test_s5_3_sbo_goes_in_sbo_term_not_annotation` | ✅ |

## §6 Annotations (pp. 100–112)

| Spec § (page) | Construct.attribute | Req/default | IR field | Writer | Reader | Parser A/B/C | Validation rule(s) | Test(s) | Status |
|---|---|---|---|---|---|---|---|---|---|
| §6.2–6.3 (100–101) | RDF annotation in `rdf:RDF` with `rdf:about="#metaid"` | — | `annotations` | ✅ | ✅ | —/✅/✅ | 10401, 10402 | `test_spec_coverage.py::test_s6_2_rdf_about_metaid` | ✅ |
| §6.4 (102) | URIs (identifiers.org recommended, §8.1.4) | — | `CVTerm.resources` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s6_4_resource_uris_kept_verbatim` | ✅ |
| §6.5 (103) | relation elements: BQB_* (biological) and BQM_* (model) qualifiers | — | `CVTerm.qualifier` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s6_5_qualifiers` | ✅ |
| §6.5 (104) | nested annotations (qualifiers nested in a Bag) | — | kept verbatim in `annotation_xml` | ✅ (verbatim) | ✅ (verbatim) | — | — | `test_spec_coverage.py::test_s6_5_nested_annotations_kept_verbatim`, `test_sbml_reader.py::test_nested_rdf_is_kept_verbatim` | ⛔ not modelled as CVTerms (rare); the RDF survives read and write unchanged (DEC-005) |
| §6.6 (105) | ModelHistory: creators (vCard4), created, modified (W3CDTF) | optional | `ODEModel.history` | ✅ | ✅ | —/✅/✅ | — | `test_spec_coverage.py::test_s6_6_model_history`, `test_spec_coverage.py::test_s6_6_model_history_requires_metaid` | ✅ |
| §3.2.6 (16) | non-RDF annotation XML preserved | optional | `annotation_xml` | ✅ | ✅ | —/✅/✅ | 10401–10404 | `test_spec_coverage.py::test_s3_2_6_non_rdf_annotation_preserved` | ✅ |

## §7 Examples (pp. 113–145) — golden fixtures (Phase 2g)

Each example is built by hand through the IR and must give the spec's own XML back (`tests/test_spec_examples.py`), and `from_sbml` → writer must give the same document. Both sides are normalised by a libsbml read and write; math is compared up to the order of operands of `+` and `*`, with literals (and their `sbml:units`) and identifiers compared exactly. Two PDF typos are fixed in the fixtures (see `tests/fixtures/spec_examples/README.md`).

| Spec § (page) | Example | Constructs exercised | Fixture | Test(s) | Status |
|---|---|---|---|---|---|
| §7.1 (113) | Simple enzyme reaction | reactions, kinetic laws, units | `example_7_01.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_01.xml]` | ✅ |
| §7.2 (115) | conversionFactor | conversion factors, multi-compartment | `example_7_02.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_02.xml]` | ✅ |
| §7.3 (118) | conversionFactor alternative | same, via rates | `example_7_03.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_03.xml]` | ✅ |
| §7.4 (120) | Discrete dimerization | item units, avogadro | `example_7_04.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_04.xml]` | ✅ |
| §7.5 (124) | Assignment rules | assignment rules + reactions | `example_7_05.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_05.xml]` | ✅ |
| §7.6 (126) | Algebraic rules | algebraic rule | `example_7_06.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_06.xml]` | ✅ |
| §7.7 (128) | boundaryCondition × constant | Table 4 combinations | `example_7_07.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_07.xml]` | ✅ |
| §7.8 (130) | Multi-compartment → ODEs | compartment volumes in rates | `example_7_08.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_08.xml]` | ✅ |
| §7.9 (133) | Function definitions | lambda | `example_7_09.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_09.xml]` | ✅ |
| §7.10 (134) | Delay functions | delay csymbol | `example_7_10.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_10.xml]` | ✅ |
| §7.11 (135) | Events | events, delays | `example_7_11.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_11.xml]` | ✅ |
| §7.12 (137) | Two-dimensional compartments | spatialDimensions 2 | `example_7_12.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_12.xml]` | ✅ |
| §7.13 (141) | Reaction at a membrane | reaction compartment, mixed dims | `example_7_13.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_13.xml]` | ✅ |
| §7.14 (143) | Non-persistent trigger + delay | persistent=false, delay | `example_7_14.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[example_7_14.xml]` | ✅ |
| §8.2.3 (151) | Fully determined model with an algebraic rule | algebraic rule, event | `section_8_2_3.xml` | `test_spec_examples.py::test_hand_built_model_matches_spec_example[section_8_2_3.xml]` | ✅ |
| §7 (113) | every example read back with `from_sbml` and rewritten | reader | all fixtures | `test_spec_examples.py::test_spec_example_survives_read_and_write` | ✅ |

## §8 Recommended practices (pp. 146–154)

| Spec § (page) | Practice | Applies to ode2sbml as | Test(s) | Status |
|---|---|---|---|---|
| §8.1.1 (146) | Readable ids; `name` shown when present | ids come from user names; only metaids are generated | `test_spec_coverage.py::test_s8_1_1_ids_come_from_the_user` | ✅ |
| §8.1.2 (146) | Prefer attribute values to InitialAssignment for plain numbers | numbers go to attributes, expressions to initial assignments | `test_spec_coverage.py::test_s8_1_2_numbers_go_to_attributes` | ✅ |
| §8.1.3 (147) | `constant=true` unless changed | targets of rules, events and reactions are written `constant=false` (D1) | `test_spec_coverage.py::test_s8_1_3_constant_unless_changed` | ✅ |
| §8.1.4 (147) | identifiers.org URIs; annotate the specific element | per-component annotations; docs use identifiers.org | `test_spec_coverage.py::test_s8_1_4_identifiers_org_in_docs` | ✅ |
| §8.2.1 (148) | Declare units of all quantities | units declared from what is used; validator reports unit warnings | `test_spec_coverage.py::test_s8_2_1_units_declared_from_use` | ✅ |
| §8.2.2 (150) | Always set compartment size; SBO:0000410 for a default compartment | parsers set the size; the compartment they create gets SBO:0000410 | `test_spec_coverage.py::test_s8_2_2_compartment_size_always_set` | ✅ |
| §8.2.3 (151) | Prefer AssignmentRule to AlgebraicRule; check both equation sets with events | `structure.overdetermined_at_events` (DEC-019); validator warning | `test_structure.py::test_spec_8_2_3_example_is_determined_at_its_event` | ✅ |
| §8.2.4 (153) | Kinetic laws in amount/time (multiply by volume) | documented in input-conventions | `test_spec_coverage.py::test_s8_2_4_kinetic_laws_in_amount_per_time_documented` | ✅ |
| §8.2.5 (153) | Undefined event ordering; simultaneity caveats | documented in input-conventions | `test_spec_coverage.py::test_s8_2_5_event_ordering_documented` | ✅ |

## Appendices A, B and C

| Spec § (page) | Construct | Target behaviour | Test(s) | Status |
|---|---|---|---|---|
| App. A (155) | Validation rules | every rule has a guarantee in [spec-coverage-appendix-a.md](spec-coverage-appendix-a.md); every "IR validator" rule has a test that triggers it; "reported" rules are checked by the syntactic test suite (1159/1159 agree); "libsbml", "types" and "math pipeline" rules by the semantic suite (no new libsbml errors on any in-scope case) and the property tests | `test_spec_coverage.py::test_appendix_a_ir_validator_rules_all_have_tests`, `test_spec_coverage.py::test_appendix_a_ir_validator_rules` | ✅ |
| App. B (175) | Overdetermination: bipartite graph of equations × variables, maximum matching | `structure.overdetermined`, agrees with libsbml 10601 on every in-scope test-suite case; Appendix B's own example (p. 176) is a fixture | `test_structure.py::test_appendix_b_example_is_overdetermined`, `test_spec_coverage.py::test_s4_9_5_not_overdetermined` | ✅ |
| App. C (178) | Unit consistency in kinetic laws with variable stoichiometry | documented; stoichiometry math kept; libsbml unit checks run | `test_spec_coverage.py::test_appendix_c_variable_stoichiometry_units` | ✅ |

---

## Cross-cutting items (not spec rows, but required by the standing order)

| Item | Where | Test(s) | Status |
|---|---|---|---|
| `schema_version` on `ODEModel`; 0.1.x JSON loads | `model.py` | `test_model.py::test_json_written_by_0_1_3_still_loads` | ✅ |
| `from_sbml(path_or_string)` reader | `converters/sbml_reader.py` | `test_sbml_reader.py::test_full_model_round_trip_is_stable` | ✅ |
| `to_python(ir, convention="B"/"C")` emitter | `converters/python_emitter.py` | `test_python_emitter.py::test_emitted_source_rebuilds_the_model` | ✅ |
| SBML Test Suite benchmark (semantic + syntactic) | `benchmarks/testsuite/` | `benchmarks/testsuite/test_testsuite.py::test_round_trip_a_passes_every_reference_pass_case`, `benchmarks/testsuite/test_testsuite.py::test_validator_agrees_with_every_syntactic_case` | ✅ |
| PEtab v1 (D6 fixed) and v2 export | `converters/petab_writer.py`, `converters/_petab_v2.py` | `test_regressions.py::test_D6_parameter_scale_and_bounds_contain_nominal`, `test_petab_v2.py::test_tutorial_examples_lint_clean` | ✅ |
| CI / packaging (D7, D8, D9) | `.github/`, `pyproject.toml` | `test_regressions.py::test_D8_publish_is_gated_on_tests_for_the_tag`, `test_regressions.py::test_D9_floors_match_lowest_constraints_file` | ✅ |
