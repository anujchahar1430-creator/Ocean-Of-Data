"""
OCEAN OF DATA — WHO GHO Connector
Fetches health indicators from the WHO Global Health Observatory OData API.
Covers: Life expectancy, mortality, immunization, disease prevalence (1950–2024).
No API key required.
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# WHO GHO indicators we want to ingest (code → name, unit, category)
WHO_INDICATORS = {
    "WHOSIS_000001": ("Life expectancy at birth (both sexes)", "years", "health"),
    "WHOSIS_000015": ("Adult mortality rate (15-60, both sexes)", "per 1000", "health"),
    "MDG_0000000001": ("Infant mortality rate", "per 1000 live births", "health"),
    "WHS4_100":       ("Immunization coverage — DTP3 (%)", "%", "health"),
    "WHS4_543":       ("Immunization coverage — Measles (%)", "%", "health"),
    "WHS7_104":       ("Prevalence of obesity (BMI≥30)", "%", "health"),
    "WHS7_156":       ("Prevalence of raised blood pressure", "%", "health"),
    "NCD_BMI_30A":    ("Obesity among adults (BMI≥30)", "%", "health"),
    "GHED_CHEGDP_SHA2011": ("Health expenditure as % of GDP", "% of GDP", "health"),
    "MDG_0000000026": ("Maternal mortality ratio", "per 100,000 live births", "health"),
    "WHOSIS_000002": ("Healthy life expectancy at birth", "years", "health"),
    "WHS6_102":      ("Physicians density (per 10,000)", "per 10,000", "health"),
    "WHS6_104":      ("Nursing and midwifery density (per 10,000)", "per 10,000", "health"),
    "SA_0000001688": ("Total alcohol per capita consumption", "litres pure alcohol", "health"),
    "M_Est_smk_curr_std": ("Tobacco use prevalence", "%", "health"),
}

WHO_API_BASE = "https://ghoapi.azureedge.net/api"


class WHOConnector(BaseConnector):
    SOURCE_NAME = "who"
    SOURCE_DISPLAY = "World Health Organization"
    SOURCE_URL = "https://www.who.int/data/gho"
    SOURCE_LICENSE = "CC-BY-NC-SA-3.0-IGO"

    def fetch(self) -> dict[str, list[dict]]:
        """Fetch all indicators from WHO GHO API."""
        results = {}
        client = httpx.Client(timeout=60, follow_redirects=True)

        for code in WHO_INDICATORS:
            print(f"  [{self.SOURCE_NAME}] Fetching {code}...")
            try:
                url = f"{WHO_API_BASE}/{code}"
                params = {"$filter": "SpatialDimType eq 'COUNTRY'"}
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                records = data.get("value", [])
                results[code] = records
                print(f"  [{self.SOURCE_NAME}] {code}: {len(records)} records")
            except Exception as e:
                print(f"  [{self.SOURCE_NAME}] Error fetching {code}: {e}")
                results[code] = []

        client.close()
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform WHO GHO API response to unified format."""
        records = []
        for code, rows in raw_data.items():
            if code not in WHO_INDICATORS:
                continue
            name, unit, category = WHO_INDICATORS[code]
            for row in rows:
                value = row.get("NumericValue")
                if value is None:
                    continue

                country_code = row.get("SpatialDim", "")
                year_str = row.get("TimeDim", "")
                if not country_code or not year_str:
                    continue

                # Filter for "Both sexes" or "BTSX" when sex dimension exists
                dim1 = row.get("Dim1", "")
                if dim1 and dim1 not in ("BTSX", "TOTAL", ""):
                    continue

                try:
                    year = int(str(year_str)[:4])
                    value = float(value)
                except (ValueError, TypeError):
                    continue

                records.append({
                    "category": category,
                    "indicator_code": f"who_{code}",
                    "indicator_name": name,
                    "unit": unit,
                    "description": f"{name} — Source: WHO Global Health Observatory",
                    "entity_iso": country_code,
                    "entity_name": country_code,  # Will be resolved to name via upsert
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
