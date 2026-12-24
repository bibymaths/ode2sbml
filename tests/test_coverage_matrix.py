"""The coverage matrix (docs/reference/spec-coverage.md) is the v0.2.0 contract.

Standing order §3: a row may say ✅ only when a passing test that cites the spec section
exists. These tests check that mechanically: every ✅ row names tests (``file.py::name`` or
``file.py::name[param]``) that exist and whose source cites the row's section; every ⛔ row
gives a reason; and no row is left open (🟡/❌), which is release gate 1.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "reference" / "spec-coverage.md"
REF = re.compile(r"((?:[\w.-]+/)*test_\w+\.py)::(\w+)(?:\[([^\]]+)\])?")


def _rows():
    """(table heading, {column: cell}) for every data row of every table."""
    heading, header = "", None
    for line in MATRIX.read_text().splitlines():
        if line.startswith("## "):
            heading, header = line[3:], None
            continue
        if not line.startswith("|"):
            header = None if not line.strip() else header
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = cells
        elif not set("".join(cells)) <= set("-: "):
            yield heading, dict(zip(header, cells, strict=False))


ROWS = list(_rows())


def _status(row: dict[str, str]) -> str:
    return row.get("Status", "")


def _function_source(path: Path, name: str) -> str | None:
    text = path.read_text()
    m = re.search(rf"^def {re.escape(name)}\(", text, flags=re.M)
    if not m:
        return None
    body = text.find("\n", m.end()) + 1  # the first line after the signature's first line
    end = re.search(r"^(?:def |class |@|[^\s)])", text[body:], flags=re.M)
    return text[m.start(): body + (end.start() if end else len(text))]


def _sections(row: dict[str, str]) -> list[str]:
    """Sections a row is about: every number in its first cell before the page in parentheses
    ("§7.5–7.6" gives §7.5 and §7.6; "§7.1–7.4, 7.7" gives §7.1, §7.4, §7.7), and appendices."""
    first = next(iter(row.values()))
    head = first.split("(")[0]
    out = [f"§{n}" for n in re.findall(r"(?<![\d.])(\d+(?:\.\d+)*)", head)] if "§" in head else []
    out += [a.replace("App. ", "Appendix ") for a in re.findall(r"App\. [ABC]", first)]
    return out


def _cites(source: str, section: str) -> bool:
    return re.search(re.escape(section) + r"(?!\d)", source) is not None


def test_matrix_parses():
    assert len(ROWS) > 150
    assert all(_status(r) for _, r in ROWS), "every row has a Status"


@pytest.mark.parametrize("heading, row", ROWS, ids=[f"{h[:12]}|{next(iter(r.values()))[:40]}" for h, r in ROWS])
def test_no_open_rows(heading, row):
    """Release gate 1: every row is done (✅) or out of scope (⛔, with a reason)."""
    status = _status(row)
    assert status.startswith(("✅", "⛔")), f"{heading}: open row {row}"
    if status.startswith("⛔"):
        assert len(status) > 3, f"{heading}: ⛔ needs a reason"


@pytest.mark.parametrize(
    "heading, row",
    [(h, r) for h, r in ROWS if _status(r).startswith("✅")],
    ids=[f"{h[:12]}|{next(iter(r.values()))[:40]}" for h, r in ROWS if _status(r).startswith("✅")],
)
def test_done_rows_cite_existing_spec_tests(heading, row):
    """A ✅ row names tests that exist and cite the row's spec section."""
    refs = REF.findall(row.get("Test(s)", ""))
    assert refs, f"{heading}: ✅ row without a test reference: {row}"
    sections = _sections(row)
    for file, name, param in refs:
        path = ROOT / file if "/" in file else ROOT / "tests" / file
        assert path.exists(), f"{file} does not exist"
        source = _function_source(path, name)
        assert source is not None, f"{file}::{name} does not exist"
        if param:
            assert param in path.read_text(), f"{file}::{name}[{param}]: no such parameter"
            source += param + (_function_source(path, param.split(".")[0]) or "")
        if sections:
            assert any(_cites(source, s) for s in sections), (
                f"{file}::{name} does not cite {sections}")
