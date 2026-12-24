## What and why
<!-- one paragraph; link the issue: Fixes #123 -->

## Spec reference
<!-- the SBML L3V2 Core Release 2 section(s) and page(s) this touches, or "none" -->

## How it was checked
<!-- commands you ran and what they showed -->

## Checklist
- [ ] Tests pass locally (`uv run pytest -q`), and a behaviour change or fix has a test that failed before it
- [ ] `uvx ruff check .` and `uv run --only-group docs zensical build --strict` pass
- [ ] New ✅ rows in the coverage matrix name tests that cite their spec section
- [ ] No test or tolerance weakened; no SBML Test Suite expected result edited
- [ ] Interpretation calls logged in `docs/reference/decisions.md`
- [ ] Public signatures unchanged (keyword arguments may be added); old IR JSON still loads
- [ ] Docs updated; conventional commit messages
