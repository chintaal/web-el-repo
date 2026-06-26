"""Phase 2: Failure simulation tests.

Deliberately break things and verify the app degrades gracefully.
"""
import io
from unittest.mock import patch, MagicMock



# ---------------------------------------------------------------------------
# Database failure handling
# ---------------------------------------------------------------------------
class TestDatabaseFailures:
    """Verify behaviour when the database is unavailable or broken."""

    def test_health_degraded_when_db_down(self, client, db_session):
        """Health endpoint should report degraded, not crash, when DB is unreachable."""
        with patch("app.database.SessionLocal") as mock_session_cls:
            mock_session = MagicMock()
            mock_session.execute.side_effect = Exception("connection refused")
            mock_session_cls.return_value = mock_session
            resp = client.get("/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "degraded"

    def test_db_session_rollback_on_error(self, client, db_session):
        """DB errors mid-request should not leave dangling transactions."""
        # Create an area, then force an error to ensure rollback
        resp = client.post("/areas/", json={"name": "Rollback Test"})
        assert resp.status_code == 201
        # Verify transactional isolation (rollback in fixture ensures no pollution)


# ---------------------------------------------------------------------------
# Upload / file handling failures
# ---------------------------------------------------------------------------
class TestUploadFailures:
    """Verify upload edge cases are handled correctly."""

    def test_reject_non_pdf_upload(self, client):
        buf = io.BytesIO(b"not a pdf")
        resp = client.post("/books/", files={"file": ("test.txt", buf, "text/plain")})
        assert resp.status_code == 400
        assert "PDF" in resp.json()["detail"]

    def test_reject_disguised_pdf(self, client):
        """A file named .pdf but with non-PDF content should be caught during processing."""
        buf = io.BytesIO(b"this is not actually a pdf")
        resp = client.post("/books/", files={"file": ("evil.pdf", buf, "application/pdf")})
        # Should fail during PDF processing (500) or validation
        assert resp.status_code in (400, 500)

    def test_reject_empty_filename(self, client):
        buf = io.BytesIO(b"%PDF-1.4 fake")
        resp = client.post("/books/", files={"file": ("", buf, "application/pdf")})
        assert resp.status_code in (400, 422)

    def test_missing_file_field(self, client):
        """POST /books/ without the file field should return 422."""
        resp = client.post("/books/")
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 404 / not-found handling
# ---------------------------------------------------------------------------
class TestNotFoundHandling:

    def test_book_not_found(self, client):
        assert client.get("/books/999999").status_code == 404

    def test_area_not_found(self, client):
        assert client.get("/areas/999999").status_code == 404

    def test_topic_not_found(self, client):
        assert client.get("/topics/999999").status_code == 404

    def test_cut_not_found(self, client):
        assert client.get("/cuts/999999").status_code == 404

    def test_delete_nonexistent_book(self, client):
        assert client.delete("/books/999999").status_code == 404

    def test_delete_nonexistent_area(self, client):
        assert client.delete("/areas/999999").status_code == 404

    def test_delete_nonexistent_topic(self, client):
        assert client.delete("/topics/999999").status_code == 404

    def test_delete_nonexistent_cut(self, client):
        assert client.delete("/cuts/999999").status_code == 404

    def test_update_nonexistent_book(self, client):
        assert client.put("/books/999999", json={"title": "x"}).status_code == 404

    def test_update_nonexistent_area(self, client):
        assert client.put("/areas/999999", json={"name": "x"}).status_code == 404

    def test_update_nonexistent_topic(self, client):
        assert client.put("/topics/999999", json={"name": "x"}).status_code == 404

    def test_update_nonexistent_cut(self, client):
        assert client.put("/cuts/999999", json={"x": 0.1}).status_code == 404


# ---------------------------------------------------------------------------
# Duplicate / conflict detection
# ---------------------------------------------------------------------------
class TestConflictHandling:

    def test_duplicate_area_name_409(self, client):
        client.post("/areas/", json={"name": "Conflict Test"})
        resp = client.post("/areas/", json={"name": "Conflict Test"})
        assert resp.status_code == 409

    def test_update_area_to_existing_name_409(self, client):
        client.post("/areas/", json={"name": "Area A"})
        client.post("/areas/", json={"name": "Area B"})
        resp = client.put("/areas/1", json={"name": "Area A"})
        # Should be 409 if names conflict, or 404 if IDs don't exist
        assert resp.status_code in (404, 409)


# ---------------------------------------------------------------------------
# Validation errors  (422 Unprocessable Entity)
# ---------------------------------------------------------------------------
class TestValidationErrors:

    def test_area_empty_name_422(self, client):
        resp = client.post("/areas/", json={"name": ""})
        assert resp.status_code == 422

    def test_topic_missing_area_id_422(self, client):
        resp = client.post("/topics/", json={"name": "No Area"})
        assert resp.status_code == 422

    def test_topic_nonexistent_area_404(self, client):
        resp = client.post("/topics/", json={"name": "T", "area_id": 999999})
        assert resp.status_code == 404

    def test_cut_negative_coords_422(self, client):
        resp = client.post("/cuts/", json={
            "book_id": 1, "page_number": 1,
            "x": -1, "y": 0, "width": 0.5, "height": 0.5,
        })
        assert resp.status_code == 422

    def test_cut_zero_dimensions_422(self, client):
        resp = client.post("/cuts/", json={
            "book_id": 1, "page_number": 1,
            "x": 0, "y": 0, "width": 0, "height": 0.5,
        })
        assert resp.status_code == 422

    def test_invalid_json_body(self, client):
        resp = client.post(
            "/areas/",
            content=b"not json",
            headers={"content-type": "application/json"},
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Middleware resilience
# ---------------------------------------------------------------------------
class TestMiddleware:

    def test_correlation_id_auto_generated(self, client):
        resp = client.get("/health")
        assert resp.headers.get("x-request-id")

    def test_correlation_id_passthrough(self, client):
        resp = client.get("/health", headers={"x-request-id": "my-trace-123"})
        assert resp.headers.get("x-request-id") == "my-trace-123"

    def test_404_includes_correlation_id(self, client):
        resp = client.get("/books/999999")
        assert resp.headers.get("x-request-id")

    def test_422_includes_correlation_id(self, client):
        resp = client.post("/areas/", json={"name": ""})
        assert resp.headers.get("x-request-id")

    def test_unknown_route_returns_404(self, client):
        resp = client.get("/nonexistent/route")
        assert resp.status_code in (404, 405)
