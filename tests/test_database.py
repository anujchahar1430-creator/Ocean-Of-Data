"""
OCEAN OF DATA — Database Layer Tests
Tests for database operations: entities, indicators, datapoints, search, FTS.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import (
    upsert_entity, upsert_indicator, insert_datapoints_batch,
    search_indicators, get_entities, get_datapoints,
    get_categories, get_sources, get_stats, get_correlation_data,
    get_db, rebuild_fts
)


def test_upsert_entity(setup_test_db):
    """Upsert entity creates and returns ID."""
    with get_db() as conn:
        eid = upsert_entity("USA", "United States", "country", conn=conn)
        assert eid > 0
        # Upsert again should return same ID
        eid2 = upsert_entity("USA", "United States", "country", conn=conn)
        assert eid == eid2


def test_upsert_indicator(setup_test_db):
    """Upsert indicator creates and returns ID."""
    with get_db() as conn:
        iid = upsert_indicator(
            source="test", category="energy",
            indicator_code="test_1", indicator_name="Test Indicator",
            unit="TWh", conn=conn
        )
        assert iid > 0


def test_insert_datapoints(setup_test_db):
    """Batch insert datapoints."""
    with get_db() as conn:
        eid = upsert_entity("USA", "United States", conn=conn)
        iid = upsert_indicator("test", "energy", "test_1", "Test", conn=conn)
        rows = [(iid, eid, y, y * 100.0) for y in range(2000, 2010)]
        insert_datapoints_batch(rows, conn=conn)

    stats = get_stats()
    assert stats["datapoints"] >= 10


def test_search_indicators(sample_data):
    """FTS search finds indicators."""
    results = search_indicators("Oil")
    assert len(results) >= 1
    assert any("Oil" in r["indicator_name"] for r in results)

    results = search_indicators("CO2")
    assert len(results) >= 1


def test_search_indicators_with_filters(sample_data):
    """Search with source and category filters."""
    results = search_indicators("", source="test", category="energy")
    assert len(results) >= 1
    assert all(r["source"] == "test" for r in results)
    assert all(r["category"] == "energy" for r in results)


def test_get_entities(sample_data):
    """Get entities with filters."""
    all_entities = get_entities()
    assert len(all_entities) >= 3

    countries = get_entities(entity_type="country")
    assert len(countries) >= 2
    assert all(e["type"] == "country" for e in countries)

    world = get_entities(entity_type="world")
    assert len(world) >= 1


def test_get_datapoints(sample_data):
    """Get datapoints for comparison."""
    ids = sample_data
    results = get_datapoints(
        indicator_ids=[ids["indicators"]["oil"]],
        entity_ids=[ids["entities"]["usa"]],
        year_start=2000,
        year_end=2010,
    )
    assert len(results) > 0
    assert all(r["year"] >= 2000 and r["year"] <= 2010 for r in results)


def test_get_categories(sample_data):
    """Get all categories."""
    cats = get_categories()
    assert "energy" in cats
    assert "climate" in cats


def test_get_sources(sample_data):
    """Get all sources."""
    sources = get_sources()
    assert "test" in sources


def test_get_stats(sample_data):
    """Get database statistics."""
    stats = get_stats()
    assert stats["indicators"] >= 2
    assert stats["entities"] >= 3
    assert stats["datapoints"] > 0
    assert stats["sources"] >= 1


def test_correlation_data(sample_data):
    """Get paired data for correlation."""
    ids = sample_data
    pairs = get_correlation_data(
        indicator_id_x=ids["indicators"]["oil"],
        indicator_id_y=ids["indicators"]["co2"],
        entity_ids=[ids["entities"]["usa"]],
        year_start=2000,
        year_end=2023,
    )
    assert len(pairs) > 0
    assert all("value_x" in p and "value_y" in p for p in pairs)
