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
from collections.abc import Callable
from typing import Any

import sympy as sp

from .converters.mathml_utils import parse_formula, sympy_to_formula
from .model import (
    AssignmentRule,
    Compartment,
    EventTrigger,
    ODEModel,
    Parameter,
    RateRule,
    Species,
)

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
    where ``y`` is the state vector and ``p`` is the parameter vector.
    """
    src = inspect.getsource(func)
    src = textwrap.dedent(src)
    tree = ast.parse(src)

    func_def = next(
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
    )
    visitor = _ODEFunctionVisitor()
    visitor.visit(func_def)

    # Map y[i] → state_vars[i],  p[i] → param_names[i]
    y_arg = func_def.args.args[1].arg  # second arg is state vector
    p_arg = func_def.args.args[2].arg if len(func_def.args.args) > 2 else None

    # Substitute y[i] and p[i] references using exact-token regex to avoid
    # substring collisions (e.g. y[1] being matched inside y[10]).
    def _sub(expr: str) -> str:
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

    comp = Compartment(id=compartment, size=compartment_size)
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
    )


# ---------------------------------------------------------------------------
# Convention B: dict-of-formulas style
# ---------------------------------------------------------------------------


def from_dict(
    model_dict: dict[str, Any],
    model_id: str = "model",
    model_name: str = "ODE Model",
    notes: str = "",
) -> ODEModel:
    """
    Parse a dict-of-formulas specification into an :class:`ODEModel`.

    Expected keys:
      - ``species``: {name: initial_value}
      - ``parameters``: {name: value}
      - ``odes``: {species_name: formula_string}
      - ``compartments``: {name: size}  (optional, defaults to ``{"cell": 1.0}``)
      - ``assignment_rules``: {name: formula_string}  (optional)
      - ``events``: list of {trigger, assignments, delay}  (optional)
    """
    species_raw: dict[str, Any] = dict(
        model_dict.get("species", model_dict.get("initial_conditions", {}))
    )
    param_vals: dict[str, float] = model_dict.get("parameters", {})
    odes: dict[str, str] = model_dict.get("odes", {})
    comps_raw: dict[str, float] = model_dict.get("compartments", {"cell": 1.0})
    ar_raw: dict[str, str] = model_dict.get("assignment_rules", {})
    ev_raw: list[dict] = model_dict.get("events", [])

    # Every ODE state is a species (0.1.x accepted odes without a species entry).
    for sid in odes:
        species_raw.setdefault(sid, None)

    state_ids = list(species_raw.keys())
    param_ids = list(param_vals.keys())

    compartments = [Compartment(id=cid, size=sz) for cid, sz in comps_raw.items()]
    default_comp = list(comps_raw.keys())[0] if comps_raw else "cell"

    species_list = []
    for sid, spec in species_raw.items():
        if isinstance(spec, dict):
            # Full form: any Species attribute, e.g. {"initial_concentration": 0.5}
            kwargs = dict(spec)
            kwargs.setdefault("compartment", default_comp)
            species_list.append(Species(id=sid, **kwargs))
        else:
            species_list.append(
                Species(id=sid, compartment=default_comp, initial_amount=spec)
            )
    _punits: dict[str, str] = model_dict.get("parameter_units", {})
    param_list = [
        Parameter(id=pid, value=pv, units=_punits.get(pid, "dimensionless"))
        for pid, pv in param_vals.items()
    ]
    rate_rules = [
        RateRule(
            variable=sid,
            formula=_simplify_formula(formula, state_ids, param_ids),
        )
        for sid, formula in odes.items()
    ]
    assignment_rules = [
        AssignmentRule(
            variable=name,
            formula=_simplify_formula(formula, state_ids, param_ids),
        )
        for name, formula in ar_raw.items()
    ]
    events = [
        EventTrigger(
            trigger_formula=ev.get("trigger", "false"),
            assignments=ev.get("assignments", {}),
            delay=ev.get("delay", 0.0),
        )
        for ev in ev_raw
    ]

    return ODEModel(
        id=model_id,
        name=model_name,
        compartments=compartments,
        species=species_list,
        parameters=param_list,
        rate_rules=rate_rules,
        assignment_rules=assignment_rules,
        events=events,
        notes=notes,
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
    events: list[EventTrigger] | None = None,
    notes: str = "",
) -> ODEModel:
    """
    Parse a SymPy symbolic ODE system into an :class:`ODEModel`.

    Parameters
    ----------
    odes:
        Mapping from species symbol to its rate expression.
    params:
        Mapping from parameter symbol to its nominal value.
    inits:
        Mapping from species symbol to initial condition.
    """
    parameter_units = parameter_units or {}
    species_units = species_units or {}

    state_syms = list(odes.keys())

    comp = Compartment(id=compartment, size=compartment_size)
    species_list = [
        Species(
            id=str(sym),
            compartment=compartment,
            initial_value=float(inits.get(sym, 0.0)),
            units=species_units.get(str(sym), "substance"),
        )
        for sym in state_syms
    ]
    param_list = [
        Parameter(
            id=str(sym),
            value=float(val),
            units=parameter_units.get(str(sym), "dimensionless"),
        )
        for sym, val in params.items()
    ]
    rate_rules = [
        RateRule(variable=str(sym), formula=_expr_to_formula(expr)) for sym, expr in odes.items()
    ]
    ar_list: list[AssignmentRule] = []
    if assignment_rules:
        ar_list = [
            AssignmentRule(variable=str(sym), formula=_expr_to_formula(expr))
            for sym, expr in assignment_rules.items()
        ]

    return ODEModel(
        id=model_id,
        name=model_name,
        compartments=[comp],
        species=species_list,
        parameters=param_list,
        rate_rules=rate_rules,
        assignment_rules=ar_list,
        events=events or [],
        notes=notes,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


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
