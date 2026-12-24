"""Phase 2e: to_python emits Convention B / C source that rebuilds the same model."""

from __future__ import annotations

import pytest

import ode2sbml
from ode2sbml import from_sbml, to_python
from ode2sbml.converters.sbml_writer import model_to_sbml_string

from .test_sbml_reader import _annotated_model


def _run(src: str) -> ode2sbml.ODEModel:
    ns: dict = {}
    exec(compile(src, "<to_python>", "exec"), ns)  # noqa: S102 - our own generated code
    return ns["model"]


def _tricky_model() -> ode2sbml.ODEModel:
    """Ids that clash with Python keywords and SymPy names, every math construct."""
    return ode2sbml.ODEModel(
        id="tricky",
        compartments=[ode2sbml.Compartment(id="c", size=1.0)],
        species=[
            ode2sbml.Species(id="S", compartment="c", initial_amount=1.0),
            ode2sbml.Species(id="E", compartment="c", initial_concentration=0.5),
        ],
        parameters=[
            ode2sbml.Parameter(id="lambda", value=0.25),
            ode2sbml.Parameter(id="exp", value=2.0),
            ode2sbml.Parameter(id="pi", value=3.0),
            ode2sbml.Parameter(id="x", constant=False),
        ],
        function_definitions=[ode2sbml.FunctionDefinition(id="f", arguments=["a", "b"], formula="a*b + 1/2")],
        rate_rules=[
            ode2sbml.RateRule(variable="S", formula="-lambda*S + rem(t, 3) + quotient(7, 2) + f(S, exp)"),
            ode2sbml.RateRule(variable="E", formula="piecewise(1, (S > 0.5) & (t < 2), 0) * pi + constant(pi)"),
        ],
        assignment_rules=[
            ode2sbml.AssignmentRule(variable="x", formula="max(S, E) + abs(-S) + floor(E) + delay(S, 0.1) + rateOf(S)")
        ],
        events=[ode2sbml.Event(id="ev", trigger="(t >= 1) | Xor(S < 0, E > 10)", assignments={"S": "S/2"}, priority="1")],
    )


@pytest.mark.parametrize("convention", ["B", "C"])
@pytest.mark.parametrize("make", [_tricky_model, _annotated_model])
def test_emitted_source_rebuilds_the_model(convention, make):
    ir = make()
    src = to_python(ir, convention=convention)
    assert "model = " in src
    rebuilt = _run(src)
    assert model_to_sbml_string(rebuilt) == model_to_sbml_string(ir)


def test_source_from_a_read_model_round_trips():
    ir = from_sbml(model_to_sbml_string(_tricky_model()))
    for conv in ("B", "C"):
        assert model_to_sbml_string(_run(to_python(ir, convention=conv))) == model_to_sbml_string(ir)


def test_unknown_convention_is_rejected():
    with pytest.raises(ValueError, match="convention"):
        to_python(_tricky_model(), convention="Z")


def test_to_python_uses_no_deprecated_pydantic_api():
    """to_python must keep working on pydantic V3: no deprecation warnings from our code."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        for convention in ("B", "C"):
            _run(to_python(_tricky_model(), convention))
