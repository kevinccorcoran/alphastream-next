"""The engine's jobs. Each one is a single command: docker compose run --rm engine <job>"""
import shutil
from datetime import datetime, timezone

from engine import config, sec


def run(job) -> None:
    """Open the live warehouse, run the job, close it cleanly, then refresh the copy."""
    with config.connect() as con:
        job(con)
        con.execute("checkpoint")
    config.publish_copy()


def copy() -> None:
    """Refresh the copy without changing anything. The first run creates the warehouse."""
    run(lambda con: None)


def status() -> None:
    """Where everything lives and what the warehouse holds."""
    live, copy_, raw = config.live_warehouse(), config.warehouse_copy(), config.data_dir() / "raw"
    print(f"live warehouse  {live}")
    if live.exists():
        with config.connect(read_only=True) as con:
            tables = con.execute("select schema_name || '.' || table_name, estimated_size from duckdb_tables() order by 1").fetchall()
        for name, rows in tables:
            print(f"  {name}  about {rows:,} rows")
        if not tables:
            print("  no tables yet")
    else:
        print("  not created yet. The first job creates it.")
    if copy_.exists():
        refreshed = datetime.fromtimestamp(copy_.stat().st_mtime, timezone.utc)
        print(f"copy            {copy_}  refreshed {refreshed:%Y-%m-%d %H:%M} UTC")
    else:
        print(f"copy            {copy_}  not made yet")
    files = [p for p in raw.rglob("*") if p.is_file()] if raw.exists() else []
    print(f"raw files       {len(files)} files, {sum(p.stat().st_size for p in files) / 1e9:.1f} GB")
    print(f"free disk       {shutil.disk_usage(config.data_dir()).free / 1e9:.0f} GB")


def sec_history() -> None:
    """Pull the SEC's full history once and load it into the raw schema."""
    folder = sec.pull_bulk()
    run(lambda con: sec.load_bulk(con, folder))


def sec_load() -> None:
    """Reload the raw SEC tables from the latest bulk pull on disk, without downloading again."""
    folder = sec.latest_bulk()
    run(lambda con: sec.load_bulk(con, folder))


JOBS = {"status": status, "copy": copy, "sec-history": sec_history, "sec-load": sec_load}
