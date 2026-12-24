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
