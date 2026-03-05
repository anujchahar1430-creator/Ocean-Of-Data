"""
OCEAN OF DATA — US EIA API Connector
Fetches energy data from the US Energy Information Administration.
Covers: Oil, gas, coal, renewables, electricity — by country & US states (1949–2024).
Requires free API key from https://www.eia.gov/opendata/register.php
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.config import EIA_API_KEY
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# EIA API series we want to ingest
EIA_SERIES = {
    # International petroleum
    "INTL.57-1-WORL-TBPD.A": ("World Oil Production", "Thousand Barrels per Day", "energy"),
    "INTL.57-3-WORL-TBPD.A": ("World Oil Consumption", "Thousand Barrels per Day", "energy"),
    "INTL.26-1-WORL-TBPD.A": ("World Natural Gas Production", "Billion Cubic Feet", "energy"),
    "INTL.26-3-WORL-TBPD.A": ("World Natural Gas Consumption", "Billion Cubic Feet", "energy"),
    "INTL.7-1-WORL-TST.A":   ("World Coal Production", "Thousand Short Tons", "energy"),
    "INTL.7-2-WORL-TST.A":   ("World Coal Consumption", "Thousand Short Tons", "energy"),
    "INTL.2-2-WORL-BKWH.A":  ("World Electricity Net Generation", "Billion kWh", "energy"),
    "INTL.28-1-WORL-BKWH.A": ("World Nuclear Electricity", "Billion kWh", "energy"),
    "INTL.33-1-WORL-BKWH.A": ("World Hydroelectric Generation", "Billion kWh", "energy"),
    "INTL.116-1-WORL-BKWH.A": ("World Renewable Electricity", "Billion kWh", "energy"),
}

EIA_API_BASE = "https://api.eia.gov/v2"


class EIAConnector(BaseConnector):
    SOURCE_NAME = "eia"
    SOURCE_DISPLAY = "US Energy Information Administration"
    SOURCE_URL = "https://www.eia.gov/opendata"
    SOURCE_LICENSE = "Public Domain (US Government)"

    def __init__(self):
        if not EIA_API_KEY:
            print(f"  [{self.SOURCE_NAME}] ⚠ No API key set. Set EIA_API_KEY in .env")
            print(f"  [{self.SOURCE_NAME}] Get free key: https://www.eia.gov/opendata/register.php")

    def fetch(self) -> dict[str, list[dict]]:
        """Fetch data from EIA API v2."""
        if not EIA_API_KEY:
            print(f"  [{self.SOURCE_NAME}] Skipping — no API key")
            return {}

        results = {}
        client = httpx.Client(timeout=60, follow_redirects=True)

        for series_id, (name, unit, cat) in EIA_SERIES.items():
            print(f"  [{self.SOURCE_NAME}] Fetching {name}...")
            try:
                url = f"{EIA_API_BASE}/seriesid/{series_id}"
                params = {"api_key": EIA_API_KEY}
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

                series_data = data.get("response", {}).get("data", [])
                results[series_id] = series_data
                print(f"  [{self.SOURCE_NAME}] {name}: {len(series_data)} records")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {name}: {e}")
                results[series_id] = []

        client.close()
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform EIA API response."""
        records = []
        for series_id, rows in raw_data.items():
            if series_id not in EIA_SERIES:
                continue
            name, unit, category = EIA_SERIES[series_id]
            for row in rows:
                period = row.get("period", "")
                value = row.get("value")
                if value is None or period == "":
                    continue
                try:
                    year = int(str(period)[:4])
                    value = float(value)
                except (ValueError, TypeError):
                    continue

                records.append({
                    "category": category,
                    "indicator_code": f"eia_{series_id}",
                    "indicator_name": name,
                    "unit": unit,
                    "description": f"{name} — Source: US EIA",
                    "entity_iso": "WLD",
                    "entity_name": "World",
                    "entity_type": "world",
                    "parent_iso": None,
                    "continent": None,
                    "year": year,
                    "value": value,
                })
        return records

    def load(self, records: list[dict]):
        """Load records into the database."""
        if not records:
            return

        with get_db() as conn:
            entity_cache = {}
            indicator_cache = {}
            batch = []

            for rec in records:
                ekey = (rec["entity_iso"], rec["entity_type"])
                if ekey not in entity_cache:
                    entity_cache[ekey] = upsert_entity(
                        iso_code=rec["entity_iso"], name=rec["entity_name"],
                        entity_type=rec["entity_type"], conn=conn
                    )
                entity_id = entity_cache[ekey]

                ikey = rec["indicator_code"]
                if ikey not in indicator_cache:
                    indicator_cache[ikey] = upsert_indicator(
                        source=self.SOURCE_NAME, category=rec["category"],
                        indicator_code=rec["indicator_code"],
                        indicator_name=rec["indicator_name"],
                        unit=rec["unit"], description=rec["description"],
                        source_url=self.SOURCE_URL,
                        source_license=self.SOURCE_LICENSE,
                        last_updated=self.last_updated, conn=conn
                    )
                indicator_id = indicator_cache[ikey]

                batch.append((indicator_id, entity_id, rec["year"], rec["value"]))

            insert_datapoints_batch(batch, conn=conn)

        rebuild_fts()
