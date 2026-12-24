# CLAUDE.md

Read `.claude/STANDING_ORDER.md` and `STATUS.md` at the start of every session and continue from the first unchecked item.

## Project quick facts

- Package: `ode2sbml` (Python ≥ 3.12; CI 3.12–3.15, DEC-022). Dev env: `uv sync --python 3.15 --extra dev --extra benchmark --extra petab2` (`.python-version` is 3.15). AMICI/pyPESTO smoke test: `pixi run smoke`.
- Tests: `uv run pytest -q`. Lint: `uv run ruff check .`. Docs: `uv run --only-group docs zensical build --strict` (config `zensical.toml`, DEC-025).
- Spec of record: `docs/reference/spec/sbml-l3v2-core-rel2.pdf` (SBML L3V2 Core Release 2, 182 pp.).
- Coverage matrix: `docs/reference/spec-coverage.md`. Decision log: `docs/reference/decisions.md`.
- Work on branch `feat/l3v2-core-completion`; conventional commits (git-cliff builds the changelog).
