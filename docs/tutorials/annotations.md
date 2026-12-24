# Notes, annotations and SBO terms

Every SBML component can carry a `name`, a `metaid`, an SBO term, notes and annotations
(spec §3.2). ode2sbml has the same fields on every IR class.

```python
import ode2sbml

model = ode2sbml.from_dict({
    "id": "glycolysis_step",
    "notes": "Hexokinase step, simplified.",
    "annotations": [{"qualifier": "BQM_IS_DESCRIBED_BY",
                     "resources": ["https://identifiers.org/doi:10.1515/jib-2019-0021"]}],
    "history": {
        "creators": [{"family_name": "Doe", "given_name": "Jo", "organisation": "Lab"}],
        "created": "2026-01-02T03:04:05Z",
    },
    "species": {
        "glucose": {
            "initial_amount": 5.0,
            "name": "D-glucose",
            "sbo_term": "SBO:0000247",
            "annotations": [{"qualifier": "BQB_IS",
                             "resources": ["https://identifiers.org/CHEBI:17634"]}],
        },
    },
    "parameters": {"k": 0.1},
    "odes": {"glucose": "-k*glucose"},
})
xml = ode2sbml.model_to_sbml_string(model)
print("identifiers.org/CHEBI:17634" in xml)  # True
```

- **Notes** are text or XHTML. Plain text is wrapped in an XHTML `<body>` (spec §3.2.5).
- **Annotations** are written as RDF that refers to the element by its metaid. ode2sbml
  creates a metaid when an element has annotations but no metaid (spec §6.3). Qualifiers are
  the `BQB_*` (biology) and `BQM_*` (model) names of spec §6.5. Use identifiers.org URIs
  (spec §8.1.4).
- **SBO terms** go in `sbo_term`, not in an annotation (spec §5.3). The validator reports a term
  from the wrong SBO branch for its class (Table 6).
- **Other annotation XML** can be passed as `annotation_xml`. It is kept verbatim on read and
  write, including nested RDF that ode2sbml does not model (DEC-005).
