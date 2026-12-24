"""
Release bar for the SBML Test Suite benchmark (standing order §6).

Run with ``pytest benchmarks/testsuite -m testsuite --no-cov``. It downloads the
pinned suite into the cache directory and needs libroadrunner (``[benchmark]``
extra).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.testsuite
pytest.importorskip("roadrunner")

sys.path.insert(0, str(Path(__file__).parent))
import runner  # noqa: E402

#: Documented exceptions: case id → reason (each needs a tracking issue).
KNOWN_EXCEPTIONS: dict[str, str] = {}


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    out = tmp_path_factory.mktemp("bench")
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
