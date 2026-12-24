# SBML L3V2 Core Release 2 — example documents

Extracted from `docs/reference/spec/sbml-l3v2-core-rel2.pdf` with `pdftotext -layout`
(page numbers removed, indentation dedented; pages below are the printed page numbers, which equal the PDF page numbers: the cover is page 1). `example_7_NN.xml` is the document in
§7.NN; `section_8_2_3.xml` is the fully-determined example of §8.2.3 (p. 151); `appendix_b.xml` is
the overdetermined example of Appendix B (p. 176).

Two documents in the PDF are not well-formed XML; the fixtures fix them minimally:

| File | PDF | Problem | Fix |
|---|---|---|---|
| `example_7_11.xml` | §7.11, p. 136 | `<sbml … version="2">` is closed before its `xmlns:math` and `xmlns:sbml` attributes | removed the stray `>` |
| `example_7_14.xml` | §7.14, p. 143 | uses `sbml:units` without declaring the `sbml` prefix | declared `xmlns:sbml` on `<sbml>` |

Everything else is verbatim. libsbml reports 0 errors for every file.
