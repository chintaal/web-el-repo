from fastapi import HTTPException

from app.modules.tb.api.extraction import _parse_requested_pages, _validate_page_window


def test_parse_requested_pages_preserves_order_and_deduplicates():
    assert _parse_requested_pages("3, 1, 3, 2", total_pages=5) == [3, 1, 2]


def test_parse_requested_pages_rejects_invalid_and_out_of_range_values():
    try:
        _parse_requested_pages("1, two, 8", total_pages=5)
        raise AssertionError("Expected HTTPException for invalid page list")
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "invalid page numbers: two" in exc.detail
        assert "out-of-range pages (1-5): 8" in exc.detail


def test_validate_page_window_rejects_inverted_range():
    try:
        _validate_page_window(start_page=5, end_page=3, total_pages=10)
        raise AssertionError("Expected HTTPException for inverted page range")
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "cannot be less than start_page" in exc.detail


def test_validate_page_window_rejects_out_of_range_start():
    try:
        _validate_page_window(start_page=12, end_page=None, total_pages=10)
        raise AssertionError("Expected HTTPException for out-of-range start page")
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "start_page 12 out of range (1-10)" == exc.detail
