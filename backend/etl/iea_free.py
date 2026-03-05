"""
OCEAN OF DATA — IEA Free Data Connector
Fetches CC-BY licensed data from the IEA's publicly available datasets.
Covers: EV sales, fuel economy, energy efficiency (2010–2024).
No API key required — uses IEA's public CC-BY CSV/JSON data.
"""
import csv
import io
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# IEA publicly available datasets (CC-BY)
IEA_DATASETS = {
    "gevo": {
        "url": "https://api.iea.org/evs?parameters=EV+sales&category=Historical&mode=Cars&csv=true",
        "alt_url": "https://api.iea.org/evs?parameters=EV+stock&category=Historical&mode=Cars&csv=true",
        "indicators": {
            "EV sales": ("Electric Vehicle Sales", "vehicles", "transport"),
            "EV stock": ("Electric Vehicle Stock", "vehicles", "transport"),
            "EV sales share": ("Electric Vehicle Sales Share", "%", "transport"),
            "EV stock share": ("Electric Vehicle Stock Share", "%", "transport"),
        },
        "category": "transport",
    },
}

# Alternative: scrape IEA Global EV Data Explorer
IEA_EV_API = "https://api.iea.org/evs"


class IEAFreeConnector(BaseConnector):
    SOURCE_NAME = "iea_free"
    SOURCE_DISPLAY = "IEA (CC-BY Data)"
    SOURCE_URL = "https://www.iea.org/data-and-statistics"
    SOURCE_LICENSE = "CC-BY-4.0"

    def fetch(self) -> list[dict]:
        """Fetch EV data from IEA Global EV Data Explorer API."""
        all_data = []
        client = httpx.Client(timeout=120, follow_redirects=True)

        queries = [
            {"parameters": "EV sales", "category": "Historical", "mode": "Cars"},
            {"parameters": "EV stock", "category": "Historical", "mode": "Cars"},
            {"parameters": "EV sales share", "category": "Historical", "mode": "Cars"},
            {"parameters": "EV stock share", "category": "Historical", "mode": "Cars"},
        ]

        for params in queries:
            param_name = params["parameters"]
            print(f"  [{self.SOURCE_NAME}] Fetching {param_name}...")
            try:
                resp = client.get(IEA_EV_API, params=params)
                resp.raise_for_status()
                data = resp.json()
                if isinstance(data, list):
                    for item in data:
                        item["_param"] = param_name
                    all_data.extend(data)
                    print(f"  [{self.SOURCE_NAME}] {param_name}: {len(data)} records")
                else:
                    print(f"  [{self.SOURCE_NAME}] {param_name}: unexpected format")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {param_name}: {e}")

                # Fallback: try CSV endpoint
                try:
                    params_csv = {**params, "csv": "true"}
                    resp = client.get(IEA_EV_API, params=params_csv)
                    if resp.status_code == 200:
                        reader = csv.DictReader(io.StringIO(resp.text))
                        rows = list(reader)
                        for r in rows:
                            r["_param"] = param_name
                        all_data.extend(rows)
                        print(f"  [{self.SOURCE_NAME}] {param_name} (CSV fallback): {len(rows)} records")
                except Exception:
                    pass

        client.close()
        return all_data

    def transform(self, raw_data: list[dict]) -> list[dict]:
        """Transform IEA EV data to unified format."""
        records = []
        indicator_map = {
            "EV sales": ("Electric Vehicle Sales", "vehicles", "transport"),
            "EV stock": ("Electric Vehicle Stock", "vehicles", "transport"),
            "EV sales share": ("EV Sales Share", "%", "transport"),
            "EV stock share": ("EV Stock Share", "%", "transport"),
        }

        for row in raw_data:
            param = row.get("_param", row.get("parameter", ""))
            if param not in indicator_map:
                continue

            name, unit, category = indicator_map[param]
            value = row.get("value", row.get("Value"))
            if value is None:
                continue

            region = row.get("region", row.get("Region", ""))
            year_str = row.get("year", row.get("Year", ""))

            if not region or not year_str:
                continue

            try:
                year = int(str(year_str)[:4])
                value = float(value)
            except (ValueError, TypeError):
                continue

            # Determine entity type
            if region in ("World", "Global"):
                entity_type = "world"
                iso = "WLD"
            elif region in ("Europe", "China", "USA", "Japan", "India", "Other"):
                entity_type = "country" if region not in ("Europe", "Other") else "continent"
                iso_map = {"China": "CHN", "USA": "USA", "Japan": "JPN", "India": "IND",
                           "Europe": "EUR", "Other": "OTH", "World": "WLD", "Global": "WLD"}
                iso = iso_map.get(region, region[:3].upper())
            else:
                entity_type = "country"
                iso = region[:3].upper()

            records.append({
                "category": category,
                "indicator_code": f"iea_{param.lower().replace(' ', '_')}",
                "indicator_name": name,
                "unit": unit,
                "description": f"{name} — Source: IEA Global EV Data Explorer",
                "entity_iso": iso,
                "entity_name": region,
                "entity_type": entity_type,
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
