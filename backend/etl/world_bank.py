"""
OCEAN OF DATA — World Bank API Connector
Fetches development indicators from the World Bank Open Data API.
Covers: GDP, poverty, trade, infrastructure, education (1960–2024).
"""
import httpx
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts

# Key World Bank indicators (code → name, unit, category)
WB_INDICATORS = {
    # Economy
    "NY.GDP.MKTP.CD":        ("GDP (current US$)", "US$", "economy"),
    "NY.GDP.MKTP.KD.ZG":     ("GDP Growth Rate", "% annual", "economy"),
    "NY.GDP.PCAP.CD":        ("GDP per Capita", "US$", "economy"),
    "NY.GDP.PCAP.PP.CD":     ("GDP per Capita (PPP)", "international $", "economy"),
    "FP.CPI.TOTL.ZG":       ("Inflation Rate (CPI)", "% annual", "economy"),
    "SL.UEM.TOTL.ZS":       ("Unemployment Rate", "% of labor force", "economy"),
    "NE.TRD.GNFS.ZS":       ("Trade (% of GDP)", "% of GDP", "economy"),
    "BX.KLT.DINV.WD.GD.ZS": ("Foreign Direct Investment (% of GDP)", "% of GDP", "economy"),

    # Population & Society
    "SP.POP.TOTL":           ("Total Population", "people", "demographics"),
    "SP.POP.GROW":           ("Population Growth Rate", "% annual", "demographics"),
    "SP.URB.TOTL.IN.ZS":    ("Urban Population (%)", "%", "demographics"),
    "SP.DYN.LE00.IN":       ("Life Expectancy at Birth", "years", "health"),
    "SP.DYN.IMRT.IN":       ("Infant Mortality Rate", "per 1000 live births", "health"),
    "SH.XPD.CHEX.GD.ZS":   ("Health Expenditure (% of GDP)", "% of GDP", "health"),

    # Education
    "SE.ADT.LITR.ZS":       ("Literacy Rate (adult)", "%", "education"),
    "SE.XPD.TOTL.GD.ZS":   ("Education Expenditure (% of GDP)", "% of GDP", "education"),
    "SE.PRM.ENRR":           ("Primary School Enrollment", "% gross", "education"),

    # Energy & Environment
    "EG.USE.PCAP.KG.OE":    ("Energy Use per Capita", "kg of oil equivalent", "energy"),
    "EG.USE.ELEC.KH.PC":    ("Electric Power Consumption per Capita", "kWh", "energy"),
    "EN.ATM.CO2E.PC":       ("CO2 Emissions per Capita", "metric tons", "climate"),
    "EG.FEC.RNEW.ZS":       ("Renewable Energy (% of total)", "%", "energy"),
    "AG.LND.FRST.ZS":       ("Forest Area (% of land)", "%", "environment"),

    # Infrastructure
    "IT.NET.USER.ZS":       ("Internet Users (%)", "% of population", "technology"),
    "IT.CEL.SETS.P2":       ("Mobile Subscriptions (per 100)", "per 100 people", "technology"),
}

WB_API_BASE = "https://api.worldbank.org/v2"


class WorldBankConnector(BaseConnector):
    SOURCE_NAME = "world_bank"
    SOURCE_DISPLAY = "World Bank"
    SOURCE_URL = "https://data.worldbank.org"
    SOURCE_LICENSE = "CC-BY-4.0"

    def fetch(self) -> dict[str, list[dict]]:
        """Fetch all indicators from World Bank API."""
        results = {}
        client = httpx.Client(timeout=60, follow_redirects=True)

        for code in WB_INDICATORS:
            print(f"  [{self.SOURCE_NAME}] Fetching {code}...")
            all_data = []
            page = 1

            while True:
                url = (
                    f"{WB_API_BASE}/country/all/indicator/{code}"
                    f"?format=json&per_page=1000&page={page}&date=1900:2024"
                )
                resp = client.get(url)
                resp.raise_for_status()
                data = resp.json()

                if not isinstance(data, list) or len(data) < 2:
                    break

                page_info = data[0]
                records = data[1]
                if not records:
                    break

                all_data.extend(records)
                if page >= page_info.get("pages", 1):
                    break
                page += 1

            results[code] = all_data
            print(f"  [{self.SOURCE_NAME}] {code}: {len(all_data)} records")

        client.close()
        return results

    def transform(self, raw_data: dict[str, list[dict]]) -> list[dict]:
        """Transform World Bank API response to unified format."""
        records = []
        for code, rows in raw_data.items():
            name, unit, category = WB_INDICATORS[code]
            for row in rows:
                value = row.get("value")
                if value is None:
                    continue

                country_info = row.get("country", {})
                country_name = country_info.get("value", "")
                country_id = country_info.get("id", "")

                # Skip aggregate regions that WB includes
                if len(country_id) != 3:
                    continue

                year_str = row.get("date", "")
                try:
                    year = int(year_str)
                    value = float(value)
                except (ValueError, TypeError):
                    continue

                records.append({
                    "category": category,
                    "indicator_code": f"wb_{code}",
                    "indicator_name": name,
                    "unit": unit,
                    "description": f"{name} — Source: World Bank Development Indicators",
                    "entity_iso": country_id,
                    "entity_name": country_name,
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
                        source_url=f"{self.SOURCE_URL}/indicator/{rec['indicator_code'].replace('wb_', '')}",
                        source_license=self.SOURCE_LICENSE,
                        last_updated=self.last_updated, conn=conn
                    )
                indicator_id = indicator_cache[ikey]

                batch.append((indicator_id, entity_id, rec["year"], rec["value"]))

            insert_datapoints_batch(batch, conn=conn)

        rebuild_fts()
