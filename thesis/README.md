# Thesis: Measuring the Security and Performance Impact of Zero-Trust Enforcement Placement in Event-Driven FinTech APIs

LaTeX source of the thesis book, formatted to the BUP CSE *Guidelines for Thesis and Project Report* (Feb. 2026):
A4, Times 12 pt, double spacing, margins 35 mm left and 25 mm elsewhere, centred upper-case 14 pt chapter titles,
per-chapter figure/table/equation numbering, roman-numbered preliminary pages, IEEE references in order of citation.

- `main.pdf`: the compiled thesis.
- `details.tex`: **edit this first**: name, ID, roll, session, degree, supervisor, board, dates; `\graduatetrue` / `\graduatefalse` switches between the Annex-II and Annex-III approval page.
- `chapters/`: the five chapters and the appendices.
- `frontmatter/`: cover, title, approval, declaration, dedication, acknowledgement, abstract, abbreviations.
- `diagrams/`: TikZ diagrams (architecture, methodology, project structure, etc.).
- `scripts/make_figures.py`: regenerates the four data charts in `figures/` (values copied from the submitted paper).
- `references.bib`: bibliography.

Build:

```bash
python3 scripts/make_figures.py
latexmk -pdf main.tex
```

## Word version

`thesis.docx` is generated from the same LaTeX sources (run the PDF build first,
because figure, table and equation numbers are read from `main.aux`):

    python3 scripts/build_docx.py

Requires pandoc and python-docx. Diagram and chart images for Word are in
`docx/png/`. When Word opens the file it asks to update fields: answer Yes to
fill in the table of contents and the lists of figures and tables.
