"""
Validate an SBML file using libsbml consistency checks.

Usage:
    python scripts/validate.py <sbml_file>
"""

import sys

import libsbml


def main(filepath: str) -> None:
    reader = libsbml.SBMLReader()
    doc = reader.readSBMLFromFile(filepath)
    if doc is None:
        print(f"[Error] Could not read SBML file: {filepath}")
        sys.exit(1)

    doc.checkInternalConsistency()
    doc.checkConsistency()

    n = doc.getNumErrors()
    if n == 0:
        print(f"[OK] {filepath} is valid SBML (0 issues).")
        return

    has_error = False
    for i in range(n):
        err = doc.getError(i)
        severity = err.getSeverityAsString()
        print(f"[{severity}] {err.getMessage()}")
        if severity in ("Error", "Fatal"):
            has_error = True

    if has_error:
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: python {sys.argv[0]} <sbml_file>")
        sys.exit(1)
    main(sys.argv[1])
