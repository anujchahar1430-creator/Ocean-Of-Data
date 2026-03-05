# Contributing to OCEAN OF DATA

Thank you for wanting to make public data more accessible! 🌊

## Adding a New Data Source

1. Create a new connector in `backend/etl/your_source.py`
2. Inherit from `BaseConnector` in `base_connector.py`
3. Implement `fetch()`, `transform()`, and `load()` methods
4. Register your connector in `backend/etl/registry.py`

### Connector Template

```python
from backend.etl.base_connector import BaseConnector
from backend.database import upsert_entity, upsert_indicator, insert_datapoints_batch, get_db, rebuild_fts

class YourConnector(BaseConnector):
    SOURCE_NAME = "your_source"
    SOURCE_DISPLAY = "Your Source Name"
    SOURCE_URL = "https://your-source.org"
    SOURCE_LICENSE = "CC-BY-4.0"

    def fetch(self):
        # Download data from API or CSV
        pass

    def transform(self, raw_data):
        # Convert to unified format: list of dicts with
        # category, indicator_code, indicator_name, unit,
        # entity_iso, entity_name, entity_type, year, value
        pass

    def load(self, records):
        # Use upsert_entity, upsert_indicator, insert_datapoints_batch
        pass
```

### Data Format Rules
- **Country codes**: Use ISO 3166-1 alpha-3 (e.g., "USA", "IND", "CHN")
- **Years**: Integer years only (no quarters or months for now)
- **Values**: Float numbers. Use standard SI units where possible.
- **Categories**: Use existing categories when possible (`energy`, `economy`, `health`, `climate`, `demographics`, `education`, `technology`, `environment`, `agriculture`)

## Adding Featured Questions

Edit `frontend/src/main.js` and add to the `FEATURED_QUESTIONS` array.

## Code Style
- Python: Follow PEP 8
- JavaScript: ES modules, no semicolons optional
- CSS: BEM-ish naming in kebab-case

## Reporting Issues
Please include:
- What you expected to happen
- What actually happened
- Screenshots if relevant
- Browser + OS info
