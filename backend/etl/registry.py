"""
OCEAN OF DATA — Connector Registry
Central registry of all available data source connectors.
"""
from backend.etl.owid import OWIDConnector
from backend.etl.world_bank import WorldBankConnector
from backend.etl.eia import EIAConnector
from backend.etl.who import WHOConnector
from backend.etl.noaa import NOAAConnector
from backend.etl.ember import EmberConnector
from backend.etl.fao import FAOConnector
from backend.etl.un_population import UNPopulationConnector
from backend.etl.imf import IMFConnector
from backend.etl.iea_free import IEAFreeConnector


# All available connectors
CONNECTORS = {
    "owid": OWIDConnector,
    "world_bank": WorldBankConnector,
    "eia": EIAConnector,
    "who": WHOConnector,
    "noaa": NOAAConnector,
    "ember": EmberConnector,
    "fao": FAOConnector,
    "un_population": UNPopulationConnector,
    "imf": IMFConnector,
    "iea_free": IEAFreeConnector,
}


# Data source metadata for the frontend
SOURCE_INFO = {
    "owid": {
        "name": "Our World in Data",
        "url": "https://ourworldindata.org",
        "license": "CC-BY-4.0",
        "description": "Research and data on the world's largest problems. Energy, CO2, population, health, economy.",
        "data_range": "1900–2024",
        "domains": ["energy", "climate", "demographics", "economy"],
    },
    "world_bank": {
        "name": "World Bank",
        "url": "https://data.worldbank.org",
        "license": "CC-BY-4.0",
        "description": "Development indicators for 200+ countries. GDP, poverty, trade, infrastructure, education.",
        "data_range": "1960–2024",
        "domains": ["economy", "demographics", "health", "education", "energy", "technology"],
    },
    "eia": {
        "name": "US Energy Information Administration",
        "url": "https://www.eia.gov/opendata",
        "license": "Public Domain (US Government)",
        "description": "Comprehensive energy statistics. Oil, gas, coal, renewables, electricity.",
        "data_range": "1949–2024",
        "domains": ["energy"],
    },
    "who": {
        "name": "World Health Organization",
        "url": "https://www.who.int/data/gho",
        "license": "CC-BY-NC-SA-3.0-IGO",
        "description": "Global health indicators. Life expectancy, mortality, immunization, disease prevalence.",
        "data_range": "1950–2024",
        "domains": ["health"],
    },
    "noaa": {
        "name": "NOAA NCEI",
        "url": "https://www.ncei.noaa.gov",
        "license": "Public Domain (US Government)",
        "description": "Climate and weather data. Global temperature anomalies, atmospheric CO2 concentration.",
        "data_range": "1880–2024",
        "domains": ["climate"],
    },
    "ember": {
        "name": "Ember",
        "url": "https://ember-energy.org",
        "license": "CC-BY-4.0",
        "description": "Global electricity data. Generation by source, carbon intensity, clean energy share.",
        "data_range": "2000–2024",
        "domains": ["energy", "climate"],
    },
    "fao": {
        "name": "FAO FAOSTAT",
        "url": "https://www.fao.org/faostat",
        "license": "CC-BY-NC-SA-3.0-IGO",
        "description": "Agriculture and food data. Crop production, land use, food supply, nutrition.",
        "data_range": "1961–2024",
        "domains": ["agriculture", "environment"],
    },
    "un_population": {
        "name": "UN Population Division",
        "url": "https://population.un.org",
        "license": "Public Domain",
        "description": "World Population Prospects. Demographics, fertility, migration, age structure.",
        "data_range": "1950–2024",
        "domains": ["demographics", "health"],
    },
    "imf": {
        "name": "International Monetary Fund",
        "url": "https://www.imf.org/en/Data",
        "license": "IMF Copyright (free for non-commercial)",
        "description": "World Economic Outlook. GDP projections, inflation, debt, trade balances.",
        "data_range": "1980–2024",
        "domains": ["economy"],
    },
    "iea_free": {
        "name": "IEA (CC-BY Data)",
        "url": "https://www.iea.org/data-and-statistics",
        "license": "CC-BY-4.0",
        "description": "Electric vehicle data. EV sales, stock, market share by country.",
        "data_range": "2010–2024",
        "domains": ["transport", "energy"],
    },
}


def run_all_connectors():
    """Run all registered connectors."""
    for name, cls in CONNECTORS.items():
        try:
            connector = cls()
            connector.run()
        except Exception as e:
            print(f"[{name}] ✗ Error: {e}")


def run_connector(name: str):
    """Run a single connector by name."""
    if name not in CONNECTORS:
        print(f"Unknown connector: {name}. Available: {list(CONNECTORS.keys())}")
        return
    connector = CONNECTORS[name]()
    connector.run()
