"""
OCEAN OF DATA — NOAA Climate Connector
Fetches climate data from NOAA's public datasets.
Covers: Global temperature anomalies, CO2 concentration, sea level (1880–2024).
Uses publicly available CSV data (no API key required for these specific datasets).
"""
import csv
import io
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# NOAA public datasets (CSV endpoints)
NOAA_DATASETS = {
    "global_temp": {
        "url": "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/land_ocean/ann/12/1880-2024/data.csv",
        "indicator_code": "noaa_global_temp_anomaly",
        "indicator_name": "Global Temperature Anomaly",
        "unit": "°C",
        "category": "climate",
        "description": "Global land and ocean temperature anomaly relative to 20th century average — Source: NOAA NCEI",
        "skip_lines": 4,
        "year_col": 0,
        "value_col": 1,
    },
    "co2_mauna_loa": {
        "url": "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.csv",
        "indicator_code": "noaa_co2_mlo",
        "indicator_name": "Atmospheric CO2 (Mauna Loa)",
        "unit": "ppm",
        "category": "climate",
        "description": "Annual mean CO2 concentration at Mauna Loa Observatory — Source: NOAA GML",
        "skip_lines": 57,
        "year_col": 0,
        "value_col": 1,
    },
    "co2_global": {
        "url": "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_gl.csv",
        "indicator_code": "noaa_co2_global",
        "indicator_name": "Atmospheric CO2 (Global Mean)",
        "unit": "ppm",
        "category": "climate",
        "description": "Annual global mean CO2 concentration — Source: NOAA GML",
        "skip_lines": 57,
        "year_col": 0,
        "value_col": 1,
    },
}

# Arctic sea ice data from NSIDC (via NOAA)
SEA_ICE_DATASETS = {
    "arctic_ice_extent": {
        "url": "https://noaadata.apps.nsidc.org/NOAA/G02135/seaice_analysis/Sea_Ice_Index_Monthly_Data_by_Year_G02135_v3.0.xlsx",
        "indicator_code": "noaa_arctic_sea_ice",
        "indicator_name": "Arctic Sea Ice Extent (September min)",
        "unit": "million km²",
        "category": "climate",
    },
}


class NOAAConnector(BaseConnector):
    SOURCE_NAME = "noaa"
    SOURCE_DISPLAY = "NOAA National Centers for Environmental Information"
    SOURCE_URL = "https://www.ncei.noaa.gov"
    SOURCE_LICENSE = "Public Domain (US Government)"

    def fetch(self) -> dict[str, list]:
        """Fetch climate CSV data from NOAA."""
        results = {}
        client = httpx.Client(timeout=120, follow_redirects=True)

        for key, ds in NOAA_DATASETS.items():
            print(f"  [{self.SOURCE_NAME}] Downloading {key}...")
            try:
                resp = client.get(ds["url"])
                resp.raise_for_status()
                results[key] = resp.text
                print(f"  [{self.SOURCE_NAME}] {key}: downloaded")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {key}: {e}")
                results[key] = ""

        client.close()
        return results

    def transform(self, raw_data: dict[str, str]) -> list[dict]:
        """Transform NOAA CSV data to unified format."""
        records = []
        for key, text in raw_data.items():
            if not text or key not in NOAA_DATASETS:
                continue
            ds = NOAA_DATASETS[key]
            lines = text.strip().split("\n")

            # Skip header/comment lines
            data_lines = lines[ds["skip_lines"]:]
            for line in data_lines:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(",")
                if len(parts) <= max(ds["year_col"], ds["value_col"]):
                    continue
                try:
                    year_raw = parts[ds["year_col"]].strip()
                    year = int(str(year_raw)[:4])
                    value = float(parts[ds["value_col"]].strip())
                except (ValueError, IndexError):
                    continue

                records.append({
                    "category": ds["category"],
                    "indicator_code": ds["indicator_code"],
                    "indicator_name": ds["indicator_name"],
                    "unit": ds["unit"],
                    "description": ds["description"],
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
