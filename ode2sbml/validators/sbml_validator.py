"""
SBML validator: wraps libsbml's consistency checks.

Every check category libsbml has is switched on (spec Appendix A rules, units,
modelling practice, MathML, SBO, identifiers, and the Appendix B
overdetermination check, rule 10601). Algebraic loops, i.e. circular
dependencies among assignment rules, initial assignments and kinetic laws, are
rule 20906. Each diagnostic keeps libsbml's numeric rule id.

libsbml does not check the equations at each event (§8.2.3, p. 151); that check
comes from :mod:`ode2sbml.validators.structure` and is reported as a 10601
warning (DEC-019).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import libsbml


class SBMLValidationError(Exception):
    """Raised when SBML consistency checks find errors (or, in strict mode, warnings)."""


#: Every category of ``SBMLDocument.checkConsistency``; libsbml leaves some off
#: unless asked (spec Appendix A, Appendix B, units, modelling practice).
CHECK_CATEGORIES = (
    libsbml.LIBSBML_CAT_GENERAL_CONSISTENCY,
    libsbml.LIBSBML_CAT_IDENTIFIER_CONSISTENCY,
    libsbml.LIBSBML_CAT_UNITS_CONSISTENCY,
    libsbml.LIBSBML_CAT_MATHML_CONSISTENCY,
    libsbml.LIBSBML_CAT_SBO_CONSISTENCY,
    libsbml.LIBSBML_CAT_OVERDETERMINED_MODEL,
    libsbml.LIBSBML_CAT_MODELING_PRACTICE,
)

_FAILING = {"Error", "Fatal"}


@dataclass(frozen=True)
class Diagnostic:
    """One libsbml finding: ``rule_id`` is the spec's validation rule (Appendix A) number."""

    rule_id: int
    severity: str  # "Info", "Warning", "Error" or "Fatal"
    category: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.rule_id} (line {self.line}) {self.message}"


def diagnose_sbml_doc(doc: libsbml.SBMLDocument) -> list[Diagnostic]:
    """Run every consistency check on *doc* and return all findings, reading errors included."""
    for category in CHECK_CATEGORIES:
        doc.setConsistencyChecks(category, True)
    doc.checkConsistency()
    doc.checkInternalConsistency()
    out = []
    seen = set()
    for i in range(doc.getNumErrors()):
        err = doc.getError(i)
        d = Diagnostic(
            rule_id=err.getErrorId(),
            severity=err.getSeverityAsString(),
            category=err.getCategoryAsString(),
            line=err.getLine(),
            message=err.getMessage().strip(),
        )
        if d not in seen:  # internal and full checks can report the same finding
            seen.add(d)
            out.append(d)
    model = doc.getModel()
    if model is not None and not any(d.severity in _FAILING for d in out):
        out += _event_diagnostics(model)
    return out


def _event_diagnostics(model: libsbml.Model) -> list[Diagnostic]:
    from .structure import overdetermined_at_events

    lines = {}
    for i, e in enumerate(model.getListOfEvents(), start=1):
        lines[e.getId() if e.isSetId() else f"event {i}"] = e.getLine()
    return [
        Diagnostic(
            rule_id=10601,
            severity="Warning",
            category="Overdetermined model (at an event)",
            line=lines[event],
            message=(
                f"At {event}, the assignment and algebraic rules together with the event's "
                f"assignments are overdetermined: {', '.join(bad)} cannot be satisfied "
                "(spec §8.2.3, Appendix B)."
            ),
        )
        for event, bad in overdetermined_at_events(model).items()
    ]


def validate_sbml_doc(doc: libsbml.SBMLDocument, raise_on_error: bool = True, *, strict: bool = False) -> list:
    """
    Run libsbml consistency checks on *doc*, with every check category on.

    Parameters
    ----------
    doc:
        The SBMLDocument to validate.
    raise_on_error:
        If True (default), raise :class:`SBMLValidationError` when errors
        or fatal errors are found.
    strict:
        If True, warnings count as failures too.

    Returns
    -------
    list of str
        All diagnostic messages, as ``"[Severity] rule_id (line n) message"``.
    """
    diags = diagnose_sbml_doc(doc)
    failing = _FAILING | ({"Warning"} if strict else set())
    for d in diags:
        if d.severity == "Warning":
            warnings.warn(f"SBML validation warning: {d}", stacklevel=2)
    messages = [str(d) for d in diags]
    if raise_on_error and any(d.severity in failing for d in diags):
        what = "error(s) or warning(s)" if strict else "error(s)"
        raise SBMLValidationError(
            f"SBML validation failed with {what}; {len(diags)} diagnostic(s):\n" + "\n".join(messages)
        )
    return messages


def validate_sbml_file(filepath: str, raise_on_error: bool = True, *, strict: bool = False) -> list:
    """Validate an SBML file on disk."""
    doc = libsbml.SBMLReader().readSBMLFromFile(filepath)
    if doc is None:
        raise SBMLValidationError(f"Could not read SBML file: {filepath}")
    return validate_sbml_doc(doc, raise_on_error=raise_on_error, strict=strict)


def validate_sbml_string(xml_string: str, raise_on_error: bool = True, *, strict: bool = False) -> list:
    """Validate an SBML XML string."""
    doc = libsbml.SBMLReader().readSBMLFromString(xml_string)
    if doc is None:
        raise SBMLValidationError("Could not parse SBML XML string.")
    return validate_sbml_doc(doc, raise_on_error=raise_on_error, strict=strict)
