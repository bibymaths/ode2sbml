# Reactions and kinetic laws

Rate rules write each ODE out by hand. Reactions let SBML build the ODEs instead: each
species changes by the sum, over the reactions it takes part in, of its stoichiometry
times the reaction rate (spec §4.11.7, p. 77). Reactions also keep the network structure,
which tools that draw or analyse networks need.

## A reaction in Convention B

```python
import ode2sbml

model = ode2sbml.from_dict({
    "id": "enzyme",
    "compartments": {"cell": {"size": 1.0, "units": "litre"}},
    "species": {"S": 10.0, "E": 1.0, "P": 0.0},
    "parameters": {"kcat": {"value": 2.0, "units": "per_second"},
                   "Km": {"value": 0.5, "units": "mole"}},
    "reactions": {
        "conversion": {
            "reactants": {"S": 1},
            "products": {"P": 1},
            "modifiers": ["E"],
            "kinetic_law": "kcat*E*S/(Km + S)",
            "reversible": False,
        },
    },
})
xml = ode2sbml.model_to_sbml_string(model)
ode2sbml.validate_sbml_string(xml)  # raises SBMLValidationError on any error
```

The kinetic law gives the reaction's *extent per time*, here mole per second (spec §4.11.5).
With concentration-based rate laws, multiply by the compartment volume (spec §8.2.4):
`"kcat*E*S/(Km + S)*cell"` when `E` and `S` are concentrations.

## Local parameters and stoichiometry

A kinetic law can carry its own parameters. They are visible only inside that law, and
they shadow global parameters with the same id (spec §4.11.6). A species reference can
have an id; in math that id stands for its stoichiometry (spec §4.11.3), which rules
and events may change when `constant` is false.

```python
model = ode2sbml.from_dict({
    "species": {"A": 5.0, "B": 0.0},
    "parameters": {"n": {"value": 2, "constant": False}},
    "reactions": {
        "dimerise": {
            "reactants": [{"species": "A", "id": "a_stoich", "stoichiometry": 2, "constant": False}],
            "products": {"B": 1},
            "kinetic_law": {"formula": "k*A^2", "local_parameters": {"k": 0.1}},
        },
    },
    "assignment_rules": {"a_stoich": "n"},
})
reaction = model.reactions[0]
print(reaction.kinetic_law.local_parameters[0].id)  # k
```

## Reactions in Convention C and as IR objects

`from_sympy` takes the same forms, and SymPy expressions as kinetic laws:

```python
import sympy as sp

S, P, k = sp.symbols("S P k")
model = ode2sbml.from_sympy(
    {}, {k: 0.3}, {},
    species={"S": 1.0, "P": 0.0},
    reactions={"decay": {"reactants": {"S": 1}, "products": {"P": 1}, "kinetic_law": k * S}},
)

same = ode2sbml.Reaction(
    id="decay",
    reactants=[ode2sbml.SpeciesReference(species="S", stoichiometry=1)],
    products=[ode2sbml.SpeciesReference(species="P", stoichiometry=1)],
    kinetic_law=ode2sbml.KineticLaw(formula="k*S"),
)
print(model.reactions[0].kinetic_law.formula)  # S*k: the same law as `same`
```

A species changed by a reaction must not also be the variable of an assignment or rate rule,
unless it is a boundary species (spec §4.6.6, Table 4). ode2sbml rejects that combination when the
model is built, citing rule 20610.
