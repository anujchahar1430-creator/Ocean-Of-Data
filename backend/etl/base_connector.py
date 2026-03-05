"""
OCEAN OF DATA — ETL Base Connector
All data source connectors inherit from this.
"""
from abc import ABC, abstractmethod
from datetime import datetime, timezone


class BaseConnector(ABC):
    """Abstract base class for data source connectors."""

    SOURCE_NAME: str = ""          # e.g. "world_bank"
    SOURCE_DISPLAY: str = ""       # e.g. "World Bank"
    SOURCE_URL: str = ""           # e.g. "https://data.worldbank.org"
    SOURCE_LICENSE: str = ""       # e.g. "CC-BY-4.0"

    @abstractmethod
    def fetch(self):
        """Fetch raw data from the source (API calls, CSV downloads, etc.)."""
        pass

    @abstractmethod
    def transform(self, raw_data) -> list[dict]:
        """
        Transform raw data into our unified format.
        Returns list of dicts: {
            'category': str,
            'indicator_code': str,
            'indicator_name': str,
            'unit': str,
            'description': str,
            'entity_iso': str,
            'entity_name': str,
            'entity_type': 'country' | 'continent' | 'state' | 'world',
            'parent_iso': str | None,
            'continent': str | None,
            'year': int,
            'value': float
        }
        """
        pass

    @abstractmethod
    def load(self, records: list[dict]):
        """Load transformed records into the database."""
        pass

    def run(self):
        """Full ETL pipeline: fetch → transform → load."""
        print(f"[{self.SOURCE_NAME}] Starting ingestion...")
        start = datetime.now(timezone.utc)

        raw = self.fetch()
        print(f"[{self.SOURCE_NAME}] Fetched data, transforming...")

        records = self.transform(raw)
        print(f"[{self.SOURCE_NAME}] Transformed {len(records)} records, loading...")

        self.load(records)
        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        print(f"[{self.SOURCE_NAME}] ✓ Done in {elapsed:.1f}s — {len(records)} records loaded")

    @property
    def last_updated(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
