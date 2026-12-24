# CLI

The command-line interface is implemented with Click and provides two commands:

```bash
ode2sbml convert INPUT_FILE --output OUTPUT --format sbml
ode2sbml validate SBML_FILE
```

## Convert

```bash
ode2sbml convert path/to/model.py --output build/model.xml --format sbml
```

Options:

| Option | Required | Values | Description |
|---|---:|---|---|
| `INPUT_FILE` | yes | path | Python file containing a supported ODE convention. |
| `--output`, `-o` | yes | path | Output XML file for SBML or output directory for PEtab. |
| `--format`, `-f` | no | `sbml`, `petab` | Output format. Default: `sbml`. |
| `--petab-version` | no | `1`, `2` | PEtab format version, with `--format petab` only. Default: `1`. Version 2 needs `pip install "ode2sbml[petab2]"` (Python ≥ 3.12). |

## PEtab export

```bash
ode2sbml convert path/to/model.py --output build/petab_problem --format petab
```

This writes a PEtab v1 bundle containing:

```text
build/petab_problem/
├── <model_id>.xml
├── conditions.tsv
├── measurements.tsv   # an empty template, with a warning: add measurements before linting
├── observables.tsv
├── parameters.tsv     # only when free parameters exist
└── petab_problem.yaml
```

With `--petab-version 2` the bundle is PEtab v2 (`format_version: 2.0.0`): conditions in long
format, an `experiments.tsv` when there are experiments, and a `parameters.tsv` that is always
written. The default may change to v2 in a later release. From Python, `to_petab(...,
version="2")` also takes experiments, a mapping table and priors; see
[`write_petab`](api/petab_writer.md) and [decision DEC-021](reference/decisions.md).

!!! tip "PEtab output path"
    For `--format petab`, pass a directory path to `--output`, not an XML filename.

## Validate

```bash
ode2sbml validate build/model.xml
```

The validator prints a Rich table when warnings or errors are found. It exits with non-zero status if libSBML reports `Error` or `Fatal` diagnostics.

!!! warning "Validation is structural"
    SBML validation checks file consistency and SBML rules. It does not determine whether the model fits experimental data.

## Auto-detection order

The CLI inspects the input Python file in this order:

1. `model` dictionary with an `odes` key → Convention B.
2. `odes` dictionary whose keys are SymPy objects → Convention C.
3. callable named `model`, `ode`, `f`, or `rhs` → Convention A.

!!! flame "Failure mode"
    If Convention A is detected but `state_vars` is missing, conversion fails. Define `state_vars` explicitly because the AST parser cannot infer biological state names safely.
