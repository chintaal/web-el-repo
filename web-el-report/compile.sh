#!/usr/bin/env bash
# Build Cogito Hub major project report (requires pdflatex, bibtex, makeindex)
set -euo pipefail
cd "$(dirname "$0")"
export TEXINPUTS=".:./texmf/tex/latex//:${TEXINPUTS:-}"

pdflatex -interaction=nonstopmode MajorProjectReport.tex
makeindex -s MajorProjectReport.ist -o MajorProjectReport.gls MajorProjectReport.glo 2>/dev/null || true
makeindex -s MajorProjectReport.ist -o MajorProjectReport.sym1.gls MajorProjectReport.sym1.glo 2>/dev/null || true
bibtex MajorProjectReport
pdflatex -interaction=nonstopmode MajorProjectReport.tex
pdflatex -interaction=nonstopmode MajorProjectReport.tex

echo "Done: MajorProjectReport.pdf"
