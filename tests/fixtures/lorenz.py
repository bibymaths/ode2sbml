"""
Lorenz chaotic system.
Convention C (SymPy symbolic).
"""
import sympy as sp

x, y, z = sp.symbols("x y z")
sigma, rho, b = sp.symbols("sigma rho b")

odes = {
    x: sigma * (y - x),
    y: x * (rho - z) - y,
    z: x * y - b * z,
}

params = {sigma: 10.0, rho: 28.0, b: 8.0 / 3.0}
inits = {x: 0.0, y: 1.0, z: 0.0}

# Unit assignments — Lorenz is dimensionless by construction
parameter_units = {
    "sigma": "per_second",
    "rho":   "dimensionless",
    "b":     "per_second",
}
species_units = {
    "x": "dimensionless",
    "y": "dimensionless",
    "z": "dimensionless",
}

notes = (
    "Lorenz attractor (1963). The z-equation (x*y - b*z) is dimensionally "
    "inconsistent by construction: x*y has units dim^2 while b*z has dim/s. "
    "One unit warning for variable z is expected and accepted."
)