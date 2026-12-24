# Events

An event changes values at a moment, not continuously. A trigger condition switches it on.
After an optional delay, its assignments run (spec §4.12). ode2sbml writes every L3V2 event
attribute: `persistent` and `initialValue` on the trigger, a delay *expression*, a priority, and
`useValuesFromTriggerTime`.

## A dosing event

```python
import ode2sbml

model = ode2sbml.from_dict({
    "species": {"drug": 0.0},
    "parameters": {"k_el": {"value": 0.3, "units": "per_second"},
                   "dose": {"value": 5.0, "units": "mole"},
                   "t_dose": {"value": 10.0, "units": "second"}},
    "odes": {"drug": "-k_el*drug"},
    "events": [
        {
            "id": "dose_at_10",
            "trigger": "t >= t_dose",
            "assignments": {"drug": "drug + dose"},
        },
    ],
})
ode2sbml.validate_sbml_string(ode2sbml.model_to_sbml_string(model))
```

`t` and `time` are the time csymbol (spec §3.4.6); change the names with `"time_symbols"`.
Every number in the example is a parameter with units, so libsbml can check the units of every
expression. A plain literal such as `t >= 10` also works, but it has no units, and libsbml then
warns that it cannot check them (99505). `units(10, second)` gives a literal its units (spec §3.4.2).

## Trigger flags, delay and priority

```python
model = ode2sbml.from_dict({
    "species": {"x": 0.0},
    "parameters": {"k": {"value": 1.0, "units": "rate"}, "lag": {"value": 0.5, "units": "second"}},
    "odes": {"x": "k"},
    "events": [
        {
            "id": "reset",
            "trigger": {"formula": "x >= units(10, mole)", "persistent": False, "initial_value": True},
            "delay": "lag",
            "priority": "units(1, dimensionless)",
            "use_values_from_trigger_time": False,
            "assignments": {"x": "units(0, mole)"},
        },
    ],
})
ode2sbml.validate_sbml_string(ode2sbml.model_to_sbml_string(model))
event = model.events[0]
print(event.trigger.persistent, event.delay.formula)  # False lag
```

What the flags mean (spec §4.12.2–§4.12.7):

- `persistent=False`: if the trigger goes false again during the delay, the event is cancelled.
- `initial_value=True`: the trigger counts as true just before t = 0, so a condition that is
  already true at the start does not fire the event.
- `use_values_from_trigger_time=False`: the assignments use values from the time they run,
  not from the time the trigger fired.
- `priority`: decides the order among events that run at the same time. Events with equal
  priority run in random order (§4.12.7).

These defaults differ from a bare SBML document, as in 0.1.x: `persistent=True`,
`initial_value=False`, `use_values_from_trigger_time=True` (DEC-004).

## IR objects and Convention C

```python
import sympy as sp

x, t = sp.symbols("x t")
ev = ode2sbml.Event(
    id="reset",
    trigger=ode2sbml.Trigger(formula=x >= 10, persistent=False, initial_value=True),
    delay=ode2sbml.Delay(formula="0.5"),
    assignments=[ode2sbml.EventAssignment(variable="x", formula="0")],
)
model = ode2sbml.from_sympy({x: sp.Integer(1)}, {}, {x: 0.0}, events=[ev])
```

The 0.1 class `EventTrigger(trigger_formula=..., assignments=..., delay=2.5)` still works.

## Simulating

ode2sbml does not simulate. Any SBML simulator runs the file. With libroadrunner
(`pip install "ode2sbml[benchmark]"`):

```python
import roadrunner

rr = roadrunner.RoadRunner(ode2sbml.model_to_sbml_string(model))
result = rr.simulate(0, 20, 201)
```

The SBML Test Suite benchmark runs every event semantics case of the suite through
libroadrunner, before and after a round trip through ode2sbml: see [Benchmark](../benchmark.md).
