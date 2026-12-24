"""One version and one date everywhere (standing order §10: pyproject, CITATION.cff, .zenodo.json)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def test_citation_and_zenodo_carry_the_package_version_and_one_date():
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text())
    zen = json.loads((ROOT / ".zenodo.json").read_text())
    assert str(cff["version"]) == VERSION == zen["version"]
    assert str(cff["date-released"]) == zen["publication_date"]


def test_changelog_opens_with_this_version_on_the_release_date():
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text())
    first = re.search(r"^## \[([^\]]+)\] - (\S+)", (ROOT / "CHANGELOG.md").read_text(), re.M)
    assert first is not None and first.groups() == (VERSION, str(cff["date-released"]))


def test_release_notes_exist_for_this_version():
    notes = ROOT / "release-notes" / f"v{VERSION}.md"
    assert notes.exists()
    text = notes.read_text()
    for needed in ("Breaking changes", "D1", "D9", "Benchmark"):
        assert needed in text, f"release notes must cover {needed!r} (standing order §10, gate 7)"
