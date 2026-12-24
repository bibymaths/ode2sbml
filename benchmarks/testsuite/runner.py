"""
SBML Test Suite benchmark for ode2sbml (standing order §6).

Usage::

    python benchmarks/testsuite/runner.py [--cases 1-100] [--jobs N] [--out DIR]

Downloads the pinned test-suite release into a cache directory (never into the
repository), runs every *in-scope* semantic case through

1. the reference: libroadrunner on the original L3V2 file;
2. round trip A: ``from_sbml`` → IR → ``model_to_sbml_string`` → libsbml check →
   libroadrunner;

and compares each simulation with ``NNNNN-results.csv`` using the test suite's
own rule ``|sim − expected| ≤ atol + rtol·|expected|`` with the case's
tolerances. One JSON row per case goes to ``results.json``; ``report.py`` turns
that into ``docs/benchmark.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import re
import sys
import time
import urllib.request
import warnings
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import equivalence  # noqa: E402

SUITE_VERSION = "3.5.0"
ARCHIVES = {
    "semantic": (
        f"https://github.com/sbmlteam/sbml-test-suite/releases/download/{SUITE_VERSION}/"
        f"semantic_tests_v{SUITE_VERSION}.zip",
        "523bed258b384f761da211c233c5b4a7f28cd6cc2197ff709c6e253a6eacea77",
    ),
    # SHA-256 matches the digest GitHub publishes for the release asset.
    "syntactic": (
        f"https://github.com/sbmlteam/sbml-test-suite/releases/download/{SUITE_VERSION}/"
        f"syntactic_tests_v{SUITE_VERSION}.zip",
        "bd3f96cbcf775de53e772c66d02fb010bb4124828e59c5b115ccd0f485d9fce0",
    ),
}
CASE_TIMEOUT_S = 120
#: Integrator settings for every simulation (reference and round trip alike).
INTEGRATOR = {
    "relative_tolerance": 1e-10,
    "absolute_tolerance": 1e-14,
    "maximum_num_steps": 200_000,
    "variable_step_size": False,
    "stiff": True,
}


def cache_dir() -> Path:
    env = os.environ.get("ODE2SBML_TESTSUITE_CACHE")
    base = Path(env) if env else Path.home() / ".cache" / "ode2sbml" / "sbml-test-suite"
    return base / SUITE_VERSION


def fetch(kind: str = "semantic") -> Path:
    """Download (once) and unpack one archive; verify its pinned SHA-256."""
    url, sha = ARCHIVES[kind]
    root = cache_dir()
    target = root / kind
    marker = target / ".complete"
    if marker.exists():
        return target / kind
    root.mkdir(parents=True, exist_ok=True)
    archive = root / Path(url).name
    if not archive.exists():
        print(f"downloading {url}", file=sys.stderr)
        tmp = archive.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.rename(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != sha:
        archive.unlink()
        raise SystemExit(f"{archive.name}: SHA-256 {digest} does not match pinned {sha}")
    with zipfile.ZipFile(archive) as z:
        z.extractall(target)  # zipfile drops absolute paths and '..' components
    marker.touch()
    return target / kind  # both archives unpack into a directory named after their kind


# ---------------------------------------------------------------------------
# Case metadata
# ---------------------------------------------------------------------------


@dataclass
class Settings:
    start: float
    duration: float
    steps: int
    variables: list[str]
    absolute: float
    relative: float
    amount: list[str]
    concentration: list[str]


def _list(v: str) -> list[str]:
    return [x.strip() for x in v.split(",") if x.strip()]


def read_settings(path: Path) -> Settings:
    kv = {}
    for line in path.read_text().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip()
    return Settings(
        start=float(kv["start"]),
        duration=float(kv["duration"]),
        steps=int(float(kv["steps"])),
        variables=_list(kv.get("variables", "")),
        absolute=float(kv["absolute"]),
        relative=float(kv["relative"]),
        amount=_list(kv.get("amount", "")),
        concentration=_list(kv.get("concentration", "")),
    )


def read_tags(path: Path) -> dict[str, object]:
    """The header fields of ``NNNNN-model.m`` (first occurrence of each key wins)."""
    meta: dict[str, object] = {"componentTags": [], "testTags": [], "packagesPresent": []}
    seen: set[str] = set()
    for line in path.read_text(errors="replace").splitlines():
        m = re.match(r"^\s*(componentTags|testTags|packagesPresent|testType|levels|generatedBy"
                     r"|category|synopsis):\s*(.*?)\s*$", line)
        if not m or m.group(1) in seen:
            continue
        k, v = m.groups()
        seen.add(k)
        meta[k] = _list(v) if k in ("componentTags", "testTags", "packagesPresent") else v
    return meta


def scope(case_dir: Path, meta: dict) -> str | None:
    """None when the case is in scope, else the reason (generated from the tags)."""
    cid = case_dir.name
    if not (case_dir / f"{cid}-sbml-l3v2.xml").exists():
        return "no L3V2 file"
    if meta.get("packagesPresent"):
        return "uses package(s): " + ", ".join(meta["packagesPresent"])
    tags = [*meta["componentTags"], *meta["testTags"]]
    pkg = sorted({t.split(":")[0] for t in tags if ":" in t})
    if pkg:
        return "package tags: " + ", ".join(pkg)
    if meta.get("testType", "TimeCourse") != "TimeCourse":
        return f"test type {meta.get('testType')}"
    return None


# ---------------------------------------------------------------------------
# Simulation and comparison
# ---------------------------------------------------------------------------


def read_expected(path: Path) -> tuple[list[str], list[list[float]]]:
    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    header = [h.strip() for h in lines[0].split(",")]
    rows = [[float(x) for x in ln.split(",")] for ln in lines[1:]]
    return header, rows


# Fixed seed for libroadrunner's random choice between simultaneous events of equal priority
# (spec §4.12.7, p. 90; suite tag RandomEventExecution), so a run can be repeated exactly.
SEED = 20190329


def simulate(sbml: str, st: Settings, columns: list[str]) -> list[list[float]]:
    import roadrunner

    roadrunner.Logger.setLevel(roadrunner.Logger.LOG_ERROR)
    # Seed through Config *before* loading: libroadrunner 2.12's setSeed on a loaded model resets it
    # so that a delayed event firing at t0 runs twice (case 01757; DEC-023).
    roadrunner.Config.setValue(roadrunner.Config.RANDOM_SEED, SEED)
    rr = roadrunner.RoadRunner(sbml)
    integ = rr.getIntegrator()
    for k, v in INTEGRATOR.items():
        integ.setValue(k, v)
    sel = ["time"]
    for c in columns[1:]:
        sel.append(f"[{c}]" if c in st.concentration else c)
    rr.timeCourseSelections = sel
    res = rr.simulate(st.start, st.start + st.duration, st.steps + 1)
    return [list(map(float, row)) for row in res]


def compare(sim, expected, st: Settings) -> tuple[bool, float, float, str]:
    """Test-suite rule at every point. Returns (ok, max_abs_err, max_rel_err, first_failure)."""
    if len(sim) != len(expected):
        return False, math.inf, math.inf, f"{len(sim)} rows, expected {len(expected)}"
    max_abs = max_rel = 0.0
    first = ""
    ok = True
    for i, (srow, erow) in enumerate(zip(sim, expected, strict=True)):
        for j, (s, e) in enumerate(zip(srow, erow, strict=True)):
            if math.isnan(e) and math.isnan(s):
                continue
            if math.isinf(e) and s == e:
                continue
            err = abs(s - e)
            if math.isnan(err):
                err = math.inf
            max_abs = max(max_abs, err)
            if e != 0:
                max_rel = max(max_rel, err / abs(e))
            if not err <= st.absolute + st.relative * abs(e):
                if ok:
                    first = f"row {i} col {j}: got {s!r}, expected {e!r}"
                ok = False
    return ok, max_abs, max_rel, first


@dataclass
class Row:
    id: str
    tags: list[str] = field(default_factory=list)
    in_scope: bool = True
    exclusion: str | None = None
    stage: str = "start"
    reference: str = "not run"
    sbml_errors: list[str] = field(default_factory=list)
    original_errors: list[str] = field(default_factory=list)
    roundtrip_a: str = "not run"
    roundtrip_b: str = "not run"  # IR -> Convention B source -> from_dict -> SBML
    roundtrip_c: str = "not run"  # IR -> Convention C source -> from_sympy -> SBML
    equivalence: str = "not run"  # written document vs original (equivalence.py)
    max_abs_err: float | None = None
    max_rel_err: float | None = None
    passed: bool = False
    reason: str = ""
    seconds: float = 0.0


def _errors(xml: str) -> list[str]:
    import libsbml

    doc = libsbml.readSBMLFromString(xml)
    doc.checkConsistency()
    return [
        f"{doc.getError(i).getErrorId()}"
        for i in range(doc.getNumErrors())
        if doc.getError(i).getSeverity() >= libsbml.LIBSBML_SEV_ERROR
    ]


def run_case(case_dir: Path) -> Row:
    t0 = time.time()
    cid = case_dir.name
    meta = read_tags(case_dir / f"{cid}-model.m")
    row = Row(id=cid, tags=sorted({*meta["componentTags"], *meta["testTags"]}))
    reason = scope(case_dir, meta)
    if reason:
        row.in_scope, row.exclusion, row.stage = False, reason, "excluded"
        return row
    st = read_settings(case_dir / f"{cid}-settings.txt")
    columns, expected = read_expected(case_dir / f"{cid}-results.csv")
    original = (case_dir / f"{cid}-sbml-l3v2.xml").read_text()

    row.stage = "reference"
    try:
        ok, *_rest, why = compare(simulate(original, st, columns), expected, st)
        row.reference = "pass" if ok else f"fail: {why}"
    except Exception as exc:  # the reference simulator's limits are not ours
        row.reference = f"fail: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"

    from ode2sbml import from_sbml
    from ode2sbml.converters.sbml_writer import model_to_sbml_string

    row.stage = "read"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ir = from_sbml(original)
            row.stage = "write"
            xml = model_to_sbml_string(ir)
    except Exception as exc:
        row.reason = f"{row.stage}: {type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
        row.seconds = time.time() - t0
        return row
    row.stage = "equivalence"
    try:
        diffs = equivalence.equivalent(original, xml)
        row.equivalence = "equivalent" if not diffs else f"differs: {diffs[0][:300]}"
    except Exception as exc:
        row.equivalence = f"error: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
    row.stage = "validate"
    row.sbml_errors = _errors(xml)
    row.original_errors = _errors(original)
    new = sorted(set(row.sbml_errors) - set(row.original_errors))
    if new:
        row.reason = "new libsbml errors: " + ", ".join(new)
    row.stage = "simulate"
    try:
        ok, mabs, mrel, why = compare(simulate(xml, st, columns), expected, st)
        row.max_abs_err, row.max_rel_err = mabs, mrel
        row.roundtrip_a = "pass" if ok else f"fail: {why}"
    except Exception as exc:
        row.roundtrip_a = f"fail: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
    for conv in ("B", "C"):
        setattr(row, f"roundtrip_{conv.lower()}", _round_trip_python(ir, conv, xml, st, columns, expected))
    row.stage = "done"
    row.passed = row.roundtrip_a == "pass" and not new
    if not row.passed and not row.reason:
        row.reason = row.roundtrip_a
    row.seconds = time.time() - t0
    return row


def _round_trip_python(ir, conv, xml_a, st, columns, expected) -> str:
    """SBML -> IR -> Python (Convention B/C) -> parser -> IR -> SBML -> simulate."""
    from ode2sbml import to_python
    from ode2sbml.converters.sbml_writer import model_to_sbml_string

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ns: dict = {}
            exec(compile(to_python(ir, convention=conv), f"<{conv}>", "exec"), ns)  # noqa: S102
            xml = model_to_sbml_string(ns["model"])
    except Exception as exc:
        return f"fail: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
    if xml == xml_a:
        return "pass (identical SBML)"
    if set(_errors(xml)) - set(_errors(xml_a)):
        return "fail: new libsbml errors"
    try:
        ok, *_r, why = compare(simulate(xml, st, columns), expected, st)
    except Exception as exc:
        return f"fail: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
    return "pass" if ok else f"fail: {why}"


def _worker(case_dir: str, q) -> None:
    try:
        q.put(asdict(run_case(Path(case_dir))))
    except BaseException as exc:  # never lose a row
        q.put({"id": Path(case_dir).name, "stage": "crash", "reason": repr(exc)})


def run_all(dirs: list[Path], jobs: int) -> list[dict]:
    """One forked process per case, so a hung or crashing simulation costs one row."""
    ctx = mp.get_context("fork")
    pending = list(dirs)
    running: dict[str, tuple] = {}
    out: list[dict] = []
    while pending or running:
        while pending and len(running) < jobs:
            d = pending.pop(0)
            q = ctx.Queue()
            p = ctx.Process(target=_worker, args=(str(d), q), daemon=True)
            p.start()
            running[d.name] = (p, q, time.time())
        for cid, (p, q, t0) in list(running.items()):
            got = None
            try:
                got = q.get_nowait()
            except Exception:
                pass
            if got is not None:
                out.append(got)
                p.join()
                del running[cid]
            elif not p.is_alive() and q.empty():
                out.append({"id": cid, "stage": "crash", "reason": f"exit code {p.exitcode}"})
                del running[cid]
            elif time.time() - t0 > CASE_TIMEOUT_S:
                p.kill()
                p.join()
                out.append({"id": cid, "stage": "timeout", "reason": f"> {CASE_TIMEOUT_S} s"})
                del running[cid]
        time.sleep(0.01)
        if len(out) and len(out) % 100 == 0:
            print(f"  {len(out)}/{len(dirs)}", file=sys.stderr, end="\r")
    defaults = asdict(Row(id=""))
    return sorted(({**defaults, **r} for r in out), key=lambda r: r["id"])


def versions() -> dict[str, str]:
    import libsbml
    import roadrunner
    import sbmlmath

    import ode2sbml

    def ver(mod):
        try:
            from importlib.metadata import version

            return version(mod)
        except Exception:
            return "?"

    return {
        "sbml_test_suite": SUITE_VERSION,
        "ode2sbml": ode2sbml.__version__,
        "libroadrunner": roadrunner.__version__,
        "python-libsbml": libsbml.getLibSBMLDottedVersion(),
        "sbmlmath": getattr(sbmlmath, "__version__", ver("sbmlmath")),
        "sympy": ver("sympy"),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def _case_range(spec: str | None, all_dirs: list[Path]) -> list[Path]:
    if not spec:
        return all_dirs
    keep = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        keep.update(range(int(a), int(b or a) + 1))
    return [d for d in all_dirs if int(d.name) in keep]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cases", help="e.g. 1-100,1500")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default="benchmarks/testsuite/out")
    ap.add_argument("--suite-dir", help="use an unpacked semantic directory instead of the cache")
    args = ap.parse_args(argv)

    root = Path(args.suite_dir) if args.suite_dir else fetch("semantic")
    dirs = _case_range(args.cases, sorted(p for p in root.iterdir() if p.name.isdigit()))
    t0 = time.time()
    rows = run_all(dirs, args.jobs)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    payload = {"versions": versions(), "integrator": INTEGRATOR, "seed": SEED,
               "seconds": time.time() - t0, "cases": rows}
    (out / "results.json").write_text(json.dumps(payload, indent=1))
    with open(out / "results.csv", "w") as f:
        cols = ["id", "in_scope", "exclusion", "stage", "reference", "roundtrip_a", "roundtrip_b",
                "roundtrip_c", "passed",
                "max_abs_err", "max_rel_err", "reason"]
        f.write(",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(json.dumps(r.get(c)) for c in cols) + "\n")
    ins = [r for r in rows if r["in_scope"]]
    ref = [r for r in ins if r["reference"] == "pass"]
    print(
        f"\ncases={len(rows)} in_scope={len(ins)} reference_pass={len(ref)} "
        f"roundtrip_A_pass={sum(r['passed'] for r in ref)} "
        f"B_pass={sum(r['roundtrip_b'].startswith('pass') for r in ref)} "
        f"C_pass={sum(r['roundtrip_c'].startswith('pass') for r in ref)} "
        f"zero_new_errors={sum(not r['reason'].startswith('new libsbml') for r in ins)} "
        f"({time.time() - t0:.0f} s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
