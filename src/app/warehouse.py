"""What the dashboard shows. It reads the warehouse copy and the raw folder, never the live warehouse:
that one is inside Docker and only the engine opens it. Each read opens the copy fresh, so the copy a job
swaps in shows on the next page load."""

import shutil
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import pandas as pd

from engine import config

LAYERS = ("raw", "clean", "features", "predictions", "backtest")
TIMES = ["fetched_at", "public_at"]  # when a row arrived and when it became public: the newest of each per table
# Until the clean layer stamps public_at, a raw table's own publication time stands in for it
PUBLIC = {"raw.sec_filings": "try_cast(acceptance_datetime as timestamptz)"}  # text, true UTC


def query(sql: str, params=None) -> pd.DataFrame:
    """One read of the copy, as a table. Pages read through this, never the live warehouse."""
    with config.connect_copy() as con:
        return con.execute(sql, params).df()


def has_table(name: str) -> bool:
    """Whether the copy holds this table or view, named schema.table."""
    if not config.warehouse_copy().exists():
        return False
    schema, table = name.split(".")
    with config.connect_copy() as con:
        return (
            con.execute(
                "select count(*) from information_schema.tables where table_schema = ? and table_name = ?",
                [schema, table],
            ).fetchone()[0]
            > 0
        )


def copy() -> dict | None:
    """The copy's refresh time and size, or None before the first job makes it."""
    path = config.warehouse_copy()
    if not path.exists():
        return None
    st = path.stat()
    return {"path": str(path), "refreshed": datetime.fromtimestamp(st.st_mtime, UTC), "gb": st.st_size / 1e9}


def tables() -> list[dict]:
    """One row per table in the copy: its layer, rows, columns and the newest of each time it carries."""
    path = config.warehouse_copy()
    if not path.exists():
        return []
    st = path.stat()
    return _tables(str(path), st.st_ino, st.st_mtime_ns, st.st_size)


@lru_cache(maxsize=4)
def _tables(path: str, *version) -> list[dict]:
    """Cached per copy, because the newest times scan whole columns. A new copy is a new file, so a new key.
    Times come back as UTC text, formatted in DuckDB: turning a timestamptz into Python would need pytz."""
    with config.connect_copy() as con:
        found = con.execute(
            "select schema_name, table_name, estimated_size, column_count from duckdb_tables() order by 1, 2"
        ).fetchall()
        timed = con.execute(
            "select table_schema || '.' || table_name, column_name, data_type from information_schema.columns "
            "where list_contains($times, column_name)",
            {"times": TIMES},
        ).fetchall()
        types = {(t, c): kind for t, c, kind in timed}
        out = []
        for schema, table, rows, columns in found:
            name = f"{schema}.{table}"
            row = {"layer": schema, "table": name, "rows": rows, "columns": columns}
            times = {c: (c, types[name, c]) for c in TIMES if (name, c) in types}
            if name in PUBLIC:
                times["public_at"] = (PUBLIC[name], "TIMESTAMP WITH TIME ZONE")
            if times:
                newest = con.execute(
                    "select "
                    + ", ".join(_utc(f"max({e})", kind) for e, kind in times.values())
                    + f' from "{schema}"."{table}"'
                ).fetchone()
                row.update({f"newest_{c}": v for c, v in zip(times, newest, strict=True)})
            out.append(row)
    return out


def _utc(expr: str, kind: str) -> str:
    if kind == "TIMESTAMP WITH TIME ZONE":
        expr = f"{expr} at time zone 'UTC'"
    return f"strftime({expr}, '%Y-%m-%d %H:%M')" if kind.startswith("TIMESTAMP") else f"{expr}::varchar"


def layers(found: list[dict]) -> list[dict]:
    """Every layer in build order, with its tables and rows. A layer with no tables is not built yet."""
    return [
        {
            "layer": layer,
            "tables": sum(1 for t in found if t["layer"] == layer),
            "rows": sum(t["rows"] for t in found if t["layer"] == layer),
        }
        for layer in LAYERS
    ]


def raw_pulls() -> list[dict]:
    """One row per kind of pull under raw/<source>/<kind>/: how many pulls, their size and the newest.
    A pull is a folder or a file kept as received. The notes beside them are not pulls."""
    out = []
    for kind in sorted(p for p in (config.data_dir() / "raw").glob("*/*") if p.is_dir()):
        pulls = [p for p in kind.iterdir() if not _is_note(p)]
        newest = max(pulls, key=lambda p: p.stat().st_mtime, default=None)
        out.append(
            {
                "source": kind.parent.name,
                "kind": kind.name,
                "pulls": len(pulls),
                "gb": sum(f.stat().st_size for f in kind.rglob("*") if f.is_file()) / 1e9,
                "newest": newest.name if newest else None,
                "newest_at": datetime.fromtimestamp(newest.stat().st_mtime, UTC) if newest else None,
            }
        )
    return out


def _is_note(p: Path) -> bool:
    return p.name == "notes.jsonl" or p.suffix == ".part" or (p.suffix == ".json" and p.with_suffix("").exists())


def free_gb() -> float:
    folder = config.data_dir()
    while not folder.exists():
        folder = folder.parent
    return shutil.disk_usage(folder).free / 1e9
