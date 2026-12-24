# Input conventions

ode2sbml builds an `ODEModel` (the intermediate representation, IR) from three
input styles, from SBML, or directly from IR classes. All of them meet in the same IR,
so everything below ends up written and validated the same way.

| Path | Function | Covers |
|---|---|---|
| A — Python ODE function | `from_function` | rate rules, assignment rules (restricted) |
| B — dict of formulas | `from_dict` | every SBML L3V2 Core construct |
| C — SymPy objects | `from_sympy` | every SBML L3V2 Core construct |
| SBML | `from_sbml` | every SBML L3V2 Core construct (others upconverted) |
| IR | `ODEModel(...)` | everything |

`to_python(model, convention="B" | "C")` writes Python source in Convention B or C that
rebuilds a model. That is a quick way to see how any SBML model is spelled in either style.

## Selection guide

| Use case | Recommended path |
|---|---|
| Existing scipy simulation function | A |
| Documentation, tests, reproducible examples | B |
| Symbolic derivation or simplification | C |
| Reactions, events, units, annotations | B or C |
| Large curated models | B, or direct `ODEModel` construction |
| An existing SBML file | `from_sbml`, then `to_python` to edit it as B or C |

## Model files for the CLI

`ode2sbml convert FILE.py` imports the file and picks the first of these that applies:

1. a module-level `model` that is an `ODEModel` (the output of `to_python` has this form);
2. a module-level dict `model` with Convention B keys;
3. a module-level SymPy dict `odes`, with optional `params`, `inits`,
   `parameter_units`, `species_units`, `model_id`, `model_name` and `notes` (Convention C);
4. a function named `model`, `ode`, `f` or `rhs`, with module-level `state_vars`,
   `param_names`, `initial_conditions` and `parameter_values` (Convention A).

## Formula syntax

Formulas are strings (Convention B, IR) or SymPy expressions (Convention C). The string
syntax is Python/SymPy expression syntax with these SBML additions:

| Write | Means | SBML |
|---|---|---|
| `t`, `time` | simulation time (configurable: `time_symbols`) | `<csymbol …/time>` |
| `avogadro` | Avogadro's constant (configurable: `avogadro_symbol`) | `<csymbol …/avogadro>` |
| `delay(x, d)` | value of `x` at time `t − d` | `<csymbol …/delay>` |
| `rateOf(x)` | rate of change of `x` | `<csymbol …/rateOf>` |
| `rem(a, b)`, `quotient(a, b)` | remainder / integer quotient of truncated division | `<rem/>`, `<quotient/>` |
| `Mod(a, b)` | floored modulo | `a − b·floor(a/b)` (SBML has no `mod`) |
| `max(a, b)`, `min(a, b)` (also `Max`, `Min`) | maximum / minimum | `<max/>`, `<min/>` |
| `piecewise(v1, c1, v2, c2, …, otherwise)` | SBML-style piecewise | `<piecewise>` |
| `Piecewise((v1, c1), …, (otherwise, True))` | SymPy piecewise | `<piecewise>` |
| `(a > 1) & (b < 2)`, `\|`, `~`, `Xor(a, b)`, `Implies(a, b)` | logic | `<and/>`, `<or/>`, `<not/>`, `<xor/>`, `<implies/>` |
| `Eq(a, b)`, `Ne(a, b)`, `<`, `<=`, `>`, `>=` | relations | `<eq/>`, `<neq/>`, … |
| `pi`, `exponentiale`, `oo`/`inf`/`infinity`, `nan`/`NaN`/`notanumber`, `true`, `false` | constants | `<pi/>`, … |
| `constant(pi)` | the constant, even if a component is called `pi` | `<pi/>` |
| `units(2, mole)` | a literal with explicit units | `<cn sbml:units="mole">2</cn>` |
| `f(x, y)` | call of the FunctionDefinition `f` | `<apply><ci>f</ci>…` |
| `ln(x)`, `log(x)` | natural logarithm | `<ln/>` |
| `log10(x)`, `log(x, b)` | logarithm with base | `<log/>` |
| `sqrt(x)`, `x**y`, `x^y`, `abs`, `floor`, `ceiling`, `exp`, `factorial`, trigonometric and hyperbolic functions and inverses | as in SymPy | §3.4.1 operators |

Rules worth knowing:

- **A declared component id always wins** over a built-in name. If a model has a
  parameter called `pi` or `time`, then `pi`/`time` refers to it. Use `constant(pi)` for
  the constant. The time symbol must not be a component id, so change `time_symbols`
  instead.
- **Logic needs parentheses.** As in Python, `&` and `|` bind tighter than comparisons:
  write `(S > 1) & (t < 5)`. `S > 1 & t < 5` means something else. The libsbml
  operators `&&`, `||` and `!` are not accepted.
- `log(x)` is the natural logarithm, as in SymPy (libsbml's own formula parser reads it
  as log10 by default).
- **Literal units.** A bare number in a multiplicative, exponent or function-argument
  position is written with `sbml:units="dimensionless"`. In additive or relational
  positions it is written without units, because it takes the units of the other
  operand (DEC-006). Use `units(value, unit_id)` when a literal has real units.
- Floats keep full precision in the IR and in formula text. A **written SBML file holds 15
  significant digits**, because libsbml writes every double with `%.15g` (DEC-017). Integers stay
  integers (`<cn type="integer">`).
- SBML has no complex numbers. A formula SymPy folds into one (e.g. `asin(2.0)`) is an
  error.

## Convention A — Python ODE function (restricted)

```python
import ode2sbml


def rhs(t, y, p):
    S, P = y
    k, = p
    dS = -k * S
    dP = k * S
    return [dS, dP]

model = ode2sbml.from_function(rhs, ["S", "P"], ["k"], {"S": 1.0, "P": 0.0}, {"k": 0.3})
```

- The signature is `f(t, y, p)` or `f(t, y)`. **The first argument is time,** whatever its
  name. `y[i]` and `p[i]` map to `state_vars[i]` and `param_names[i]`, and tuple
  unpacking works.
- The returned names are the derivatives, in `state_vars` order. Each becomes a rate
  rule. Other assignments become assignment rules.
- `np.`, `numpy.`, `math.`, `sp.` and `sympy.` prefixes on calls are dropped (`np.exp(x)` →
  `exp(x)`).
- Keyword arguments: `parameter_units`, `compartment`, `compartment_size`, `model_id`,
  `model_name`, `notes`.
- Convention A covers rate rules and assignment rules only. For anything else,
  convert the IR with `to_python(model, "B")` and extend it, or use Conventions B or C.

!!! warning "AST parsing limitations"
    Convention A reads the function's source statically: plain assignments and one
    `return` of names. Loops, conditionals and derivatives built at run time are not
    understood.

## Convention B — dict of formulas

`from_dict(spec, model_id=None, model_name=None, notes="")`. Keyword arguments
override the dict's `id`/`name`/`notes`. Unknown keys are ignored with a warning (DEC-015).
Every component key accepts either `{id: spec}` or a list of specs. A spec is a dict of
the attributes of the IR class named in the table.

| Key | Form | IR class / meaning |
|---|---|---|
| `id`, `name`, `notes`, `metaid`, `sbo_term`, `annotations`, `annotation_xml` | value | model SBase content. `notes` is text or XHTML; `annotations` is a list of `{"qualifier": "BQB_IS", "resources": [...]}` |
| `history` | dict | `ModelHistory` (`creators`, `created`, `modified`) |
| `units` | `{"time": …, "substance": …, "volume": …, "area": …, "length": …, "extent": …}` | model unit attributes (also `time_units`, … as top-level keys) |
| `conversion_factor` | id | model conversion factor |
| `time_symbols`, `avogadro_symbol` | list / str | names that mean time / Avogadro in formulas |
| `compartments` | `{id: size}` or `{id: {…}}` | `Compartment` (`size`, `spatial_dimensions`, `units`, `constant`). Default: one compartment `cell` of size 1, marked SBO:0000410 (implicit compartment, §8.2.2) |
| `species` (alias `initial_conditions`) | `{id: initial_amount}` or `{id: {…}}` | `Species` (`compartment` defaults to the first compartment; `initial_amount` **or** `initial_concentration`; `units`, `has_only_substance_units`, `boundary_condition`, `constant`, `conversion_factor`) |
| `parameters` | `{id: value}` or `{id: {…}}` | `Parameter` (`value`, `units`, `constant`). Units default to `parameter_units[id]` or `dimensionless` |
| `parameter_units` | `{id: unit}` | units for the short parameter form (0.1.x) |
| `odes` | `{species_id: formula}` | a rate rule per key. **Every key is declared as a species** (0.1.x) |
| `rate_rules` | `{variable: formula}` or list | `RateRule` on any declared variable |
| `assignment_rules` | `{variable: formula}` or list | `AssignmentRule` (an undeclared variable becomes a non-constant parameter, DEC-009) |
| `algebraic_rules` | `[formula, …]` or list of dicts | `AlgebraicRule` |
| `initial_assignments` | `{symbol: formula}` or list | `InitialAssignment` |
| `function_definitions` | `{id: {"arguments": [...], "formula": …}}` | `FunctionDefinition` |
| `unit_definitions` | `{id: [unit, …]}` or `{id: {"units": [...], "name": …}}` | `UnitDefinition`. A unit is `{"kind", "exponent", "scale", "multiplier"}` |
| `reactions` | `{id: {…}}` | `Reaction`: `reactants`/`products` as `{species: stoichiometry}` or a list of `SpeciesReference` dicts; `modifiers` as a list of ids; `kinetic_law` as a formula or `{"formula": …, "local_parameters": {id: value}}`; `reversible`, `compartment` |
| `constraints` | `[formula, …]` or `[{"formula": …, "message": …}]` | `Constraint`. ode2sbml writes constraints but never evaluates them; what a simulator does when one becomes false is up to the simulator (spec §4.10.3 p. 67) |
| `events` | list | `Event`: `trigger` (formula or `{"formula", "persistent", "initial_value"}`; `persistent`/`initial_value` may also sit at the top level), `assignments` (`{variable: formula}`), `delay` (formula or number; `0` means none), `priority`, `use_values_from_trigger_time`, `id` |

Every attribute dict may also carry the SBase fields `name`, `metaid`, `sbo_term`,
`notes`, `annotations` and `annotation_xml`.

Defaults that differ from a bare SBML document, kept from 0.1.x (DEC-004):
- species `has_only_substance_units=True` (`False` when only a concentration is given);
- event triggers `persistent=True`, `initial_value=False`, and
  `use_values_from_trigger_time=True`;
- model units second / mole / litre / metre / mole.

## Convention C — SymPy

```python
import sympy as sp
S, P, k, t = sp.symbols("S P k t")
model = ode2sbml.from_sympy(
    {S: -k * S, P: k * S}, {k: 0.3}, {S: 1.0, P: 0.0},
    events=[ode2sbml.Event(id="e", trigger=t > 5, assignments={S: 1})],
)
```

Positional arguments (0.1.x): `odes` (`{symbol: rate}`; each key is a species with
`inits[symbol]` as initial amount), `params` (`{symbol: value}`) and `inits`.
Keyword arguments from 0.1.x: `compartment`, `compartment_size`, `species_units`,
`parameter_units`, `model_id`, `model_name`, `assignment_rules`, `events`, `notes`.

Keyword-only arguments added in 0.2 take SymPy expressions, formula strings, IR objects
or Convention B forms:
- `initial_concentrations` (`{symbol: value}`);
- `species` and `compartments` (Convention B forms; override the defaults);
- `reactions`, `initial_assignments` and `rate_rules` (on any variable);
- `algebraic_rules`, `function_definitions`, `unit_definitions` and `constraints`;
- any other `ODEModel` attribute (`parameters`, `sbo_term`, `annotations`,
  `time_units`, `history`, …).

The symbols `t` and `time` are the time csymbol. SymPy expressions are turned into
formula text with every id of the model reserved. `sp.pi` therefore stays the constant
even when the model has a parameter called `pi` (DEC-011). SymPy's `re(x)`/`im(x)`
artifacts are dropped, since SBML values are real (DEC-012).

## IR objects

All IR classes (`ode2sbml.Species`, `Reaction`, `Event`, …) can be built directly, and
they accept SymPy expressions wherever a formula is expected. Unknown keyword arguments
are errors (DEC-010). `ODEModel` checks the model-level rules decidable from the IR:
- the shared SId namespace;
- references to undeclared ids;
- rule targets and `constant` flags;
- calls to FunctionDefinitions and recursion.

Errors name the Appendix A rule ids.

## Modelling notes from the spec

ode2sbml writes what you declare; these points from the spec decide what that means.

- **Annotations (spec §8.1.4 p. 147).** Put each MIRIAM annotation on the element it describes,
  and use identifiers.org URIs, for example
  `{"qualifier": "BQB_IS", "resources": ["https://identifiers.org/CHEBI:17234"]}`.
- **Implicit compartment (spec §8.2.2 p. 150).** When you declare no compartment, the parsers
  create `cell` (size 1) and give it `SBO:0000410` (implicit compartment). A compartment you
  declare gets no SBO term unless you give one.
- **Kinetic laws (spec §8.2.4 p. 153).** A kinetic law is a rate of *extent* per time
  (substance per time), not a concentration change. With species in concentration form, multiply
  by the compartment size, for example `"k*S*cell"` for a first-order reaction in `cell`. Rate
  rules (`odes`) are different: they give the rate of the variable itself.
- **Event order (spec §8.2.5 p. 153).** Events that fire at the same time without a `priority`
  run in an order the spec leaves undefined, and simulators differ. Give priorities when the
  order matters.
- **Variable stoichiometry (spec Appendix C p. 178).** When a species reference's
  stoichiometry is changed by a rule or event (`constant=False`), unit consistency of the species
  equation is your responsibility. ode2sbml keeps the stoichiometry math as written; libsbml's
  unit checks (rules 10513 and 10514) still report what they can.
