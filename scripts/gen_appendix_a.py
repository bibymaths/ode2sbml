"""Generate ``docs/reference/spec-coverage-appendix-a.md``.

Inputs
------
* ``docs/reference/spec/appendix-a-rules.json``: rule IDs and page numbers extracted
  from Appendix A of SBML L3V2 Core Release 2 (pp. 155-174) with ``pdftotext -layout``.
* libsbml's own error table (``libsbml.SBMLError(id, 3, 2)``): the short message and
  the severity that libsbml assigns to each rule in L3V2.
* ``GUARANTEE`` below: how ode2sbml makes sure that the SBML it *writes* never violates
  the rule, with the phase that owns the work and the test(s) that prove it.

Run ``uv run python scripts/gen_appendix_a.py`` after changing ``GUARANTEE``.
"""

from __future__ import annotations

import json
from pathlib import Path

import libsbml

ROOT = Path(__file__).resolve().parents[1]
RULES_JSON = ROOT / "docs" / "reference" / "spec" / "appendix-a-rules.json"
OUT = ROOT / "docs" / "reference" / "spec-coverage-appendix-a.md"

# Guarantee classes ---------------------------------------------------------
LIB = "libsbml"  # libsbml serialises the document; ode2sbml cannot produce a violation
TYPE = "types"  # attribute value types: Pydantic field types + typed libsbml setters
IRV = "IR validator"  # ODEModel model-level validation rejects the input
MATH = "math pipeline"  # mathml_utils builds the AST; checked by tests
REPORT = "reported"  # user-dependent (units, SBO branch); validator reports with rule ID
CHECK = "2h check"  # structural check in validators (overdetermination, loops)
NA = "n/a"  # does not apply to L3V2 Core

# (guarantee, owner phase, how / tests).  Tests column is updated as tests land.
G = {}


def _set(ids, guarantee, phase, how=""):
    for i in ids.split():
        G[i] = (guarantee, phase, how)


_set("10101 10102 10104", LIB, "2c", "libsbml writer emits UTF-8, well-formed XML")
_set("10201 10202 10203 10204 10206 10207", MATH, "2b",
     "AST built by libsbml from sbmlmath MathML; hypothesis round trip + checkConsistency")
_set("10205", MATH, "2b", "only time/avogadro/delay/rateOf csymbols are generated")
_set("10208 10216 20201 20410 20912 21009 21101 21108 21121 21201 21202", NA, "-",
     "spec: does not apply in L3V2 Core")
_set("10209 10210 10211 10212 10213 10217 20203 20413 21001 21103 21123 21203", NA, "-",
     "libsbml: not applicable in L3V2 (typing/empty-list rules relaxed)")
_set("10214", IRV, "2a/2b", "every called function must be a FunctionDefinition or a MathML builtin")
_set("10215", IRV, "2a/2b", "every free symbol must name a component or a csymbol (fixes D2)")
_set("10218", MATH, "2b", "operators come from SymPy nodes with fixed arity")
_set("10219", IRV, "2a/2b", "call arity checked against FunctionDefinition arguments")
_set("10220 10221", MATH, "2b", "sbml:units only on cn, value must be a known unit (fixes D3)")
_set("10223 10224 10225", IRV, "2a/2b",
     "rateOf target is a single ci, not set by an assignment or algebraic rule; for a concentration "
     "species neither is its compartment")
_set("10301", IRV, "2a", "single SId namespace across all components")
_set("10302", IRV, "2a", "UnitSId namespace kept separate; duplicates rejected")
_set("10303", IRV, "2a", "local parameter ids unique within a kinetic law")
_set("10304 10305 10306", IRV, "2a", "rule/event-assignment target uniqueness")
_set("10307", IRV, "2a/2c", "metaids unique; auto-generated metaids never collide")
_set("10308 10309 10310 10311", TYPE, "2a", "regex validation of SBOTerm, ID, SId, UnitSId")
_set("10312", TYPE, "2a", "name is any string")
_set("10313", IRV, "2a", "every unit reference is a base unit or a declared UnitDefinition")
_set("10401 10402 10404", LIB, "2c", "CVTerms via libsbml API; raw annotation XML parsed and namespace-checked")
_set("10501 10503 10511 10512 10513 10514 10521 10522 10523 10524 10531 10532 10533 10534 "
     "10541 10542 10551 10561 10562 10563 10564 10565", REPORT, "2c/2h",
     "user units; validator reports; writer must not add new unit warnings (round-trip test)")
_set("10601", CHECK, "2h", "libsbml 10601 + `structure.overdetermined` (Appendix B) and `overdetermined_at_events` (§8.2.3)")
_set("10701 10702 10703 10704 10705 10706 10707 10708 10709 10710 10711 10712 10713 10716 "
     "10717 10718 10719", REPORT, "2a/2h", "SBO branch per class (Table 6); validator reports")
_set("10801 10802 10803 10805", LIB, "2c", "notes wrapped in XHTML body; user XHTML parsed before set")
_set("20101 20102 20103 20104 20105 20106 20107 20108", LIB, "2c", "SBMLDocument(3, 2), no packages")
_set("20204 20601", IRV, "2a", "species need an existing compartment")
_set("20205 20206 20207 20208 20209 20210 20211 20212 20213 20214 20215 20222 20223 20224 20225 "
     "20226 20227 20228 20229 20230 20231 20232", LIB, "2c", "libsbml list containers")
_set("20216 20617", IRV, "2a", "conversionFactor must name a Parameter")
_set("20705", IRV, "2a", "conversionFactor parameter must be constant")
_set("20217 20218 20219 20220 20221 20233", REPORT, "2c/2h", "model unit attributes; Table 9 kinds")
_set("20301 20306 20307 20308", LIB, "2c", "lambda built from arguments + body")
_set("20303", IRV, "2a", "no (mutually) recursive FunctionDefinitions")
_set("20304", IRV, "2a", "lambda body may only use its bvars and calls to other functions; no csymbols")
_set("20305", MATH, "2b", "body is a numeric or boolean SymPy expression")
_set("20401", IRV, "2a", "UnitDefinition id must not be a base unit name (Table 2)")
_set("20414 20415 20419 20420 20421", LIB, "2c", "libsbml ListOfUnits")
_set("20416 20417 20418 20514 20515 20516 20618 20619 20620 20621 20622 20703 20704 21114 21115 "
     "21171 21208", TYPE, "2a", "typed IR fields; typed libsbml setters")
_set("20507 20508 20509 20511 20512 20513 20518", REPORT, "2c/2h",
     "compartment units vs spatialDimensions; writer picks matching default unit")
_set("20517 20623 20706 20805 20908 20909 20910 21110 21116 21117 21132 21172 21173 21214 "
     "21225 21226 21227 21232 21150 21151 21129 21224", LIB, "2c", "only spec attributes are set")
_set("20608 20616 20701 20702 21174", REPORT, "2c/2h", "missing/odd units are warnings")
_set("20609", IRV, "2a", "initial_amount and initial_concentration are mutually exclusive")
_set("20610", IRV, "2a", "non-boundary species in a reaction cannot also be a rule target")
_set("20611", IRV, "2a", "constant non-boundary species cannot be reactant/product")
_set("20614", TYPE, "2a", "Species.compartment is a required field")
_set("20801 20802 20803", IRV, "2a", "InitialAssignment symbol valid, unique, not an assignment-rule target")
_set("20804 20907 21007 21130 21209 21210 21213 21231", LIB, "2c", "one math per object")
_set("20901 20902", IRV, "2a/2c", "rule targets are compartments/species/parameters/species refs (fixes D1)")
_set("20903 20904", IRV, "2a", "rule target must have constant=false")
_set("20906", CHECK, "2h", "libsbml 20906 + `structure.algebraic_loops`")
_set("21004 21005 21008", LIB, "2c", "Constraint message wrapped in XHTML body")
_set("21104 21105 21106 21127 21128 21221 21222 21223 21230", LIB, "2c", "libsbml containers")
_set("21107", IRV, "2a", "reaction compartment must exist")
_set("21109", NA, "-", "extraction artefact (footnote of a retired rule)")
_set("21111", IRV, "2a", "species references name existing species")
_set("21211", IRV, "2a", "event-assignment target is compartment/species/parameter/species ref")
_set("21212", IRV, "2a", "event-assignment target must have constant=false")
_set("21228 21229", TYPE, "2a", "Trigger persistent/initialValue are bools")


def main() -> None:
    rules = json.loads(RULES_JSON.read_text())
    missing = [r["id"] for r in rules if r["id"] not in G]
    if missing:
        raise SystemExit(f"unclassified rules: {missing}")
    counts: dict = {}
    lines = []
    for r in rules:
        err = libsbml.SBMLError(int(r["id"]), 3, 2)
        sev = err.getSeverityAsString()
        msg = err.getShortMessage()
        if msg.startswith("Encountered unknown internal"):
            msg = "(no L3V2 libsbml message; attribute-type or retired rule)"
        g, phase, how = G[r["id"]]
        counts[g] = counts.get(g, 0) + 1
        lines.append(
            f"| {r['id']} | {r['page']} | {sev} | {msg.replace('|', '/')} | {g} | {phase} | {how} |"
        )
    header = [
        "# Appendix A coverage: validation rules",
        "",
        "Generated by `scripts/gen_appendix_a.py`; do not edit by hand.",
        "",
        "Rule IDs and pages: SBML L3V2 Core Release 2, Appendix A (pp. 155-174).",
        f"Messages and severities: libsbml {libsbml.getLibSBMLDottedVersion()} "
        "(`SBMLError(id, 3, 2)`).",
        "",
        "**Guarantee** says how the SBML that ode2sbml *writes* is kept from violating each rule:",
        "",
        "- `libsbml`: libsbml serialises the document; ode2sbml cannot express a violation.",
        "- `types`: typed IR fields (Pydantic) and typed libsbml setters.",
        "- `IR validator`: `ODEModel` rejects the input before any SBML is written.",
        "- `math pipeline`: guaranteed by `mathml_utils`; checked by property-based tests.",
        "- `reported`: depends on user choices (units, SBO terms); the validator reports it with "
        "its rule ID and the writer must not introduce it on its own.",
        "- `2h check`: structural check in the validators (Appendix B, algebraic loops).",
        "- `n/a`: does not apply to L3V2 Core.",
        "",
        "Counts: " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + f" (total {len(rules)}).",
        "",
        "| Rule | Page | libsbml severity | Summary | Guarantee | Phase | How |",
        "|------|------|------------------|---------|-----------|-------|-----|",
    ]
    OUT.write_text("\n".join(header + lines) + "\n")
    print(f"wrote {OUT} ({len(rules)} rules)")


if __name__ == "__main__":
    main()
