"""
Lotka-Volterra predator-prey model.
Convention B (dict-of-formulas) and Convention A (scipy-style function).
"""

# Convention B
model = {
    "species": {"x": 10.0, "y": 5.0},
    "parameters": {"alpha": 1.1, "beta": 0.4, "delta": 0.1, "gamma": 0.4},
    "parameter_units": {
        "alpha": "per_second",
        "beta":  "per_mole_per_second",
        "delta": "per_mole_per_second",
        "gamma": "per_second",
    },
    "odes": {
        "x": "alpha*x - beta*x*y",
        "y": "-gamma*y + delta*x*y",
    },
    "compartments": {"env": 1.0},
}

# Convention A metadata
state_vars = ["x", "y"]
param_names = ["alpha", "beta", "delta", "gamma"]
initial_conditions = {"x": 10.0, "y": 5.0}
parameter_values = {"alpha": 1.1, "beta": 0.4, "delta": 0.1, "gamma": 0.4}
parameter_units = {
    "alpha": "per_second",
    "beta":  "per_mole_per_second",
    "delta": "per_mole_per_second",
    "gamma": "per_second",
}


def model_func(t, y, p):
    x, y_val = y
    alpha, beta, delta, gamma = p
    dx = alpha * x - beta * x * y_val
    dy = -gamma * y_val + delta * x * y_val
    return [dx, dy]