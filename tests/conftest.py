"""
OCEAN OF DATA — Test Fixtures
Shared test fixtures for the entire test suite.
"""
import os
import sys
import pytest
import tempfile

# Ensure the project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Override DB path BEFORE importing anything from backend
_test_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["OOD_DB_PATH"] = _test_db.name
_test_db.close()

from backend.database import init_db, get_db, upsert_entity, upsert_indicator, insert_datapoints_batch, rebuild_fts


@pytest.fixture(autouse=True)
def setup_test_db():
    """Create a fresh test database for each test."""
    os.environ["OOD_DB_PATH"] = tempfile.mktemp(suffix=".db")
    from backend import config
    config.DB_PATH = os.environ["OOD_DB_PATH"]
    init_db()
    yield
    try:
        os.unlink(os.environ["OOD_DB_PATH"])
    except OSError:
        pass


@pytest.fixture
def sample_data():
    """Insert sample entities, indicators, and datapoints."""
    from backend import config
    from backend.database import get_db as _get_db

    with _get_db() as conn:
        # Entities
        e1 = upsert_entity("USA", "United States", "country", conn=conn)
        e2 = upsert_entity("GBR", "United Kingdom", "country", conn=conn)
        e3 = upsert_entity("WLD", "World", "world", conn=conn)

        # Indicators
        i1 = upsert_indicator(
            source="test", category="energy", indicator_code="test_oil",
            indicator_name="Oil Consumption", unit="TWh", conn=conn
        )
        i2 = upsert_indicator(
            source="test", category="climate", indicator_code="test_co2",
            indicator_name="CO2 Emissions", unit="Mt", conn=conn
        )

        # Datapoints
        rows = []
        for year in range(2000, 2024):
            rows.append((i1, e1, year, 1000 + year * 10))
            rows.append((i1, e2, year, 500 + year * 5))
            rows.append((i2, e1, year, 5000 - year * 2))
            rows.append((i2, e2, year, 400 - year * 0.5))
            rows.append((i1, e3, year, 15000 + year * 100))
        insert_datapoints_batch(rows, conn=conn)

    rebuild_fts()

    return {
        "entities": {"usa": e1, "gbr": e2, "world": e3},
        "indicators": {"oil": i1, "co2": i2},
    }


@pytest.fixture
def client(setup_test_db):
    """FastAPI test client."""
    from fastapi.testclient import TestClient
    from backend.main import app
    return TestClient(app)
