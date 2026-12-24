# Upstream issues (drafts for the owner to file)

## libsbml: doubles are written with 15 significant digits

**Repository:** sbmlteam/libsbml · **Found with:** python-libsbml 5.22.0, Python 3.12, Linux x86-64

**Summary.** libsbml writes every floating-point number with `LIBSBML_FLOAT_FORMAT` (`"%.15g"`).
Fifteen significant digits do not round-trip IEEE-754 doubles. Writing a model and reading it back
changes values, both in attributes and in MathML.

**Reproducer.**
```python
import libsbml

d = libsbml.SBMLDocument(3, 2)
p = d.createModel().createParameter()
p.setId("k"); p.setConstant(True); p.setValue(0.30000000000000004)
print(libsbml.writeSBMLToString(d))          # value="0.3"

n = libsbml.ASTNode(libsbml.AST_REAL); n.setValue(6.02214076e23)
back = libsbml.readMathMLFromString(libsbml.writeMathMLToString(n))
print(repr(back.getValue()))                 # 6.0221407600000005e+23, not 6.02214076e+23
```

**Expected.** Written numbers read back as the same double: use `%.17g`, or the shortest
representation that round-trips. For `e-notation` `<cn>`, the value read should equal
`strtod("<mantissa>e<exponent>")` instead of `mantissa * 10^exponent`.

**Impact.** Tools that convert to and from SBML (here: ode2sbml round trips) cannot be lossless.
Parameter values estimated to full precision are silently rounded when the model is saved.

## SymPy: `Piecewise` with a constant complex comparison never returns

**Repository:** sympy/sympy · **Found with:** SymPy 1.14.0, Python 3.12, Linux x86-64

**Summary.** Building a `Piecewise` whose condition compares two numbers, one of them a complex-valued
power, runs until the C stack overflows (segmentation fault after several minutes, or a hang).

**Reproducer.**
```python
import sympy as sp
from sympy.core.relational import _canonical_coeff

x, y = sp.symbols("x y")
d = (-sp.pi / 5) ** sp.log(4)          # complex: negative base, irrational exponent
print(_canonical_coeff(sp.Eq(-1, d)))  # Eq(1, zoo*(-1 - (-pi/5)**log(4)))  -- zoo is wrong
sp.Piecewise((x, sp.Eq(-1, d)), (y, True))  # never returns
```

**Expected.** `_canonical_coeff` leaves the relational unchanged (or returns `False`, since
|d| ≈ 0.53), and `Piecewise` returns promptly.

**Notes.** `Eq(-1, d)` itself, `.canonical`, `.simplify()` and `(d + 1).is_zero` all return at once;
only `_canonical_coeff` (used by `_piecewise_collapse_arguments`) produces `zoo`.
