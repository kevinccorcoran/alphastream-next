"""Fill dev or staging from production's warehouse copy. Production itself is never a target.

staging  a full copy of production, raw files included, to try a deploy or a risky change on first.
dev      the companies in TICKERS_SUB (src/engine/targets.py) with their full history, rebuilt in seconds.

Both read production's copy, never its live warehouse. The seed service mounts production's data folder
read only at /prod-data."""

import os
import shutil
from pathlib import Path

import duckdb

from engine import clean, config, features, report, targets


def prod_dir() -> Path:
    return Path(config.setting("PROD_DATA", "/prod-data"))


def seed() -> None:
    env = config.environment()
    if env == "prod":
        raise RuntimeError("Production is never seeded: it is what the others are seeded from.")
    source = prod_dir() / "warehouse.duckdb"
    if not source.exists():
        raise RuntimeError(f"No production copy at {source}. Production's jobs make it.")
    if env == "staging":
        _staging(source)
    else:
        _dev(source)
    config.publish_copy()


def _staging(source: Path) -> None:
    """All of production: its warehouse and its raw files."""
    raw_from, raw_to = prod_dir() / "raw", config.data_dir() / "raw"
    live = config.live_warehouse()
    _check_space(live.parent, source.stat().st_size)
    _check_space(config.data_dir(), source.stat().st_size + _size(raw_from))
    _swap_in(lambda tmp: shutil.copyfile(source, tmp), live)
    if raw_from.exists():
        shutil.copytree(raw_from, raw_to, dirs_exist_ok=True)  # raw files never change, so a copy over is the same


def _dev(source: Path) -> None:
    """The listed companies, each with every row production holds for it, and their places in the pool. A table keyed
    by ticker alone keeps their tickers' rows. Then clean, features and the report views rebuilt."""

    def build(tmp: Path) -> None:
        with duckdb.connect(str(tmp), config=config.duckdb_settings()) as con:
            con.execute(f"attach '{source}' as prod (read_only)")
            keep = targets.resolve(con, "prod.raw")
            con.execute("create temp table keep as select unnest($1::integer[]) as cik", [keep])
            # their tickers, for the tables a source keys by ticker alone, such as the daily bars
            con.execute(
                """create temp table keep_tickers as
                   select ticker from prod.raw.sec_tickers where cik in (select cik from keep)
                   union select unnest(tickers) from prod.raw.sec_companies where cik in (select cik from keep)"""
            )
            con.execute("create schema raw")
            for table, has_cik, has_ticker in con.execute(
                """select table_name, bool_or(column_name = 'cik'), bool_or(column_name = 'ticker')
                   from information_schema.columns
                   where table_catalog = 'prod' and table_schema = 'raw' group by 1 order by 1"""
            ).fetchall():
                where = (
                    "where cik in (select cik from keep)"
                    if has_cik
                    else "where ticker in (select ticker from keep_tickers)"
                    if has_ticker
                    else ""
                )
                con.execute(f"create table raw.{table} as select * from prod.raw.{table} {where}")
            if con.execute(
                "select count(*) from duckdb_tables() where database_name = 'prod' and schema_name = 'clean' "
                "and table_name = 'pool'"
            ).fetchone()[0]:
                con.execute("create schema clean")
                con.execute(
                    "create table clean.pool as select * from prod.clean.pool where cik in (select cik from keep)"
                )
            con.execute("detach prod")
            clean.build(con)
            features.build(con)
            report.build(con)
            con.execute("checkpoint")

    _swap_in(build, config.live_warehouse())


def _swap_in(make, live: Path) -> None:
    """Build the new warehouse beside the old one, then swap it in whole."""
    live.parent.mkdir(parents=True, exist_ok=True)
    # never .tmp: DuckDB names its spill folder for a database that way, and a build that spilled leaves it behind
    tmp = live.with_name(live.name + ".new")
    tmp.unlink(missing_ok=True)
    make(tmp)
    live.with_name(live.name + ".wal").unlink(missing_ok=True)
    os.replace(tmp, live)


def _size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) if folder.exists() else 0


def _check_space(folder: Path, need: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < need * 1.2:
        raise RuntimeError(f"Seeding needs about {need / 1e9:.1f} GB in {folder}, and only {free / 1e9:.1f} GB is free")
