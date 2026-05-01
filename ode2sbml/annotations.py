"""
Annotations utilities: SBO terms, MIRIAM URIs.
"""

from __future__ import annotations

import libsbml

# Common SBO terms
SBO_SIMPLE_CHEMICAL = "SBO:0000247"
SBO_MACROMOLECULE = "SBO:0000245"
SBO_GENE = "SBO:0000243"
SBO_PARAMETER = "SBO:0000545"
SBO_RATE_LAW = "SBO:0000001"
SBO_KINETIC_CONSTANT = "SBO:0000009"


def set_sbo_term(sbml_obj: libsbml.SBase, sbo_term: str) -> None:
    """Annotate an SBML object with an SBO term."""
    sbml_obj.setSBOTerm(sbo_term)


def add_miriam_annotation(
    sbml_obj: libsbml.SBase,
    qualifier: str,
    uri: str,
) -> None:
    """
    Add a MIRIAM annotation to an SBML object.

    Parameters
    ----------
    sbml_obj:
        The SBML object to annotate.
    qualifier:
        BQB qualifier string, e.g. ``"BQB_IS"``.
    uri:
        Identifiers.org URI, e.g. ``"https://identifiers.org/uniprot/P12345"``.
    """
    cv = libsbml.CVTerm()
    cv.setQualifierType(libsbml.BIOLOGICAL_QUALIFIER)
    bqb = getattr(libsbml, qualifier, libsbml.BQB_IS)
    cv.setBiologicalQualifierType(bqb)
    cv.addResource(uri)
    sbml_obj.addCVTerm(cv)
