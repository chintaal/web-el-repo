import fitz

from app.modules.tb.services.cv_cards_engine import CVCardsEngine


def _build_cv_textbook_pdf(tmp_path):
    path = tmp_path / "cv_textbook_detection.pdf"

    doc = fitz.open()
    header_text = "Operating System Concepts"

    for page_idx in range(4):
        page = doc.new_page(width=612, height=792)
        page.insert_text((185, 42), header_text, fontsize=16, fontname="hebo")
        page.insert_text((300, 768), str(page_idx + 1), fontsize=11, fontname="helv")

        if page_idx == 0:
            page.insert_text((72, 92), "1.1 What Operating Systems Do", fontsize=18, fontname="hebo")
            page.insert_text(
                (72, 126),
                "An operating system coordinates hardware, memory, and running programs.",
                fontsize=11,
                fontname="helv",
            )
            page.insert_text(
                (96, 212),
                "Modern operating systems coordinate many moving parts.",
                fontsize=18,
                fontname="helv",
            )
            page.insert_text(
                (72, 298),
                "Important. The kernel remains active throughout the system lifetime.",
                fontsize=11,
                fontname="hebo",
            )
        elif page_idx == 1:
            page.insert_text((72, 96), "1.2 Computer-System Organization", fontsize=18, fontname="hebo")
            page.insert_text(
                (72, 130),
                "Computers rely on interrupts, controllers, and buses to coordinate I/O.",
                fontsize=11,
                fontname="helv",
            )
        elif page_idx == 2:
            page.insert_text((72, 184), "System Calls", fontsize=14, fontname="hebo")
            page.insert_text(
                (72, 212),
                "System calls let user programs ask the kernel to perform protected work.",
                fontsize=11,
                fontname="helv",
            )
        else:
            page.insert_text((72, 184), "Process States", fontsize=14, fontname="hebo")
            page.insert_text(
                (72, 212),
                "Processes move through new, ready, running, waiting, and terminated states.",
                fontsize=11,
                fontname="helv",
            )

    doc.save(path)
    doc.close()
    return path


def test_cv_detect_headings_prefers_real_textbook_structure(tmp_path):
    pdf_path = _build_cv_textbook_pdf(tmp_path)
    engine = CVCardsEngine()

    headings = engine.detect_headings(pdf_path)

    assert [heading.text for heading in headings] == [
        "1.1 What Operating Systems Do",
        "1.2 Computer-System Organization",
        "System Calls",
        "Process States",
    ]
    assert all(heading.confidence >= 0.5 for heading in headings)
    assert all("Operating System Concepts" not in heading.text for heading in headings)
    assert all(
        "Modern operating systems coordinate many moving parts." not in heading.text
        for heading in headings
    )
    assert all(
        "Important. The kernel remains active throughout the system lifetime." not in heading.text
        for heading in headings
    )


def test_cv_generate_cards_skips_running_headers_in_content_preview(tmp_path):
    pdf_path = _build_cv_textbook_pdf(tmp_path)
    engine = CVCardsEngine()

    headings = engine.detect_headings(pdf_path)
    cards = engine.generate_cards(pdf_path, headings=headings)

    assert len(cards) == 4
    assert "Operating System Concepts" not in cards[0].content.text_preview
    assert cards[0].content.text_preview.startswith(
        "An operating system coordinates hardware, memory, and running programs."
    )
