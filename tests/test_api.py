"""
OCEAN OF DATA — API Tests
Tests for all FastAPI endpoints.
"""
import json


def test_health(client, sample_data):
    """Health check endpoint."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert "stats" in data


def test_stats(client, sample_data):
    """Stats endpoint returns correct counts."""
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["indicators"] >= 2
    assert data["entities"] >= 3
    assert data["datapoints"] > 0
    assert data["sources"] >= 1


def test_sources(client, sample_data):
    """Sources endpoint returns source info."""
    resp = client.get("/api/sources")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, dict)
    assert len(data) > 0


def test_indicators_search(client, sample_data):
    """Search indicators by keyword."""
    resp = client.get("/api/indicators?q=oil")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert any("Oil" in i["indicator_name"] for i in data)


def test_indicators_no_query(client, sample_data):
    """List all indicators without query."""
    resp = client.get("/api/indicators")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2


def test_categories(client, sample_data):
    """Categories endpoint."""
    resp = client.get("/api/categories")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert "energy" in data or "climate" in data


def test_entities(client, sample_data):
    """Get entities."""
    resp = client.get("/api/entities")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 3


def test_entities_filter_type(client, sample_data):
    """Filter entities by type."""
    resp = client.get("/api/entities?type=country")
    assert resp.status_code == 200
    data = resp.json()
    assert all(e["type"] == "country" for e in data)


def test_compare(client, sample_data):
    """Core comparison endpoint."""
    ids = sample_data
    resp = client.post("/api/compare", json={
        "indicator_ids": [ids["indicators"]["oil"]],
        "entity_ids": [ids["entities"]["usa"], ids["entities"]["gbr"]],
        "year_start": 2000,
        "year_end": 2023,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) > 0
    assert all(d["year"] >= 2000 and d["year"] <= 2023 for d in data)


def test_compare_validation(client, sample_data):
    """Compare endpoint rejects empty input."""
    resp = client.post("/api/compare", json={
        "indicator_ids": [],
        "entity_ids": [1],
    })
    assert resp.status_code == 400


def test_correlate(client, sample_data):
    """Correlation endpoint calculates Pearson r."""
    ids = sample_data
    resp = client.post("/api/correlate", json={
        "indicator_id_x": ids["indicators"]["oil"],
        "indicator_id_y": ids["indicators"]["co2"],
        "entity_ids": [ids["entities"]["usa"]],
        "year_start": 2000,
        "year_end": 2023,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "r_value" in data
    assert "r_squared" in data
    assert "interpretation" in data
    assert "n_points" in data
    assert data["n_points"] > 0
    assert -1.0 <= data["r_value"] <= 1.0


def test_save_and_list_queries(client, sample_data):
    """Save and list queries."""
    # Save
    resp = client.post("/api/queries", json={
        "title": "Test Query",
        "description": "A test",
        "config": {"indicator_ids": [1], "entity_ids": [1]},
        "is_public": True,
    })
    assert resp.status_code == 200
    saved = resp.json()
    assert saved["title"] == "Test Query"
    assert saved["id"]

    # List
    resp = client.get("/api/queries")
    assert resp.status_code == 200
    queries = resp.json()
    assert len(queries) >= 1
    assert any(q["title"] == "Test Query" for q in queries)

    # Get by ID
    resp = client.get(f"/api/queries/{saved['id']}")
    assert resp.status_code == 200
    q = resp.json()
    assert q["title"] == "Test Query"


def test_like_query(client, sample_data):
    """Like a saved query."""
    # First save one
    resp = client.post("/api/queries", json={
        "title": "Likeable Query",
        "config": {"test": True},
    })
    qid = resp.json()["id"]

    # Like it
    resp = client.post(f"/api/queries/{qid}/like")
    assert resp.status_code == 200

    # Check likes increased
    resp = client.get(f"/api/queries/{qid}")
    assert resp.json()["likes"] >= 1


def test_query_not_found(client, sample_data):
    """404 for missing query."""
    resp = client.get("/api/queries/nonexistent")
    assert resp.status_code == 404
