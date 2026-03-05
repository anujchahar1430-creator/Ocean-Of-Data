"""
OCEAN OF DATA — ETL Connector Tests
Tests transform methods with mock data (no network calls).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_owid_transform(setup_test_db):
    """OWID connector transforms CSV rows correctly."""
    from backend.etl.owid import OWIDConnector

    connector = OWIDConnector()
    # Simulate fetched CSV data
    mock_data = {
        "energy": [
            {"iso_code": "USA", "country": "United States", "year": "2020",
             "primary_energy_consumption": "90000", "oil_consumption": "35000"},
            {"iso_code": "GBR", "country": "United Kingdom", "year": "2020",
             "primary_energy_consumption": "7000"},
            {"iso_code": "", "country": "World", "year": "2020",
             "primary_energy_consumption": "580000"},
        ],
    }

    records = connector.transform(mock_data)
    assert len(records) >= 3

    usa_records = [r for r in records if r["entity_iso"] == "USA"]
    assert len(usa_records) >= 1
    assert usa_records[0]["entity_type"] == "country"
    assert usa_records[0]["category"] == "energy"

    world_records = [r for r in records if r["entity_name"] == "World"]
    assert len(world_records) >= 1
    assert world_records[0]["entity_type"] == "world"


def test_world_bank_transform(setup_test_db):
    """World Bank connector transforms API response correctly."""
    from backend.etl.world_bank import WorldBankConnector

    connector = WorldBankConnector()
    mock_data = {
        "NY.GDP.MKTP.CD": [
            {"country": {"id": "USA", "value": "United States"}, "date": "2020", "value": 21400000000000},
            {"country": {"id": "GBR", "value": "United Kingdom"}, "date": "2020", "value": 2700000000000},
            {"country": {"id": "1A", "value": "Arab World"}, "date": "2020", "value": None},  # Skip
        ],
    }

    records = connector.transform(mock_data)
    assert len(records) == 2
    assert records[0]["entity_iso"] == "USA"
    assert records[0]["indicator_name"] == "GDP (current US$)"
    assert records[0]["value"] == 21400000000000


def test_eia_transform(setup_test_db):
    """EIA connector transforms API response."""
    from backend.etl.eia import EIAConnector

    connector = EIAConnector()
    mock_data = {
        "INTL.57-1-WORL-TBPD.A": [
            {"period": "2020", "value": 95000},
            {"period": "2019", "value": 100000},
            {"period": "", "value": None},  # Should skip
        ],
    }

    records = connector.transform(mock_data)
    assert len(records) == 2
    assert records[0]["entity_type"] == "world"
    assert records[0]["category"] == "energy"


def test_imf_transform(setup_test_db):
    """IMF connector transforms DataMapper response."""
    from backend.etl.imf import IMFConnector

    connector = IMFConnector()
    mock_data = {
        "NGDPD": {
            "USA": {"2020": 21400.0, "2021": 23000.0, "2030": 30000.0},  # 2030 should be skipped
            "GBR": {"2020": 2700.0},
            "AA": {"2020": 1000.0},  # Too short ISO, should skip
        },
    }

    records = connector.transform(mock_data)
    assert len(records) == 3  # USA 2020, USA 2021, GBR 2020
    assert all(r["year"] <= 2024 for r in records)


def test_who_transform(setup_test_db):
    """WHO connector transforms GHO response."""
    from backend.etl.who import WHOConnector

    connector = WHOConnector()
    mock_data = {
        "WHOSIS_000001": [
            {"SpatialDim": "USA", "TimeDim": "2020", "NumericValue": 78.5, "Dim1": "BTSX"},
            {"SpatialDim": "GBR", "TimeDim": "2020", "NumericValue": 81.0, "Dim1": "BTSX"},
            {"SpatialDim": "GBR", "TimeDim": "2020", "NumericValue": 83.5, "Dim1": "FMLE"},  # Skip female-only
        ],
    }

    records = connector.transform(mock_data)
    assert len(records) == 2
    assert records[0]["indicator_name"] == "Life expectancy at birth (both sexes)"


def test_noaa_transform(setup_test_db):
    """NOAA connector transforms CSV data."""
    from backend.etl.noaa import NOAAConnector

    connector = NOAAConnector()
    # Simulate CSV with header lines
    mock_csv = "skip\n" * 4 + "2020,1.20\n2021,1.30\n"
    mock_data = {"global_temp": mock_csv}

    records = connector.transform(mock_data)
    assert len(records) == 2
    assert records[0]["year"] == 2020
    assert records[0]["value"] == 1.20
    assert records[0]["entity_type"] == "world"


def test_base_connector_interface(setup_test_db):
    """BaseConnector ABC is properly defined."""
    from backend.etl.base_connector import BaseConnector
    import inspect

    assert inspect.isabstract(BaseConnector)
    abstract_methods = {m for m in BaseConnector.__abstractmethods__}
    assert "fetch" in abstract_methods
    assert "transform" in abstract_methods
    assert "load" in abstract_methods
