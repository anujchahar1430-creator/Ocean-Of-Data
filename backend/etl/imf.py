"""
OCEAN OF DATA — IMF World Economic Outlook Connector
Fetches macroeconomic data from the IMF DataMapper API.
Covers: GDP projections, inflation, debt, unemployment (1980–2024).
No API key required.
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# IMF WEO indicators (code → name, unit, category)
IMF_INDICATORS = {
    "NGDPD":    ("GDP (current prices, USD)", "billions USD", "economy"),
    "NGDPDPC":  ("GDP per Capita (current prices)", "USD", "economy"),
    "NGDP_RPCH": ("Real GDP Growth Rate", "% change", "economy"),
    "PCPIPCH":  ("Inflation Rate (CPI)", "% change", "economy"),
    "GGXWDG_NGDP": ("Government Gross Debt (% of GDP)", "% of GDP", "economy"),
    "BCA_NGDPD": ("Current Account Balance (% of GDP)", "% of GDP", "economy"),
    "LUR":      ("Unemployment Rate (IMF)", "% of labor force", "economy"),
    "LP":       ("Population (IMF)", "millions", "demographics"),
    "GGR_NGDP": ("Government Revenue (% of GDP)", "% of GDP", "economy"),
    "GGX_NGDP": ("Government Expenditure (% of GDP)", "% of GDP", "economy"),
    "PPPSH":    ("Share of World GDP (PPP)", "%", "economy"),
    "NID_NGDP": ("Total Investment (% of GDP)", "% of GDP", "economy"),
}

IMF_API_BASE = "https://www.imf.org/external/datamapper/api/v1"


class IMFConnector(BaseConnector):
    SOURCE_NAME = "imf"
    SOURCE_DISPLAY = "International Monetary Fund"
    SOURCE_URL = "https://www.imf.org/en/Data"
    SOURCE_LICENSE = "IMF Copyright (free for non-commercial)"

    def fetch(self) -> dict[str, dict]:
        """Fetch data from IMF DataMapper API."""
        results = {}
        client = httpx.Client(timeout=120, follow_redirects=True)

        for code in IMF_INDICATORS:
            print(f"  [{self.SOURCE_NAME}] Fetching {code}...")
            try:
                url = f"{IMF_API_BASE}/{code}"
                resp = client.get(url)
                resp.raise_for_status()
                data = resp.json()
                # Structure: {"values": {"INDICATOR": {"COUNTRY_ISO": {"year": value}}}}
                indicator_data = data.get("values", {}).get(code, {})
                results[code] = indicator_data
                country_count = len(indicator_data)
                print(f"  [{self.SOURCE_NAME}] {code}: {country_count} countries")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {code}: {e}")
                results[code] = {}

        client.close()
        return results

    def transform(self, raw_data: dict[str, dict]) -> list[dict]:
        """Transform IMF DataMapper response to unified format."""
        records = []
        for code, country_data in raw_data.items():
            if code not in IMF_INDICATORS:
                continue
            name, unit, category = IMF_INDICATORS[code]

            for iso, year_values in country_data.items():
                if not isinstance(year_values, dict):
                    continue

                # Skip aggregate codes
                if len(iso) != 3:
                    continue

                for year_str, value in year_values.items():
                    if value is None:
                        continue
                    try:
                        year = int(year_str)
                        value = float(value)
                    except (ValueError, TypeError):
                        continue

                    # Skip future projections
                    if year > 2024:
                        continue

                    records.append({
                        "category": category,
                        "indicator_code": f"imf_{code}",
                        "indicator_name": name,
                        "unit": unit,
                        "description": f"{name} — Source: IMF World Economic Outlook",
                        "entity_iso": iso,
                        "entity_name": iso,  # Will be resolved via upsert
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
