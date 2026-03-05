"""
OCEAN OF DATA — FAO FAOSTAT Connector
Fetches agriculture and food data from the FAO FAOSTAT API.
Covers: Food production, land use, agriculture trade (1961–2024).
No API key required.
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# FAOSTAT API domains and elements we want
FAO_DATASETS = {
    "QCL": {
        "name": "Crops and livestock products",
        "items": {
            "15": ("Wheat Production", "tonnes", "agriculture"),
            "27": ("Rice Production", "tonnes", "agriculture"),
            "56": ("Maize Production", "tonnes", "agriculture"),
            "236": ("Soybean Production", "tonnes", "agriculture"),
            "156": ("Sugar Cane Production", "tonnes", "agriculture"),
        },
        "element_code": "5510",  # Production
    },
    "RL": {
        "name": "Land use",
        "items": {
            "6600": ("Agricultural Land Area", "1000 ha", "agriculture"),
            "6601": ("Arable Land Area", "1000 ha", "agriculture"),
            "6602": ("Permanent Crops Area", "1000 ha", "agriculture"),
            "6610": ("Forest Land Area", "1000 ha", "environment"),
        },
        "element_code": "5110",  # Area
    },
    "FBS": {
        "name": "Food balances",
        "items": {
            "2501": ("Total Population (FAO est.)", "1000 persons", "demographics"),
            "2901": ("Food Supply (kcal/capita/day)", "kcal/capita/day", "agriculture"),
            "2903": ("Protein Supply (g/capita/day)", "g/capita/day", "agriculture"),
        },
        "element_code": "664", # Per capita
    },
}

FAO_API_BASE = "https://fenixservices.fao.org/faostat/api/v1/en/data"


class FAOConnector(BaseConnector):
    SOURCE_NAME = "fao"
    SOURCE_DISPLAY = "FAO FAOSTAT"
    SOURCE_URL = "https://www.fao.org/faostat"
    SOURCE_LICENSE = "CC-BY-NC-SA-3.0-IGO"

    def fetch(self) -> dict[str, list[dict]]:
        """Fetch data from FAOSTAT API."""
        results = {}
        client = httpx.Client(timeout=120, follow_redirects=True)

        for domain, ds in FAO_DATASETS.items():
            item_codes = list(ds["items"].keys())
            print(f"  [{self.SOURCE_NAME}] Fetching {domain} ({ds['name']})...")
            try:
                url = f"{FAO_API_BASE}/{domain}"
                # FAOSTAT API uses query parameters
                params = {
                    "area": "5000>",  # All countries
                    "item": ">".join(item_codes),
                    "element": ds["element_code"],
                    "year": ">".join(str(y) for y in range(1961, 2025)),
                    "show_codes": "true",
                    "show_unit": "true",
                    "show_flags": "false",
                    "null_values": "false",
                    "output_type": "objects",
                }
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                records = data.get("data", [])
                results[domain] = records
                print(f"  [{self.SOURCE_NAME}] {domain}: {len(records)} records")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {domain}: {e}")
                # Fallback: try bulk download
                try:
                    bulk_url = f"https://fenixservices.fao.org/faostat/api/v1/en/data/{domain}?area_cs=ISO3&show_codes=true&show_unit=true&output_type=objects&limit=50000"
                    resp = client.get(bulk_url)
                    if resp.status_code == 200:
                        data = resp.json()
                        results[domain] = data.get("data", [])
                        print(f"  [{self.SOURCE_NAME}] {domain} (fallback): {len(results[domain])} records")
                    else:
                        results[domain] = []
                except Exception:
                    results[domain] = []

        client.close()
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform FAOSTAT API response to unified format."""
        records = []
        for domain, rows in raw_data.items():
            if domain not in FAO_DATASETS:
                continue
            ds = FAO_DATASETS[domain]
            for row in rows:
                item_code = str(row.get("Item Code", row.get("item_code", "")))
                if item_code not in ds["items"]:
                    continue

                name, unit, category = ds["items"][item_code]
                value = row.get("Value", row.get("value"))
                if value is None:
                    continue

                area = row.get("Area", row.get("area", ""))
                area_code = row.get("Area Code (ISO3)", row.get("area_code", ""))
                year_str = row.get("Year", row.get("year", ""))

                if not area or not year_str:
                    continue

                # Skip aggregate regions
                if not area_code or len(str(area_code)) != 3:
                    continue

                try:
                    year = int(str(year_str)[:4])
                    value = float(value)
                except (ValueError, TypeError):
                    continue

                records.append({
                    "category": category,
                    "indicator_code": f"fao_{domain}_{item_code}",
                    "indicator_name": name,
                    "unit": unit,
                    "description": f"{name} — Source: FAO FAOSTAT ({ds['name']})",
                    "entity_iso": str(area_code),
                    "entity_name": area,
                    "entity_type": "country",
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
