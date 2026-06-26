"""Smart textbook structure extractor.

A tiered, native pipeline that maps a textbook's full hierarchy:

  embedded PDF outline (spine)  +  native Docling headings (flesh)
  → canonical numbering-driven levels  → nested tree with page spans

No docling-serve, no MinerU.  Designed to run inside the local ``docling-env``
(activated by the ``dcli`` alias) so Docling executes in-process.

Entry point::

    from di.smart import analyze_structure
    result = analyze_structure(Path("book.pdf"), enrich=True)
    print(result.to_dict())

or the CLI::

    python -m di.smart book.pdf --enrich --json out.json
"""

from di.smart.model import StructNode, StructureResult
from di.smart.pipeline import analyze_structure

__all__ = ["analyze_structure", "StructNode", "StructureResult"]
