#!/usr/bin/env python3
"""Run the README quick start against an installed ode2sbml (release gate 6).

Runs every ```python block of the README, then the shell quick start with the `ode2sbml` command
installed next to this interpreter, in the current directory. Use it from a clean venv with the
wheel installed, in a folder outside the clone:

    python scripts/smoke_quickstart.py [path/to/README.md]
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


def main() -> int:
    readme = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "README.md"
    blocks = re.findall(r"```(python|bash)\n(.*?)```", readme.read_text(encoding="utf-8"), re.S)
    import ode2sbml

    print("ode2sbml", ode2sbml.__version__, "from", Path(ode2sbml.__file__).parent)
    for kind, code in blocks:
        if kind == "python":
            exec(compile(code, "README quick start", "exec"), {"__name__": "__quickstart__"})  # noqa: S102
    exe = Path(sys.executable).parent / "ode2sbml"
    shell = [code for kind, code in blocks if kind == "bash" and "ode2sbml convert" in code]
    for code in shell:
        subprocess.run(["bash", "-euo", "pipefail", "-c", code.replace("ode2sbml ", f"{exe} ")], check=True)
    for out in ("conversion.xml", "decay.xml", "decay_petab"):
        if not Path(out).exists():
            print("missing output:", out)
            return 1
    print("quick start ok:", ", ".join(sorted(p.name for p in Path().iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
