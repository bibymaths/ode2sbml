# Developer notes

## Extension points

Add a new input format by writing a parser that returns `ODEModel`.

```mermaid
flowchart LR
    New[New input format] --> Parser[New parser]
    Parser --> IR[ODEModel]
    IR --> SBML[SBML writer]
    IR --> PEtab[PEtab writer]
```

Do not make exporters depend on input-specific structures.

## Testing strategy

Recommended test layers:

1. Unit-test `ODEModel` validation.
2. Unit-test parser conversion for each convention.
3. Snapshot-test SBML strings for small models.
4. Validate generated SBML with libSBML.
5. Smoke-test PEtab bundle generation.

## CI example

```yaml
name: tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e ".[test,docs]"
      - run: pytest
      - run: mkdocs build --strict
```

!!! tip "Strict docs build"
    Use `mkdocs build --strict` in CI so broken links, invalid mkdocstrings references, and malformed Mermaid blocks are caught early.

## Release checklist

- All tests pass.
- Example models convert to SBML.
- Generated SBML validates.
- PEtab example writes expected files.
- `mkdocs build --strict` passes.
- Version and changelog are updated.

## Simulation smoke test (AMICI, pyPESTO)

`tests/test_simulation_smoke.py` imports and simulates the PEtab v1 and v2 bundles with AMICI
and pyPESTO. AMICI simulates the v1 bundle, which must match an independent SciPy solution; the
v2 bundle must give the same log-likelihood; pyPESTO's objective must equal its negative. AMICI and
pyPESTO are not on conda-forge and AMICI compiles C++, so they live in a separate pixi environment
(`pixi.toml`, `pixi.lock`): conda-forge supplies Python 3.15, the compilers, SWIG, CMake, BLAS and
HDF5, and AMICI, pyPESTO and ode2sbml (editable, `[dev,petab2]`) come from PyPI.

```bash
pixi run smoke
```

The manifest points `CC`, `CXX`, `AR` and `RANLIB` at conda-forge's toolchain so AMICI's model
builds never use the host's binutils. Outside the pixi environment the test is skipped.
Development itself uses uv.
