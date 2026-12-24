"""
SBML writer: ODEModel IR → libsbml → SBML Level 3 Version 2 Core XML.

Every IR attribute is emitted; optional attributes that are ``None`` in the IR are
left unset (spec §3.2 and §4, L3 has almost no defaults). Section references are to
SBML L3V2 Core Release 2.
"""

from __future__ import annotations

import os
import xml.sax.saxutils as _saxutils
from collections.abc import Iterable

import libsbml

from ..model import (
    BASE_UNITS,
    LEGACY_UNITS,
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Constraint,
    Event,
    FunctionDefinition,
    InitialAssignment,
    ODEModel,
    Parameter,
    RateRule,
    Reaction,
    SBase,
    Species,
    UnitDefinition,
)
from .mathml_utils import formula_to_astnode, lambda_to_astnode, parse_formula, units_in_formula

XHTML_NS = "http://www.w3.org/1999/xhtml"


class SBMLWriteError(Exception):
    """Raised when a libsbml write operation fails."""


def _check(value: int, message: str) -> None:
    """Raise :class:`SBMLWriteError` unless *value* is ``LIBSBML_OPERATION_SUCCESS``."""
    if value != libsbml.LIBSBML_OPERATION_SUCCESS:
        errmsg = libsbml.OperationReturnValue_toString(value).strip()
        raise SBMLWriteError(f"{message}: {errmsg} (code {value})")


# ---------------------------------------------------------------------------
# Context: per-model state needed to convert formulas
# ---------------------------------------------------------------------------


class _Ctx:
    def __init__(self, ir: ODEModel) -> None:
        self.ir = ir
        self.math_ids = ir._math_ids()
        self.function_ids = ir.function_ids()
        self.used_metaids: set[str] = {o.metaid for o in ir._all_sbase() if o.metaid}
        self._meta_counter = 0

    def math(self, formula: str | None, what: str, extra: Iterable[str] = ()) -> libsbml.ASTNode | None:
        if formula is None:
            return None
        try:
            return formula_to_astnode(
                formula,
                time_symbols=self.ir.time_symbols,
                avogadro_symbol=self.ir.avogadro_symbol,
                component_ids=self.math_ids | set(extra),
                function_ids=self.function_ids,
            )
        except Exception as exc:
            raise SBMLWriteError(f"Cannot convert {what} '{formula}': {exc}") from exc

    def new_metaid(self, hint: str | None) -> str:
        base = f"meta_{hint}" if hint else "meta"
        cand = base
        while cand in self.used_metaids:
            self._meta_counter += 1
            cand = f"{base}_{self._meta_counter}"
        self.used_metaids.add(cand)
        return cand


def _set_math(obj, node: libsbml.ASTNode | None, what: str) -> None:
    if node is not None:
        _check(obj.setMath(node), f"setMath for {what}")


# ---------------------------------------------------------------------------
# SBase content (spec §3.2, §5, §6)
# ---------------------------------------------------------------------------


def _xhtml(content: str, wrapper: str) -> str:
    """Wrap *content* (plain text or XHTML) into ``<wrapper>`` with XHTML namespace."""
    text = content.strip()
    if text.startswith(f"<{wrapper}"):
        return text
    if text.startswith("<"):
        if XHTML_NS in text:
            return f"<{wrapper}>{text}</{wrapper}>"
        return f'<{wrapper}><body xmlns="{XHTML_NS}">{text}</body></{wrapper}>'
    escaped = _saxutils.escape(text)
    return f'<{wrapper}><body xmlns="{XHTML_NS}"><p>{escaped}</p></body></{wrapper}>'


def _set_notes(sbml_obj: libsbml.SBase, notes_text: str | None) -> None:
    if not notes_text:
        return
    _check(sbml_obj.setNotes(_xhtml(notes_text, "notes")), "setNotes")


def _set_sbase(sobj: libsbml.SBase, ir_obj: SBase, ctx: _Ctx, hint: str | None = None) -> None:
    if ir_obj.name is not None:
        _check(sobj.setName(ir_obj.name), "setName")
    metaid = ir_obj.metaid
    needs_metaid = bool(ir_obj.annotations) or (
        isinstance(ir_obj, ODEModel) and ir_obj.history is not None
    )
    if metaid is None and needs_metaid:
        metaid = ctx.new_metaid(hint)  # spec §6.3: RDF refers to the element by metaid
    if metaid is not None:
        _check(sobj.setMetaId(metaid), f"setMetaId({metaid})")
    if ir_obj.sbo_term is not None:
        _check(sobj.setSBOTerm(ir_obj.sbo_term), f"setSBOTerm({ir_obj.sbo_term})")
    _set_notes(sobj, ir_obj.notes)
    if ir_obj.annotation_xml:
        _check(sobj.appendAnnotation(ir_obj.annotation_xml), "appendAnnotation")
    for cv in ir_obj.annotations:
        term = libsbml.CVTerm()
        if cv.qualifier.startswith("BQB_"):
            term.setQualifierType(libsbml.BIOLOGICAL_QUALIFIER)
            term.setBiologicalQualifierType(getattr(libsbml, cv.qualifier))
        else:
            term.setQualifierType(libsbml.MODEL_QUALIFIER)
            term.setModelQualifierType(getattr(libsbml, cv.qualifier))
        for uri in cv.resources:
            _check(term.addResource(uri), f"addResource({uri})")
        _check(sobj.addCVTerm(term), "addCVTerm")


# ---------------------------------------------------------------------------
# Units (spec §4.4): only definitions that are used are written
# ---------------------------------------------------------------------------


def _used_units(ir: ODEModel) -> set[str]:
    used = {u for _, u in ir._unit_refs() if u is not None}
    for _, formula, _extra in ir.iter_formulas():
        if formula:
            used |= units_in_formula(parse_formula(formula, time_symbols=ir.time_symbols,
                                                   avogadro_symbol=ir.avogadro_symbol,
                                                   component_ids=ir._math_ids(),
                                                   function_ids=ir.function_ids()))
    return used


def _add_unit_definition(model: libsbml.Model, ud: UnitDefinition, ctx: _Ctx) -> None:
    d = model.createUnitDefinition()
    _check(d.setId(ud.id), f"setId({ud.id})")
    _set_sbase(d, ud, ctx, ud.id)
    for u in ud.units:
        unit = d.createUnit()
        _check(unit.setKind(libsbml.UnitKind_forName(u.kind)), f"setKind({u.kind})")
        _check(unit.setExponent(float(u.exponent)), "setExponent")
        _check(unit.setScale(int(u.scale)), "setScale")
        _check(unit.setMultiplier(float(u.multiplier)), "setMultiplier")
        _set_sbase(unit, u, ctx)


def _add_unit_definitions(model: libsbml.Model, ir: ODEModel, ctx: _Ctx) -> None:
    for ud in ir.unit_definitions:
        _add_unit_definition(model, ud, ctx)
    declared = ir.unit_ids()
    for uid in sorted(_used_units(ir)):
        if uid in declared or uid in BASE_UNITS or uid not in LEGACY_UNITS:
            continue
        d = model.createUnitDefinition()
        _check(d.setId(uid), f"setId({uid})")
        for kind, exp, scale, mult in LEGACY_UNITS[uid]:
            unit = d.createUnit()
            _check(unit.setKind(libsbml.UnitKind_forName(kind)), f"setKind for {uid}")
            _check(unit.setExponent(float(exp)), f"setExponent for {uid}")
            _check(unit.setScale(scale), f"setScale for {uid}")
            _check(unit.setMultiplier(mult), f"setMultiplier for {uid}")


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------


def _add_function_definition(model: libsbml.Model, fd: FunctionDefinition, ctx: _Ctx) -> None:
    f = model.createFunctionDefinition()
    _check(f.setId(fd.id), f"setId({fd.id})")
    _set_sbase(f, fd, ctx, fd.id)
    if fd.formula is not None or fd.arguments:
        node = lambda_to_astnode(fd.arguments, fd.formula, function_ids=ctx.function_ids)
        _set_math(f, node, f"FunctionDefinition({fd.id})")


def _add_compartment(model: libsbml.Model, comp: Compartment, ctx: _Ctx) -> None:
    c = model.createCompartment()
    _check(c.setId(comp.id), f"setId({comp.id})")
    _set_sbase(c, comp, ctx, comp.id)
    if comp.spatial_dimensions is not None:
        _check(c.setSpatialDimensions(float(comp.spatial_dimensions)), f"setSpatialDimensions for {comp.id}")
    if comp.size is not None:
        _check(c.setSize(comp.size), f"setSize for {comp.id}")
    if comp.units is not None:
        _check(c.setUnits(comp.units), f"setUnits for {comp.id}")
    _check(c.setConstant(comp.constant), f"setConstant for {comp.id}")


def _add_species(model: libsbml.Model, sp_ir: Species, ctx: _Ctx) -> None:
    s = model.createSpecies()
    _check(s.setId(sp_ir.id), f"setId({sp_ir.id})")
    _set_sbase(s, sp_ir, ctx, sp_ir.id)
    _check(s.setCompartment(sp_ir.compartment), f"setCompartment for {sp_ir.id}")
    if sp_ir.initial_amount is not None:
        _check(s.setInitialAmount(sp_ir.initial_amount), f"setInitialAmount for {sp_ir.id}")
    if sp_ir.initial_concentration is not None:
        _check(
            s.setInitialConcentration(sp_ir.initial_concentration),
            f"setInitialConcentration for {sp_ir.id}",
        )
    if sp_ir.units is not None:
        _check(s.setSubstanceUnits(sp_ir.units), f"setSubstanceUnits for {sp_ir.id}")
    _check(s.setHasOnlySubstanceUnits(sp_ir.has_only_substance_units), "setHasOnlySubstanceUnits")
    _check(s.setBoundaryCondition(sp_ir.boundary_condition), "setBoundaryCondition")
    _check(s.setConstant(sp_ir.constant), f"setConstant for {sp_ir.id}")
    if sp_ir.conversion_factor is not None:
        _check(s.setConversionFactor(sp_ir.conversion_factor), "setConversionFactor")


def _add_parameter(model: libsbml.Model, param: Parameter, ctx: _Ctx) -> None:
    p = model.createParameter()
    _check(p.setId(param.id), f"setId({param.id})")
    _set_sbase(p, param, ctx, param.id)
    if param.value is not None:
        _check(p.setValue(param.value), f"setValue for {param.id}")
    if param.units is not None:
        _check(p.setUnits(param.units), f"setUnits for {param.id}")
    _check(p.setConstant(param.constant), f"setConstant for {param.id}")


def _add_initial_assignment(model: libsbml.Model, ia: InitialAssignment, ctx: _Ctx) -> None:
    x = model.createInitialAssignment()
    _check(x.setSymbol(ia.symbol), f"setSymbol({ia.symbol})")
    if ia.id is not None:
        _check(x.setIdAttribute(ia.id), "setIdAttribute")  # getId() is the symbol
    _set_sbase(x, ia, ctx, ia.id)
    _set_math(x, ctx.math(ia.formula, f"InitialAssignment({ia.symbol})"), "InitialAssignment")


def _add_rule(model: libsbml.Model, rule, ctx: _Ctx) -> None:
    if isinstance(rule, RateRule):
        r = model.createRateRule()
        what = f"RateRule({rule.variable})"
    elif isinstance(rule, AssignmentRule):
        r = model.createAssignmentRule()
        what = f"AssignmentRule({rule.variable})"
    else:
        r = model.createAlgebraicRule()
        what = "AlgebraicRule"
    if not isinstance(rule, AlgebraicRule):
        _check(r.setVariable(rule.variable), f"setVariable for {what}")
    if rule.id is not None:
        _check(r.setIdAttribute(rule.id), "setIdAttribute")  # getId() is the variable
    _set_sbase(r, rule, ctx, rule.id)
    _set_math(r, ctx.math(rule.formula, what), what)


def _add_constraint(model: libsbml.Model, con: Constraint, ctx: _Ctx) -> None:
    c = model.createConstraint()
    if con.id is not None:
        _check(c.setId(con.id), "setId")
    _set_sbase(c, con, ctx, con.id)
    _set_math(c, ctx.math(con.formula, "Constraint"), "Constraint")
    if con.message:
        node = libsbml.XMLNode.convertStringToXMLNode(_xhtml(con.message, "message"))
        if node is None:
            raise SBMLWriteError(f"Constraint message is not valid XHTML: {con.message!r}")
        _check(c.setMessage(node), "setMessage")


def _add_reaction(model: libsbml.Model, rx: Reaction, ctx: _Ctx) -> None:
    r = model.createReaction()
    _check(r.setId(rx.id), f"setId({rx.id})")
    _set_sbase(r, rx, ctx, rx.id)
    _check(r.setReversible(rx.reversible), "setReversible")
    if rx.compartment is not None:
        _check(r.setCompartment(rx.compartment), "setCompartment")
    for refs, create in ((rx.reactants, r.createReactant), (rx.products, r.createProduct)):
        for sr in refs:
            x = create()
            _check(x.setSpecies(sr.species), f"setSpecies({sr.species})")
            if sr.id is not None:
                _check(x.setId(sr.id), "setId")
            _set_sbase(x, sr, ctx, sr.id)
            if sr.stoichiometry is not None:
                _check(x.setStoichiometry(sr.stoichiometry), "setStoichiometry")
            _check(x.setConstant(sr.constant), "setConstant")
    for mr in rx.modifiers:
        x = r.createModifier()
        _check(x.setSpecies(mr.species), f"setSpecies({mr.species})")
        if mr.id is not None:
            _check(x.setId(mr.id), "setId")
        _set_sbase(x, mr, ctx, mr.id)
    kl = rx.kinetic_law
    if kl is not None:
        k = r.createKineticLaw()
        _set_sbase(k, kl, ctx)
        for lp in kl.local_parameters:
            p = k.createLocalParameter()
            _check(p.setId(lp.id), f"setId({lp.id})")
            _set_sbase(p, lp, ctx)
            if lp.value is not None:
                _check(p.setValue(lp.value), "setValue")
            if lp.units is not None:
                _check(p.setUnits(lp.units), "setUnits")
        local = {lp.id for lp in kl.local_parameters}
        _set_math(k, ctx.math(kl.formula, f"KineticLaw({rx.id})", local), f"KineticLaw({rx.id})")


def _add_event(model: libsbml.Model, ev: Event, ctx: _Ctx) -> None:
    e = model.createEvent()
    if ev.id is not None:
        _check(e.setId(ev.id), f"setId({ev.id})")
    _set_sbase(e, ev, ctx, ev.id)
    _check(e.setUseValuesFromTriggerTime(ev.use_values_from_trigger_time), "setUseValuesFromTriggerTime")
    if ev.trigger is not None:
        t = e.createTrigger()
        _set_sbase(t, ev.trigger, ctx)
        _check(t.setInitialValue(ev.trigger.initial_value), "setInitialValue")
        _check(t.setPersistent(ev.trigger.persistent), "setPersistent")
        _set_math(t, ctx.math(ev.trigger.formula, "trigger"), "Trigger")
    if ev.priority is not None:
        p = e.createPriority()
        _set_sbase(p, ev.priority, ctx)
        _set_math(p, ctx.math(ev.priority.formula, "priority"), "Priority")
    if ev.delay is not None:
        d = e.createDelay()
        _set_sbase(d, ev.delay, ctx)
        _set_math(d, ctx.math(ev.delay.formula, "delay"), "Delay")
    for a in ev.assignments:
        ea = e.createEventAssignment()
        _check(ea.setVariable(a.variable), f"setVariable({a.variable})")
        if a.id is not None:
            _check(ea.setIdAttribute(a.id), "setIdAttribute")  # getId() is the variable
        _set_sbase(ea, a, ctx, a.id)
        _set_math(ea, ctx.math(a.formula, f"EventAssignment({a.variable})"), "EventAssignment")


def _set_history(model: libsbml.Model, ir: ODEModel) -> None:
    h = ir.history
    if h is None:
        return
    mh = libsbml.ModelHistory()
    for c in h.creators:
        mc = libsbml.ModelCreator()
        if c.family_name is not None:
            mc.setFamilyName(c.family_name)
        if c.given_name is not None:
            mc.setGivenName(c.given_name)
        if c.email is not None:
            mc.setEmail(c.email)
        if c.organisation is not None:
            mc.setOrganisation(c.organisation)
        _check(mh.addCreator(mc), "addCreator")
    if h.created is not None:
        _check(mh.setCreatedDate(libsbml.Date(h.created)), "setCreatedDate")
    for d in h.modified:
        _check(mh.addModifiedDate(libsbml.Date(d)), "addModifiedDate")
    _check(model.setModelHistory(mh), "setModelHistory")


# ---------------------------------------------------------------------------
# Main writer
# ---------------------------------------------------------------------------


def model_to_sbml_doc(ir: ODEModel) -> libsbml.SBMLDocument:
    """Convert an :class:`~ode2sbml.model.ODEModel` to an SBML L3V2 SBMLDocument."""
    doc = libsbml.SBMLDocument(3, 2)
    model = doc.createModel()
    ctx = _Ctx(ir)

    if ir.id is not None:
        _check(model.setId(ir.id), f"setId({ir.id})")
    _set_sbase(model, ir, ctx, ir.id or "model")
    for attr, setter in (
        ("time_units", model.setTimeUnits),
        ("substance_units", model.setSubstanceUnits),
        ("volume_units", model.setVolumeUnits),
        ("area_units", model.setAreaUnits),
        ("length_units", model.setLengthUnits),
        ("extent_units", model.setExtentUnits),
    ):
        value = getattr(ir, attr)
        if value is not None:
            _check(setter(value), f"set {attr}")
    if ir.conversion_factor is not None:
        _check(model.setConversionFactor(ir.conversion_factor), "setConversionFactor")
    _set_history(model, ir)

    for fd in ir.function_definitions:
        _add_function_definition(model, fd, ctx)
    _add_unit_definitions(model, ir, ctx)
    for comp in ir.compartments:
        _add_compartment(model, comp, ctx)
    for sp_ir in ir.species:
        _add_species(model, sp_ir, ctx)
    for param in ir.parameters:
        _add_parameter(model, param, ctx)
    for pid in ir.implicit_parameter_ids():
        # D1: an undeclared assignment-rule target is a variable parameter (rule 20901)
        _add_parameter(model, Parameter(id=pid, units=None, constant=False), ctx)
    for ia in ir.initial_assignments:
        _add_initial_assignment(model, ia, ctx)
    for rule in list(ir.rate_rules) + list(ir.assignment_rules) + list(ir.algebraic_rules):
        _add_rule(model, rule, ctx)
    for con in ir.constraints:
        _add_constraint(model, con, ctx)
    for rx in ir.reactions:
        _add_reaction(model, rx, ctx)
    for ev in ir.events:
        _add_event(model, ev, ctx)
    return doc


def write_sbml(ir: ODEModel, filepath: str) -> None:
    """Write an :class:`~ode2sbml.model.ODEModel` to an SBML XML file."""
    doc = model_to_sbml_doc(ir)
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    result = libsbml.writeSBMLToFile(doc, filepath)
    if result != 1:
        raise SBMLWriteError(f"libsbml failed to write SBML to '{filepath}'.")


def model_to_sbml_string(ir: ODEModel) -> str:
    """Return the SBML XML as a string (for testing / in-memory use)."""
    doc = model_to_sbml_doc(ir)
    return libsbml.SBMLWriter().writeSBMLToString(doc)
