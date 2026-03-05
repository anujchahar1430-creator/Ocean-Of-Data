"""
OCEAN OF DATA — Our World in Data Connector
Fetches CSV datasets from OWID's GitHub repos.
Richest free source: energy, CO2, population, health, economy (1900–2024).
"""
import csv
import io
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts


# ── OWID datasets we want to ingest ─────────────────────────
OWID_DATASETS = {
    "energy": {
        "url": "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
        "category": "energy",
        "indicators": {
            "primary_energy_consumption":    ("Primary Energy Consumption", "TWh"),
            "oil_consumption":               ("Oil Consumption", "TWh"),
            "gas_consumption":               ("Gas Consumption", "TWh"),
            "coal_consumption":              ("Coal Consumption", "TWh"),
            "nuclear_consumption":           ("Nuclear Consumption", "TWh"),
            "hydro_consumption":             ("Hydropower Consumption", "TWh"),
            "solar_consumption":             ("Solar Consumption", "TWh"),
            "wind_consumption":              ("Wind Consumption", "TWh"),
            "renewables_consumption":        ("Renewables Consumption", "TWh"),
            "biofuel_consumption":           ("Biofuel Consumption", "TWh"),
            "fossil_fuel_consumption":       ("Fossil Fuel Consumption", "TWh"),
            "electricity_generation":        ("Electricity Generation", "TWh"),
            "oil_production":                ("Oil Production", "TWh"),
            "gas_production":                ("Gas Production", "TWh"),
            "coal_production":               ("Coal Production", "TWh"),
            "renewables_share_energy":       ("Renewables Share of Energy", "%"),
            "fossil_share_energy":           ("Fossil Fuel Share of Energy", "%"),
            "carbon_intensity_elec":         ("Carbon Intensity of Electricity", "gCO2/kWh"),
            "energy_per_capita":             ("Energy per Capita", "kWh"),
            "oil_elec_per_capita":           ("Oil Electricity per Capita", "kWh"),
            "per_capita_electricity":        ("Electricity per Capita", "kWh"),
            "electricity_demand":            ("Electricity Demand", "TWh"),
            "oil_share_energy":              ("Oil Share of Energy", "%"),
        },
    },
    "co2": {
        "url": "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv",
        "category": "climate",
        "indicators": {
            "co2":                           ("CO2 Emissions", "million tonnes"),
            "co2_per_capita":                ("CO2 per Capita", "tonnes"),
            "cumulative_co2":                ("Cumulative CO2", "million tonnes"),
            "co2_per_gdp":                   ("CO2 per GDP", "kg/$"),
            "share_global_co2":              ("Share of Global CO2", "%"),
            "methane":                       ("Methane Emissions", "million tonnes"),
            "nitrous_oxide":                 ("Nitrous Oxide Emissions", "million tonnes"),
            "ghg_per_capita":                ("Greenhouse Gas per Capita", "tonnes CO2eq"),
            "coal_co2":                      ("CO2 from Coal", "million tonnes"),
            "oil_co2":                       ("CO2 from Oil", "million tonnes"),
            "gas_co2":                       ("CO2 from Gas", "million tonnes"),
            "cement_co2":                    ("CO2 from Cement", "million tonnes"),
            "flaring_co2":                   ("CO2 from Flaring", "million tonnes"),
            "transport_co2":                 ("CO2 from Transport", "million tonnes"),
            "land_use_change_co2":           ("CO2 from Land Use Change", "million tonnes"),
            "temperature_change_from_co2":   ("Temperature Change from CO2", "°C"),
            "temperature_change_from_ghg":   ("Temperature Change from GHG", "°C"),
            "population":                    ("Population", "people"),
            "gdp":                           ("GDP", "international-$ PPP"),
        },
    },
}

# Continent mapping for OWID entities
CONTINENT_MAP = {
    "Africa": "Africa", "Asia": "Asia", "Europe": "Europe",
    "North America": "North America", "South America": "South America",
    "Oceania": "Oceania", "World": None,
}


class OWIDConnector(BaseConnector):
    SOURCE_NAME = "owid"
    SOURCE_DISPLAY = "Our World in Data"
    SOURCE_URL = "https://ourworldindata.org"
    SOURCE_LICENSE = "CC-BY-4.0"

    def fetch(self) -> dict[str, list[dict]]:
        """Download all OWID CSV datasets."""
        results = {}
        for key, ds in OWID_DATASETS.items():
            print(f"  [{self.SOURCE_NAME}] Downloading {key}...")
            resp = httpx.get(ds["url"], timeout=120, follow_redirects=True)
            resp.raise_for_status()
            reader = csv.DictReader(io.StringIO(resp.text))
            results[key] = list(reader)
            print(f"  [{self.SOURCE_NAME}] {key}: {len(results[key])} rows")
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform OWID CSVs into our unified format."""
        records = []
        for key, rows in raw_data.items():
            ds = OWID_DATASETS[key]
            for row in rows:
                iso = row.get("iso_code", "")
                country = row.get("country", "")
                year_str = row.get("year", "")

                if not year_str or not country:
                    continue
                try:
                    year = int(year_str)
                except ValueError:
                    continue

                # Determine entity type
                if country in CONTINENT_MAP:
                    entity_type = "continent" if country != "World" else "world"
                    continent = None
                else:
                    entity_type = "country"
                    continent = None  # Will be enriched later

                for col, (name, unit) in ds["indicators"].items():
                    val = row.get(col, "")
                    if val == "" or val is None:
                        continue
                    try:
                        value = float(val)
                    except (ValueError, TypeError):
                        continue

                    records.append({
                        "category": ds["category"],
                        "indicator_code": f"owid_{key}_{col}",
                        "indicator_name": name,
                        "unit": unit,
                        "description": f"{name} — Source: Our World in Data ({key} dataset)",
                        "entity_iso": iso if iso else country[:3].upper(),
                        "entity_name": country,
                        "entity_type": entity_type,
                        "parent_iso": None,
                        "continent": continent,
                        "year": year,
                        "value": value,
                    })
        return records

    def load(self, records: list[dict]):
        """Load records into the database."""
        if not records:
            return

        with get_db() as conn:
            # Cache for entity/indicator IDs
            entity_cache = {}
            indicator_cache = {}
            batch = []

            for rec in records:
                # Upsert entity
                ekey = (rec["entity_iso"], rec["entity_type"])
                if ekey not in entity_cache:
                    entity_cache[ekey] = upsert_entity(
                        iso_code=rec["entity_iso"],
                        name=rec["entity_name"],
                        entity_type=rec["entity_type"],
                        parent_iso=rec["parent_iso"],
                        continent=rec["continent"],
                        conn=conn
                    )
                entity_id = entity_cache[ekey]

                # Upsert indicator
                ikey = rec["indicator_code"]
                if ikey not in indicator_cache:
                    indicator_cache[ikey] = upsert_indicator(
                        source=self.SOURCE_NAME,
                        category=rec["category"],
                        indicator_code=rec["indicator_code"],
                        indicator_name=rec["indicator_name"],
                        unit=rec["unit"],
                        description=rec["description"],
                        source_url=self.SOURCE_URL,
                        source_license=self.SOURCE_LICENSE,
                        last_updated=self.last_updated,
                        conn=conn
                    )
                indicator_id = indicator_cache[ikey]

                batch.append((indicator_id, entity_id, rec["year"], rec["value"]))

            insert_datapoints_batch(batch, conn=conn)

        rebuild_fts()
