"""Structural equivalence used by the benchmark for cases no simulator can run."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks" / "testsuite"))
from equivalence import equivalent  # noqa: E402

_HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core" level="3" version="2">'
    '<model id="m">'
)
_TAIL = "</model></sbml>"
_M = 'xmlns="http://www.w3.org/1998/Math/MathML"'


def _doc(body: str) -> str:
    return _HEAD + body + _TAIL


def _params(*ids: str) -> str:
    return "<listOfParameters>" + "".join(
        f'<parameter id="{i}" value="1" constant="false"/>' for i in ids
    ) + "</listOfParameters>"


def _rule(kind: str, var: str, math: str) -> str:
    return f'<{kind} variable="{var}"><math {_M}>{math}</math></{kind}>'


def _rules(*rules: str) -> str:
    return _params("a", "b", "c") + "<listOfRules>" + "".join(rules) + "</listOfRules>"


def _fd(body: str, *args: str) -> str:
    bvars = "".join(f"<bvar><ci>{a}</ci></bvar>" for a in args)
    return (
        '<listOfFunctionDefinitions><functionDefinition id="f">'
        f"<math {_M}><lambda>{bvars}{body}</lambda></math>"
        "</functionDefinition></listOfFunctionDefinitions>"
    )


PROD = "<apply><times/><ci>a</ci><ci>b</ci></apply>"
SUM = "<apply><plus/><ci>a</ci><ci>b</ci></apply>"


@pytest.mark.parametrize(
    ("original", "written"),
    [
        pytest.param(_rules(_rule("assignmentRule", "c", PROD)), _rules(_rule("assignmentRule", "c", PROD)),
                     id="identical"),
        pytest.param(
            _rules(_rule("rateRule", "a", SUM), _rule("assignmentRule", "c", PROD)),
            _rules(_rule("assignmentRule", "c", PROD), _rule("rateRule", "a", SUM)),
            id="rule order has no meaning in L3",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", PROD)),
            _rules(_rule("assignmentRule", "c", "<apply><times/><ci>b</ci><ci>a</ci></apply>")),
            id="operand order",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", '<cn type="rational">1<sep/>2</cn>')),
            _rules(_rule("assignmentRule", "c", "<cn>0.5</cn>")),
            id="rational literal",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", "<apply><divide/><cn>2</cn><cn>3</cn></apply>")),
            _rules(_rule("assignmentRule", "c", "<cn>0.666666666666667</cn>")),
            id="constant folded to 15 digits",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", "<apply><tanh/><cn>-0.4</cn></apply>")),
            _rules(_rule("assignmentRule", "c", "<cn>-0.379948962255225</cn>")),
            id="folded value on a rounding boundary",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", '<apply><times/><cn xmlns:s="http://www.sbml.org/sbml/'
                                                'level3/version2/core" s:units="dimensionless">2</cn>'
                                                "<ci>a</ci></apply>")),
            _rules(_rule("assignmentRule", "c", "<apply><times/><cn>2</cn><ci>a</ci></apply>")),
            id="literal units",
        ),
        pytest.param(
            _fd("<apply><and/><ci>x</ci></apply>", "x"),
            _fd("<apply><neq/><ci>x</ci><cn>0</cn></apply>", "x"),
            id="number in boolean context is != 0 (sec 3.4.4 p. 24)",
        ),
        pytest.param(
            _fd("<apply><and/><ci>x</ci><ci>y</ci></apply>", "x", "y"),
            _fd("<apply><and/><apply><neq/><ci>x</ci><cn>0</cn></apply>"
                "<apply><neq/><ci>y</ci><cn>0</cn></apply></apply>", "x", "y"),
            id="numbers as and-operands",
        ),
    ],
)
def test_equivalent(original, written):
    assert equivalent(_doc(original), _doc(written)) == []


@pytest.mark.parametrize(
    ("original", "written"),
    [
        pytest.param(
            _rules(_rule("assignmentRule", "c", "<cn>0.1</cn>")),
            _rules(_rule("assignmentRule", "c", "<cn>0.1000000001</cn>")),
            id="value beyond the rounding tolerance",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", SUM)),
            _rules(_rule("assignmentRule", "c", "<apply><minus/><ci>a</ci><ci>b</ci></apply>")),
            id="operator",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", SUM)),
            _rules(_rule("assignmentRule", "b", SUM)),
            id="rule variable",
        ),
        pytest.param(
            _rules(_rule("assignmentRule", "c", SUM)),
            _rules(_rule("rateRule", "c", SUM)),
            id="rule kind",
        ),
        pytest.param(
            _rules(_rule("rateRule", "a", SUM), _rule("assignmentRule", "c", PROD)),
            _rules(_rule("assignmentRule", "c", PROD)),
            id="missing rule",
        ),
        pytest.param(_params("a", "b"), _params("a", "x"), id="parameter id"),
        pytest.param(
            _params("a"),
            '<listOfParameters><parameter id="a" value="2" constant="false"/></listOfParameters>',
            id="attribute value",
        ),
        pytest.param(
            _fd("<apply><and/><ci>x</ci></apply>", "x"),
            _fd("<ci>x</ci>", "x"),
            id="boolean context lost",
        ),
        pytest.param(
            _fd("<apply><minus/><ci>x</ci><ci>y</ci></apply>", "x", "y"),
            _fd("<apply><minus/><ci>x</ci><ci>y</ci></apply>", "y", "x"),
            id="lambda argument order",
        ),
    ],
)
def test_not_equivalent(original, written):
    assert equivalent(_doc(original), _doc(written)) != []
