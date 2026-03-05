"""
OCEAN OF DATA — Configuration
"""
import os
from dotenv import load_dotenv

load_dotenv()


# ── Database ──────────────────────────────────────────────
DB_PATH = os.getenv("OOD_DB_PATH", os.path.join(os.path.dirname(__file__), "data", "ocean.db"))

# ── API Keys (free tier) ──────────────────────────────────
EIA_API_KEY = os.getenv("EIA_API_KEY", "")
NOAA_API_TOKEN = os.getenv("NOAA_API_TOKEN", "")

# ── Server ────────────────────────────────────────────────
HOST = os.getenv("OOD_HOST", "127.0.0.1")
PORT = int(os.getenv("OOD_PORT", "8000"))
CORS_ORIGINS = os.getenv("OOD_CORS_ORIGINS", "http://localhost:5173").split(",")

# ── Data settings ─────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
MIN_YEAR = 1900
MAX_YEAR = 2024
