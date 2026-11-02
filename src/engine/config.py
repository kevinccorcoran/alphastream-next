"""Where the data lives. Every path comes from here, so nothing else needs to know the repo's name."""
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]


def _env_file() -> dict:
    path = ROOT / ".env"
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def setting(name: str, default: str = "") -> str:
    return os.environ.get(name) or _env_file().get(name) or default


def data_dir() -> Path:
    return Path(setting("DATA_DIR") or ROOT / "data").expanduser()


def raw_dir(source: str) -> Path:
    return data_dir() / "raw" / source


def warehouse() -> Path:
    return data_dir() / "warehouse.duckdb"


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """One writing program at a time. Readers pass read_only=True and open between runs."""
    path = warehouse()
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)
