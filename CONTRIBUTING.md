# Contributing to ode2sbml

Thanks for helping. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first.

## What is welcome
- Bug reports with a minimal model that shows the problem (see the issue template).
- Documentation, tests and bug fixes: open a pull request.
- Support for more of the SBML specification, or a new input convention: open an issue first.
  ode2sbml follows SBML Level 3 Version 2 Core, Release 2
  ([doi:10.1515/jib-2019-0021](https://doi.org/10.1515/jib-2019-0021)). Say which section of the spec the change is about.

## The rules this project keeps
- **Spec claims need a test.** A row of the [coverage matrix](docs/reference/spec-coverage.md) may say ✅ only when a
  passing test cites that spec section ("§4.11.3 (p. 71)") in its docstring. `tests/test_coverage_matrix.py` checks this,
  and `tests/test_readme.py` keeps the README table in line with the matrix.
- **Test first.** A bug fix starts with a test that fails without it.
- **Never weaken a test or a tolerance, and never edit the SBML Test Suite's expected results.**
- **Interpretation calls go in the decision log** (`docs/reference/decisions.md`): when the spec leaves a choice open,
  write down what was chosen and why.
- **Backward compatibility.** Public functions keep their signatures (new keyword arguments only), and IR JSON written
  by older versions keeps loading.

## Workflow
1. Fork, then branch from `main`: `git switch -c short-description`.
2. Set up: `uv sync --extra dev --extra benchmark --extra petab2` and `uvx pre-commit install`.
3. Make focused commits with [conventional commit](https://www.conventionalcommits.org) messages (`fix(reader): ...`,
   `feat(parser): ...`, `docs: ...`); git-cliff builds the changelog from them.
4. Check:
   - `uv run pytest -q` (unit tests, the docs examples and the matrix checks);
   - `uvx ruff check .`;
   - `uv run --only-group docs zensical build --strict` (the documentation site);
   - for changes to the writer, reader or math: the SBML Test Suite benchmark,
     `uv run pytest benchmarks/testsuite -m testsuite --no-cov` (downloads the pinned suite once).
5. Open a pull request with the template. The checks must pass.

One person maintains this project, so a review can take a while.

## Security
Not here: see [SECURITY.md](SECURITY.md).
