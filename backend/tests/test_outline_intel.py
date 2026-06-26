"""Tests for outline_intel — canonical level + role classification.

Locks in the numbering-driven leveling that the embedded-outline detection
path relies on: chapters at level 0, sections at 1, subsections at 2, with
front/back matter tagged regardless of how the PDF bookmarked it.
"""

from app.modules.tb.services.outline_intel import (
    ROLE_BACK,
    ROLE_CONTENT,
    ROLE_FRONT,
    classify_outline_entry,
)


def test_decimal_numbering_drives_level():
    assert classify_outline_entry("4 File Systems").level == 0
    assert classify_outline_entry("4.1 Overview").level == 1
    assert classify_outline_entry("4.1.2 Details").level == 2
    # Deeper decimals collapse onto the topic level (3).
    assert classify_outline_entry("4.1.2.3.4 Deep").level == 3


def test_chapter_and_part_are_level_zero():
    assert classify_outline_entry("Chapter 7 Deadlocks").level == 0
    assert classify_outline_entry("PART ONE OVERVIEW").level == 0
    assert classify_outline_entry("Part I: Foundations").level == 0
    assert classify_outline_entry("Unit 3 Networking").level == 0


def test_chapter_numbering_extracted():
    oc = classify_outline_entry("Chapter 12 Concurrency")
    assert oc.level == 0
    assert oc.numbering == "12"
    assert classify_outline_entry("3.2.1 Mutexes").numbering == "3.2.1"


def test_front_and_back_matter_tagged_without_promoting():
    # Front/back matter keeps the source's depth (so a per-chapter
    # "Bibliography" stays a leaf) but is tagged for downstream exclusion.
    front = classify_outline_entry("Preface", fallback_level=0)
    assert front.role == ROLE_FRONT and front.level == 0

    nested_bib = classify_outline_entry("Bibliography", fallback_level=2)
    assert nested_bib.role == ROLE_BACK and nested_bib.level == 2

    assert classify_outline_entry("Index").role == ROLE_BACK
    assert classify_outline_entry("Table of Contents").role == ROLE_FRONT


def test_book_with_parts_and_one_without_both_land_chapters_at_zero():
    # The core normalization guarantee: a "PART"-rooted outline and a
    # "Chapter"-rooted outline both put chapters at level 0.
    with_parts = classify_outline_entry("Chapter 1 Introduction")
    without_parts = classify_outline_entry("1 Introduction")
    assert with_parts.level == without_parts.level == 0
    assert with_parts.role == without_parts.role == ROLE_CONTENT


def test_unnumbered_heading_falls_back_to_outline_depth():
    assert classify_outline_entry("Some Prose Heading", fallback_level=1).level == 1
    assert classify_outline_entry("", fallback_level=2).level == 2
