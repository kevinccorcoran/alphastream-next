"""Fill dev or staging from production's warehouse copy. Production itself is never a target.

staging  a full copy of production, raw files included, to try a deploy or a risky change on first.
dev      a sample of companies with their full history, so the pipeline rebuilds in minutes.

Both read production's copy, never its live warehouse. The seed service mounts production's data folder
read only at /prod-data."""

import os
import shutil
from pathlib import Path

import duckdb

from engine import clean, config, features

SAMPLE = 50  # companies in dev, unless DEV_SAMPLE says otherwise
KEEP = (789019, 320193)  # Microsoft and Apple: always in dev, so a familiar name is there to check against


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
        _dev(source, int(config.setting("DEV_SAMPLE", str(SAMPLE))))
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


def _dev(source: Path, size: int) -> None:
    """A sample of companies, each with every row production holds for it. Then clean and features rebuilt."""

    def build(tmp: Path) -> None:
        with duckdb.connect(str(tmp), config=config.duckdb_settings()) as con:
            con.execute(f"attach '{source}' as prod (read_only)")
            keep = sample(con, size)
            con.execute("create temp table keep as select unnest($1::integer[]) as cik", [keep])
            con.execute("create schema raw")
            for table, has_cik in con.execute(
                """select table_name, bool_or(column_name = 'cik') from information_schema.columns
                   where table_catalog = 'prod' and table_schema = 'raw' group by 1 order by 1"""
            ).fetchall():
                where = "where cik in (select cik from keep)" if has_cik else ""
                con.execute(f"create table raw.{table} as select * from prod.raw.{table} {where}")
            con.execute("detach prod")
            clean.build(con)
            features.build(con)
            con.execute("checkpoint")

    _swap_in(build, config.live_warehouse())


def sample(con: duckdb.DuckDBPyConnection, size: int) -> list[int]:
    """The same companies every time: the ones to keep, then the rest in a fixed scrambled order."""
    filers = "select distinct cik from prod.raw.sec_facts"
    keep = [cik for (cik,) in con.execute(f"{filers} where cik in {KEEP} order by cik").fetchall()]
    rest = con.execute(
        f"select cik from ({filers}) where cik not in {KEEP} order by hash(cik), cik limit $1",
        [max(size - len(keep), 0)],
    ).fetchall()
    return keep + [cik for (cik,) in rest]


def _swap_in(make, live: Path) -> None:
    """Build the new warehouse beside the old one, then swap it in whole."""
    live.parent.mkdir(parents=True, exist_ok=True)
    tmp = live.with_name(live.name + ".tmp")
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
