# Textbook Tools — Major Project Report

LaTeX report for the **Design and Development of an Intelligent Textbook-to-Anki Conversion System** project, based on the RVCE `ecproject` template.

## Before compiling

1. **Student and guide details** — Edit `MajorProjectReport.tex` (names, USNs, guide, panel members, project code).
2. **RVCE logos** — PNG files are included in `Figures/`. For PDF versions, copy from the [official template repository](https://github.com/rvce-latex/Project-Report-Template/tree/main/Figures).
3. **TeX Live** — Requires a full TeX Live install (not BasicTeX). The `ecproject` package depends on `xifthen`, `biblatex`, `glossaries`, `tcolorbox`, `qrcode`, and related packages.

## Build (TeXMaker / CLI)

Run in order (from this directory):

```bash
pdflatex MajorProjectReport.tex
bibtex MajorProjectReport
makeglossaries MajorProjectReport
pdflatex MajorProjectReport.tex
pdflatex MajorProjectReport.tex
```

Or use TeXMaker with BibTeX backend configured as `bibtex %`.

## Report structure

| File | Content |
|------|---------|
| `CoverPages/Abstract.tex` | Abstract |
| `Chapter1/chapter1-Intro.tex` | Introduction, literature review, objectives |
| `Chapter2/chapter2-Funda.tex` | Theory: spaced repetition, PDF parsing, stack |
| `Chapter3/chapter3-design.tex` | Requirements, architecture, database, API design |
| `Chapter4/chapter4-implement.tex` | Implementation across all four services |
| `Chapter5/chapter5-result.tex` | Results, parser comparison, deck export metrics |
| `Chapter6/chapter6-conclution.tex` | Conclusion, future scope, learning outcomes |
| `Appendix/Apndx.tex` | API reference, env vars, sample JSON |
| `AuxFiles/ProjectBib.bib` | Bibliography (15 references) |
| `AuxFiles/Glossaries.tex` | Acronyms and symbols |

Content is derived from the Textbook Tools codebase and `docs/PROJECT_REPORT.md`.

## Plagiarism check mode

Uncomment `\EnPlagReport` in `MajorProjectReport.tex` to omit certificate, declaration, acknowledgements, and TOC pages.
