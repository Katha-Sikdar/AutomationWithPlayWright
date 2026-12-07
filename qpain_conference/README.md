# QPAIN submission: It Is Not the Signature

Anonymized IEEE conference paper (6 pages) for double-blind review.

## Overleaf
1. Upload `qpain_overleaf.zip` with New Project, Upload Project.
2. Menu: Compiler `pdfLaTeX`, Main document `main.tex`.
3. Recompile. Expected result: 6 pages, no undefined references.

## Contents
- `main.tex`: the paper (IEEEtran, conference mode).
- `references.bib`: bibliography (IEEEtran style).
- `macros/`: every measured value, generated from the replication package.
- `figures/`: data figures (PDF), the verify.js excerpt and the TikZ diagram.
- `scripts/make_figures.py`: regenerates the data figures:
  `python3 scripts/make_figures.py <path to replication package>`

## Camera-ready (after acceptance)
Restore the author block, Acknowledgment, the Zenodo and GitHub links and
the upstream issue and pull request numbers.
