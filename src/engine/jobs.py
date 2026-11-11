"""The engine's jobs. Each one is a single command: docker compose run --rm engine <job>"""

import shutil
from datetime import UTC, datetime

from engine import backup, clean, config, features, sec


def run(job) -> None:
    """Open the live warehouse, run the job, close it cleanly, then refresh the copy."""
    with config.connect() as con:
        job(con)
        con.execute("checkpoint")
    config.publish_copy()


def refresh_copy() -> None:
    """Refresh the copy without changing anything. The first run creates the warehouse."""
    run(lambda con: None)


def status() -> None:
    """Where everything lives and what the warehouse holds."""
    live, copy_, raw = config.live_warehouse(), config.warehouse_copy(), config.data_dir() / "raw"
    print(f"live warehouse  {live}")
    if live.exists():
        with config.connect(read_only=True) as con:
            tables = con.execute(
                "select schema_name || '.' || table_name, estimated_size from duckdb_tables() order by 1"
            ).fetchall()
        for name, rows in tables:
            print(f"  {name}  about {rows:,} rows")
        if not tables:
            print("  no tables yet")
    else:
        print("  not created yet. The first job creates it.")
    if copy_.exists():
        refreshed = datetime.fromtimestamp(copy_.stat().st_mtime, UTC)
        print(f"copy            {copy_}  refreshed {refreshed:%Y-%m-%d %H:%M} UTC")
    else:
        print(f"copy            {copy_}  not made yet")
    files = [p for p in raw.rglob("*") if p.is_file()] if raw.exists() else []
    print(f"raw files       {len(files)} files, {sum(p.stat().st_size for p in files) / 1e9:.1f} GB")
    print(f"free disk       {shutil.disk_usage(config.data_dir()).free / 1e9:.0f} GB")


def sec_fetch_history() -> None:
    """Pull the SEC's full history once and load it into the raw schema."""
    folder = sec.pull_bulk()
    run(lambda con: sec.load_bulk(con, folder))


def sec_reload_history() -> None:
    """Reload the raw SEC tables from the latest bulk pull on disk, without downloading again."""
    folder = sec.latest_bulk()
    run(lambda con: sec.load_bulk(con, folder))


def sec_fetch_daily() -> None:
    """Fetch every company that filed a report since the last run from the SEC's API, and add what is new."""
    run(sec.daily)


def clean_build() -> None:
    """Rebuild the clean layer from the raw SEC tables: each company's quarters, every version as it went public."""
    run(clean.build)


def features_build() -> None:
    """Rebuild the features layer from the clean one: ratios as they could be known at each moment."""
    run(features.build)


def backup_raw() -> None:
    """Send the raw pulls to the off-site backup. Without RESTIC_REPOSITORY in .env it only says so."""
    if not backup.backup():
        print("No backup set up: RESTIC_REPOSITORY is empty in .env")


def backup_init() -> None:
    """Create the off-site backup's repository, once, before the first backup."""
    backup.init()


JOBS = {
    "status": status,
    "refresh-copy": refresh_copy,
    "sec-fetch-history": sec_fetch_history,
    "sec-reload-history": sec_reload_history,
    "sec-fetch-daily": sec_fetch_daily,
    "clean-build": clean_build,
    "features-build": features_build,
    "backup": backup_raw,
    "backup-init": backup_init,
}
