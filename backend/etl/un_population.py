"""
OCEAN OF DATA — UN Population Division Connector
Fetches demographic data from the UN World Population Prospects API.
Covers: Population, fertility, urbanization, age structure (1950–2024).
No API key required.
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# UN Population indicators we want
UN_INDICATORS = {
    "47": ("Total Population (UN)", "thousands", "demographics", "TPopulation1Jan"),
    "48": ("Male Population", "thousands", "demographics", "TPopulationMale1Jan"),
    "49": ("Female Population", "thousands", "demographics", "TPopulationFemale1Jan"),
    "19": ("Total Fertility Rate", "children per woman", "demographics", "TFR"),
    "54": ("Population Growth Rate (UN)", "% per year", "demographics", "PopGrowthRate"),
    "67": ("Median Age", "years", "demographics", "MedianAgePop"),
    "72": ("Population Density", "per km²", "demographics", "PopDensity"),
    "65": ("Life Expectancy at Birth (UN)", "years", "health", "LEx"),
    "69": ("Infant Mortality Rate (UN)", "per 1000", "health", "IMR"),
    "41": ("Net Migration Rate", "per 1000", "demographics", "CNMR"),
    "55": ("Natural Change Rate", "per 1000", "demographics", "NatIncr"),
    "57": ("Crude Birth Rate", "per 1000", "demographics", "CBR"),
    "60": ("Crude Death Rate", "per 1000", "demographics", "CDR"),
}

UN_API_BASE = "https://population.un.org/dataportalapi/api/v1"


class UNPopulationConnector(BaseConnector):
    SOURCE_NAME = "un_population"
    SOURCE_DISPLAY = "UN Population Division"
    SOURCE_URL = "https://population.un.org"
    SOURCE_LICENSE = "Public Domain"

    def fetch(self) -> dict[str, list[dict]]:
        """Fetch data from UN Population API."""
        results = {}
        client = httpx.Client(timeout=120, follow_redirects=True)

        for ind_id, (name, unit, cat, code) in UN_INDICATORS.items():
            print(f"  [{self.SOURCE_NAME}] Fetching {name}...")
            all_data = []
            page = 1

            try:
                while True:
                    url = f"{UN_API_BASE}/data/indicators/{ind_id}"
                    params = {
                        "startYear": 1950,
                        "endYear": 2024,
                        "variant": "Median",
                        "pageNumber": page,
                        "pageSize": 1000,
                    }
                    resp = client.get(url, params=params)
                    resp.raise_for_status()
                    data = resp.json()

                    records = data.get("data", [])
                    if not records:
                        break

                    all_data.extend(records)

                    # Check pagination
                    total_pages = data.get("totalPages", 1)
                    if page >= total_pages:
                        break
                    page += 1

                results[ind_id] = all_data
                print(f"  [{self.SOURCE_NAME}] {name}: {len(all_data)} records")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {name}: {e}")
                results[ind_id] = []

        client.close()
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform UN Population API response to unified format."""
        records = []
        for ind_id, rows in raw_data.items():
            if ind_id not in UN_INDICATORS:
                continue
            name, unit, category, code = UN_INDICATORS[ind_id]
            for row in rows:
                value = row.get("value")
                if value is None:
                    continue

                iso = row.get("iso3", "")
                location = row.get("location", "")
                year_val = row.get("timeLabel", row.get("year", ""))
                loc_type = row.get("locationType", "")

                if not location or not year_val:
                    continue

                # Only take country-level and world
                if loc_type and loc_type not in ("Country/Area", "World"):
                    entity_type = "continent" if "region" in str(loc_type).lower() else "country"
                    if loc_type not in ("Country/Area", "World", "Region"):
                        continue
                else:
                    entity_type = "world" if location == "World" else "country"

                if location == "World":
                    entity_type = "world"
                    iso = iso or "WLD"

                try:
                    year = int(str(year_val)[:4])
                    value = float(value)
                except (ValueError, TypeError):
                    continue

                records.append({
                    "category": category,
                    "indicator_code": f"un_{code}",
                    "indicator_name": name,
                    "unit": unit,
                    "description": f"{name} — Source: UN World Population Prospects",
                    "entity_iso": iso if iso else location[:3].upper(),
                    "entity_name": location,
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
