"""The US consumer price index: what the same basket of everyday goods costs, each month.

It makes old dollars and new ones the same size. Every figure in dollars has a twin beside it in clean.fundamentals
(revenue_real), at the prices of one fixed month, BASE_OF: August 2012, the last month whose prices were out by the
first decision date. So every decision date knew every price a twin uses, and a twin never moves as new prices come
out. The report views show the same figures in today's dollars, at DOLLARS_OF's prices, for looking only.

The series is the Bureau of Labor Statistics' CPI-U: all items, all urban consumers, not seasonally adjusted, with
1982 to 1984 at 100. It comes from FRED, the St. Louis Fed's copy, as one small file a day. Each pull stays on disk
exactly as received. raw.price_index adds a month's value only when it is new or has changed, so a correction keeps
both. A month the government never published, such as October 2025, has no row."""

import csv
import json
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb

from engine import config, sec

SERIES = "CPIAUCNS"
URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES}"
TABLE = "month date, value double, fetched_at timestamptz"
# The model's dollars are this month's: its prices came out on 2012-09-14, before the first decision date
# (targets.RANKS_FROM). Moved back only with the first decision date. The features build stops if they came out later
BASE_OF = "2012-08-01"
# Today's dollars in the report views are this month's, chosen 2026-11-30: the newest month published then. Moved
# only on purpose
DOLLARS_OF = "2026-10-01"


def _open(url: str):
    # The request goes with Python's own name, which says nothing about this Mac or its owner, as FRED asks.
    # Since December 2026 FRED drops a request that poses as a browser: the daily fetch timed out on every try
    return urllib.request.urlopen(urllib.request.Request(url), timeout=60)


def pull() -> Path:
    """Save today's copy of the whole series, exactly as received, with a note of where and when it came from."""
    dest = config.raw_dir("price_index") / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.csv"
    sec.download(URL, dest, dest.parent / "notes.jsonl", opener=_open)
    return dest


def latest() -> Path:
    """The newest pull on disk."""
    found = sorted(config.raw_dir("price_index").glob("*.csv"))
    if not found:
        raise RuntimeError("No price index on disk yet. Fetch one: make job JOB=price-index-fetch")
    return found[-1]


def months(path: Path) -> list[tuple[date, float]]:
    """Each month in a pull and its value. A month with no value was never published and is left out."""
    found = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            value = (row.get(SERIES) or "").strip()
            if value and value != ".":
                found.append((date.fromisoformat(row["observation_date"]), float(value)))
    if not found:
        raise RuntimeError(f"{path.name} holds no months of {SERIES}: FRED may have changed its file")
    return found


def load(con: duckdb.DuckDBPyConnection, path: Path) -> int:
    """Add each month whose value is new or has changed since the last pull, stamped with when this pull arrived.
    Returns how many were added."""
    at = next(
        json.loads(line)["fetched_at"]
        for line in (path.parent / "notes.jsonl").read_text().splitlines()
        if json.loads(line)["file"] == path.name
    )
    con.execute("create schema if not exists raw")
    con.execute(f"create table if not exists raw.price_index ({TABLE})")
    con.execute("create or replace temp table pulled (month date, value double)")
    con.executemany("insert into pulled values (?, ?)", months(path))
    before = con.execute("select count(*) from raw.price_index").fetchone()[0]
    con.execute(
        """
        insert into raw.price_index
        select p.month, p.value, ?::timestamptz from pulled p
        -- rule: Adds a month only when it is new or its value changed
        where p.value is distinct from (
            select arg_max(r.value, r.fetched_at) from raw.price_index r where r.month = p.month)""",
        [at],
    )
    added = con.execute("select count(*) from raw.price_index").fetchone()[0] - before
    newest = con.execute("select max(month) from raw.price_index").fetchone()[0]
    print(f"price index: {added:,} months added, newest {newest:%B %Y}", flush=True)
    return added
