# Architecture

`ode2sbml` uses a layered architecture. Input-specific parsers normalize Python ODE definitions into a shared `ODEModel` intermediate representation. Writers then export that IR to SBML XML or PEtab bundles.

```mermaid
flowchart LR
    A[Convention A<br/>scipy-style function] --> P[parser.from_function]
    B[Convention B<br/>dict-of-formulas] --> Q[parser.from_dict]
    C[Convention C<br/>SymPy system] --> R[parser.from_sympy]

    P --> IR[ODEModel IR]
    Q --> IR
    R --> IR

    IR --> S[SBML writer<br/>libSBML document]
    IR --> T[PEtab writer<br/>SBML + TSV + YAML]
    S --> V[SBML validator]
    T --> V

    M[MathML utilities<br/>SymPy ↔ SBML MathML] --> S
    N[Annotations<br/>SBO + MIRIAM helpers] -. optional .-> S
```

## Package layout

```text
ode2sbml/
├── annotations.py
├── cli.py
├── converters/
│   ├── mathml_utils.py
│   ├── petab_writer.py
│   └── sbml_writer.py
├── model.py
├── parser.py
└── validators/
    └── sbml_validator.py
```

## Data flow

1. A Python model is loaded from a file or imported as Python objects.
2. The parser converts the source convention into `ODEModel`.
3. `ODEModel` validates SBML-compatible identifiers and duplicate IDs.
4. SBML export builds a libSBML document with every SBML L3V2 Core component: function definitions, unit definitions, compartments, species, parameters, initial assignments, rules, constraints, reactions and events, each with its SBase content.
5. Formula strings are parsed through SymPy and converted to SBML MathML AST nodes.
6. Optional validation runs libSBML consistency and internal consistency checks.
7. PEtab export writes SBML plus PEtab tables and a YAML manifest (PEtab v1 or v2).
8. `from_sbml` reads SBML back into the same `ODEModel`, and `to_python` writes the model as Convention B or C source.

!!! warning "Boundary of responsibility"
    `ode2sbml` translates model structure. It does not prove biological correctness, parameter identifiability, or numerical stability of the ODE system.

## Component responsibilities

| Component | Responsibility |
|---|---|
| `model.py` | Defines the IR: one Pydantic class per SBML Core component (`Compartment`, `Species`, `Reaction`, `Event`, `FunctionDefinition`, …) and `ODEModel`, which checks the model-level rules decidable from the IR. |
| `parser.py` | Converts supported Python conventions into `ODEModel`. |
| `mathml_utils.py` | Converts SymPy-parseable formulas and SymPy expressions into libSBML AST nodes. |
| `sbml_writer.py` | Creates SBML Level 3 Version 2 documents and writes XML. |
| `sbml_reader.py` | `from_sbml`: reads SBML (any level, converted to L3V2) into `ODEModel`. |
| `python_emitter.py` | `to_python`: writes Python source (Convention B or C) that rebuilds a model. |
| `petab_writer.py` | Creates PEtab v1 bundles from `ODEModel`; `_petab_v2.py` writes PEtab v2. |
| `sbml_validator.py` | Wraps libSBML consistency checks, with every category on and the rule id in each message. |
| `structure.py` | Appendix B overdetermination check, algebraic loops, and the §8.2.3 per-event check. |
| `annotations.py` | Provides SBO constants and MIRIAM annotation helpers. |
| `cli.py` | Provides `convert` and `validate` commands. |

!!! flame "Design invariant"
    All import formats should converge to the same IR. Exporters should depend on `ODEModel`, not on the original input convention.

## Export path

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Parser
    participant IR as ODEModel
    participant Writer as SBML Writer
    participant Math as MathML Utils
    participant File as XML/PEtab Files

    User->>CLI: ode2sbml convert model.py -o model.xml
    CLI->>Parser: auto-detect convention
    Parser->>IR: build validated ODEModel
    IR->>Writer: model_to_sbml_doc(ir)
    Writer->>Math: formula_to_astnode(rate.formula)
    Math-->>Writer: libSBML ASTNode
    Writer->>File: write SBML XML
```
