"""
Syntactic SBML Test Suite: does ode2sbml's validator agree with each case?

Every L3V2 Core case ``RRRRR/RRRRR-{pass,fail}-NN-NN[-XXXXX][-sevS]-l3v2.xml`` is
checked with :func:`ode2sbml.validators.sbml_validator.diagnose_sbml_doc`:

* every (rule, severity) its ``.txt`` file lists must be reported;
* a ``fail`` case must report rule ``RRRRR``; when the ``.txt`` lists nothing and
  the name has no second rule ``XXXXX``, at the severity ``sevS`` gives
  (``sev1`` Warning, ``sev2`` Error, ``sev3`` Fatal);
* a ``pass`` case must not report rule ``RRRRR``.

For rules 10601 (overdetermined, Appendix B) and 20906 (algebraic loop) the
structural checks of :mod:`ode2sbml.validators.structure` must agree too.
One JSON row per case goes to ``syntactic.json``.

    python benchmarks/testsuite/syntactic.py [--suite-dir DIR] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import warnings
from pathlib import Path

import libsbml

sys.path.insert(0, str(Path(__file__).parent))
from runner import fetch, versions  # noqa: E402

from ode2sbml.validators.sbml_validator import diagnose_sbml_doc  # noqa: E402
from ode2sbml.validators.structure import algebraic_loops, overdetermined  # noqa: E402

_NAME = re.compile(r"^(\d{5})-(pass|fail)-\d{2}-\d{2}(?:-(\d{5}))?(?:-sev(\d))?-l3v2\.xml$")
_EXPECTED = re.compile(r"Validation id\s*:\s*(\d+)\s*\n.*\n.*\nSeverity\s*:\s*(\w+)")
_SEVERITY = {"1": "Warning", "2": "Error", "3": "Fatal"}
_STRUCTURE = {10601: overdetermined, 20906: algebraic_loops}


def cases(root: Path) -> list[Path]:
    """The L3V2 Core cases: five-digit rule directories (packages have prefixed names)."""
    return sorted(p for p in root.glob("[0-9][0-9][0-9][0-9][0-9]/*-l3v2.xml") if _NAME.match(p.name))


def run_case(path: Path) -> dict:
    rule_s, kind, second, sev = _NAME.match(path.name).groups()
    rule = int(rule_s)
    txt = path.with_suffix(".txt")
    listed = {(int(i), s) for i, s in _EXPECTED.findall(txt.read_text())} if txt.exists() else set()
    doc = libsbml.readSBMLFromFile(str(path))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        diags = diagnose_sbml_doc(doc)
    reported = {(d.rule_id, d.severity) for d in diags}
    found = sorted({s for r, s in reported if r == rule})
    problems = [f"listed {i} ({s}) not reported" for i, s in sorted(listed - reported)]
    if kind == "fail":
        want = _SEVERITY[sev] if (sev and not listed and not second) else None
        if not found or (want and want not in found):
            problems.append(f"rule {rule} not reported{' as ' + want if want else ''} (got {found or 'nothing'})")
    elif found:
        problems.append(f"rule {rule} reported ({', '.join(found)}) on a pass case")
    ok = not problems
    reason = "; ".join(problems)
    row = {
        "case": path.name,
        "rule": rule,
        "expected": kind,
        "listed": sorted(f"{i}:{s}" for i, s in listed),
        "reported": sorted({d.rule_id for d in diags}),
        "passed": ok,
        "reason": reason,
        "structure": None,
    }
    check = _STRUCTURE.get(rule)
    model = doc.getModel()
    if check is not None and model is not None and not doc.getNumErrors(libsbml.LIBSBML_SEV_FATAL):
        flagged = bool(check(model))
        row["structure"] = "agrees" if flagged == (kind == "fail") else f"{check.__name__} disagrees"
        if flagged != (kind == "fail"):
            row["passed"] = False
            row["reason"] = (row["reason"] + "; " if row["reason"] else "") + row["structure"]
    return row


def run(root: Path) -> dict:
    t0 = time.time()
    rows = [run_case(p) for p in cases(root)]
    return {"versions": versions(), "seconds": time.time() - t0, "cases": rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="benchmarks/testsuite/out")
    ap.add_argument("--suite-dir", help="use an unpacked syntactic directory instead of the cache")
    args = ap.parse_args(argv)
    root = Path(args.suite_dir) if args.suite_dir else fetch("syntactic")
    payload = run(root)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "syntactic.json").write_text(json.dumps(payload, indent=1))
    rows = payload["cases"]
    struct = [r for r in rows if r["structure"]]
    print(
        f"syntactic L3V2 core cases={len(rows)} agree={sum(r['passed'] for r in rows)} "
        f"structure_checked={len(struct)} structure_agree={sum(r['structure'] == 'agrees' for r in struct)} "
        f"({payload['seconds']:.0f} s)"
    )
    return 0 if all(r["passed"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
