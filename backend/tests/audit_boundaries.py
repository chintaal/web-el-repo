"""
Adversarial audit harness for the two-stage boundary engine.

Runs real PDFs through the full pipeline (heading detection → generate_cuts
with legacy vs two-stage) and produces structured diagnostic output for
every failure pattern:
  - cuts inside examples
  - cuts inside proofs
  - figures detached from captions
  - list fragmentation
  - giant monolithic spans
  - undersized orphan fragments
  - continuation orphans (Therefore at cut start)

Usage:
    cd backend
    poetry run python tests/audit_boundaries.py
"""

import json
import re
import sys
import os
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Optional

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.modules.tb.services.auto_cutter import AutoCutter, HeadingAnchor, ProposedCut
from app.modules.tb.services.auto_cutter_boundaries import (
    propose_structural_cuts,
    correct_boundaries,
    two_stage_segment,
    StructuralUnit,
    _LABELED_BLOCK_RE,
    _CONTINUATION_RE,
    _PROOF_START_RE,
    _PROOF_END_RE,
    _LIST_ITEM_RE,
)
from app.modules.tb.services.auto_cutter_page import detect_body_font_size
import fitz

# ── Failure detectors ────────────────────────────────────────────────

@dataclass
class Failure:
    pdf_name: str
    page: int
    y_start: float
    y_end: float
    failure_type: str
    stage: str           # "A", "B", or "legacy"
    severity: str        # "critical", "major", "minor"
    description: str
    text_snippet: str
    suggested_fix: str


def detect_cut_inside_example(unit: StructuralUnit) -> Optional[str]:
    """Check if a unit starts mid-example (text begins with continuation of example)."""
    text = unit.text.strip()
    if not text:
        return None
    lines = text.split('\n')
    first = lines[0].strip()
    # Example continuation: starts with "= " or "where" after math, or a solution step
    if re.match(r'^\s*=\s', first) or re.match(r'^\s*where\b', first, re.I):
        return f"Unit starts with continuation '{first[:60]}'"
    return None


def detect_cut_inside_proof(unit: StructuralUnit) -> Optional[str]:
    """Check if a unit starts inside a proof (no Proof. marker but ends with QED)."""
    text = unit.text.strip()
    if not text:
        return None
    lines = text.split('\n')
    first = lines[0].strip()
    if _PROOF_END_RE.search(text) and not _PROOF_START_RE.match(first):
        return f"Unit contains QED but doesn't start with 'Proof': '{first[:60]}'"
    return None


def detect_figure_caption_detachment(units: List[StructuralUnit]) -> List[str]:
    """Check if a figure reference is in one unit but its caption in another."""
    issues = []
    for i, u in enumerate(units):
        text = u.text.strip()
        lines = text.split('\n')
        # Check if last line is "Figure X.Y" with no description
        if lines:
            last = lines[-1].strip()
            if re.match(r'^(Figure|Fig\.|Table)\s+\d', last, re.I) and len(last) < 40:
                if i + 1 < len(units):
                    next_first = units[i+1].text.strip().split('\n')[0]
                    issues.append(f"'{last}' at end of unit {i}, caption might be in unit {i+1}: '{next_first[:50]}'")
    return issues


def detect_list_fragmentation(unit: StructuralUnit) -> Optional[str]:
    """Check if a unit starts with a list item but has fewer than 2 items."""
    text = unit.text.strip()
    if not text:
        return None
    lines = [l for l in text.split('\n') if l.strip()]
    if not lines:
        return None
    if _LIST_ITEM_RE.match(lines[0]):
        list_items = sum(1 for l in lines if _LIST_ITEM_RE.match(l))
        if list_items <= 1 and len(lines) <= 2:
            return f"Single orphan list item: '{lines[0][:60]}'"
    return None


def detect_continuation_orphan(unit: StructuralUnit) -> Optional[str]:
    """Unit starts with a continuation word."""
    text = unit.text.strip()
    if not text:
        return None
    first = text.split('\n')[0].strip()
    if _CONTINUATION_RE.match(first):
        return f"Starts with continuation: '{first[:60]}'"
    return None


def detect_giant_span(unit: StructuralUnit, page_height: float) -> Optional[str]:
    """Span is unreasonably large (> 1.5 pages)."""
    height = 0
    if unit.page_start == unit.page_end:
        height = unit.y_end - unit.y_start
    else:
        height = (1.0 - unit.y_start) + (unit.page_end - unit.page_start - 1) + unit.y_end
    if height > 1.5:
        return f"Giant span: {height:.2f} pages ({unit.page_start}:{unit.y_start:.2f} → {unit.page_end}:{unit.y_end:.2f})"
    return None


def detect_tiny_orphan(unit: StructuralUnit) -> Optional[str]:
    """Unit is too small to be a useful card."""
    text = unit.text.strip()
    lines = [l for l in text.split('\n') if l.strip()]
    if len(text) < 20 and len(lines) <= 1:
        return f"Tiny orphan ({len(text)} chars): '{text[:40]}'"
    return None


# ── Harness ──────────────────────────────────────────────────────────

def audit_chapter(
    pdf_path: str,
    pdf_name: str,
    page_range: tuple = None,
) -> dict:
    """
    Run full audit on a PDF chapter.
    Returns structured results for analysis.
    """
    path = Path(pdf_path)
    cutter = AutoCutter()

    # Step 1: Detect headings
    headings = cutter.auto_detect_sections(path)
    if page_range:
        headings = [h for h in headings if page_range[0] <= h.page_number <= page_range[1]]

    # Step 2: Generate cuts with LEGACY mode
    legacy_cuts = cutter.generate_cuts(
        pdf_path=path,
        anchors=headings,
        use_two_stage_cuts=False,
    )

    # Step 3: Generate cuts with TWO-STAGE mode
    two_stage_cuts = cutter.generate_cuts(
        pdf_path=path,
        anchors=headings,
        use_two_stage_cuts=True,
    )

    # Step 4: Also run raw Stage A and B on each heading span for detailed inspection
    doc = fitz.open(pdf_path)
    body_size = detect_body_font_size(doc)
    if body_size <= 0:
        body_size = 10.0

    sorted_headings = sorted(headings, key=lambda h: (h.page_number, h.y_position))
    stage_a_units_all = []
    stage_b_units_all = []

    for i, anchor in enumerate(sorted_headings):
        if i + 1 < len(sorted_headings):
            next_h = sorted_headings[i + 1]
            end_page = next_h.page_number
            end_y = next_h.y_position
        else:
            end_page = doc.page_count
            end_y = 1.0

        # Approximate heading bottom
        content_start_y = min(1.0, anchor.y_position + 0.04)
        content_start_page = anchor.page_number

        # Stage A only
        stage_a = propose_structural_cuts(
            doc,
            page_start=content_start_page,
            y_start=content_start_y,
            page_end=end_page,
            y_end=end_y,
            body_size=body_size,
            heading_path=anchor.title,
        )
        stage_a_units_all.append({
            "heading": anchor.title,
            "page": anchor.page_number,
            "units": stage_a,
        })

        # Stage A + B
        stage_b = two_stage_segment(
            doc,
            page_start=content_start_page,
            y_start=content_start_y,
            page_end=end_page,
            y_end=end_y,
            body_size=body_size,
            heading_path=anchor.title,
        )
        stage_b_units_all.append({
            "heading": anchor.title,
            "page": anchor.page_number,
            "units": stage_b,
        })

    doc.close()

    # Step 5: Run failure detectors on Stage B output
    failures: List[Failure] = []

    for entry in stage_b_units_all:
        heading = entry["heading"]
        units = entry["units"]
        page = entry["page"]

        for j, unit in enumerate(units):
            # Cut inside example
            issue = detect_cut_inside_example(unit)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="cut_inside_example",
                    stage="B" if unit.unit_type in ("valley", "remainder") else "A",
                    severity="major",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:200],
                    suggested_fix="Stage B: add math-continuation detection to _merge_continuation_orphans",
                ))

            # Cut inside proof
            issue = detect_cut_inside_proof(unit)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="cut_inside_proof",
                    stage="B",
                    severity="critical",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:200],
                    suggested_fix="Stage B: _merge_proof_spans not catching this case",
                ))

            # List fragmentation
            issue = detect_list_fragmentation(unit)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="list_fragmentation",
                    stage="A",
                    severity="minor",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:200],
                    suggested_fix="Stage A: valley split through list block",
                ))

            # Continuation orphan (Stage B should have caught this)
            issue = detect_continuation_orphan(unit)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="continuation_orphan",
                    stage="B",
                    severity="major",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:200],
                    suggested_fix="Stage B: _merge_continuation_orphans regex missing this pattern",
                ))

            # Giant span
            issue = detect_giant_span(unit, 792.0)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="giant_span",
                    stage="A",
                    severity="major",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:200],
                    suggested_fix="Stage A: no sub-boundaries found; may need font-shift detection or lower valley threshold",
                ))

            # Tiny orphan
            issue = detect_tiny_orphan(unit)
            if issue:
                failures.append(Failure(
                    pdf_name=pdf_name, page=unit.page_start,
                    y_start=unit.y_start, y_end=unit.y_end,
                    failure_type="tiny_orphan",
                    stage="B",
                    severity="minor",
                    description=f"Under '{heading}': {issue}",
                    text_snippet=unit.text[:100],
                    suggested_fix="Stage B: _merge_undersized should have caught this",
                ))

        # Figure-caption detachment (across all units in this heading)
        fig_issues = detect_figure_caption_detachment(units)
        for issue in fig_issues:
            failures.append(Failure(
                pdf_name=pdf_name, page=page,
                y_start=0, y_end=0,
                failure_type="figure_caption_detached",
                stage="A",
                severity="major",
                description=f"Under '{heading}': {issue}",
                text_snippet="",
                suggested_fix="Stage A: need figure-caption proximity detection",
            ))

    # Step 6: Compute stats
    legacy_backs = [c for c in legacy_cuts if c.section_type == "back"]
    two_stage_backs = [c for c in two_stage_cuts if c.section_type == "back"]

    total_stage_a_units = sum(len(e["units"]) for e in stage_a_units_all)
    total_stage_b_units = sum(len(e["units"]) for e in stage_b_units_all)

    # Count heading spans that produced >1 unit (meaningful splitting)
    spans_with_splits_a = sum(1 for e in stage_a_units_all if len(e["units"]) > 1)
    spans_with_splits_b = sum(1 for e in stage_b_units_all if len(e["units"]) > 1)

    # Count labeled blocks detected
    labeled_count = sum(
        sum(1 for u in e["units"] if u.unit_type == "labeled_block")
        for e in stage_a_units_all
    )
    valley_count = sum(
        sum(1 for u in e["units"] if u.unit_type == "valley")
        for e in stage_a_units_all
    )

    result = {
        "pdf_name": pdf_name,
        "total_pages": fitz.open(pdf_path).page_count,
        "headings_detected": len(headings),
        "body_font_size": body_size,
        "legacy_cuts": {
            "total": len(legacy_cuts),
            "fronts": sum(1 for c in legacy_cuts if c.section_type == "front"),
            "backs": len(legacy_backs),
            "avg_back_height": round(sum(c.height for c in legacy_backs) / max(len(legacy_backs), 1), 4),
        },
        "two_stage_cuts": {
            "total": len(two_stage_cuts),
            "fronts": sum(1 for c in two_stage_cuts if c.section_type == "front"),
            "backs": len(two_stage_backs),
            "avg_back_height": round(sum(c.height for c in two_stage_backs) / max(len(two_stage_backs), 1), 4),
        },
        "stage_a": {
            "total_units": total_stage_a_units,
            "spans_with_splits": spans_with_splits_a,
            "labeled_blocks": labeled_count,
            "valley_splits": valley_count,
        },
        "stage_b": {
            "total_units": total_stage_b_units,
            "units_merged": total_stage_a_units - total_stage_b_units,
        },
        "failures": {
            "total": len(failures),
            "by_type": {},
            "by_severity": {"critical": 0, "major": 0, "minor": 0},
            "by_stage": {"A": 0, "B": 0},
        },
        "failure_details": [asdict(f) for f in failures],
    }

    for f in failures:
        result["failures"]["by_type"][f.failure_type] = result["failures"]["by_type"].get(f.failure_type, 0) + 1
        result["failures"]["by_severity"][f.severity] += 1
        result["failures"]["by_stage"][f.stage] += 1

    return result


def print_report(result: dict):
    """Pretty-print audit results."""
    print(f"\n{'='*72}")
    print(f"  AUDIT: {result['pdf_name']}")
    print(f"  {result['total_pages']} pages, {result['headings_detected']} headings, body_size={result['body_font_size']:.1f}")
    print(f"{'='*72}")

    print(f"\n  Legacy mode:    {result['legacy_cuts']['fronts']} fronts, {result['legacy_cuts']['backs']} backs, avg_back_h={result['legacy_cuts']['avg_back_height']:.4f}")
    print(f"  Two-stage mode: {result['two_stage_cuts']['fronts']} fronts, {result['two_stage_cuts']['backs']} backs, avg_back_h={result['two_stage_cuts']['avg_back_height']:.4f}")

    sa = result['stage_a']
    print(f"\n  Stage A: {sa['total_units']} units ({sa['spans_with_splits']} spans split, {sa['labeled_blocks']} labeled blocks, {sa['valley_splits']} valleys)")

    sb = result['stage_b']
    print(f"  Stage B: {sb['total_units']} units ({sb['units_merged']} merged away)")

    fl = result['failures']
    print(f"\n  Failures: {fl['total']} total")
    if fl['total'] > 0:
        print(f"    By severity: critical={fl['by_severity']['critical']}, major={fl['by_severity']['major']}, minor={fl['by_severity']['minor']}")
        print(f"    By stage:    A={fl['by_stage']['A']}, B={fl['by_stage']['B']}")
        print(f"    By type:")
        for ft, count in sorted(fl['by_type'].items(), key=lambda x: -x[1]):
            print(f"      {ft}: {count}")

        print(f"\n  Failure details:")
        for i, fd in enumerate(result['failure_details'][:30]):
            print(f"    [{i+1}] {fd['failure_type']} ({fd['severity']}, Stage {fd['stage']})")
            print(f"        Page {fd['page']}, y={fd['y_start']:.3f}-{fd['y_end']:.3f}")
            print(f"        {fd['description'][:100]}")
            snippet = fd['text_snippet'][:80].replace('\n', ' | ')
            if snippet:
                print(f"        Text: '{snippet}'")
            print(f"        Fix: {fd['suggested_fix'][:100]}")


# ── Main ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent.parent

    test_pdfs = [
        # Chapter 5: Process Synchronization — algorithms, pseudocode, multi-step examples
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/062_sec_Chapter 5 Process Synchronization.pdf",
         "Ch5-ProcessSync", None),
        # Chapter 3: Processes — diagrams, code examples, process lifecycle
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/039_sec_Chapter 3 Processes.pdf",
         "Ch3-Processes", None),
        # Chapter 8: Main Memory — tables, paging diagrams, algorithm descriptions
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/102_sec_Chapter 8 Main Memory.pdf",
         "Ch8-MainMemory", None),
        # Chapter 7: Deadlocks — algorithms, resource graphs, examples
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/090_sec_Chapter 7 Deadlocks.pdf",
         "Ch7-Deadlocks", None),
        # Chapter 9: Virtual Memory — dense, many figures, complex algorithms
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/115_sec_Chapter 9 Virtual Memory.pdf",
         "Ch9-VirtualMem", None),
        # Chapter 6: CPU Scheduling — scheduling algorithms, Gantt charts, examples
        ("uploads/chapters/12_Abraham Silberschatz-Operating System Concepts _9t/077_sec_Chapter 6 CPU Scheduling.pdf",
         "Ch6-CPUSched", None),
        # Full book, pages 60-90 (Chapter 1 end + Chapter 2 start — diverse)
        ("../Abraham Silberschatz-Operating System Concepts (9th,2012_12).pdf",
         "FullBook-p60-90", (60, 90)),
    ]

    all_results = []

    for rel_path, name, page_range in test_pdfs:
        pdf_path = str(base / "backend" / rel_path) if not rel_path.startswith("..") else str(base / rel_path.lstrip("../"))
        if not os.path.exists(pdf_path):
            # Try from backend dir
            pdf_path = str(Path(__file__).resolve().parent.parent / rel_path)
        if not os.path.exists(pdf_path):
            print(f"SKIP: {name} — file not found: {pdf_path}")
            continue

        print(f"\nAuditing {name}...")
        result = audit_chapter(pdf_path, name, page_range)
        all_results.append(result)
        print_report(result)

    # Summary
    print(f"\n{'='*72}")
    print(f"  AGGREGATE SUMMARY ({len(all_results)} PDFs)")
    print(f"{'='*72}")
    total_failures = sum(r['failures']['total'] for r in all_results)
    total_headings = sum(r['headings_detected'] for r in all_results)
    total_legacy_backs = sum(r['legacy_cuts']['backs'] for r in all_results)
    total_ts_backs = sum(r['two_stage_cuts']['backs'] for r in all_results)
    total_labeled = sum(r['stage_a']['labeled_blocks'] for r in all_results)
    total_valleys = sum(r['stage_a']['valley_splits'] for r in all_results)
    total_merged = sum(r['stage_b']['units_merged'] for r in all_results)

    print(f"  Headings: {total_headings}")
    print(f"  Legacy backs: {total_legacy_backs}")
    print(f"  Two-stage backs: {total_ts_backs} (delta: {total_ts_backs - total_legacy_backs:+d})")
    print(f"  Stage A: {total_labeled} labeled blocks, {total_valleys} valleys")
    print(f"  Stage B: {total_merged} units merged")
    print(f"  Failures: {total_failures}")

    agg_types = {}
    agg_severity = {"critical": 0, "major": 0, "minor": 0}
    for r in all_results:
        for ft, c in r['failures']['by_type'].items():
            agg_types[ft] = agg_types.get(ft, 0) + c
        for sev in ("critical", "major", "minor"):
            agg_severity[sev] += r['failures']['by_severity'][sev]

    if total_failures:
        print(f"  By severity: critical={agg_severity['critical']}, major={agg_severity['major']}, minor={agg_severity['minor']}")
        for ft, c in sorted(agg_types.items(), key=lambda x: -x[1]):
            print(f"    {ft}: {c}")
