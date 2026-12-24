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
