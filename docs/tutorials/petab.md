# PEtab export

PEtab export writes an SBML model plus PEtab-compatible tabular files and a YAML manifest.

## CLI workflow

With `decay_dict.py` from the [Convention B tutorial](convention-b.md):

```bash
ode2sbml convert decay_dict.py --output build/decay_petab --format petab
```

Expected output:

```text
build/decay_petab/
├── decay.xml
├── conditions.tsv
├── measurements.tsv
├── observables.tsv
├── parameters.tsv
└── petab_problem.yaml
```

## Python workflow with custom observables

```python
from ode2sbml import from_dict, to_petab

model = {
    "species": {"S": 10.0, "P": 0.0},
    "parameters": {"k": 0.1},
    "odes": {"S": "-k*S", "P": "k*S"},
}

ir = from_dict(model, model_id="conversion")

observables = {
    "obs_P": {
        "name": "Product observable",
        "formula": "P",
        "noise_formula": "0.1",
        "transformation": "lin",
    }
}

measurements = [
    {"observableId": "obs_P", "simulationConditionId": "default_condition", "time": t, "measurement": m}
    for t, m in [(0, 0.0), (5, 3.9)]
]

yaml_path = to_petab(
    ir,
    "build/conversion_petab",
    observables=observables,
    measurements=measurements,
)
```

The bundle passes `petab lint`. Without measurements the writer still writes the bundle, with an
empty measurement-table template, and warns that the bundle is not lint-clean until you add data.

## PEtab v2

`version="2"` writes a PEtab v2 bundle (`format_version: 2.0.0`) with `petab.v2`. It needs
`pip install "ode2sbml[petab2]"` (petab ≥ 0.10 and SciPy). v1 stays the default in 0.2; the
default may change in a later release.

```python
conditions = [{"conditionId": "high_S", "S": 20.0}]  # wide rows, as in v1
experiments = [{"experimentId": "high_S_run", "time": 0, "conditionId": "high_S"}]
measurements = [
    {"observableId": "obs_P", "experimentId": "high_S_run", "time": t, "measurement": m}
    for t, m in [(1, 1.9), (5, 7.9)]
]

yaml_path = to_petab(
    ir,
    "build/conversion_petab_v2",
    observables={"obs_P": {"formula": "P", "noise_formula": "0.5", "transformation": "log"}},
    measurements=measurements,
    conditions=conditions,
    experiments=experiments,
    parameter_options={"k": {"prior": ("log-normal", [-2.3, 0.5])}},
    version="2",
)
```

What changes from v1:

- The condition table is long: one `conditionId`, `targetId`, `targetValue` row per change.
- Measurements are keyed by `experimentId`, and `experiments.tsv` lists each experiment's periods.
  v1-style measurement rows (`simulationConditionId`, `preequilibrationConditionId`) are accepted
  and turned into experiments the way `petab.v2.petab1to2` does.
- The `log` transformation becomes the `log-normal` noise distribution. v2 has no `log10` noise
  model.
- There is no parameter scale. A `"prior": (distribution, parameters)` entry in `parameter_options`
  writes a v2 prior instead.
- `mapping={petab_id: model_id}` writes a mapping table, for model ids that are not valid PEtab
  ids, such as the local parameter `r1.k`.

!!! warning "Parameter table behavior"
    Only constant model parameters with a value are free parameters. A parameter that a condition
    sets is left out of the table, as both PEtab versions require. In v1, `parameters.tsv` is left
    out when no parameter is free; v2 always writes it, possibly empty.

!!! tip "Default observables"
    Without a custom `observables` dictionary, the writer creates one linear observable per species.
