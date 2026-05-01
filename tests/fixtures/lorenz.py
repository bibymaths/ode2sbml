"""
Lorenz chaotic system — Convention C (pure SymPy).
"""

import sympy as sp

x, y, z = sp.symbols("x y z")
sigma, rho, b = sp.symbols("sigma rho b")

odes = {x: sigma * (y - x), y: x * (rho - z) - y, z: x * y - b * z}
params = {sigma: 10.0, rho: 28.0, b: 8.0 / 3.0}
inits = {x: 0.0, y: 1.0, z: 0.0}

# Units: Lorenz is dimensionless — state vars are NOT mole
species_units = {"x": "dimensionless", "y": "dimensionless", "z": "dimensionless"}

# sigma*(dim-dim)=dim/s  rho must match z units (dimensionless)  b*z=dim/s
# Remaining unit warnings (3 total, unavoidable by construction):
#   y-equation: x*(rho-z) - y evaluates to dimensionless, but SBML expects per_second (1 warning)
#   z-equation: x*y=dim^2 vs b*z=dim/s — inconsistent argument units + wrong rate units (2 warnings)
parameter_units = {"sigma": "per_second", "rho": "dimensionless", "b": "per_second"}

model_id = "lorenz"
model_name = "Lorenz Attractor"
notes = (
    "Lorenz (1963) chaotic attractor. "
    "The Lorenz system is dimensionally inconsistent by construction. "
    "y-equation: x*(rho-z) - y evaluates to dimensionless but rate is expected per_second (1 warning). "
    "z-equation: x*y has units dim^2 while b*z has dim/s, causing both argument and rate unit warnings (2 warnings). "
    "Three libsbml unit warnings total (1 on y, 2 on z) are expected and accepted."
)
