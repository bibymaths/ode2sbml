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
