"""
Lorenz chaotic system — Convention C (pure SymPy).
"""
import sympy as sp

x, y, z = sp.symbols("x y z")
sigma, rho, b = sp.symbols("sigma rho b")

odes  = {x: sigma*(y - x),  y: x*(rho - z) - y,  z: x*y - b*z}
params = {sigma: 10.0, rho: 28.0, b: 8.0/3.0}
inits  = {x: 0.0, y: 1.0, z: 0.0}

# Units: Lorenz is dimensionless — state vars are NOT mole
species_units = {"x": "dimensionless", "y": "dimensionless", "z": "dimensionless"}

# sigma*(dim-dim)=dim/s ✓  rho must match z units (dimensionless) ✓  b*z=dim/s ✓
# z-equation: x*y=dim^2 vs b*z=dim/s — ONE warning on z is unavoidable by construction.
parameter_units = {"sigma": "per_second", "rho": "dimensionless", "b": "per_second"}

model_id   = "lorenz"
model_name = "Lorenz Attractor"
notes = (
    "Lorenz (1963) chaotic attractor. "
    "The z-equation (dz/dt = x*y - b*z) is dimensionally inconsistent "
    "by construction: x*y has units dim^2, b*z has dim/s. "
    "Exactly one libsbml unit warning on variable z is expected and accepted."
)
