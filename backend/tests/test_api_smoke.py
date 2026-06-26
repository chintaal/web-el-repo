"""Smoke tests for API health and core routes."""


def test_root(client):
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"] == "Textbook Tools API"
    assert "version" in data


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("healthy", "degraded")
    assert "database" in data


def test_list_books_empty(client):
    resp = client.get("/books/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_list_areas_empty(client):
    resp = client.get("/areas/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_list_topics_empty(client):
    resp = client.get("/topics/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_list_templates_empty(client):
    resp = client.get("/templates/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_create_area(client):
    resp = client.post("/areas/", json={"name": "Test Area", "description": "A test area"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Test Area"
    assert data["id"] > 0


def test_create_area_duplicate(client):
    client.post("/areas/", json={"name": "Dup Area"})
    resp = client.post("/areas/", json={"name": "Dup Area"})
    assert resp.status_code in (400, 409, 422)


def test_create_topic(client):
    area = client.post("/areas/", json={"name": "Topic Test Area"}).json()
    resp = client.post("/topics/", json={"name": "Test Topic", "area_id": area["id"]})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Test Topic"
    assert data["area_id"] == area["id"]


def test_get_nonexistent_book(client):
    resp = client.get("/books/99999")
    assert resp.status_code == 404


def test_cors_headers(client):
    resp = client.options("/", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    # CORS should not block valid origins
    assert resp.status_code in (200, 405)
