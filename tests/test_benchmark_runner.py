"""The benchmark runner simulates reproducibly (spec §4.12.7 random tie-breaks between events)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("roadrunner")
sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks" / "testsuite"))
import runner  # noqa: E402

# Two events with the same trigger and the same priority that each switch the other off:
# §4.12.7 (p. 90) leaves the choice to chance, so one of Q or R is raised at random each step.
_TIE = """<?xml version="1.0" encoding="UTF-8"?>
<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">
<model id="tie">
<listOfParameters>
  <parameter id="Q" value="0" constant="false"/>
  <parameter id="R" value="0" constant="false"/>
  <parameter id="reset" value="0" constant="false"/>
</listOfParameters>
%s
</model></sbml>"""
_M = 'xmlns="http://www.w3.org/1998/Math/MathML"'


def _event(eid: str, var: str) -> str:
    return f"""<event id="{eid}" useValuesFromTriggerTime="true">
  <trigger initialValue="true" persistent="false"><math {_M}><apply><geq/>
    <apply><minus/><csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">t</csymbol><ci>reset</ci></apply>
    <cn>0.01</cn></apply></math></trigger>
  <priority><math {_M}><cn>10</cn></math></priority>
  <listOfEventAssignments>
    <eventAssignment variable="reset"><math {_M}><csymbol definitionURL="http://www.sbml.org/sbml/symbols/time">t</csymbol></math></eventAssignment>
    <eventAssignment variable="{var}"><math {_M}><apply><plus/><ci>{var}</ci><cn>1</cn></apply></math></eventAssignment>
  </listOfEventAssignments></event>"""


def test_simulations_with_random_event_order_are_reproducible():
    sbml = _TIE % ("<listOfEvents>" + _event("Qinc", "Q") + _event("Rinc", "R") + "</listOfEvents>")
    st = runner.Settings(start=0.0, duration=2.0, steps=200, variables=["Q", "R"], absolute=1e-6,
                         relative=1e-6, amount=["Q", "R"], concentration=[])
    runs = [runner.simulate(sbml, st, ["time", "Q", "R"]) for _ in range(3)]
    q = runs[0][-1][1]
    assert 0 < q < runs[0][-1][1] + runs[0][-1][2], "both events should fire some of the time"
    assert runs[1] == runs[0] and runs[2] == runs[0]
