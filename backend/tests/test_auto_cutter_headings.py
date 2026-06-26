import fitz

from app.modules.tb.services.auto_cutter import AutoCutter


def _build_heading_pdf(tmp_path):
    path = tmp_path / "heading_detection.pdf"

    doc = fitz.open()

    page1 = doc.new_page(width=612, height=792)
    page1.insert_text((72, 92), "3.1 Process Concept", fontsize=18)
    page1.insert_text(
        (72, 126),
        "A process is a program in execution. The process state changes over time.",
        fontsize=11,
    )
    page1.insert_text((72, 228), "Definition 1.1", fontsize=15)
    page1.insert_text(
        (72, 248),
        "A process is the unit of work scheduled by the operating system.",
        fontsize=11,
    )
    page1.insert_text((72, 322), "Example 1.1", fontsize=15)
    page1.insert_text(
        (72, 342),
        "Consider three processes sharing a single CPU in round-robin order.",
        fontsize=11,
    )

    page2 = doc.new_page(width=612, height=792)
    page2.insert_text((72, 96), "3.2 Process Scheduling", fontsize=18)
    page2.insert_text(
        (72, 130),
        "Schedulers choose which ready process runs next based on policy and state.",
        fontsize=11,
    )

    doc.save(path)
    doc.close()
    return path


def test_auto_detect_sections_stays_conservative(tmp_path):
    pdf_path = _build_heading_pdf(tmp_path)
    cutter = AutoCutter()

    headings = cutter.auto_detect_sections(pdf_path)
    titles = [h.title for h in headings]

    assert titles == ["3.1 Process Concept", "3.2 Process Scheduling"]
    assert all(h.confidence is not None and h.confidence >= 0.85 for h in headings)
    assert all(h.numbering_score is not None and h.numbering_score >= 0.9 for h in headings)


def test_generated_front_cuts_expose_heading_diagnostics(tmp_path):
    pdf_path = _build_heading_pdf(tmp_path)
    cutter = AutoCutter()

    headings = cutter.auto_detect_sections(pdf_path)
    cuts = cutter.generate_cuts(pdf_path, headings, use_two_stage_cuts=True)
    fronts = [c for c in cuts if c.section_type == "front"]

    assert len(fronts) == 2
    assert all(c.heading_confidence is not None and c.heading_confidence >= 0.85 for c in fronts)
    assert all(c.heading_font_score is not None for c in fronts)
    assert all(c.heading_spacing_score is not None for c in fronts)
    assert all(c.heading_numbering_score is not None for c in fronts)
    assert all(c.heading_book_consistency_score is not None for c in fronts)


def test_numbered_hierarchy_stays_clean_and_shallow(tmp_path):
    path = tmp_path / "numbered_hierarchy.pdf"

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 92), "1.1 What Operating Systems Do", fontsize=18)
    page.insert_text((72, 126), "Introductory body text for the section.", fontsize=11)
    page.insert_text((72, 214), "1.1.1 User View", fontsize=15)
    page.insert_text((72, 242), "Subsection body text for the user view.", fontsize=11)
    page.insert_text((72, 332), "Definition 1.1", fontsize=15)
    page.insert_text((72, 356), "An operating system manages hardware resources.", fontsize=11)
    page.insert_text((72, 448), "1.2 Computer-System Organization", fontsize=18)
    page.insert_text((72, 480), "More body text for the next structural section.", fontsize=11)
    doc.save(path)
    doc.close()

    cutter = AutoCutter()
    headings = cutter.auto_detect_sections(path)

    assert [h.title for h in headings] == [
        "1.1 What Operating Systems Do",
        "1.1.1 User View",
        "1.2 Computer-System Organization",
    ]
    assert [h.level for h in headings] == [1, 2, 1]
