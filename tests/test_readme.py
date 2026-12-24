"""The README feature table agrees with the coverage matrix (standing order §9)."""

from __future__ import annotations

import re

import pytest

from .test_coverage_matrix import ROOT, ROWS, _sections, _status

README = ROOT / "README.md"


def _readme_rows() -> list[dict[str, str]]:
    text = README.read_text()
    table = text.split("## SBML L3V2 Core coverage", 1)[1].split("\n## ", 1)[0]
    lines = [ln for ln in table.splitlines() if ln.startswith("|")]
    header = [c.strip() for c in lines[0].strip("|").split("|")]
    return [dict(zip(header, [c.strip() for c in ln.strip().strip("|").split("|")], strict=True))
            for ln in lines[2:]]


README_ROWS = _readme_rows()


def _readme_sections(row: dict[str, str]) -> list[str]:
    spec = row["Spec"]
    return re.findall(r"§\d+(?:\.\d+)*", spec) + [a.replace("App. ", "Appendix ")
                                                  for a in re.findall(r"App\. [ABC]", spec)]


def _covers(readme_section: str, matrix_section: str) -> bool:
    return matrix_section == readme_section or matrix_section.startswith(readme_section + ".")


def _matched(row: dict[str, str]) -> list[dict[str, str]]:
    mine = _readme_sections(row)
    return [r for _, r in ROWS if any(_covers(a, b) for a in mine for b in _sections(r))]


@pytest.mark.parametrize("row", README_ROWS, ids=[r["Feature"][:40] for r in README_ROWS])
def test_readme_status_follows_the_matrix(row):
    matched = _matched(row)
    assert matched, f"no matrix row for {row['Spec']}"
    done = {_status(r).startswith("✅") for r in matched}
    status = row["Status"]
    if done == {True}:
        assert status == "✅"
    elif done == {False}:
        assert status.startswith("⛔ ") and len(status) > 4
    else:
        assert status.startswith("✅ / ⛔ "), "some rows are out of scope: say which"


def test_every_spec_row_of_the_matrix_is_in_the_readme():
    spec_rows = [r for _, r in ROWS if _sections(r)]
    missing = [next(iter(r.values())) for r in spec_rows
               if not any(r in _matched(x) for x in README_ROWS)]
    assert missing == []
