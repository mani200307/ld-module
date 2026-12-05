"""Project configuration and paths."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw"
BRONZE = ROOT / "data/bronze"
STAGING = ROOT / "data/staging"
SILVER = ROOT / "data/silver"
OLAP = ROOT / "data/olap/ldpipe.duckdb"
OLTP = ROOT / "data/oltp/ldpipe.sqlite"
VECTOR = ROOT / "data/vector/chroma"
LOGS = ROOT / "outputs/logs"
RETRY_ATTEMPTS = 3
RETRY_BASE_SECONDS = 0.25
SCHEMA_VERSION = "1.0.0"
