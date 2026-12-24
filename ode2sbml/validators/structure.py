"""
Structural checks on an SBML model: overdetermination and algebraic loops.

* :func:`overdetermined` is the method of spec Appendix B (p. 175): a bipartite
  graph of the model's equations and variables, and a maximum matching. An
  equation left unmatched makes the model overdetermined (libsbml rule 10601).
* :func:`overdetermined_at_events` applies the same matching to the rules plus
  the assignments of each event, which §8.2.3 (p. 151) asks for and libsbml does
  not check (DEC-019).
* :func:`algebraic_loops` finds dependency cycles among assignment rules,
  initial assignments and kinetic laws (§4.9.5, p. 64; libsbml rule 20906).

All three work on a ``libsbml.Model``, so any document can be checked; an
:class:`~ode2sbml.model.ODEModel` can be checked after writing it.
"""

from __future__ import annotations

import libsbml

__all__ = ["algebraic_loops", "overdetermined", "overdetermined_at_events"]


def _names(ast: libsbml.ASTNode | None, exclude: frozenset[str] = frozenset()) -> set[str]:
    """Identifiers used as ``<ci>`` in *ast* (a reaction id included: it stands for the rate)."""
    out: set[str] = set()
    stack = [ast] if ast is not None else []
    while stack:
        n = stack.pop()
        if n.getType() == libsbml.AST_NAME and n.getName() not in exclude:
            out.add(n.getName())
        stack.extend(n.getChild(i) for i in range(n.getNumChildren()))
    return out


def _variables(m: libsbml.Model) -> set[str]:
    """Appendix B step 2: everything a rule or the reactions can determine."""
    out = {s.getId() for s in m.getListOfSpecies() if not s.getConstant()}
    out |= {c.getId() for c in m.getListOfCompartments() if not c.getConstant()}
    out |= {p.getId() for p in m.getListOfParameters() if not p.getConstant()}
    for r in m.getListOfReactions():
        out.add(r.getId())
        for ref in (*r.getListOfReactants(), *r.getListOfProducts()):
            if ref.isSetId() and not ref.getConstant():
                out.add(ref.getId())
    return out


def _rules(m: libsbml.Model, kinds: tuple[str, ...]):
    """(label, variables it may determine) for the rules of the given kinds, algebraic last."""
    variables = _variables(m)
    found, algebraic = [], []
    for r in m.getListOfRules():
        if r.isAlgebraic():
            # math is optional in L3V2; an empty algebraic rule states nothing (libsbml agrees)
            if "algebraic" in kinds and r.isSetMath():
                algebraic.append(_names(r.getMath()) & variables)
        elif r.isAssignment() and "assignment" in kinds:
            found.append((f"assignment rule for {r.getVariable()}", {r.getVariable()} & variables))
        elif r.isRate() and "rate" in kinds:
            found.append((f"rate rule for {r.getVariable()}", {r.getVariable()} & variables))
    # Algebraic rules come last: they are the equations that may choose their variable,
    # so a conflict is reported on them.
    return found, [(f"algebraic rule {i}", v) for i, v in enumerate(algebraic, start=1)]


def _unmatched(equations: list[tuple[str, set[str]]]) -> list[str]:
    """Labels of the equations a maximum bipartite matching leaves unmatched."""
    return matching(equations)[0]


def matching(equations: list[tuple[str, set[str]]]) -> tuple[list[str], dict[str, int]]:
    """Maximum bipartite matching of equations to variables (Appendix B, p. 175).

    Returns the labels of unmatched equations and ``{variable: equation index}``.
    """
    owner: dict[str, int] = {}  # variable -> index of the equation it is matched to
    unmatched = []
    for start, (label, _) in enumerate(equations):
        # augmenting-path search from equation *start* (iterative, no recursion limit)
        parent: dict[int, tuple[int, str] | None] = {start: None}
        stack = [start]
        end = None
        while stack and end is None:
            eq = stack.pop()
            for var in sorted(equations[eq][1]):
                nxt = owner.get(var)
                if nxt is None:
                    end = (eq, var)
                    break
                if nxt not in parent:
                    parent[nxt] = (eq, var)
                    stack.append(nxt)
        if end is None:
            unmatched.append(label)
            continue
        eq, var = end
        while True:  # flip the path
            owner[var] = eq
            step = parent[eq]
            if step is None:
                break
            eq, var = step
    return unmatched, owner


def overdetermined(model: libsbml.Model) -> list[str]:
    """Equations left unmatched by the Appendix B method (empty: not overdetermined)."""
    variables = _variables(model)
    equations: list[tuple[str, set[str]]] = []
    with_rates = set()
    for r in model.getListOfReactions():
        if r.isSetKineticLaw():
            for ref in (*r.getListOfReactants(), *r.getListOfProducts()):
                with_rates.add(ref.getSpecies())
    for s in model.getListOfSpecies():  # step 1(a)
        if s.getId() in with_rates and not s.getBoundaryCondition() and not s.getConstant():
            equations.append((f"species {s.getId()}", {s.getId()}))
    rules, algebraic = _rules(model, ("assignment", "rate", "algebraic"))  # steps 1(b)-(d)
    equations += rules
    for r in model.getListOfReactions():  # step 1(e)
        if r.isSetKineticLaw():
            equations.append((f"kinetic law of {r.getId()}", {r.getId()} & variables))
    return _unmatched(equations + algebraic)


def overdetermined_at_events(model: libsbml.Model) -> dict[str, list[str]]:
    """For each event: equations left unmatched among the assignment and algebraic rules
    and that event's assignments (§8.2.3). Rate rules and reactions are left out: an
    event assignment to their variables is a reset, not a second equation (DEC-019)."""
    variables = _variables(model)
    rules, algebraic = _rules(model, ("assignment", "algebraic"))
    out = {}
    for i, e in enumerate(model.getListOfEvents(), start=1):
        assigns = [
            (f"event assignment to {a.getVariable()}", {a.getVariable()} & variables)
            for a in e.getListOfEventAssignments()
        ]
        bad = _unmatched(rules + assigns + algebraic)
        if bad:
            out[e.getId() if e.isSetId() else f"event {i}"] = bad
    return out


def algebraic_loops(model: libsbml.Model) -> list[list[str]]:
    """Dependency cycles among assignment rules, initial assignments and kinetic laws.

    Each loop is the sorted list of the symbols (rule variables, initial-assignment
    symbols, reaction ids) on it; a symbol that uses itself is a loop of one. A
    concentration depends on its compartment's size.
    """
    deps: dict[str, set[str]] = {}
    for r in model.getListOfRules():
        if r.isAssignment():
            deps.setdefault(r.getVariable(), set()).update(_names(r.getMath()))
    for ia in model.getListOfInitialAssignments():
        deps.setdefault(ia.getSymbol(), set()).update(_names(ia.getMath()))
    for r in model.getListOfReactions():
        if r.isSetKineticLaw():
            kl = r.getKineticLaw()
            local = frozenset(p.getId() for p in kl.getListOfLocalParameters())
            deps.setdefault(r.getId(), set()).update(_names(kl.getMath(), local))
    # A species with hasOnlySubstanceUnits="false" stands for amount / compartment size in
    # math (§4.6.5), so using it depends on its compartment too (as libsbml's 20906).
    in_compartment = {
        s.getId(): s.getCompartment() for s in model.getListOfSpecies() if not s.getHasOnlySubstanceUnits()
    }
    for used in deps.values():
        used |= {in_compartment[n] for n in used if n in in_compartment}
    graph = {k: sorted(v & deps.keys()) for k, v in deps.items()}

    # Tarjan's strongly connected components, iteratively.
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    loops = []
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(graph[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            child = next(children, None)
            if child is not None:
                if child not in index:
                    index[child] = low[child] = len(index)
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(graph[child])))
                elif child in on_stack:
                    low[node] = min(low[node], index[child])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1 or node in graph[node]:
                    loops.append(sorted(comp))
    return sorted(loops)
