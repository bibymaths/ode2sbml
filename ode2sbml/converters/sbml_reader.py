"""
SBML reader: SBML (L3V2 Core; older levels/versions upconverted) → ODEModel IR.

Public entry point: :func:`from_sbml`. Section references are to SBML L3V2 Core
Release 2.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import libsbml

from ..model import (
    AlgebraicRule,
    AssignmentRule,
    Compartment,
    Constraint,
    Creator,
    CVTerm,
    Delay,
    Event,
    EventAssignment,
    FunctionDefinition,
    InitialAssignment,
    KineticLaw,
    LocalParameter,
    ModelHistory,
    ModifierSpeciesReference,
    ODEModel,
    Parameter,
    Priority,
    RateRule,
    Reaction,
    Species,
    SpeciesReference,
    Trigger,
    Unit,
    UnitDefinition,
)
from .mathml_utils import astnode_to_formula


class SBMLReadError(Exception):
    """Raised when an SBML document cannot be read into the IR."""


@dataclass
class ReadReport:
    """What happened while reading: conversion notes and dropped content."""

    source_level: int = 3
    source_version: int = 2
    converted: bool = False
    messages: list[str] = field(default_factory=list)


_BQB = {getattr(libsbml, n): n for n in dir(libsbml) if n.startswith("BQB_") and n != "BQB_UNKNOWN"}
_BQM = {getattr(libsbml, n): n for n in dir(libsbml) if n.startswith("BQM_") and n != "BQM_UNKNOWN"}
_RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"


def _load_document(source: str | os.PathLike) -> libsbml.SBMLDocument:
    reader = libsbml.SBMLReader()
    text = str(source)
    if isinstance(source, os.PathLike) or (
        "<" not in text and (os.path.exists(text) or text.endswith((".xml", ".sbml")))
    ):
        if not os.path.exists(text):
            raise SBMLReadError(f"SBML file not found: {text}")
        doc = reader.readSBMLFromFile(text)
    else:
        doc = reader.readSBMLFromString(text)
    if doc is None:
        raise SBMLReadError("libsbml returned no document")
    fatal = [
        doc.getError(i)
        for i in range(doc.getNumErrors())
        if doc.getError(i).getSeverity() in (libsbml.LIBSBML_SEV_FATAL, libsbml.LIBSBML_SEV_ERROR)
        and doc.getError(i).getCategory()
        in (libsbml.LIBSBML_CAT_XML, libsbml.LIBSBML_CAT_SBML)
    ]
    if fatal or doc.getModel() is None and doc.getNumErrors():
        msgs = "\n".join(
            f"  [{e.getErrorId()}] line {e.getLine()}: {e.getShortMessage()}" for e in fatal
        ) or "  (no model element)"
        raise SBMLReadError(f"SBML could not be parsed:\n{msgs}")
    return doc


def _refuse_packages(doc: libsbml.SBMLDocument) -> None:
    """ode2sbml handles SBML Core only (spec §4.1.3): refuse any declared package."""
    core = {
        libsbml.SBMLNamespaces.getSBMLNamespaceURI(level, version)
        for level, version in ((1, 2), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (3, 1), (3, 2))
    }
    ns = doc.getSBMLNamespaces().getNamespaces()
    names = [
        ns.getURI(i)
        for i in range(ns.getLength())
        if "sbml.org/sbml/level3" in ns.getURI(i) and ns.getURI(i) not in core
    ]
    names += [doc.getUnknownPackageURI(i) for i in range(doc.getNumUnknownPackages())]
    if names:
        raise SBMLReadError(
            "This document uses SBML Level 3 package(s) "
            f"{sorted(set(names))}; ode2sbml supports SBML Core only."
        )


def _upconvert(doc: libsbml.SBMLDocument, report: ReadReport) -> libsbml.SBMLDocument:
    report.source_level, report.source_version = doc.getLevel(), doc.getVersion()
    if (doc.getLevel(), doc.getVersion()) == (3, 2):
        return doc
    report.converted = True
    props = libsbml.ConversionProperties()
    props.addOption("setLevelAndVersion", True)
    props.addOption("strict", False)
    target = libsbml.SBMLNamespaces(3, 2)
    props.setTargetNamespaces(target)
    n_before = doc.getNumErrors()
    rc = doc.convert(props)
    for i in range(n_before, doc.getNumErrors()):
        e = doc.getError(i)
        report.messages.append(f"conversion [{e.getErrorId()}]: {e.getShortMessage()}")
    if rc != libsbml.LIBSBML_OPERATION_SUCCESS or (doc.getLevel(), doc.getVersion()) != (3, 2):
        raise SBMLReadError(
            f"Could not convert SBML L{report.source_level}V{report.source_version} to L3V2: "
            + "; ".join(report.messages)
        )
    return doc


# ---------------------------------------------------------------------------
# SBase
# ---------------------------------------------------------------------------


_BQ_NS = ("http://biomodels.net/biology-qualifiers/", "http://biomodels.net/model-qualifiers/")
_HISTORY_NS = ("http://purl.org/dc/elements/1.1/", "http://purl.org/dc/terms/")


def _rdf_is_modelled(rdf: libsbml.XMLNode, sobj: libsbml.SBase) -> bool:
    """True when the IR (flat CVTerms, model history) represents *rdf* completely.

    That is: one ``rdf:Description`` about this element, whose children are
    BQB/BQM qualifiers holding one flat ``rdf:Bag`` of ``rdf:li rdf:resource``, plus
    ``dc:creator``/``dcterms:created``/``dcterms:modified`` on the model only.
    Anything else (nested terms, history on other elements, other RDF) is kept
    verbatim instead (DEC-005).
    """
    elems = [rdf.getChild(i) for i in range(rdf.getNumChildren()) if rdf.getChild(i).isElement()]
    if len(elems) != 1 or elems[0].getName() != "Description":
        return False
    desc = elems[0]
    about = desc.getAttrValue("about", _RDF_NS)
    if sobj.isSetMetaId() and about != f"#{sobj.getMetaId()}":
        return False
    is_model = sobj.getTypeCode() == libsbml.SBML_MODEL
    for i in range(desc.getNumChildren()):
        q = desc.getChild(i)
        if not q.isElement():
            continue
        if q.getURI() in _HISTORY_NS:
            if not is_model:
                return False
            continue
        if q.getURI() not in _BQ_NS:
            return False
        inner = [q.getChild(j) for j in range(q.getNumChildren()) if q.getChild(j).isElement()]
        if len(inner) != 1 or inner[0].getName() != "Bag":
            return False
        bag = inner[0]
        for j in range(bag.getNumChildren()):
            li = bag.getChild(j)
            if not li.isElement():
                continue
            if li.getName() != "li" or li.getNumChildren() or not li.getAttrValue("resource", _RDF_NS):
                return False
    return True


def _annotation_parts(sobj: libsbml.SBase) -> tuple[list[CVTerm], str | None]:
    """MIRIAM CVTerms + the rest of the annotation, kept verbatim (DEC-005)."""
    if not sobj.isSetAnnotation():
        return [], None
    ann = sobj.getAnnotation()
    modelled = True
    rest = []
    for i in range(ann.getNumChildren()):
        child = ann.getChild(i)
        if child.getURI() == _RDF_NS and child.getName() == "RDF":
            if _rdf_is_modelled(child, sobj):
                continue  # represented by CVTerms / ModelHistory
            modelled = False
        rest.append(child.toXMLString())
    cvs: list[CVTerm] = []
    if modelled:
        for i in range(sobj.getNumCVTerms()):
            cv = sobj.getCVTerm(i)
            if cv.getQualifierType() == libsbml.BIOLOGICAL_QUALIFIER:
                q = _BQB.get(cv.getBiologicalQualifierType())
            else:
                q = _BQM.get(cv.getModelQualifierType())
            res = [cv.getResourceURI(j) for j in range(cv.getNumResources())]
            if q and res:
                cvs.append(CVTerm(qualifier=q, resources=res))
    return cvs, ("".join(rest) or None)


def _opt_id(sobj: libsbml.SBase) -> str | None:
    """The optional L3V2 ``id`` attribute (libsbml's getId() returns the target on rules)."""
    return sobj.getIdAttribute() if sobj.isSetIdAttribute() else None


def _sbase(sobj: libsbml.SBase) -> dict[str, Any]:
    cvs, ann = _annotation_parts(sobj)
    return {
        "name": sobj.getName() if sobj.isSetName() else None,
        "metaid": sobj.getMetaId() if sobj.isSetMetaId() else None,
        "sbo_term": sobj.getSBOTermID() if sobj.isSetSBOTerm() else None,
        "notes": sobj.getNotesString() if sobj.isSetNotes() else None,
        "annotations": cvs,
        "annotation_xml": ann,
    }


class _Math:
    def __init__(self, time_name: str, avogadro_name: str, ids: set[str]) -> None:
        self.time_name = time_name
        self.avogadro_name = avogadro_name
        self.ids = ids

    def __call__(self, sobj, what: str) -> str | None:
        if not sobj.isSetMath():
            return None
        try:
            return astnode_to_formula(
                sobj.getMath(),
                time_name=self.time_name,
                avogadro_name=self.avogadro_name,
                reserved=self.ids,
            )
        except Exception as exc:
            raise SBMLReadError(f"Cannot convert the math of {what}: {exc}") from exc


def _pick_name(preferred: list[str], taken: set[str]) -> str:
    for name in preferred:
        if name not in taken:
            return name
    i = 1
    while f"{preferred[0]}_{i}" in taken:
        i += 1
    return f"{preferred[0]}_{i}"


def _csymbol_names(model: libsbml.Model) -> tuple[list[str], list[str]]:
    """Names the document gives its time and avogadro csymbols (first seen first)."""
    time_names: list[str] = []
    avo_names: list[str] = []

    def walk(node):
        if node is None:
            return
        t = node.getType()
        name = node.getName()
        if name and libsbml.SyntaxChecker.isValidSBMLSId(name):
            if t == libsbml.AST_NAME_TIME and name not in time_names:
                time_names.append(name)
            elif t == libsbml.AST_NAME_AVOGADRO and name not in avo_names:
                avo_names.append(name)
        for i in range(node.getNumChildren()):
            walk(node.getChild(i))

    for el in model.getListOfAllElements():
        if hasattr(el, "isSetMath") and el.isSetMath():
            walk(el.getMath())
    return time_names, avo_names


def _all_ids(model: libsbml.Model) -> set[str]:
    ids: set[str] = set()
    for el in model.getListOfAllElements():
        if el.isSetIdAttribute():
            ids.add(el.getIdAttribute())
    return ids


# ---------------------------------------------------------------------------
# Main reader
# ---------------------------------------------------------------------------


def from_sbml(
    source: str | os.PathLike,
    *,
    return_report: bool = False,
) -> ODEModel | tuple[ODEModel, ReadReport]:
    """
    Read SBML into an :class:`~ode2sbml.model.ODEModel`.

    *source* is a file path or an XML string. Documents in other levels/versions are
    converted to L3V2 with libsbml's converter; anything the converter reports is
    returned in the :class:`ReadReport` (and emitted as a ``UserWarning``). Documents
    that use SBML Level 3 packages are refused.
    """
    report = ReadReport()
    doc = _load_document(source)
    _refuse_packages(doc)
    doc = _upconvert(doc, report)
    model = doc.getModel()
    if model is None:
        raise SBMLReadError("The SBML document contains no model (spec §4.1.2)")

    sb = doc  # SBase content on <sbml> is out of scope (DEC-005)
    if sb.isSetNotes() or sb.isSetAnnotation() or sb.isSetSBOTerm() or sb.isSetMetaId():
        report.messages.append("dropped notes/annotation/sboTerm/metaid on the <sbml> element")

    ids = _all_ids(model)
    used_time, used_avogadro = _csymbol_names(model)
    time_name = _pick_name([*used_time, "time", "t"], ids)
    avogadro_name = _pick_name([*used_avogadro, "avogadro"], ids)
    math = _Math(time_name, avogadro_name, ids)

    fdefs = []
    for i in range(model.getNumFunctionDefinitions()):
        fd = model.getFunctionDefinition(i)
        args = [fd.getArgument(j).getName() for j in range(fd.getNumArguments())]
        body = None
        if fd.isSetMath() and fd.getBody() is not None:
            body = astnode_to_formula(
                fd.getBody(),
                time_name=time_name,
                avogadro_name=avogadro_name,
                reserved=ids | set(args),
            )
        fdefs.append(FunctionDefinition(id=fd.getId(), arguments=args, formula=body, **_sbase(fd)))

    udefs = []
    for i in range(model.getNumUnitDefinitions()):
        ud = model.getUnitDefinition(i)
        units = [
            Unit(
                kind=libsbml.UnitKind_toString(u.getKind()),
                exponent=u.getExponentAsDouble(),
                scale=u.getScale(),
                multiplier=u.getMultiplier(),
                **_sbase(u),
            )
            for u in (ud.getUnit(j) for j in range(ud.getNumUnits()))
        ]
        udefs.append(UnitDefinition(id=ud.getId(), units=units, **_sbase(ud)))

    comps = []
    for i in range(model.getNumCompartments()):
        c = model.getCompartment(i)
        comps.append(
            Compartment(
                id=c.getId(),
                spatial_dimensions=c.getSpatialDimensionsAsDouble() if c.isSetSpatialDimensions() else None,
                size=c.getSize() if c.isSetSize() else None,
                units=c.getUnits() if c.isSetUnits() else None,
                constant=c.getConstant(),
                **_sbase(c),
            )
        )

    species = []
    for i in range(model.getNumSpecies()):
        s = model.getSpecies(i)
        species.append(
            Species(
                id=s.getId(),
                compartment=s.getCompartment(),
                initial_amount=s.getInitialAmount() if s.isSetInitialAmount() else None,
                initial_concentration=(
                    s.getInitialConcentration() if s.isSetInitialConcentration() else None
                ),
                units=s.getSubstanceUnits() if s.isSetSubstanceUnits() else None,
                has_only_substance_units=s.getHasOnlySubstanceUnits(),
                boundary_condition=s.getBoundaryCondition(),
                constant=s.getConstant(),
                conversion_factor=s.getConversionFactor() if s.isSetConversionFactor() else None,
                **_sbase(s),
            )
        )

    params = []
    for i in range(model.getNumParameters()):
        p = model.getParameter(i)
        params.append(
            Parameter(
                id=p.getId(),
                value=p.getValue() if p.isSetValue() else None,
                units=p.getUnits() if p.isSetUnits() else None,
                constant=p.getConstant(),
                **_sbase(p),
            )
        )

    ias = []
    for i in range(model.getNumInitialAssignments()):
        x = model.getInitialAssignment(i)
        ias.append(
            InitialAssignment(
                id=_opt_id(x),
                symbol=x.getSymbol(),
                formula=math(x, f"the initial assignment to '{x.getSymbol()}'"),
                **_sbase(x),
            )
        )

    rate_rules, assignment_rules, algebraic_rules = [], [], []
    for i in range(model.getNumRules()):
        r = model.getRule(i)
        common = {"id": _opt_id(r), **_sbase(r)}
        if r.isAlgebraic():
            algebraic_rules.append(AlgebraicRule(formula=math(r, "an algebraic rule"), **common))
        elif r.isRate():
            rate_rules.append(
                RateRule(variable=r.getVariable(), formula=math(r, f"rate rule {r.getVariable()}"), **common)
            )
        else:
            assignment_rules.append(
                AssignmentRule(
                    variable=r.getVariable(),
                    formula=math(r, f"assignment rule {r.getVariable()}"),
                    **common,
                )
            )

    constraints = []
    for i in range(model.getNumConstraints()):
        c = model.getConstraint(i)
        constraints.append(
            Constraint(
                id=_opt_id(c),
                formula=math(c, "a constraint"),
                message=c.getMessageString() if c.isSetMessage() else None,
                **_sbase(c),
            )
        )

    reactions = []
    for i in range(model.getNumReactions()):
        r = model.getReaction(i)

        def srefs(lst):
            return [
                SpeciesReference(
                    id=_opt_id(x),
                    species=x.getSpecies(),
                    stoichiometry=x.getStoichiometry() if x.isSetStoichiometry() else None,
                    constant=x.getConstant(),
                    **_sbase(x),
                )
                for x in (lst.get(j) for j in range(lst.size()))
            ]

        kl = None
        if r.isSetKineticLaw():
            k = r.getKineticLaw()
            lps = [
                LocalParameter(
                    id=lp.getId(),
                    value=lp.getValue() if lp.isSetValue() else None,
                    units=lp.getUnits() if lp.isSetUnits() else None,
                    **_sbase(lp),
                )
                for lp in (k.getLocalParameter(j) for j in range(k.getNumLocalParameters()))
            ]
            kl = KineticLaw(
                formula=math(k, f"the kinetic law of '{r.getId()}'"), local_parameters=lps, **_sbase(k)
            )
        reactions.append(
            Reaction(
                id=r.getId(),
                reversible=r.getReversible(),
                compartment=r.getCompartment() if r.isSetCompartment() else None,
                reactants=srefs(r.getListOfReactants()),
                products=srefs(r.getListOfProducts()),
                modifiers=[
                    ModifierSpeciesReference(
                        id=_opt_id(m), species=m.getSpecies(), **_sbase(m)
                    )
                    for m in (r.getModifier(j) for j in range(r.getNumModifiers()))
                ],
                kinetic_law=kl,
                **_sbase(r),
            )
        )

    events = []
    for i in range(model.getNumEvents()):
        e = model.getEvent(i)
        label = e.getId() if e.isSetId() else f"#{i + 1}"
        trig = None
        if e.isSetTrigger():
            t = e.getTrigger()
            trig = Trigger(
                formula=math(t, f"the trigger of event {label}"),
                initial_value=t.getInitialValue(),
                persistent=t.getPersistent(),
                **_sbase(t),
            )
        pri = None
        if e.isSetPriority():
            p = e.getPriority()
            pri = Priority(formula=math(p, f"the priority of event {label}"), **_sbase(p))
        dly = None
        if e.isSetDelay():
            d = e.getDelay()
            dly = Delay(formula=math(d, f"the delay of event {label}"), **_sbase(d))
        eas = [
            EventAssignment(
                id=_opt_id(a),
                variable=a.getVariable(),
                formula=math(a, f"event {label} assignment to '{a.getVariable()}'"),
                **_sbase(a),
            )
            for a in (e.getEventAssignment(j) for j in range(e.getNumEventAssignments()))
        ]
        events.append(
            Event(
                id=_opt_id(e),
                use_values_from_trigger_time=e.getUseValuesFromTriggerTime(),
                trigger=trig,
                priority=pri,
                delay=dly,
                assignments=eas,
                **_sbase(e),
            )
        )

    history = None
    if model.isSetModelHistory():
        h = model.getModelHistory()
        history = ModelHistory(
            creators=[
                Creator(
                    family_name=c.getFamilyName() or None,
                    given_name=c.getGivenName() or None,
                    email=c.getEmail() or None,
                    organisation=c.getOrganisation() or None,
                )
                for c in (h.getCreator(j) for j in range(h.getNumCreators()))
            ],
            created=h.getCreatedDate().getDateAsString() if h.isSetCreatedDate() else None,
            modified=[h.getModifiedDate(j).getDateAsString() for j in range(h.getNumModifiedDates())],
        )

    def unit_attr(is_set, get):
        return get() if is_set() else None

    try:
        ir = ODEModel(
            schema_version="0.2",
            id=_opt_id(model),
            function_definitions=fdefs,
            unit_definitions=udefs,
            compartments=comps,
            species=species,
            parameters=params,
            initial_assignments=ias,
            rate_rules=rate_rules,
            assignment_rules=assignment_rules,
            algebraic_rules=algebraic_rules,
            constraints=constraints,
            reactions=reactions,
            events=events,
            time_units=unit_attr(model.isSetTimeUnits, model.getTimeUnits),
            substance_units=unit_attr(model.isSetSubstanceUnits, model.getSubstanceUnits),
            volume_units=unit_attr(model.isSetVolumeUnits, model.getVolumeUnits),
            area_units=unit_attr(model.isSetAreaUnits, model.getAreaUnits),
            length_units=unit_attr(model.isSetLengthUnits, model.getLengthUnits),
            extent_units=unit_attr(model.isSetExtentUnits, model.getExtentUnits),
            conversion_factor=unit_attr(model.isSetConversionFactor, model.getConversionFactor),
            history=history,
            time_symbols=[time_name],
            avogadro_symbol=avogadro_name,
            **_sbase(model),
        )
    except ValueError as exc:
        raise SBMLReadError(f"The SBML model is not valid SBML L3V2 Core: {exc}") from exc

    for msg in report.messages:
        warnings.warn(f"from_sbml: {msg}", UserWarning, stacklevel=2)
    if return_report:
        return ir, report
    return ir


def read_sbml_file(path: str | Path) -> ODEModel:
    """Alias of :func:`from_sbml` for a file path."""
    return from_sbml(os.fspath(path))  # type: ignore[return-value]
