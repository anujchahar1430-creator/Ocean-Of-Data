"""
OCEAN OF DATA — Ember Energy Connector
Fetches electricity and carbon intensity data from Ember's public GitHub data.
Covers: Electricity generation by source, carbon intensity by country (2000–2024).
No API key required — CC-BY-4.0 license.
"""
import csv
import io
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# Ember's public yearly electricity data CSV
EMBER_URL = "https://ember-energy.org/data/yearly-electricity-data.csv"

# Columns we want to extract as indicators (column_name → indicator_name, unit, category)
EMBER_INDICATORS = {
    "Electricity demand - TWh":          ("Electricity Demand", "TWh", "energy"),
    "Electricity generation - TWh":      ("Electricity Generation", "TWh", "energy"),
    "Coal - TWh":                        ("Coal Electricity", "TWh", "energy"),
    "Gas - TWh":                         ("Gas Electricity", "TWh", "energy"),
    "Hydro - TWh":                       ("Hydroelectric Generation", "TWh", "energy"),
    "Nuclear - TWh":                     ("Nuclear Electricity", "TWh", "energy"),
    "Solar - TWh":                       ("Solar Electricity", "TWh", "energy"),
    "Wind - TWh":                        ("Wind Electricity", "TWh", "energy"),
    "Bioenergy - TWh":                   ("Bioenergy Electricity", "TWh", "energy"),
    "Other renewables - TWh":            ("Other Renewable Electricity", "TWh", "energy"),
    "Clean - %":                         ("Clean Electricity Share", "%", "energy"),
    "Fossil - %":                        ("Fossil Electricity Share", "%", "energy"),
    "Renewables - %":                    ("Renewable Electricity Share", "%", "energy"),
    "Coal - %":                          ("Coal Electricity Share", "%", "energy"),
    "Gas - %":                           ("Gas Electricity Share", "%", "energy"),
    "CO2 intensity - gCO2/kWh":          ("Carbon Intensity of Electricity", "gCO2/kWh", "climate"),
}


class EmberConnector(BaseConnector):
    SOURCE_NAME = "ember"
    SOURCE_DISPLAY = "Ember"
    SOURCE_URL = "https://ember-energy.org"
    SOURCE_LICENSE = "CC-BY-4.0"

    def fetch(self) -> list[dict]:
        """Download Ember yearly electricity CSV."""
        print(f"  [{self.SOURCE_NAME}] Downloading yearly electricity data...")
        client = httpx.Client(timeout=120, follow_redirects=True)
        try:
            resp = client.get(EMBER_URL)
            resp.raise_for_status()
            reader = csv.DictReader(io.StringIO(resp.text))
            rows = list(reader)
            print(f"  [{self.SOURCE_NAME}] Downloaded {len(rows)} rows")
            return rows
        except Exception as e:
            print(f"  [{self.SOURCE_NAME}] Error: {e}")
            # Fallback: try GitHub raw
            fallback = "https://raw.githubusercontent.com/ember-climate/data-pipeline/main/output/yearly_full_release_long_format.csv"
            try:
                print(f"  [{self.SOURCE_NAME}] Trying fallback URL...")
                resp = client.get(fallback)
                resp.raise_for_status()
                reader = csv.DictReader(io.StringIO(resp.text))
                rows = list(reader)
                print(f"  [{self.SOURCE_NAME}] Fallback: {len(rows)} rows")
                return rows
            except Exception as e2:
                print(f"  [{self.SOURCE_NAME}] Fallback also failed: {e2}")
                return []
        finally:
            client.close()

    def transform(self, raw_data: list[dict]) -> list[dict]:
        """Transform Ember CSV to unified format."""
        records = []
        for row in raw_data:
            country = row.get("Country/area", row.get("Area", ""))
            iso = row.get("Country code", row.get("Area code", ""))
            year_str = row.get("Year", "")

            if not country or not year_str:
                continue
            try:
                year = int(year_str)
            except ValueError:
                continue

            # Determine entity type
            if country in ("World", "OECD", "Non-OECD"):
                entity_type = "world" if country == "World" else "continent"
                iso = iso or country[:3].upper()
            else:
                entity_type = "country"
                iso = iso or country[:3].upper()

            # Check each indicator column
            variable = row.get("Variable", "")
            unit_raw = row.get("Unit", "")
            value_str = row.get("Value", "")

            # Long format handling
            if variable and value_str:
                col_key = f"{variable} - {unit_raw}" if unit_raw else variable
                if col_key in EMBER_INDICATORS:
                    try:
                        value = float(value_str)
                    except (ValueError, TypeError):
                        continue
                    name, unit, category = EMBER_INDICATORS[col_key]
                    records.append({
                        "category": category,
                        "indicator_code": f"ember_{col_key.lower().replace(' ', '_').replace('-', '').replace('%','pct')}",
                        "indicator_name": name,
                        "unit": unit,
                        "description": f"{name} — Source: Ember Global Electricity Review",
                        "entity_iso": iso,
                        "entity_name": country,
                        "entity_type": entity_type,
                        "parent_iso": None,
                        "continent": None,
                        "year": year,
                        "value": value,
                    })
            else:
                # Wide format: check each column
                for col_key, (name, unit, category) in EMBER_INDICATORS.items():
                    val_str = row.get(col_key, "")
                    if not val_str:
                        continue
                    try:
                        value = float(val_str)
                    except (ValueError, TypeError):
                        continue
                    records.append({
                        "category": category,
                        "indicator_code": f"ember_{col_key.lower().replace(' ', '_').replace('-', '').replace('%','pct')}",
                        "indicator_name": name,
                        "unit": unit,
                        "description": f"{name} — Source: Ember Global Electricity Review",
                        "entity_iso": iso,
                        "entity_name": country,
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
