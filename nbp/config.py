import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MARTS_DIR = ROOT / "data" / "marts"
SQL_DIR = Path(__file__).parent / "sql"

API_URL = os.getenv("NBP_API_URL", "https://api.nbp.pl/api/exchangerates/tables/A")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nbp:nbp@localhost:5432/nbp")

MAX_DAYS_PER_REQUEST = 93
LOOKBACK_DAYS = 7
MAX_AGE_DAYS = 7
MAX_DAILY_CHANGE_PCT = 15
