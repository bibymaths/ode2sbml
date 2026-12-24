# CLAUDE.md

Read `.claude/STANDING_ORDER.md` and `STATUS.md` at the start of every session and continue from the first unchecked item.

## Project quick facts

- Package: `ode2sbml` (Python ≥ 3.10). Dev env: `uv sync --extra dev` (use `--python 3.12` locally; libroadrunner wheels are reliable there).
- Tests: `uv run pytest -q`. Lint: `uv run ruff check .`. Docs: `uv run mkdocs build --strict` (needs `--extra docs`).
- Spec of record: `docs/reference/spec/sbml-l3v2-core-rel2.pdf` (SBML L3V2 Core Release 2, 182 pp.).
- Coverage matrix: `docs/reference/spec-coverage.md`. Decision log: `docs/reference/decisions.md`.
- Work on branch `feat/l3v2-core-completion`; conventional commits (git-cliff builds the changelog).
