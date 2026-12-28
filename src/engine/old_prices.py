"""The old system's copy of Massive's daily bars, with its splits, dividends and tickers: the history before Massive's
daily bars begin, back to 2003.

The old system fetched each stock's bars from Massive, adjusted for every split up to the day it fetched them, and kept
them in its Postgres. tools/export_old_prices.py exports its tables once, as received, to
raw/old_system/history/<stamp>/, and this loads the newest export exactly as exported: the adjusted prices, and the
volumes it stored as an integer's raw bits. The clean layer puts each bar back as traded (clean.bars).

processed_at is when the old system fetched a row. The bars' is Amsterdam time without its zone: the old system ran
on Amsterdam's clock. Before 2022 the copy holds about 3,000 stocks a session, from 2022 about 7,000."""

import json
from pathlib import Path

import duckdb

from engine import config

_BARS = (
    "date date, open double, high double, low double, close double, adj_close double, volume double, "
    "dividends double, stock_splits double, capital_gains double, processed_at timestamp, ticker varchar, "
    "ticker_date_id varchar"
)
TABLES = {
    "old_bars": _BARS,
    "old_delisted_bars": _BARS,
    "old_splits": "id varchar, ticker varchar, execution_date date, split_from double, split_to double, "
    "processed_at timestamptz",
    "old_dividends": "id varchar, ticker varchar, ex_dividend_date date, cash_amount double, currency varchar, "
    "dividend_type varchar, frequency integer, pay_date date, record_date date, processed_at timestamptz",
    "old_tickers": "ticker varchar, name varchar, primary_exchange varchar, currency_name varchar, locale varchar, "
    "market varchar, active boolean, delisted_utc timestamptz, aggregates_fetched boolean, first_seen_at timestamptz, "
    "last_refreshed_at timestamptz, type varchar, cik integer, composite_figi varchar, share_class_figi varchar, "
    "sic_code varchar, list_date date, delisting_category varchar",
}
FILES = {  # each table, and the old system's table it is exported from
    "old_bars": "api_data_ingestion_massive",
    "old_delisted_bars": "api_data_ingestion_massive_delisted",
    "old_splits": "massive_splits",
    "old_dividends": "massive_dividends",
    "old_tickers": "ticker_metadata",
}


def newest_export() -> Path:
    exports = sorted(p for p in (config.raw_dir("old_system") / "history").glob("*") if p.is_dir())
    if not exports:
        raise RuntimeError(
            "No export of the old system's prices: run uv run python tools/export_old_prices.py on the Mac first"
        )
    return exports[-1]


def load(con: duckdb.DuckDBPyConnection, folder: Path | None = None) -> None:
    """Load each table of an export, the newest by default, exactly as exported, in place of the one before."""
    folder = folder or newest_export()
    notes = {n["file"]: n for n in map(json.loads, (folder / "notes.jsonl").read_text().splitlines())}
    con.execute("create schema if not exists raw")
    for table, exported in FILES.items():
        note = notes.get(f"{exported}.csv.gz")
        if not note:
            raise RuntimeError(f"{folder.name} has no {exported}.csv.gz with a note: its export did not finish")
        columns = ", ".join(
            f"'{name}': '{kind}'" for name, kind in (c.split(" ", 1) for c in TABLES[table].split(", "))
        )
        con.execute(
            f"create or replace table raw.{table} as select * from read_csv(?, header = true, auto_detect = false, "
            f"allow_quoted_nulls = false, columns = {{{columns}}})",
            [str(folder / note["file"])],
        )
        rows = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
        if rows != note["rows"]:
            raise RuntimeError(f"raw.{table} has {rows:,} rows, but its export wrote {note['rows']:,}")
        print(f"old system: raw.{table}: {rows:,} rows from {folder.name}", flush=True)
