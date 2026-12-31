"""Massive's daily bars: every US stock's open, high, low, close and volume for each session, as traded.

Massive, once called Polygon.io, is the source for prices and volume, chosen 2026-12-22. One request a session, its
grouped daily bars, returns every US stock that traded that day. The prices are as traded: never adjusted for a later
split or dividend (adjusted=false). The volume counts every US venue. The splits and the dividends come from two more
of its lists. All of it is on Massive's free plan, which allows 5 requests a minute and reaches 2 years back.

A session is fetched once it is the next day in New York: by then its late trading has ended and Massive has published
its bars (8:15 PM New York time). A day the market was closed gives an empty file and no rows. A weekday with no bars
is asked for again for a week, in case Massive published it late. A session with bars is not fetched again, so a
correction Massive makes to it later is not caught. Each fetch stays on disk exactly as received, as a new file. A
split or a dividend is added again only when what it says changes, so a correction keeps both. One that Massive
withdraws stays: the pages on disk show which ones each fetch listed.
The key goes in a header, never in the URL, because the URL is saved in the notes, which go off site."""

import gzip
import json
import time
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa

from engine import config, sec

HOST = "https://api.massive.com"
DAILY = HOST + "/v2/aggs/grouped/locale/us/market/stocks/{day}?adjusted=false"
REACH = 720  # days back the first run starts: inside the free plan's 2 years. No run asks for a session older
LATE = 7  # days back a weekday with no bars is asked for again: a holiday, or a session Massive published late
WINDOW = 60  # days back each run fetches the splits and dividends again, so a late or corrected one is caught
HISTORY_FROM = date(2003, 1, 1)  # the old system's copy of the bars begins in 2003: its splits from then on
SPACING = 12.5  # seconds between requests: 5 a minute, the free plan's limit
PAGES = 1000  # more pages than any list has: a list that never ends stops the fetch
NEW_YORK = ZoneInfo("America/New_York")
TABLES = {
    "massive_daily": "ticker varchar, day date, open double, high double, low double, close double, volume double, "
    "vwap double, trades bigint, fetched_at timestamptz",
    "massive_splits": "id varchar, ticker varchar, execution_date date, split_from double, split_to double, "
    "adjustment_type varchar, historical_adjustment_factor double, fetched_at timestamptz",
    "massive_dividends": "id varchar, ticker varchar, ex_dividend_date date, declaration_date date, record_date date, "
    "pay_date date, cash_amount double, currency varchar, frequency integer, distribution_type varchar, "
    "historical_adjustment_factor double, split_adjusted_cash_amount double, fetched_at timestamptz",
}
# Each list of events: its URL from a first day on, its table, and the fields that say what the event is. The others,
# the adjustment factors, are restated on today's share basis after each later event, so a change to them alone is
# not a new version
EVENTS = {
    "splits": (
        HOST + "/stocks/v1/splits?execution_date.gte={since}&limit=5000&sort=execution_date.asc",
        "massive_splits",
        ["ticker", "execution_date", "split_from", "split_to", "adjustment_type"],
    ),
    "dividends": (
        HOST + "/stocks/v1/dividends?ex_dividend_date.gte={since}&limit=5000&sort=ex_dividend_date.asc",
        "massive_dividends",
        [
            "ticker",
            "ex_dividend_date",
            "declaration_date",
            "record_date",
            "pay_date",
            "cash_amount",
            "currency",
            "frequency",
            "distribution_type",
        ],
    ),
}

_last_request = float("-inf")


def _open(url: str):
    """One request, with the key in a header, spaced to stay under the free plan's limit."""
    global _last_request
    key = config.setting("MASSIVE_API_KEY")
    if not key:
        raise RuntimeError("MASSIVE_API_KEY is empty in .env. A free key comes with an account at massive.com")
    time.sleep(max(0.0, _last_request + SPACING - time.monotonic()))
    _last_request = time.monotonic()
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    return urllib.request.urlopen(request, timeout=60)


def _columns(name: str) -> list[str]:
    return [column.split()[0] for column in TABLES[name].split(", ")]


def _fetched_at(path: Path) -> str:
    for line in (path.parent / "notes.jsonl").read_text().splitlines():
        note = json.loads(line)
        if note["file"] == path.name:
            return note["fetched_at"]
    raise RuntimeError(f"{path.name} has no note: its fetch did not finish")


def _read(path: Path) -> dict:
    with gzip.open(path, "rt") as f:
        return json.load(f)


def days_to_fetch(con: duckdb.DuckDBPyConnection, now: datetime | None = None) -> list[date]:
    """Each weekday with no bars held, up to yesterday in New York: those after the newest session held, and those of
    the last LATE days. The first run starts REACH days back, and no run starts further back."""
    yesterday = (now or datetime.now(UTC)).astimezone(NEW_YORK).date() - timedelta(days=1)
    reach = yesterday - timedelta(days=REACH)
    held = con.execute(
        "select count(*) from duckdb_tables() where schema_name = 'raw' and table_name = 'massive_daily'"
    ).fetchone()[0]
    newest = con.execute("select max(day) from raw.massive_daily").fetchone()[0] if held else None
    day = max(reach, min(newest + timedelta(days=1), yesterday - timedelta(days=LATE))) if newest else reach
    if newest and newest + timedelta(days=1) < reach:
        print(f"massive: skipped the sessions after {newest} and before {reach}: further back than REACH", flush=True)
    have = (
        {row[0] for row in con.execute("select distinct day from raw.massive_daily where day >= ?", [day]).fetchall()}
        if held
        else set()
    )
    days = []
    while day <= yesterday:
        if day.weekday() < 5 and day not in have:
            days.append(day)
        day += timedelta(days=1)
    return days


def fetch_day(day: date) -> Path:
    """Save one session's bars as received, as a new file each time: a later run never reads an earlier one's file."""
    folder = config.raw_dir("massive") / "daily"
    dest = folder / f"{day:%Y%m%d}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json.gz"
    sec.download(DAILY.format(day=day.isoformat()), dest, folder / "notes.jsonl", opener=_open)
    return dest


def bars(path: Path) -> list[dict]:
    """Each stock's bar in a fetched session. A day the market was closed has none."""
    doc = _read(path)
    if doc.get("status") not in ("OK", "DELAYED") or doc.get("adjusted") is not False:
        raise RuntimeError(f"{path.name} is not a session's bars as traded: Massive may have changed its file")
    found = [
        {
            "ticker": r["T"],
            "open": r["o"],
            "high": r["h"],
            "low": r["l"],
            "close": r["c"],
            "volume": r["v"],
            "vwap": r.get("vw"),
            "trades": r.get("n"),
        }
        for r in doc.get("results") or []
    ]
    if doc.get("resultsCount", 0) != len(found):
        raise RuntimeError(f"{path.name} says it holds {doc.get('resultsCount')} bars, not {len(found)}")
    return found


def _batch(con: duckdb.DuckDBPyConnection, table: str, rows: list[dict]) -> None:
    """The rows into a temporary table with the raw table's columns, its fetched_at aside."""
    columns = [c for c in _columns(table) if c != "fetched_at"]
    types = ", ".join(c for c in TABLES[table].split(", ") if not c.startswith("fetched_at"))
    con.execute(f"create or replace temp table batch ({types})")
    if rows:
        con.register("arrived", pa.Table.from_pylist(rows))
        con.execute(f"insert into batch by name select {', '.join(columns)} from arrived")
        con.unregister("arrived")


def load(con: duckdb.DuckDBPyConnection, path: Path) -> int:
    """Add each bar of a session that is new or changed since the last fetch, stamped with when this fetch arrived.
    Returns how many were added."""
    day = datetime.strptime(path.name[:8], "%Y%m%d").date()
    con.execute("create schema if not exists raw")
    con.execute(f"create table if not exists raw.massive_daily ({TABLES['massive_daily']})")
    found = bars(path)
    _batch(con, "massive_daily", [{**b, "day": day} for b in found])
    before = con.execute("select count(*) from raw.massive_daily").fetchone()[0]
    con.execute(
        """
        insert into raw.massive_daily
        select b.ticker, b.day, b.open, b.high, b.low, b.close, b.volume, b.vwap, b.trades, $at::timestamptz
        from batch b
        -- rule: Adds a bar only when it is new or one of its values changed
        where (b.open, b.high, b.low, b.close, b.volume, b.vwap, b.trades) is distinct from (
            select arg_max((r.open, r.high, r.low, r.close, r.volume, r.vwap, r.trades), r.fetched_at)
            from raw.massive_daily r where r.ticker = b.ticker and r.day = b.day)""",
        {"at": _fetched_at(path)},
    )
    added = con.execute("select count(*) from raw.massive_daily").fetchone()[0] - before
    print(f"massive: {day}: {added:,} bars added of {len(found):,}", flush=True)
    return added


def fetch_events(kind: str, since: date) -> list[Path]:
    """Save every page of one list of events, splits or dividends, from that day on, each page as received."""
    folder = config.raw_dir("massive") / kind
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    url, paths = EVENTS[kind][0].format(since=since.isoformat()), []
    while url:
        if len(paths) == PAGES:
            raise RuntimeError(f"Massive's {kind} ran past {PAGES} pages: its next page may never end")
        dest = folder / f"{stamp}-{len(paths) + 1:03d}.json.gz"
        sec.download(url, dest, folder / "notes.jsonl", opener=_open)
        paths.append(dest)
        url = _read(dest).get("next_url")
    return paths


def load_events(con: duckdb.DuckDBPyConnection, kind: str, path: Path) -> int:
    """Add each event on a page that is new or says something new since the last fetch. Returns how many were added."""
    _, table, says = EVENTS[kind]
    doc = _read(path)
    if doc.get("status") != "OK":
        raise RuntimeError(f"{path.name} is not a page of {kind}: Massive may have changed its file")
    columns = [c for c in _columns(table) if c != "fetched_at"]
    rows = [{c: r.get(c) for c in columns} for r in doc.get("results") or []]
    if any(not r["id"] or not r["ticker"] for r in rows):
        raise RuntimeError(f"{path.name} has {kind} with no id or ticker: Massive may have changed its file")
    con.execute("create schema if not exists raw")
    con.execute(f"create table if not exists raw.{table} ({TABLES[table]})")
    _batch(con, table, rows)
    before = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
    arrived = ", ".join("b." + c for c in columns)
    new, old = ", ".join("b." + c for c in says), ", ".join("r." + c for c in says)
    con.execute(
        f"""
        insert into raw.{table}
        select {arrived}, $at::timestamptz from batch b
        -- rule: Adds an event only when it is new or what it says changed
        where ({new}) is distinct from (
            select arg_max(({old}), r.fetched_at) from raw.{table} r where r.id = b.id)""",
        {"at": _fetched_at(path)},
    )
    added = con.execute(f"select count(*) from raw.{table}").fetchone()[0] - before
    print(f"massive: {path.name}: {added:,} {kind} added of {len(rows):,}", flush=True)
    return added


def daily(con: duckdb.DuckDBPyConnection, now: datetime | None = None) -> None:
    """Fetch and add the splits and dividends of the last WINDOW days, or from the first session to fetch when that
    reaches further back, then each session to fetch. The events come first: a run cut off among its sessions has
    already added the events of every session it added, and the next run starts after them."""
    sec._check_disk(config.raw_dir("massive"), sec.MIN_FREE_GB_DAILY)
    days = days_to_fetch(con, now)
    today = (now or datetime.now(UTC)).astimezone(NEW_YORK).date()
    since = min([*days[:1], today - timedelta(days=WINDOW)])
    for kind in EVENTS:
        for path in fetch_events(kind, since):
            load_events(con, kind, path)
    print(f"massive: {len(days)} sessions to fetch", flush=True)
    for day in days:
        load(con, fetch_day(day))


def history(con: duckdb.DuckDBPyConnection) -> None:
    """Fetch and add every split Massive lists since HISTORY_FROM, once. The old system's copy of the bars, adjusted
    for each split up to the day it was fetched, is put back as traded with them. Its own list misses most."""
    for path in fetch_events("splits", HISTORY_FROM):
        load_events(con, "splits", path)
