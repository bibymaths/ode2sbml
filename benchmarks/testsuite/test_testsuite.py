"""
Release bar for the SBML Test Suite benchmark (standing order §6).

Run with ``pytest benchmarks/testsuite -m testsuite --no-cov``. It downloads the
pinned suite into the cache directory and needs libroadrunner (``[benchmark]``
extra). With ``ODE2SBML_BENCH_OUT`` set, the results (``results.json``,
``results.csv``, ``syntactic.json``) are kept there for ``report.py``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.testsuite
pytest.importorskip("roadrunner")

sys.path.insert(0, str(Path(__file__).parent))
import runner  # noqa: E402
import syntactic  # noqa: E402

#: Documented exceptions: case id → reason (each needs a tracking issue).
KNOWN_EXCEPTIONS: dict[str, str] = {}


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    out = Path(os.environ.get("ODE2SBML_BENCH_OUT") or tmp_path_factory.mktemp("bench"))
    runner.main(["--out", str(out)])
    return json.loads((out / "results.json").read_text())["cases"]


def _reference_pass(rows):
    return [r for r in rows if r["in_scope"] and r["reference"] == "pass"]


def test_every_case_writes_valid_sbml(results):
    bad = [
        (r["id"], r["reason"])
        for r in results
        if r["in_scope"] and (r["stage"] != "done" or r["reason"].startswith("new libsbml"))
    ]
    assert bad == []


def test_round_trip_a_passes_every_reference_pass_case(results):
    failed = {r["id"]: r["reason"] for r in _reference_pass(results) if not r["passed"]}
    unexplained = {k: v for k, v in failed.items() if k not in KNOWN_EXCEPTIONS}
    assert unexplained == {}
    assert len(failed) <= 10, "more than 10 exceptions needs owner sign-off"


@pytest.mark.parametrize("trip", ["roundtrip_b", "roundtrip_c"])
def test_python_round_trips_pass_every_reference_pass_case(results, trip):
    """Standing order §6, round trip B: IR -> to_python -> rebuilt model -> SBML -> simulate."""
    # "pass (identical SBML)": the rebuilt document is the one round trip A simulated
    failed = {r["id"]: r[trip] for r in _reference_pass(results) if not r[trip].startswith("pass")}
    assert {k: v for k, v in failed.items() if k not in KNOWN_EXCEPTIONS} == {}


def test_cases_no_simulator_runs_are_structurally_equivalent(results):
    """In-scope cases libroadrunner cannot simulate (delays): the written document must match
    the original element by element (equivalence.py, DEC-020)."""
    unsimulated = [r for r in results if r["in_scope"] and r["reference"] != "pass"]
    differ = {r["id"]: r["equivalence"] for r in unsimulated if r["equivalence"] != "equivalent"}
    assert unsimulated and differ == {}


def test_validator_agrees_with_every_syntactic_case():
    """Standing order §6: validate_sbml_* agrees with the expected validity and rule id."""
    payload = syntactic.run(runner.fetch("syntactic"))
    if os.environ.get("ODE2SBML_BENCH_OUT"):
        out = Path(os.environ["ODE2SBML_BENCH_OUT"])
        out.mkdir(parents=True, exist_ok=True)
        (out / "syntactic.json").write_text(json.dumps(payload, indent=1))
    bad = {r["case"]: r["reason"] for r in payload["cases"] if not r["passed"]}
    assert payload["cases"] and bad == {}


#: Spec sections whose *simulation* semantics the writer must preserve, and the SBML Test Suite
#: tags (component or test tags of the case) that exercise them. Spec of record: SBML L3V2
#: Core Release 2 (pages in the comments); the coverage matrix cites these ids, e.g.
#: ``test_spec_semantics_by_tag[§4.6.5]``.
SPEC_TAGS: dict[str, tuple[str, ...]] = {
    # MathML operators (p. 20)
    "§3.4.1": ("L3v2MathML", "UncommonMathML"),
    # boolean/numeric swap (p. 24)
    "§3.4.4": ("BoolNumericSwap",),
    # csymbol time (p. 25)
    "§3.4.6-time": ("CSymbolTime",),
    # csymbol avogadro (p. 25)
    "§3.4.6-avogadro": ("CSymbolAvogadro",),
    # csymbol delay (p. 26)
    "§3.4.6-delay": ("CSymbolDelay",),
    # csymbol rateOf (p. 26)
    "§3.4.6-rateOf": ("CSymbolRateOf",),
    # initial values (p. 28)
    "§3.4.8": ("InitialAssignment", "InitialValueReassigned"),
    # FunctionDefinition (p. 40)
    "§4.3": ("FunctionDefinition",),
    # compartments (p. 46)
    "§4.5": ("0D-Compartment", "NonUnityCompartment", "NonConstantCompartment",
                                  "MultiCompartment"),
    # amount/concentration, Table 5 (p. 51)
    "§4.6.5": ("HasOnlySubstanceUnits", "Concentration", "Amount"),
    # boundaryCondition and constant (p. 51)
    "§4.6.6": ("BoundaryCondition", "ConstantSpecies"),
    # variable compartment size (p. 53)
    "§4.6.8": ("NonConstantCompartment", "VolumeConcentrationRates"),
    # algebraic rules (p. 61)
    "§4.9.2": ("AlgebraicRule",),
    # assignment rules (p. 62)
    "§4.9.3": ("AssignmentRule",),
    # rate rules (p. 63)
    "§4.9.4": ("RateRule",),
    # variable stoichiometry (p. 71)
    "§4.11.3": ("AssignedVariableStoichiometry", "AssignedConstantStoichiometry",
                                                "SpeciesReferenceInMath"),
    # local parameters (p. 75)
    "§4.11.6": ("LocalParameters",),
    # reaction rates in species ODEs (p. 77)
    "§4.11.7-rates": ("Reaction", "NonUnityStoichiometry", "ReversibleReaction"),
    # conversion factors (p. 78)
    "§4.11.7-conversion": ("ConversionFactors",),
    # event execution (p. 89)
    "§4.12.7": ("EventNoDelay", "EventWithDelay", "EventPriority", "EventIsPersistent",
                                        "EventIsNotPersistent", "EventT0Firing", "EventUsesTriggerTimeValues",
                                        "EventUsesAssignmentTimeValues", "RandomEventExecution"),
}


@pytest.mark.parametrize("section", list(SPEC_TAGS), ids=list(SPEC_TAGS))
def test_spec_semantics_by_tag(results, section):
    """Every in-scope case exercising *section* passes: simulated within the case's
    tolerances after the round trip, or, where libroadrunner cannot simulate it, written
    structurally equivalent (DEC-020). At least one such case exists."""
    tags = set(SPEC_TAGS[section])
    rows = [r for r in results if r["in_scope"] and tags & set(r["tags"])]
    assert rows, f"no in-scope test-suite case is tagged {sorted(tags)}"
    bad = {
        r["id"]: r["reason"] or r["equivalence"]
        for r in rows
        if not (r["passed"] if r["reference"] == "pass" else r["equivalence"] == "equivalent")
        and r["id"] not in KNOWN_EXCEPTIONS
    }
    assert bad == {}
