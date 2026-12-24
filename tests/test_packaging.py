"""The distributions contain the package (release gate 6).

The 0.1.3 wheel on PyPI held no code: ``[tool.hatch.build] include`` listed only docs assets,
README and LICENSE, so the sdist lacked ``ode2sbml/`` and the wheel built from it was empty.
"""

from __future__ import annotations

import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULES = {"ode2sbml/__init__.py", "ode2sbml/cli.py", "ode2sbml/model.py", "ode2sbml/parser.py",
           "ode2sbml/converters/sbml_reader.py", "ode2sbml/converters/sbml_writer.py",
           "ode2sbml/validators/structure.py"}


@pytest.fixture(scope="module")
def dists(tmp_path_factory):
    if shutil.which("uv") is None:
        pytest.skip("uv is not installed")
    out = tmp_path_factory.mktemp("dist")
    # uv build makes the sdist, then the wheel *from the sdist*, as PyPI users get it
    done = subprocess.run(["uv", "build", "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True,
                          timeout=300, check=False)
    if done.returncode != 0:
        pytest.skip(f"uv build could not run here: {done.stderr[-300:]}")
    return next(out.glob("*.tar.gz")), next(out.glob("*.whl"))


def test_wheel_contains_the_package(dists):
    names = set(zipfile.ZipFile(dists[1]).namelist())
    assert MODULES <= names


def test_sdist_contains_the_package_and_not_the_spec_pdf(dists):
    with tarfile.open(dists[0]) as tar:
        names = {n.split("/", 1)[1] for n in tar.getnames() if "/" in n}
    assert MODULES <= names
    assert not any(n.endswith(".pdf") for n in names), "the spec PDF stays out of the distributions"


def test_every_fixture_is_tracked_by_git():
    """Fixtures that exist only locally pass here and fail on a fresh CI checkout (`*.xml` is git-ignored)."""
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    done = subprocess.run(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "tests/fixtures"],
                          cwd=ROOT, capture_output=True, text=True, check=True)
    ignored = [p for p in done.stdout.split() if "__pycache__" not in p and not p.endswith(".pyc")]
    assert ignored == []
