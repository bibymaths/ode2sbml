"""Shared test helpers."""

from __future__ import annotations

from typing import List, Tuple

import libsbml

_ALL_CATEGORIES = (
    libsbml.LIBSBML_CAT_GENERAL_CONSISTENCY,
    libsbml.LIBSBML_CAT_IDENTIFIER_CONSISTENCY,
    libsbml.LIBSBML_CAT_UNITS_CONSISTENCY,
    libsbml.LIBSBML_CAT_MATHML_CONSISTENCY,
    libsbml.LIBSBML_CAT_SBO_CONSISTENCY,
    libsbml.LIBSBML_CAT_OVERDETERMINED_MODEL,
    libsbml.LIBSBML_CAT_MODELING_PRACTICE,
)


def sbml_issues(doc: libsbml.SBMLDocument) -> List[Tuple[int, str, str]]:
    """Run every libsbml consistency category; return (rule id, severity, message)."""
    for cat in _ALL_CATEGORIES:
        doc.setConsistencyChecks(cat, True)
    doc.checkConsistency()
    out = []
    for i in range(doc.getNumErrors()):
        e = doc.getError(i)
        out.append((e.getErrorId(), e.getSeverityAsString(), e.getMessage()))
    return out


def sbml_errors(doc: libsbml.SBMLDocument) -> List[Tuple[int, str]]:
    """Errors and fatals only (all categories, units included)."""
    return [
        (rid, msg[:300])
        for rid, sev, msg in sbml_issues(doc)
        if sev in ("Error", "Fatal")
    ]


def rule_ids(doc: libsbml.SBMLDocument) -> List[int]:
    """All rule ids reported by libsbml (any severity)."""
    return [rid for rid, _, _ in sbml_issues(doc)]
