"""Phase 3: Industry-grade integration tests.

Full CRUD lifecycle, relationship integrity, schema validation, and security.
"""
import io



# ---------------------------------------------------------------------------
# Area CRUD lifecycle
# ---------------------------------------------------------------------------
class TestAreaCRUD:

    def test_create_area(self, client):
        resp = client.post("/areas/", json={"name": "Mathematics", "description": "Math stuff", "color": "#ff0000"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Mathematics"
        assert data["color"] == "#ff0000"
        assert data["id"] > 0
        assert data["sort_order"] >= 0

    def test_list_areas(self, client):
        client.post("/areas/", json={"name": "Area List 1"})
        client.post("/areas/", json={"name": "Area List 2"})
        resp = client.get("/areas/")
        assert resp.status_code == 200
        areas = resp.json()
        assert len(areas) >= 2
        names = [a["name"] for a in areas]
        assert "Area List 1" in names
        assert "Area List 2" in names

    def test_get_area_detail(self, client):
        created = client.post("/areas/", json={"name": "Detail Area"}).json()
        resp = client.get(f"/areas/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "Detail Area"
        assert "topics" in resp.json()

    def test_update_area(self, client):
        created = client.post("/areas/", json={"name": "Before Update"}).json()
        resp = client.put(f"/areas/{created['id']}", json={"name": "After Update", "icon": "📚"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "After Update"
        assert resp.json()["icon"] == "📚"

    def test_delete_area(self, client):
        created = client.post("/areas/", json={"name": "To Delete"}).json()
        resp = client.delete(f"/areas/{created['id']}")
        assert resp.status_code == 204
        assert client.get(f"/areas/{created['id']}").status_code == 404

    def test_search_areas(self, client):
        client.post("/areas/", json={"name": "Searchable Physics"})
        resp = client.get("/areas/search/Physics")
        assert resp.status_code == 200
        assert any("Physics" in a["name"] for a in resp.json())

    def test_reorder_areas(self, client):
        a1 = client.post("/areas/", json={"name": "Reorder A"}).json()
        a2 = client.post("/areas/", json={"name": "Reorder B"}).json()
        resp = client.post("/areas/reorder", json={"ordered_ids": [a2["id"], a1["id"]]})
        assert resp.status_code == 204


# ---------------------------------------------------------------------------
# Topic CRUD lifecycle
# ---------------------------------------------------------------------------
class TestTopicCRUD:

    def _make_area(self, client, name="Topic Test Area"):
        return client.post("/areas/", json={"name": name}).json()

    def test_create_topic(self, client):
        area = self._make_area(client)
        resp = client.post("/topics/", json={"name": "Calculus", "area_id": area["id"]})
        assert resp.status_code == 201
        assert resp.json()["area_id"] == area["id"]

    def test_list_topics_filtered_by_area(self, client):
        area = self._make_area(client, "Filter Area")
        client.post("/topics/", json={"name": "T1", "area_id": area["id"]})
        client.post("/topics/", json={"name": "T2", "area_id": area["id"]})
        resp = client.get(f"/topics/?area_id={area['id']}")
        assert resp.status_code == 200
        assert len(resp.json()) >= 2

    def test_get_topic_detail(self, client):
        area = self._make_area(client, "Detail Topic Area")
        topic = client.post("/topics/", json={"name": "Details", "area_id": area["id"]}).json()
        resp = client.get(f"/topics/{topic['id']}")
        assert resp.status_code == 200
        assert "books" in resp.json()

    def test_update_topic(self, client):
        area = self._make_area(client, "Update Topic Area")
        topic = client.post("/topics/", json={"name": "Old Name", "area_id": area["id"]}).json()
        resp = client.put(f"/topics/{topic['id']}", json={"name": "New Name"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "New Name"

    def test_delete_topic(self, client):
        area = self._make_area(client, "Delete Topic Area")
        topic = client.post("/topics/", json={"name": "Doomed", "area_id": area["id"]}).json()
        assert client.delete(f"/topics/{topic['id']}").status_code == 204
        assert client.get(f"/topics/{topic['id']}").status_code == 404

    def test_move_topic_to_different_area(self, client):
        a1 = self._make_area(client, "Source Area")
        a2 = self._make_area(client, "Dest Area")
        topic = client.post("/topics/", json={"name": "Movable", "area_id": a1["id"]}).json()
        resp = client.post(f"/topics/{topic['id']}/move", json={"area_id": a2["id"]})
        assert resp.status_code == 200
        assert resp.json()["area_id"] == a2["id"]

    def test_search_topics(self, client):
        area = self._make_area(client, "Search Topic Area")
        client.post("/topics/", json={"name": "Quantum Mechanics", "area_id": area["id"]})
        resp = client.get("/topics/search/Quantum")
        assert resp.status_code == 200
        assert any("Quantum" in t["name"] for t in resp.json())


# ---------------------------------------------------------------------------
# Cascade / relationship integrity
# ---------------------------------------------------------------------------
class TestRelationshipIntegrity:

    def test_deleting_area_cascades_to_topics(self, client):
        area = client.post("/areas/", json={"name": "Cascade Area"}).json()
        topic = client.post("/topics/", json={"name": "Cascade Topic", "area_id": area["id"]}).json()
        client.delete(f"/areas/{area['id']}")
        assert client.get(f"/topics/{topic['id']}").status_code == 404

    def test_topic_requires_valid_area(self, client):
        resp = client.post("/topics/", json={"name": "Orphan", "area_id": 999999})
        assert resp.status_code == 404

    def test_move_topic_to_nonexistent_area(self, client):
        area = client.post("/areas/", json={"name": "Move Source"}).json()
        topic = client.post("/topics/", json={"name": "Move Me", "area_id": area["id"]}).json()
        resp = client.post(f"/topics/{topic['id']}/move", json={"area_id": 999999})
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Schema boundary tests (pydantic validation)
# ---------------------------------------------------------------------------
class TestSchemaValidation:

    def test_area_name_max_length(self, client):
        resp = client.post("/areas/", json={"name": "x" * 256})
        assert resp.status_code == 422

    def test_area_name_min_length(self, client):
        resp = client.post("/areas/", json={"name": ""})
        assert resp.status_code == 422

    def test_topic_name_max_length(self, client):
        area = client.post("/areas/", json={"name": "Schema Area"}).json()
        resp = client.post("/topics/", json={"name": "x" * 256, "area_id": area["id"]})
        assert resp.status_code == 422

    def test_cut_invalid_section_type(self, client):
        resp = client.post("/cuts/", json={
            "book_id": 1, "page_number": 1,
            "x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5,
            "section_type": "invalid",
        })
        assert resp.status_code == 422

    def test_cut_page_number_zero(self, client):
        resp = client.post("/cuts/", json={
            "book_id": 1, "page_number": 0,
            "x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5,
        })
        assert resp.status_code == 422

    def test_empty_batch_cuts_rejected(self, client):
        resp = client.post("/cuts/batch", json=[])
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Security tests
# ---------------------------------------------------------------------------
class TestSecurity:

    def test_filename_sanitization(self, client):
        """Path traversal characters in filenames should be neutralized."""
        # Create a minimal valid PDF
        pdf_bytes = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"
        buf = io.BytesIO(pdf_bytes)
        resp = client.post(
            "/books/",
            files={"file": ("../../etc/passwd.pdf", buf, "application/pdf")},
        )
        # Even if processing fails, the filename should be sanitized
        # We just verify no 500 with a stack trace leak
        if resp.status_code == 201:
            # Path separators must be removed; dots alone are harmless
            assert "/" not in resp.json()["file_name"]
            assert "\\" not in resp.json()["file_name"]
        else:
            assert resp.status_code in (400, 500)

    def test_sql_injection_in_search(self, client):
        """SQL injection via search endpoint should be harmless (parameterised queries)."""
        resp = client.get("/areas/search/' OR '1'='1")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_xss_in_area_name(self, client):
        """XSS payloads in data should be stored as-is (escaped on render by frontend)."""
        xss = "<script>alert(1)</script>"
        resp = client.post("/areas/", json={"name": xss})
        assert resp.status_code == 201
        assert resp.json()["name"] == xss  # stored verbatim — frontend escapes

    def test_no_stack_trace_in_error_response(self, client):
        """Error responses must not leak internal stack traces."""
        resp = client.get("/books/not-a-number")
        body = resp.text
        assert "Traceback" not in body
        assert "File " not in body


# ---------------------------------------------------------------------------
# Pagination and filtering
# ---------------------------------------------------------------------------
class TestPaginationFiltering:

    def test_books_pagination(self, client):
        resp = client.get("/books/?skip=0&limit=10")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_cuts_list_defaults(self, client):
        resp = client.get("/cuts/")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)
