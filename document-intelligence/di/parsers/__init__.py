"""Parser layer.

Each parser adapter wraps an external engine (Docling, MinerU, …) and emits
the same internal :class:`~di.parsers.base.RawBlock` shape so the fusion engine
doesn't care which library produced what.
"""

from di.parsers.base import BlockKind, ParserBase, ParserResult, RawBlock
from di.parsers.registry import available_parsers, build_parsers, parser_engine_infos

__all__ = [
    "BlockKind",
    "ParserBase",
    "ParserResult",
    "RawBlock",
    "available_parsers",
    "build_parsers",
    "parser_engine_infos",
]
