"""
Parser for Python ODE functions → ODEModel IR.

Supports three input conventions:
  A: scipy-style function (ast-parsed)
  B: dict-of-formulas style
  C: SymPy symbolic system
"""

from __future__ import annotations

import ast
import inspect
import re
import textwrap
import warnings
from collections.abc import Callable
from typing import Any

import sympy as sp
from pydantic import BaseModel

from .converters.mathml_utils import parse_formula, sympy_to_formula
from .model import (
    AssignmentRule,
    Compartment,
    ODEModel,
    Parameter,
    RateRule,
    Species,
    _sympy_to_text,
)

#: SBO term for a compartment the parser creates (spec §8.2.2 p. 150: "implicit compartment").
IMPLICIT_COMPARTMENT_SBO = "SBO:0000410"

# ---------------------------------------------------------------------------
# Convention A: scipy-style function
# ---------------------------------------------------------------------------

class _ODEFunctionVisitor(ast.NodeVisitor):
    """
    Walks the AST of an ODE function body, collecting:
      - assignments (name → expr string)
      - the return statement list of derivative names
    """

    def __init__(self) -> None:
        self.assignments: dict[str, str] = {}
        self.return_names: list[str] = []

    def visit_Assign(self, node: ast.Assign) -> None:  # noqa: N802
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            self.assignments[name] = ast.unparse(node.value)
        # Handle tuple unpacking: x1, x2 = y  or  k1, k2 = p
        elif len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
            for i, elt in enumerate(node.targets[0].elts):
                if isinstance(elt, ast.Name):
                    # store as subscript reference to unpack later
                    self.assignments[elt.id] = f"{ast.unparse(node.value)}[{i}]"
        self.generic_visit(node)

    def visit_Return(self, node: ast.Return) -> None:  # noqa: N802
        if node.value is None:
            return
        val = node.value
        # return [dx1, dx2]  or  return dx1, dx2
        if isinstance(val, (ast.List, ast.Tuple)):
            for elt in val.elts:
                if isinstance(elt, ast.Name):
                    self.return_names.append(elt.id)
        self.generic_visit(node)


def from_function(
    func: Callable,
    state_vars: list[str],
    param_names: list[str],
    initial_conditions: dict[str, float],
    parameter_values: dict[str, float],
    parameter_units: dict[str, str] | None = None,
    compartment: str = "cell",
    compartment_size: float = 1.0,
    model_id: str = "model",
    model_name: str = "ODE Model",
    notes: str = "",
) -> ODEModel:
    """
    Parse a scipy-style ODE function into an :class:`ODEModel`.

    The function must have signature ``func(t, y, p)`` or ``func(t, y)``
    where ``y`` is the state vector and ``p`` is the parameter vector. The first
    argument is the time csymbol, whatever its name. Calls such as ``np.exp(x)`` or
    ``math.sin(t)`` are read as ``exp(x)``/``sin(t)``.

    This is the restricted input path (see docs/reference/input-conventions.md):
    rate rules and assignment rules only. Use Conventions B or C for reactions,
    events, function definitions and the other SBML constructs.
    """
    src = inspect.getsource(func)
    src = textwrap.dedent(src)
    tree = ast.parse(src)

    func_def = next(
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
    )
    visitor = _ODEFunctionVisitor()
    visitor.visit(func_def)

    # Map y[i] → state_vars[i],  p[i] → param_names[i]; the first argument is time
    t_arg = func_def.args.args[0].arg
    y_arg = func_def.args.args[1].arg  # second arg is state vector
    p_arg = func_def.args.args[2].arg if len(func_def.args.args) > 2 else None
    if t_arg in state_vars or t_arg in param_names:
        raise ValueError(
            f"from_function: the time argument '{t_arg}' is also a state or parameter name"
        )
    time_symbols = ["t", "time"]
    if t_arg not in time_symbols:
        time_symbols.insert(0, t_arg)

    # Substitute y[i] and p[i] references using exact-token regex to avoid
    # substring collisions (e.g. y[1] being matched inside y[10]).
    def _sub(expr: str) -> str:
        # numpy/math/sympy calls are plain function names in the formula syntax
        expr = _MODULE_PREFIX_RE.sub("", expr)
        for i, sv in enumerate(state_vars):
            expr = re.sub(rf"\b{re.escape(y_arg)}\[{i}\]", sv, expr)
        if p_arg:
            for i, pn in enumerate(param_names):
                expr = re.sub(rf"\b{re.escape(p_arg)}\[{i}\]", pn, expr)
        return expr

    # Build substituted assignment map
    assignments: dict[str, str] = {}
    for name, expr in visitor.assignments.items():
        assignments[name] = _sub(expr)

    # Identify ODE derivatives (names in return + prefixed with 'd')
    # Heuristic: the returned variable names are the derivatives
    deriv_names = visitor.return_names or [f"d{sv}" for sv in state_vars]

    rate_rules: list[RateRule] = []
    assignment_rules: list[AssignmentRule] = []

    for sv, dname in zip(state_vars, deriv_names, strict=False):
        if dname in assignments:
            formula = assignments.pop(dname)
            # Try to simplify with sympy
            formula = _simplify_formula(formula, state_vars, param_names)
            rate_rules.append(RateRule(variable=sv, formula=formula))

    # Remaining assignments that are not state var unpackings become AssignmentRules
    for name, expr in assignments.items():
        # Skip no-op/self-referential assignments that arise from tuple-unpacking
        # after substitution, e.g. "x, y = y" → {"x": "x", "y": "y"}.
        if expr == name:
            continue
        # Skip unpack stubs where the rhs is still y_arg[i] or p_arg[i]
        if expr.startswith(f"{y_arg}["):
            continue
        if p_arg is not None and expr.startswith(f"{p_arg}["):
            continue
        # Skip any residual subscript references like "y[i]" or "p[i]"
        if "[" in expr and expr.split("[", 1)[0] in (y_arg, p_arg or ""):
            continue
        # Do not create AssignmentRules for core state variables or parameters;
        # they already participate in rate rules / parameter definitions.
        if name in state_vars or name in param_names:
            continue
        formula = _simplify_formula(expr, state_vars, param_names)
        assignment_rules.append(AssignmentRule(variable=name, formula=formula))

    # spec §8.2.2 p. 150: a compartment created for the user is the implicit compartment
    comp = Compartment(id=compartment, size=compartment_size, sbo_term=IMPLICIT_COMPARTMENT_SBO)
    species_list = [
        Species(
            id=sv,
            compartment=compartment,
            initial_value=initial_conditions.get(sv, 0.0),
        )
        for sv in state_vars
    ]

    _punits = parameter_units or {}
    param_list = [
        Parameter(
            id=pn,
            value=parameter_values.get(pn, 1.0),
            units=_punits.get(pn, "dimensionless"),
        )
        for pn in param_names
    ]

    return ODEModel(
        id=model_id,
        name=model_name,
        compartments=[comp],
        species=species_list,
        parameters=param_list,
        rate_rules=rate_rules,
        assignment_rules=assignment_rules,
        notes=notes,
        time_symbols=time_symbols,
    )


_MODULE_PREFIX_RE = re.compile(r"\b(?:np|numpy|math|sp|sympy)\.(?=[A-Za-z_]\w*\s*\()")


# ---------------------------------------------------------------------------
# Convention B: dict-of-formulas style
# ---------------------------------------------------------------------------


#: Convention B keys (see docs/reference/input-conventions.md).
_B_KEYS = frozenset(
    {
        "id", "name", "notes", "metaid", "sbo_term", "annotations", "annotation_xml", "history",
        "species", "initial_conditions", "parameters", "parameter_units", "compartments",
        "odes", "rate_rules", "assignment_rules", "algebraic_rules", "initial_assignments",
        "function_definitions", "unit_definitions", "reactions", "constraints", "events",
        "units", "time_units", "substance_units", "volume_units", "area_units", "length_units",
        "extent_units", "conversion_factor", "time_symbols", "avogadro_symbol",
    }
)
_UNIT_KEYS = ("time", "substance", "volume", "area", "length", "extent")


def _keyed(raw: Any, key: str, scalar_field: str | None = None) -> list[dict[str, Any]]:
    """``{id: spec}`` or ``[spec, ...]`` → list of dicts; a scalar spec fills *scalar_field*."""
    if raw is None:
        return []
    if isinstance(raw, dict):
        out = []
        for k, spec in raw.items():
            if isinstance(spec, dict):
                out.append({key: k, **spec})
            elif isinstance(spec, BaseModel):
                out.append({key: k, **spec.model_dump(exclude_unset=True)})
            elif scalar_field is not None:
                out.append({key: k, scalar_field: spec})
            else:
                raise ValueError(f"'{k}': expected a dict of attributes, got {spec!r}")
        return out
    out = []
    for spec in raw:
        if isinstance(spec, BaseModel):
            out.append(spec)
        elif isinstance(spec, dict):
            out.append(dict(spec))
        elif scalar_field is not None:
            out.append({scalar_field: spec})
        else:
            raise ValueError(f"expected a dict of attributes, got {spec!r}")
    return out


def _event_spec(ev: Any) -> Any:
    """Convention B event dict: trigger flags may sit at the top level."""
    if not isinstance(ev, dict):
        return ev
    ev = dict(ev)
    flags = {k: ev.pop(k) for k in ("persistent", "initial_value") if k in ev}
    if flags:
        trig = ev.get("trigger", "false")
        trig = dict(trig) if isinstance(trig, dict) else {"formula": trig}
        ev["trigger"] = {**trig, **flags}
    return ev


def _build_model(spec: dict[str, Any], defaults: dict[str, Any]) -> ODEModel:
    """Convention B dict → ODEModel. *defaults* fill keys the dict does not set."""
    unknown = sorted(set(spec) - _B_KEYS)
    if unknown:
        warnings.warn(
            f"from_dict: ignoring unknown key(s) {unknown}; see docs/reference/input-conventions.md",
            UserWarning,
            stacklevel=3,
        )
    # spec §8.2.2 p. 150: the compartment created when none is given is the implicit one
    comps = _keyed(
        spec.get("compartments", {"cell": {"size": 1.0, "sbo_term": IMPLICIT_COMPARTMENT_SBO}}),
        "id", "size",
    )
    default_comp = comps[0]["id"] if comps and isinstance(comps[0], dict) else "cell"

    species_raw: dict[str, Any] = dict(spec.get("species", spec.get("initial_conditions", {})) or {})
    odes: dict[str, Any] = dict(spec.get("odes", {}) or {})
    for sid in odes:  # every ODE state is a species (0.1.x)
        species_raw.setdefault(sid, None)
    species = []
    for item in _keyed(species_raw, "id", "initial_amount"):
        if isinstance(item, dict):
            item.setdefault("compartment", default_comp)
        species.append(item)

    punits: dict[str, str] = spec.get("parameter_units", {}) or {}
    params = []
    for item in _keyed(spec.get("parameters", {}), "id", "value"):
        if isinstance(item, dict) and "units" not in item:
            item["units"] = punits.get(item["id"], "dimensionless")
        params.append(item)

    rate = _keyed(odes, "variable", "formula") + _keyed(spec.get("rate_rules"), "variable", "formula")
    model: dict[str, Any] = {
        "compartments": comps,
        "species": species,
        "parameters": params,
        "rate_rules": rate,
        "assignment_rules": _keyed(spec.get("assignment_rules"), "variable", "formula"),
        "algebraic_rules": _keyed(spec.get("algebraic_rules"), "formula", "formula"),
        "initial_assignments": _keyed(spec.get("initial_assignments"), "symbol", "formula"),
        "function_definitions": _keyed(spec.get("function_definitions"), "id", "formula"),
        "unit_definitions": _keyed(spec.get("unit_definitions"), "id", "units"),
        "reactions": _keyed(spec.get("reactions"), "id"),
        "constraints": _keyed(spec.get("constraints"), "formula", "formula"),
        "events": [_event_spec(e) for e in _keyed(spec.get("events"), "id")],
    }
    for item in model["reactions"]:
        kl = item.get("kinetic_law") if isinstance(item, dict) else None
        if isinstance(kl, dict) and isinstance(kl.get("local_parameters"), dict):
            kl["local_parameters"] = _keyed(kl["local_parameters"], "id", "value")
    for k in ("id", "name", "notes", "metaid", "sbo_term", "annotations", "annotation_xml",
              "history", "conversion_factor", "time_symbols", "avogadro_symbol"):
        if k in spec:
            model[k] = spec[k]
    units = spec.get("units") or {}
    for k in _UNIT_KEYS:
        if k in units:
            model[f"{k}_units"] = units[k]
        if f"{k}_units" in spec:
            model[f"{k}_units"] = spec[f"{k}_units"]
    for k, v in defaults.items():
        if v is not None and (k not in model or k in defaults.get("_override", ())):
            model[k] = v
    model.pop("_override", None)
    return ODEModel(**model)


def from_dict(
    model_dict: dict[str, Any],
    model_id: str | None = None,
    model_name: str | None = None,
    notes: str = "",
) -> ODEModel:
    """
    Parse a dict-of-formulas specification (Convention B) into an :class:`ODEModel`.

    0.1.x keys keep their meaning:

    - ``species`` (alias ``initial_conditions``): ``{id: initial_amount}`` or
      ``{id: {Species attributes}}``, e.g. ``{"S": {"initial_concentration": 0.5}}``
    - ``parameters``: ``{id: value}`` or ``{id: {Parameter attributes}}``
    - ``odes``: ``{species_id: formula}`` (every key becomes a species)
    - ``compartments``: ``{id: size}`` or ``{id: {...}}`` (default ``{"cell": 1.0}``)
    - ``assignment_rules``: ``{variable: formula}``
    - ``events``: list of ``{trigger, assignments, delay}``

    New in 0.2: ``rate_rules``, ``algebraic_rules``, ``initial_assignments``,
    ``function_definitions``, ``unit_definitions``, ``reactions``, ``constraints``,
    full events (``id``, ``priority``, ``persistent``, ``initial_value``,
    ``use_values_from_trigger_time``), model ``units``, ``id``/``name``/``notes``,
    ``sbo_term`` and ``annotations``. Every key is documented in
    ``docs/reference/input-conventions.md``. Unknown keys are ignored with a warning.

    ``model_id``/``model_name``/``notes`` given here override the dict's values.
    """
    override = [k for k, v in (("id", model_id), ("name", model_name), ("notes", notes)) if v]
    return _build_model(
        model_dict,
        {
            "id": model_id or "model",
            "name": model_name or "ODE Model",
            "notes": notes or None,
            "_override": override,
        },
    )


# ---------------------------------------------------------------------------
# Convention C: SymPy symbolic system
# ---------------------------------------------------------------------------


def from_sympy(
    odes: dict[sp.Symbol, sp.Expr],
    params: dict[sp.Symbol, float],
    inits: dict[sp.Symbol, float],
    compartment: str = "cell",
    compartment_size: float = 1.0,
    species_units: dict[str, str] | None = None,
    parameter_units: dict[str, str] | None = None,
    model_id: str = "model",
    model_name: str = "ODE Model",
    assignment_rules: dict[sp.Symbol, sp.Expr] | None = None,
    events: list[Any] | None = None,
    notes: str = "",
    *,
    initial_concentrations: dict[sp.Symbol, float] | None = None,
    species: dict[str, Any] | None = None,
    compartments: dict[str, Any] | None = None,
    reactions: list[Any] | dict[str, Any] | None = None,
    initial_assignments: dict[sp.Symbol, sp.Expr] | None = None,
    rate_rules: dict[sp.Symbol, sp.Expr] | None = None,
    algebraic_rules: list[sp.Expr] | None = None,
    function_definitions: list[Any] | dict[str, Any] | None = None,
    unit_definitions: list[Any] | dict[str, Any] | None = None,
    constraints: list[Any] | None = None,
    **model_attributes: Any,
) -> ODEModel:
    """
    Parse a SymPy symbolic system (Convention C) into an :class:`ODEModel`.

    Keyword-only arguments added in 0.2 take SymPy expressions or IR objects:
    ``initial_concentrations``, ``species`` and ``compartments`` (Convention B
    forms), ``reactions``, ``initial_assignments``, ``rate_rules``,
    ``algebraic_rules``, ``function_definitions``, ``unit_definitions`` and
    ``constraints``. ``events`` also takes full :class:`~ode2sbml.model.Event`
    objects. Any other ``ODEModel`` attribute (``sbo_term``, ``annotations``,
    ``time_units``, ...) can be passed through ``**model_attributes``. The
    symbols ``t`` and ``time`` are the time csymbol.

    Parameters
    ----------
    odes:
        Mapping from species symbol to its rate expression (a rate rule).
    params:
        Mapping from parameter symbol to its nominal value.
    inits:
        Mapping from species symbol to its initial amount.
    """
    parameter_units = parameter_units or {}
    species_units = species_units or {}
    initial_concentrations = initial_concentrations or {}

    species_spec: dict[str, Any] = {}
    for sym in odes:
        sid = str(sym)
        if sym in initial_concentrations:
            species_spec[sid] = {"initial_concentration": float(initial_concentrations[sym])}
        else:
            species_spec[sid] = {"initial_value": float(inits.get(sym, 0.0))}
        species_spec[sid]["units"] = species_units.get(sid, "substance")
    for sym, val in initial_concentrations.items():
        species_spec.setdefault(str(sym), {"initial_concentration": float(val)})
    for sid, spec in (species or {}).items():
        species_spec[str(sid)] = spec

    spec: dict[str, Any] = {
        "compartments": compartments
        or {compartment: {"size": compartment_size, "sbo_term": IMPLICIT_COMPARTMENT_SBO}},
        "species": species_spec,
        "parameters": {
            str(sym): {"value": float(val), "units": parameter_units.get(str(sym), "dimensionless")}
            for sym, val in params.items()
        },
        "rate_rules": [{"variable": str(k), "formula": v} for k, v in odes.items()]
        + _keyed(_str_keys(rate_rules), "variable", "formula"),
        "assignment_rules": _str_keys(assignment_rules),
        "initial_assignments": _str_keys(initial_assignments),
        "algebraic_rules": list(algebraic_rules or []),
        "function_definitions": function_definitions,
        "unit_definitions": unit_definitions,
        "reactions": reactions,
        "constraints": constraints,
        "events": list(events or []),
    }
    for k, v in model_attributes.items():
        if k not in ODEModel.model_fields:
            raise TypeError(f"from_sympy() got an unexpected keyword argument '{k}'")
        spec[k] = v
    # Convert SymPy here, where every id of the model is known (DEC-011).
    spec = _sympy_to_text(spec, _ids_in_spec(spec))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # keys are produced here, not by the user
        return _build_model(
            spec,
            {"id": model_id, "name": model_name, "notes": notes or None,
             "_override": ["id", "name"] if "id" not in model_attributes else []},
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _str_keys(v: Any) -> Any:
    """SymPy-symbol keys → names; lists pass through (Convention C accepts both)."""
    if isinstance(v, dict):
        return {str(k): x for k, x in v.items()}
    return list(v or [])


def _ids_in_spec(spec: Any) -> set[str]:
    """Every id a Convention B/C spec declares or mentions (component keys, ``id`` /
    ``variable`` / ``symbol`` values, function arguments, SymPy symbol names)."""
    ids: set[str] = set()

    def walk(v: Any, parent: str | None = None) -> None:
        if isinstance(v, sp.Basic):
            ids.update(s.name for s in v.free_symbols if isinstance(s, sp.Symbol))
            return
        if isinstance(v, BaseModel):
            walk(v.model_dump())
            return
        if isinstance(v, dict):
            for k, x in v.items():
                if parent in _COMPONENT_KEYS and not isinstance(k, sp.Basic):
                    ids.add(str(k))
                elif isinstance(k, sp.Symbol):
                    ids.add(k.name)
                if k in ("id", "variable", "symbol") and isinstance(x, str):
                    ids.add(x)
                if k == "arguments" and isinstance(x, list):
                    ids.update(map(str, x))
                walk(x, k if isinstance(k, str) else None)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x, parent)

    walk(spec)
    return ids


_COMPONENT_KEYS = frozenset(
    {"species", "compartments", "parameters", "function_definitions", "unit_definitions",
     "reactions", "local_parameters"}
)


def _simplify_formula(
    formula: str,
    state_vars: list[str],
    param_names: list[str],
) -> str:
    """
    Check that *formula* parses and return it unchanged.

    0.1.x returned ``str(sympify(formula))``, which rounds floats to 15 significant
    digits; the formula string is now kept verbatim so no precision is lost.
    """
    try:
        parse_formula(formula, component_ids=set(state_vars) | set(param_names))
    except Exception:
        pass  # reported with context by ODEModel validation
    return formula.strip()


def _expr_to_formula(expr: Any) -> str:
    """SymPy expression → IR formula string, without loss of float precision."""
    if isinstance(expr, str):
        return expr
    return sympy_to_formula(sp.sympify(expr), time_name="t")
