"""Figure detection + caption ownership.

We collect every IMAGE block (from any source) and every CAPTION/short-text
block whose text starts with a recognized figure label ("Figure 1.2",
"Fig 3", "Figure 1-1", etc.). For each image we choose the nearest caption
on the same page that lies directly above or below the image.

We deliberately keep this deterministic — LLM disambiguation belongs in a
later phase, not the Phase 1 fusion engine.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from di.parsers.base import BlockKind, RawBlock
from di.schemas.common import Span
from di.schemas.figures import Figure
from di.utils.ids import stable_id

_log = logging.getLogger(__name__)

_FIGURE_LABEL = re.compile(
    r"^\s*(fig(?:ure)?|illustration)\s*\.?\s*([0-9A-Z]+(?:[\.\-][0-9A-Z]+)*)\b",
    re.IGNORECASE,
)


def link_figures(blocks: list[RawBlock]) -> list[Figure]:
    images = [b for b in blocks if b.kind == BlockKind.IMAGE]
    captions = [b for b in blocks if b.kind == BlockKind.CAPTION or _looks_like_caption(b)]

    figures: list[Figure] = []
    used_caption_ids: set[int] = set()

    for img in images:
        cap, position = _nearest_caption(img, captions, used_caption_ids)
        cap_text: Optional[str] = None
        cap_label: Optional[str] = None
        cap_span: Optional[Span] = None
        sources = [img.source]

        if cap is not None:
            used_caption_ids.add(id(cap))
            cap_text = cap.text.strip()
            m = _FIGURE_LABEL.match(cap_text)
            cap_label = m.group(0).strip() if m else None
            cap_span = Span(page=cap.page, bbox=cap.bbox)
            if cap.source not in sources:
                sources.append(cap.source)

        figures.append(
            Figure(
                id=stable_id(
                    "fig",
                    img.page,
                    round(img.bbox.x, 3),
                    round(img.bbox.y, 3),
                    round(img.bbox.w, 3),
                ),
                label=cap_label,
                caption=cap_text,
                image_span=Span(page=img.page, bbox=img.bbox),
                caption_span=cap_span,
                caption_position=position,
                confidence=_score(img, cap),
                sources=sorted(set(sources)),
            )
        )

    # Captions that found no image — still useful, expose as figure-less captions.
    orphan_captions = [c for c in captions if id(c) not in used_caption_ids and _FIGURE_LABEL.match(c.text)]
    for cap in orphan_captions:
        m = _FIGURE_LABEL.match(cap.text)
        figures.append(
            Figure(
                id=stable_id("fig", cap.page, round(cap.bbox.x, 3), round(cap.bbox.y, 3)),
                label=m.group(0).strip() if m else None,
                caption=cap.text.strip(),
                image_span=Span(page=cap.page, bbox=cap.bbox),
                caption_span=Span(page=cap.page, bbox=cap.bbox),
                caption_position=None,
                confidence=0.4,
                sources=[cap.source],
            )
        )

    figures.sort(key=lambda f: (f.image_span.page, f.image_span.bbox.y))
    _log.info("Linked %d figures (%d orphan captions)", len(figures), len(orphan_captions))
    return figures


def _looks_like_caption(b: RawBlock) -> bool:
    return (
        b.kind == BlockKind.PARAGRAPH
        and len(b.text) <= 280
        and bool(_FIGURE_LABEL.match(b.text))
    )


def _nearest_caption(
    img: RawBlock,
    captions: list[RawBlock],
    used: set[int],
) -> tuple[Optional[RawBlock], Optional[str]]:
    best: Optional[tuple[float, RawBlock, str]] = None
    img_cy = img.bbox.y + img.bbox.h / 2

    for cap in captions:
        if id(cap) in used or cap.page != img.page:
            continue
        cap_cy = cap.bbox.y + cap.bbox.h / 2
        # Horizontal overlap is required: caption must roughly sit under/over the image.
        if not _horizontally_overlaps(img.bbox, cap.bbox):
            continue
        if cap_cy >= img_cy + img.bbox.h / 4:
            position = "below"
        elif cap_cy <= img_cy - img.bbox.h / 4:
            position = "above"
        else:
            position = "inside"
        distance = abs(cap_cy - img_cy)
        if best is None or distance < best[0]:
            best = (distance, cap, position)

    if best is None:
        return None, None
    return best[1], best[2]


def _horizontally_overlaps(a, b) -> bool:
    ax1 = a.x
    ax2 = a.x + a.w
    bx1 = b.x
    bx2 = b.x + b.w
    overlap = min(ax2, bx2) - max(ax1, bx1)
    return overlap > 0


def _score(img: RawBlock, cap: Optional[RawBlock]) -> float:
    base = img.confidence
    if cap is not None:
        base = (base + cap.confidence) / 2 + 0.1
    return max(0.0, min(1.0, base))
