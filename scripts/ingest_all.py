"""
OCEAN OF DATA — Data Ingestion Script
Run this to fetch data from all sources and load into the database.

Usage:
    python scripts/ingest_all.py              # Ingest all sources
    python scripts/ingest_all.py owid         # Ingest only OWID
    python scripts/ingest_all.py world_bank   # Ingest only World Bank
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import init_db, get_stats
from backend.etl.registry import run_all_connectors, run_connector, CONNECTORS


def main():
    # Initialize database
    init_db()

    # Check command line args
    if len(sys.argv) > 1:
        source = sys.argv[1]
        if source == "--list":
            print("Available connectors:")
            for name in CONNECTORS:
                print(f"  • {name}")
            return
        run_connector(source)
    else:
        print("=" * 60)
        print("  OCEAN OF DATA — Full Data Ingestion")
        print("=" * 60)
        run_all_connectors()

    # Show stats
    stats = get_stats()
    print()
    print("=" * 60)
    print(f"  Database Stats:")
    print(f"    Indicators:  {stats['indicators']:,}")
    print(f"    Entities:    {stats['entities']:,}")
    print(f"    Data points: {stats['datapoints']:,}")
    print(f"    Sources:     {stats['sources']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
