# Compiling the Cogito Hub Report

## Prerequisites

- **pdflatex**, **bibtex**, **makeindex** (TeX Live Basic or MacTeX)
- No system-wide `glossaries` install required — packages are vendored in `texmf/`

Optional (to regenerate charts and mock screenshots):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install matplotlib pillow
python scripts/generate_report_images.py
```

## Build (recommended)

From this directory:

```bash
./compile.sh
```

The script sets `TEXINPUTS` to include vendored packages, runs pdflatex/bibtex/makeindex, and produces `MajorProjectReport.pdf`.

## Manual build

```bash
export TEXINPUTS=".:./texmf/tex/latex//:${TEXINPUTS:-}"
pdflatex -interaction=nonstopmode MajorProjectReport.tex
makeindex -s MajorProjectReport.ist -o MajorProjectReport.gls MajorProjectReport.glo
makeindex -s MajorProjectReport.ist -o MajorProjectReport.sym1.gls MajorProjectReport.sym1.glo
bibtex MajorProjectReport
pdflatex -interaction=nonstopmode MajorProjectReport.tex
pdflatex -interaction=nonstopmode MajorProjectReport.tex
```

## Fixes applied (vs broken state)

| Issue | Fix |
|-------|-----|
| `glossaries.sty` not found | Vendored from NPS El repo into `texmf/tex/latex/` |
| `tikzfill.image.sty` not found | Removed `tcbuselibrary{skins}` (not needed; matches NPS setup) |
| Corrupt logo PDF stubs | Deleted 14-byte placeholder `.pdf` files; LaTeX uses `.png` logos |
| `#` in tcblisting | Replaced with `--` comments in Appendix listings |

## Output

`MajorProjectReport.pdf` — typically 50+ pages with screenshots, charts, and TikZ diagrams.
