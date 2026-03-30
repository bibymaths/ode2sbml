"""
SIR epidemic model.
Convention B (dict-of-formulas).
"""

model = {
    "species": {"S": 990.0, "I": 10.0, "R": 0.0},
    "parameters": {"beta": 0.3, "gamma": 0.1},
    "parameter_units": {
        "gamma": "per_second",
        "beta": "per_mole_per_second",
    },
    "odes": {
        "S": "-beta*S*I",
        "I": "beta*S*I - gamma*I",
        "R": "gamma*I",
    },
    "compartments": {"host": 1.0},
}
