"""
SBML writer: ODEModel IR → libsbml → .xml (SBML Level 3 Version 2).
"""

from __future__ import annotations

import os

import libsbml

from ..model import (
    AssignmentRule,
    Compartment,
    EventTrigger,
    ODEModel,
    Parameter,
    RateRule,
    Species,
)
from .mathml_utils import formula_to_astnode


class SBMLWriteError(Exception):
    """Raised when a libsbml write operation fails."""


def _check(value: int, message: str) -> None:
    """
    Check the return value of a libsbml operation.

    Raises :class:`SBMLWriteError` for anything that is not
    ``LIBSBML_OPERATION_SUCCESS``.
    """
    if value != libsbml.LIBSBML_OPERATION_SUCCESS:
        errmsg = libsbml.OperationReturnValue_toString(value).strip()
        raise SBMLWriteError(f"{message}: {errmsg} (code {value})")


# ---------------------------------------------------------------------------
# Unit definitions
# ---------------------------------------------------------------------------

_UNIT_DEFS = {
    "time": [
        {"kind": libsbml.UNIT_KIND_SECOND, "exponent": 1, "scale": 0, "multiplier": 1.0}
    ],
    "substance": [
        {"kind": libsbml.UNIT_KIND_MOLE, "exponent": 1, "scale": 0, "multiplier": 1.0}
    ],
    "volume": [
        {"kind": libsbml.UNIT_KIND_LITRE, "exponent": 1, "scale": 0, "multiplier": 1.0}
    ],
    "concentration": [
        {"kind": libsbml.UNIT_KIND_MOLE, "exponent": 1, "scale": 0, "multiplier": 1.0},
        {
            "kind": libsbml.UNIT_KIND_LITRE,
            "exponent": -1,
            "scale": 0,
            "multiplier": 1.0,
        },
    ],
    "rate": [
        {"kind": libsbml.UNIT_KIND_MOLE, "exponent": 1, "scale": 0, "multiplier": 1.0},
        {
            "kind": libsbml.UNIT_KIND_SECOND,
            "exponent": -1,
            "scale": 0,
            "multiplier": 1.0,
        },
    ],
    "per_second": [
        {
            "kind": libsbml.UNIT_KIND_SECOND,
            "exponent": -1,
            "scale": 0,
            "multiplier": 1.0,
        }
    ],
    "per_mole_per_second": [
        {"kind": libsbml.UNIT_KIND_MOLE, "exponent": -1, "scale": 0, "multiplier": 1.0},
        {
            "kind": libsbml.UNIT_KIND_SECOND,
            "exponent": -1,
            "scale": 0,
            "multiplier": 1.0,
        },
    ],
}


def _add_unit_definitions(model: libsbml.Model) -> None:
    """Add standard unit definitions to the SBML model."""
    for uid, units in _UNIT_DEFS.items():
        ud = model.createUnitDefinition()
        _check(ud.setId(uid), f"setId({uid})")
        for u_spec in units:
            unit = ud.createUnit()
            _check(unit.setKind(u_spec["kind"]), f"setKind for {uid}")
            _check(unit.setExponent(u_spec["exponent"]), f"setExponent for {uid}")
            _check(unit.setScale(u_spec["scale"]), f"setScale for {uid}")
            _check(unit.setMultiplier(u_spec["multiplier"]), f"setMultiplier for {uid}")


# ---------------------------------------------------------------------------
# Compartment
# ---------------------------------------------------------------------------


def _add_compartment(model: libsbml.Model, comp: Compartment) -> None:
    c = model.createCompartment()
    _check(c.setId(comp.id), f"setId({comp.id})")
    _check(c.setSize(comp.size), f"setSize for {comp.id}")
    _check(c.setConstant(comp.constant), f"setConstant for {comp.id}")
    _check(c.setSpatialDimensions(3), f"setSpatialDimensions for {comp.id}")
    _check(c.setUnits("volume"), f"setUnits for {comp.id}")


# ---------------------------------------------------------------------------
# Species
# ---------------------------------------------------------------------------


def _add_species(model: libsbml.Model, sp_ir: Species) -> None:
    s = model.createSpecies()
    _check(s.setId(sp_ir.id), f"setId({sp_ir.id})")
    _check(s.setCompartment(sp_ir.compartment), f"setCompartment for {sp_ir.id}")
    _check(
        s.setInitialAmount(sp_ir.initial_value),
        f"setInitialAmount for {sp_ir.id}",
    )
    _check(
        s.setHasOnlySubstanceUnits(sp_ir.has_only_substance_units),
        f"setHasOnlySubstanceUnits for {sp_ir.id}",
    )
    _check(
        s.setBoundaryCondition(sp_ir.boundary_condition),
        f"setBoundaryCondition for {sp_ir.id}",
    )
    _check(s.setConstant(sp_ir.constant), f"setConstant for {sp_ir.id}")
    # Normalize the IR default species units ("mole") to the model-level
    # substance unit used elsewhere in the writer ("substance"), to avoid
    # spurious unit-definition/consistency warnings for Convention A/B models.
    units = sp_ir.units
    if units == "mole":
        units = "substance"
    _check(s.setSubstanceUnits(units), f"setSubstanceUnits for {sp_ir.id}")


# ---------------------------------------------------------------------------
# Parameter
# ---------------------------------------------------------------------------


def _add_parameter(model: libsbml.Model, param: Parameter) -> None:
    p = model.createParameter()
    _check(p.setId(param.id), f"setId({param.id})")
    _check(p.setValue(param.value), f"setValue for {param.id}")
    _check(p.setConstant(param.constant), f"setConstant for {param.id}")
    _check(p.setUnits(param.units), f"setUnits for {param.id}")


# ---------------------------------------------------------------------------
# Rate rule
# ---------------------------------------------------------------------------


def _add_rate_rule(model: libsbml.Model, rr: RateRule) -> None:
    rule = model.createRateRule()
    _check(rule.setVariable(rr.variable), f"setVariable for RateRule({rr.variable})")
    node = formula_to_astnode(rr.formula)
    _check(rule.setMath(node), f"setMath for RateRule({rr.variable})")


# ---------------------------------------------------------------------------
# Assignment rule
# ---------------------------------------------------------------------------


def _add_assignment_rule(model: libsbml.Model, ar: AssignmentRule) -> None:
    rule = model.createAssignmentRule()
    _check(
        rule.setVariable(ar.variable),
        f"setVariable for AssignmentRule({ar.variable})",
    )
    node = formula_to_astnode(ar.formula)
    _check(rule.setMath(node), f"setMath for AssignmentRule({ar.variable})")


# ---------------------------------------------------------------------------
# Event
# ---------------------------------------------------------------------------


def _add_event(model: libsbml.Model, ev: EventTrigger) -> None:
    event = model.createEvent()
    _check(event.setUseValuesFromTriggerTime(True), "setUseValuesFromTriggerTime")

    trigger = event.createTrigger()
    _check(trigger.setInitialValue(False), "setInitialValue on trigger")
    _check(trigger.setPersistent(True), "setPersistent on trigger")
    trig_node = formula_to_astnode(ev.trigger_formula)
    _check(trigger.setMath(trig_node), f"setMath for trigger '{ev.trigger_formula}'")

    if ev.delay > 0.0:
        delay = event.createDelay()
        delay_node = libsbml.parseL3Formula(str(ev.delay))
        _check(delay.setMath(delay_node), "setMath for delay")

    for var_id, formula in ev.assignments.items():
        ea = event.createEventAssignment()
        _check(ea.setVariable(var_id), f"setVariable for EventAssignment({var_id})")
        node = formula_to_astnode(formula)
        _check(ea.setMath(node), f"setMath for EventAssignment({var_id})")


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------


def _set_notes(sbml_obj: libsbml.SBase, notes_text: str) -> None:
    if not notes_text:
        return
    import xml.sax.saxutils as _saxutils

    escaped = _saxutils.escape(notes_text)
    notes_xml = (
        "<notes>"
        "<body xmlns='http://www.w3.org/1999/xhtml'>"
        f"<p>{escaped}</p>"
        "</body>"
        "</notes>"
    )
    _check(sbml_obj.setNotes(notes_xml), "setNotes")


# ---------------------------------------------------------------------------
# Main writer
# ---------------------------------------------------------------------------


def model_to_sbml_doc(ir: ODEModel) -> libsbml.SBMLDocument:
    """
    Convert an :class:`~ode2sbml.model.ODEModel` to a libsbml SBMLDocument.

    Returns
    -------
    libsbml.SBMLDocument
        A fully populated SBML Level 3 Version 2 document.
    """
    doc = libsbml.SBMLDocument(3, 2)
    model = doc.createModel()

    _check(model.setId(ir.id), f"setId({ir.id})")
    _check(model.setName(ir.name), f"setName({ir.name})")
    _check(model.setTimeUnits("time"), "setTimeUnits")
    _check(model.setSubstanceUnits("substance"), "setSubstanceUnits")
    _check(model.setVolumeUnits("volume"), "setVolumeUnits")
    _check(model.setExtentUnits("substance"), "setExtentUnits")
    _check(model.setLengthUnits("metre"), "setLengthUnits")
    _check(model.setAreaUnits("dimensionless"), "setAreaUnits")

    _add_unit_definitions(model)
    _set_notes(model, ir.notes)

    for comp in ir.compartments:
        _add_compartment(model, comp)

    for sp_ir in ir.species:
        _add_species(model, sp_ir)

    for param in ir.parameters:
        _add_parameter(model, param)

    for rr in ir.rate_rules:
        _add_rate_rule(model, rr)

    for ar in ir.assignment_rules:
        _add_assignment_rule(model, ar)

    for ev in ir.events:
        _add_event(model, ev)

    return doc


def write_sbml(ir: ODEModel, filepath: str) -> None:
    """
    Write an :class:`~ode2sbml.model.ODEModel` to an SBML XML file.

    Parameters
    ----------
    ir:
        The ODE model intermediate representation.
    filepath:
        Output path for the SBML file.
    """
    doc = model_to_sbml_doc(ir)
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    result = libsbml.writeSBMLToFile(doc, filepath)
    if result != 1:
        raise SBMLWriteError(f"libsbml failed to write SBML to '{filepath}'.")


def model_to_sbml_string(ir: ODEModel) -> str:
    """Return the SBML XML as a string (for testing / in-memory use)."""
    doc = model_to_sbml_doc(ir)
    writer = libsbml.SBMLWriter()
    return writer.writeSBMLToString(doc)
