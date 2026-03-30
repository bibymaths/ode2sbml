import libsbml

reader = libsbml.SBMLReader()
doc = reader.readSBMLFromFile("../sir.xml")

doc.checkInternalConsistency()
doc.checkConsistency()

if doc.getNumErrors() > 0:
    for i in range(doc.getNumErrors()):
        err = doc.getError(i)
        print(f"[{err.getSeverityAsString()}] {err.getMessage()}")