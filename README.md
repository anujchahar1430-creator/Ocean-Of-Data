# 🌊 OCEAN OF DATA

### See the truth in numbers. 1900–2024.

> **Stop being fooled by cherry-picked data.** Compare any public dataset across countries, continents, and 124 years of history. All data, one place.

![License](https://img.shields.io/badge/license-MIT-blue)
![Data Sources](https://img.shields.io/badge/data%20sources-10+-green)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)

---

## 🔥 The Problem

Someone tells you *"EVs are saving the planet by reducing oil consumption!"* — But is that actually true?

Right now, to verify that claim you'd need to:
1. Go to the IEA for oil data
2. Go to OWID for EV adoption stats
3. Check World Bank for economic factors
4. Cross-reference everything in Excel
5. Hope the units and time ranges match

**OCEAN OF DATA does all of that in one click.** Select the datasets, pick your countries, choose a time range, and get instant comparison graphs.

---

## 📊 What You Can Do

- **Compare any datasets** — Oil vs EVs, GDP vs CO2, Population vs Resources
- **Multi-level geography** — Compare countries, continents, states/provinces
- **124 years of data** — From 1900 to 2024. See the full zoom-out picture
- **10+ data sources** — World Bank, EIA, OWID, WHO, NOAA, and more
- **Data provenance** — Every data point shows its original source, license, and URL
- **Beginner tutorial** — Learn how to analyze data (including "correlation ≠ causation")
- **Save & share queries** — Save your analyses and share them with the world
- **Featured questions** — Pre-built investigations like "Are EVs reducing oil consumption?"

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+

### 1. Clone & Setup

```bash
git clone https://github.com/YOUR-USERNAME/ocean-of-data.git
cd ocean-of-data

# Python backend
pip install -r requirements.txt

# Frontend
cd frontend
npm install
cd ..
```

### 2. Initialize Database & Ingest Data

```bash
# Setup database
python scripts/setup_db.py

# Ingest data from all sources (OWID is the primary, no API key needed)
python scripts/ingest_all.py owid

# Optionally ingest World Bank data (takes longer, lots of API calls)
python scripts/ingest_all.py world_bank
```

### 3. Run

```bash
# Terminal 1: Backend API
uvicorn backend.main:app --reload

# Terminal 2: Frontend
cd frontend
npm run dev
```

Open **http://localhost:5173** and start analyzing! 🎉

---

## 📁 Data Sources

| Source | Domain | Range | API Key? |
|--------|--------|-------|----------|
| [Our World in Data](https://ourworldindata.org) | Energy, CO2, Population, Economy | 1900–2024 | ❌ Free |
| [World Bank](https://data.worldbank.org) | GDP, Health, Education, Trade | 1960–2024 | ❌ Free |
| [US EIA](https://www.eia.gov/opendata) | Oil, Gas, Coal, Renewables | 1949–2024 | ✅ Free key |
| [WHO](https://www.who.int/data/gho) | Health, Disease, Mortality | 1950–2024 | ❌ Free |
| [NOAA](https://www.ncei.noaa.gov) | Climate, Temperature, Sea Level | 1880–2024 | ✅ Free key |
| [Ember](https://ember-energy.org) | Electricity, Carbon Intensity | 2000–2024 | ❌ Free |
| [FAO](https://www.fao.org/faostat) | Agriculture, Food, Land Use | 1961–2024 | ❌ Free |
| [UN Population](https://population.un.org) | Demographics, Urbanization | 1950–2024 | ❌ Free |
| [IMF](https://www.imf.org/en/Data) | Inflation, Debt, Finance | 1980–2024 | ❌ Free |
| [IEA](https://www.iea.org/data-and-statistics) | EVs, World Energy Outlook | 2010–2024 | ❌ CC-BY |

---

## 🤝 Contributing

We want OCEAN OF DATA to cover **every publicly available dataset on Earth**. Help us by:

1. **Adding a new data source** — Follow the connector pattern in `backend/etl/`
2. **Improving the UI** — Make the dashboard even more beautiful
3. **Adding featured questions** — What myths should we bust?
4. **Translating** — Help make this accessible worldwide

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

---

## ☕ Support This Project

OCEAN OF DATA is 100% open source and free. If you find it useful, consider donating to help us:
- Add more data sources
- Keep the demo server running
- Build mobile apps

---

## 📜 License

MIT License. All data is from publicly available sources under their respective licenses (primarily CC-BY-4.0 and Public Domain). See each data source for specific terms.

---

**Built with ❤️ to help people see the truth in data, not opinions.**
