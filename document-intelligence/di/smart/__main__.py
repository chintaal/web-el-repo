"""CLI: map a textbook's structure.

    python -m di.smart BOOK.pdf [--enrich] [--no-fallback] [--json OUT.json]

Prints a readable tree and, optionally, writes the full JSON.  Run inside the
``docling-env`` (``dcli``) so native Docling enrichment is available.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from di.smart.model import StructNode, StructureResult
from di.smart.pipeline import analyze_structure

_KIND_TAG = {
    "part": "▣", "chapter": "■", "section": "▸", "subsection": "·",
    "frontmatter": "○", "backmatter": "○", "other": " ",
}


def _print_tree(node: StructNode, depth: int = 0) -> None:
    tag = _KIND_TAG.get(node.kind, " ")
    span = f"pp.{node.start_page}-{node.end_page}" if node.end_page else f"p.{node.start_page}"
    src = "" if node.source == "outline" else f" «{node.source}»"
    # Titles already carry their numbering for most books; only prefix when the
    # title doesn't already start with the numbering token, to avoid "1.1 1.1 …".
    title = node.title
    if (node.numbering and node.kind not in ("chapter", "part")
            and not title.lstrip().startswith(node.numbering)):
        title = f"{node.numbering} {title}"
    print(f"{'  ' * depth}{tag} {title[:74]}  [{span}]{src}")
    for c in node.children:
        _print_tree(c, depth + 1)


def _summary(result: StructureResult) -> None:
    counts = result.counts_by_level()
    print(f"\n{result.file_name} — {result.page_count} pages")
    print(f"strategy={result.strategy}  confidence={result.confidence:.2f}  "
          f"levels={ {k: counts[k] for k in sorted(counts)} }")
    for n in result.notes:
        print(f"  · {n}")
    print()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="di.smart", description="Map textbook structure")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--enrich", action="store_true",
                    help="Run native Docling over chapter ranges to add subsections")
    ap.add_argument("--no-fallback", action="store_true",
                    help="Do not fall back to a full Docling pass when the outline is weak")
    ap.add_argument("--json", type=Path, default=None, metavar="OUT",
                    help="Write the full structure as JSON")
    args = ap.parse_args(argv)

    if not args.pdf.exists():
        print(f"error: {args.pdf} not found", file=sys.stderr)
        return 2

    result = analyze_structure(
        args.pdf, enrich=args.enrich, docling_fallback=not args.no_fallback,
    )

    _summary(result)
    for root in result.roots:
        _print_tree(root)

    if args.json:
        args.json.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
