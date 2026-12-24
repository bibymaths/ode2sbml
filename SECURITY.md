# Security policy

## Reporting a vulnerability
Please **do not** open a public issue. Use GitHub's private vulnerability reporting: the repository's **Security** tab,
then **Report a vulnerability**. Include what you found, how to reproduce it, and the affected version or commit.

ode2sbml reads untrusted input in two places: SBML documents (`from_sbml`, `ode2sbml validate`) and Python model files
(`ode2sbml convert` imports the file you give it, so only convert files you trust). A crash, hang or resource
exhaustion from an SBML document is worth reporting.

## What to expect
One person maintains this project in spare time. Reports are handled on a best-effort basis, without promised response
times. You are credited in the advisory unless you prefer otherwise.

## Supported versions
Only the latest release and the `main` branch receive fixes.

## Scope
The code in this repository. Problems in libsbml, SymPy, libpetab-python or libroadrunner belong to those projects;
known ones are listed in [docs/reference/upstream-issues.md](docs/reference/upstream-issues.md).
