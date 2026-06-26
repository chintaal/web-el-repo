"""Fusion engine — combine raw blocks from many sources into stable outputs."""

from di.fusion.figures.link import link_figures
from di.fusion.headings.fuse import fuse_headings
from di.fusion.reading_order.order import sort_reading_order

__all__ = ["fuse_headings", "link_figures", "sort_reading_order"]
