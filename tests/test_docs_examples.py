"""Every Python block in the README and the tutorials runs (standing order §9 and gate 6)."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# upstream-issues.md holds reproductions of dependency bugs (one of them hangs SymPy, DEC-018): not examples.
NOT_EXAMPLES = {"docs/reference/upstream-issues.md"}
PAGES = ["README.md", *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").rglob("*.md")
                               if "spec" not in p.parts and str(p.relative_to(ROOT)) not in NOT_EXAMPLES)]
# Pages whose examples declare every unit, so libsbml has nothing to warn about. The older pages
# keep unitless 0.1-style examples on purpose; they only must not use deprecated APIs.
NO_WARNINGS = {"README.md", *(f"docs/tutorials/{n}.md" for n in
               ("reactions", "events", "function-definitions", "units", "annotations", "from-sbml"))}
BLOCK = re.compile(r"```(python|bash)([^\n]*)\n(.*?)```", re.S)
TITLE = re.compile(r'title="([\w.]+\.py)"')


def _blocks(page: str, lang: str) -> list[str]:
    """Code blocks of *lang*, without those that show a file's content (``title="x.py"``)."""
    return [code for kind, info, code in BLOCK.findall((ROOT / page).read_text())
            if kind == lang and not TITLE.search(info)]


def _files(page: str) -> dict[str, str]:
    """The files a page asks the reader to create: blocks with ``title="name.py"``."""
    return {TITLE.search(info).group(1): code for kind, info, code in BLOCK.findall((ROOT / page).read_text())
            if TITLE.search(info)}


@pytest.mark.parametrize("page", [p for p in PAGES if _blocks(p, "python")])
def test_python_blocks_run(page, tmp_path, monkeypatch):
    """The blocks of a page run in order in one namespace (no warnings on NO_WARNINGS pages)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    files = {name: code for other in PAGES for name, code in _files(other).items()}  # pages refer to each other's
    files.update(_files(page))
    for name, code in files.items():
        (tmp_path / name).write_text(code)
    ns: dict = {"__name__": "__docs__"}
    for i, code in enumerate(_blocks(page, "python")):
        if "import roadrunner" in code and importlib.util.find_spec("roadrunner") is None:
            continue
        if ("petab.v2" in code or 'version="2"' in code) and not _petab_v2_usable():
            continue  # PEtab v2 needs the [petab2] extra (petab >= 0.10, DEC-021)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Warning if page in NO_WARNINGS else DeprecationWarning)
            # SymPy 1.12 (the floor) warns from inside mpmath >= 1.4 when it is imported; not our API
            warnings.filterwarnings("ignore", category=DeprecationWarning, module=r"mpmath(\.|$)")
            src = tmp_path / f"_block{i}.py"  # a real file, so inspect.getsource works (Convention A)
            src.write_text(code)
            exec(compile(code, str(src), "exec"), ns)  # noqa: S102 - the repository's own docs


def _exe() -> str | None:
    exe = shutil.which("ode2sbml") or str(Path(sys.executable).parent / "ode2sbml")
    return exe if Path(exe).exists() else None


def _cli_blocks(page: str) -> list[str]:
    """Shell blocks made only of `ode2sbml ...` commands (and comments)."""
    out = []
    for code in _blocks(page, "bash"):
        lines = [ln for ln in code.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        if lines and all(ln.startswith("ode2sbml ") for ln in lines):
            out.append(code)
    return out


# Tutorials only: cli.md shows syntax with placeholders (INPUT_FILE, path/to/model.py).
def _petab_v2_usable() -> bool:
    """Whether ode2sbml can write PEtab v2 here, by its own requirement (not merely `petab.v2` existing)."""
    from ode2sbml.converters import _petab_v2

    try:
        _petab_v2._import_v2()
    except ImportError:
        return False
    return True


@pytest.mark.parametrize("page", [p for p in PAGES if p.startswith("docs/tutorials/") and _cli_blocks(p)])
def test_cli_blocks_run(page, tmp_path, monkeypatch):
    """A page's `ode2sbml` commands work on the files and outputs the page creates."""
    if _exe() is None:
        pytest.skip("the ode2sbml console script is not installed")
    test_python_blocks_run(page, tmp_path, monkeypatch)
    for code in _cli_blocks(page):
        script = code.replace("ode2sbml ", f"{_exe()} ")
        done = subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=tmp_path, capture_output=True,
                              text=True, timeout=120, check=False)
        assert done.returncode == 0, done.stdout + done.stderr


def test_readme_cli_quick_start(tmp_path):
    """The README's shell quick start works with the installed `ode2sbml` command."""
    exe = _exe()
    if exe is None:
        pytest.skip("the ode2sbml console script is not installed")
    (script,) = _blocks("README.md", "bash")[1:2]
    script = script.replace("ode2sbml ", f"{exe} ")
    done = subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=tmp_path, capture_output=True,
                          text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "decay.xml").exists() and (tmp_path / "decay_petab").is_dir()
