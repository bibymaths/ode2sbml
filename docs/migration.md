# Migrating from 0.1 to 0.2

0.2.0 is backward compatible at the API level. Every 0.1 function keeps its signature and
gains only keyword arguments, and JSON written by 0.1.x still loads. Most 0.1 code runs
unchanged. A few things behave differently, because 0.1 wrote invalid SBML or hid mistakes.
They are listed below.

## Requirements

| | 0.1.3 | 0.2.0 |
|---|---|---|
| Python | ≥ 3.10 | **≥ 3.12** (tested on 3.12–3.15, DEC-022) |
| python-libsbml | ≥ 5.20 | **≥ 5.22.0** (DEC-024) |
| sympy / pydantic | ≥ 1.12 / ≥ 2.0 | ≥ 1.12 / ≥ 2.10 |
| numpy / pandas | ≥ 1.24 / ≥ 1.5 | ≥ 1.26.0 / ≥ 2.1.1 |
| petab | ≥ 0.4 | ≥ 0.7.0; PEtab v2 export needs `pip install "ode2sbml[petab2]"` |

On Python 3.10 or 3.11, pip keeps installing 0.1.3.

## What is new

- Every SBML L3V2 Core construct: reactions (kinetic laws, local parameters, modifiers,
  variable stoichiometry), events with trigger flags, delay expressions and priorities,
  function definitions, unit definitions, initial assignments, algebraic rules,
  constraints, and name/metaid/SBO/notes/annotations on every component. See the
  [coverage matrix](reference/spec-coverage.md) and the tutorials.
- `from_sbml` reads SBML into the IR, and `to_python` writes the IR as Convention B or C source.
- `to_petab(..., version="2")` and `ode2sbml convert --format petab --petab-version 2`.
- `ode2sbml validate` turns on every libsbml check category, prints the rule id in each
  message, and adds `--strict` (warnings fail too).
- Structural checks: overdetermination (Appendix B), algebraic loops, and the §8.2.3
  check at events.

## Output that changed (0.1 wrote invalid SBML here)

| Defect | 0.1 | 0.2 |
|---|---|---|
| D1 | an undeclared assignment-rule target was not declared (libsbml error 20901) | declared as a parameter with `constant="false"` (an explicit `constant=True` target is refused) |
| D2 | `t`/`time` in formulas and triggers was written as `<ci>t</ci>` (error 10215) | written as the time `csymbol` |
| D3 | `sbml:units` on numbers was stripped | kept; a factor literal is dimensionless |
| D4 | species were always amounts; concentrations were not supported | `initial_concentration` and `has_only_substance_units` follow §4.6.5 |
| D5 | the delay was a float; trigger flags and `useValuesFromTriggerTime` were hard-coded | delay expressions and every flag are written |
| D6 | PEtab parameters always got log10 scale and bounds [1e-5, 1e5], even for 0 or negative values | the scale and bounds fit the nominal value and can be set with `parameter_options`; an empty measurement table warns |

Files written by 0.2 can therefore differ from 0.1 files for the same model. The 0.2 files
validate with no new libsbml errors.

## Behaviour changes to check in your code

- **A component named like the time symbol is refused.** By default `t` and `time` mean time,
  so a species or parameter called `t` now raises `ValueError`. To keep the name, pick other
  time names: `from_dict({"time_symbols": ["time"], ...})` or `ODEModel(time_symbols=[...])`.
- **Unknown keyword arguments on IR classes are errors** (DEC-010). `Species(inital_amount=1)`
  raised nothing in 0.1. Now it raises a `ValidationError` instead of silently ignoring the
  misspelled field.
- **Unknown Convention B keys warn** (DEC-015). They are still ignored, but a `UserWarning`
  names them.
- **Legacy unit names are declared only when used** (`substance`, `volume`, `per_second`, …).
  Before, all of them were always written.
- **Model checks name the spec rule.** Errors such as duplicate ids, undeclared references or
  constant targets of rules are `ValueError`s whose message ends with the Appendix A rule id,
  for example `(rule 20901)`.

## Renamed fields (old names still accepted)

| 0.1 | 0.2 |
|---|---|
| `Species(initial_value=...)` | `Species(initial_amount=...)` |
| `EventTrigger(trigger_formula=..., assignments={...}, delay=2.5)` | `Event(trigger=Trigger(formula=...), assignments=[EventAssignment(...)], delay=Delay(formula="2.5"))` |

The old forms are converted when the model is built. `model_dump_json()` output carries a
`schema_version`, and JSON without one is read as 0.1 (DEC-007).
