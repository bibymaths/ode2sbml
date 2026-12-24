"""
CLI for ode2sbml: convert Python ODE models to SBML or PEtab bundles.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

console = Console()


def _load_module_from_file(filepath: str):
    """Dynamically load a Python source file as a module."""
    spec = importlib.util.spec_from_file_location("_ode_model", filepath)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from '{filepath}'")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _autodetect_and_convert(filepath: str, output: str, fmt: str, petab_version: str = "1") -> None:
    """
    Auto-detect the ODE model convention in *filepath* and convert.

    Convention detection order:
      0. Module-level ``model`` that is an ``ODEModel`` (e.g. ``to_python`` output)
      1. Module-level dict named ``model`` with Convention B keys → Convention B
      2. Module-level SymPy dict named ``odes`` → Convention C
      3. Module-level function named ``model`` or ``ode`` → Convention A
    """
    from ode2sbml import ODEModel, from_dict, from_function, from_sympy, to_petab, to_sbml
    from ode2sbml.parser import _B_KEYS

    mod = _load_module_from_file(filepath)
    stem = Path(filepath).stem

    ir = None

    # A ready ODEModel (e.g. the output of ode2sbml.to_python)
    if isinstance(getattr(mod, "model", None), ODEModel):
        console.print("[cyan]Detected an ODEModel object[/cyan]")
        ir = mod.model

    # Convention B: dict model with any Convention B key
    if ir is None and hasattr(mod, "model") and isinstance(mod.model, dict):
        model_dict = mod.model
        if set(model_dict) & _B_KEYS - {"id", "name", "notes"}:
            console.print("[cyan]Detected Convention B (dict-of-formulas)[/cyan]")
            ir = from_dict(model_dict)

    # Convention C: SymPy odes dict
    if ir is None and hasattr(mod, "odes") and isinstance(mod.odes, dict):
        import sympy as sp

        odes = mod.odes
        if odes and isinstance(list(odes.keys())[0], sp.Basic):
            console.print("[cyan]Detected Convention C (SymPy)[/cyan]")
            params = getattr(mod, "params", {})
            inits = getattr(mod, "inits", {})
            ir = from_sympy(
                odes=odes,
                params=params,
                inits=inits,
                parameter_units=getattr(mod, "parameter_units", {}),
                species_units=getattr(mod, "species_units", {}),
                model_id=getattr(mod, "model_id", stem),
                model_name=getattr(mod, "model_name", stem),
                notes=getattr(mod, "notes", ""),
            )

    # Convention A: function
    if ir is None:
        for fname in ("model", "ode", "f", "rhs"):
            if hasattr(mod, fname) and callable(getattr(mod, fname)):
                console.print(
                    f"[cyan]Detected Convention A (function '{fname}')[/cyan]"
                )
                func = getattr(mod, fname)
                state_vars = getattr(mod, "state_vars", [])
                param_names = getattr(mod, "param_names", [])
                initial_conditions = getattr(mod, "initial_conditions", {})
                parameter_values = getattr(mod, "parameter_values", {})
                if not state_vars:
                    raise click.ClickException(
                        "Convention A requires module-level 'state_vars' list."
                    )
                ir = from_function(
                    func=func,
                    state_vars=state_vars,
                    param_names=param_names,
                    initial_conditions=initial_conditions,
                    parameter_values=parameter_values,
                )
                break

    if ir is None:
        raise click.ClickException(
            f"Could not auto-detect ODE convention in '{filepath}'. "
            "Ensure the file has a 'model' dict, 'odes' sympy dict, or 'model' function."
        )

    if fmt == "sbml":
        to_sbml(ir, output)
        console.print(f"[green]✓ SBML written to {output}[/green]")
    elif fmt == "petab":
        yaml_path = to_petab(ir, output, version=petab_version)
        console.print(f"[green]✓ PEtab bundle written to {output}[/green]")
        console.print(f"  Manifest: {yaml_path}")


@click.group()
def cli() -> None:
    """ode2sbml — Convert Python ODE models to SBML / PEtab."""


@cli.command("convert")
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--output", "-o", required=True, help="Output file or directory path.")
@click.option(
    "--format",
    "-f",
    "fmt",
    default="sbml",
    type=click.Choice(["sbml", "petab"], case_sensitive=False),
    show_default=True,
    help="Output format.",
)
@click.option(
    "--petab-version",
    type=click.Choice(["1", "2"]),
    default=None,
    help="PEtab format version for --format petab (default 1; 2 needs ode2sbml[petab2]).",
)
def convert_cmd(input_file: str, output: str, fmt: str, petab_version: str | None) -> None:
    """Convert INPUT_FILE (Python ODE model) to SBML or PEtab."""
    if petab_version is not None and fmt.lower() != "petab":
        raise click.UsageError("--petab-version applies to --format petab only.")
    try:
        _autodetect_and_convert(input_file, output, fmt.lower(), petab_version or "1")
    except click.ClickException:
        raise
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command("validate")
@click.argument("sbml_file", type=click.Path(exists=True))
@click.option("--strict", is_flag=True, help="Fail on warnings too, not only on errors.")
def validate_cmd(sbml_file: str, strict: bool) -> None:
    """Validate an SBML XML file with every libsbml check category.

    Each finding is listed with its validation rule id (spec Appendix A; 10601 is
    the Appendix B overdetermination check, 20906 an algebraic loop).
    """
    import libsbml

    from ode2sbml.validators.sbml_validator import diagnose_sbml_doc

    try:
        doc = libsbml.SBMLReader().readSBMLFromFile(sbml_file)
        diags = diagnose_sbml_doc(doc)
    except Exception as exc:
        raise click.ClickException(f"Error reading file: {exc}") from exc

    if not diags:
        console.print(f"[green]✓ {sbml_file} is valid SBML (0 issues).[/green]")
        return

    table = Table(title=f"Validation results: {sbml_file}")
    table.add_column("Severity", style="bold")
    table.add_column("Rule", justify="right")
    table.add_column("Line", justify="right")
    table.add_column("Message")
    style = {"Fatal": "red", "Error": "red", "Warning": "yellow"}
    for d in diags:
        colour = style.get(d.severity, "cyan")
        table.add_row(f"[{colour}]{d.severity.upper()}[/{colour}]", str(d.rule_id), str(d.line), d.message)
    console.print(table)

    failing = {"Error", "Fatal"} | ({"Warning"} if strict else set())
    bad = [d for d in diags if d.severity in failing]
    if bad:
        kinds = "errors or warnings (--strict)" if strict else "errors"
        rules = ", ".join(sorted({str(d.rule_id) for d in bad}))
        raise click.ClickException(f"SBML validation reported {kinds}: rule(s) {rules}.")


if __name__ == "__main__":
    cli()
