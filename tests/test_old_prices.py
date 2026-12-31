"""The old system's copy of the bars: loaded as exported, and put back as traded in clean.bars, where Massive's own
bars win and the two must agree."""

import gzip
import json
import struct
from datetime import date, datetime

import duckdb
import pytest

from engine import bars, massive, old_prices


def _raw_bits(volume: int) -> float:
    """A volume as the old system stored most: an integer's raw bits, read as a double."""
    return struct.unpack("<d", struct.pack("<q", volume))[0]


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    con.execute("create schema raw")
    con.execute("create schema clean")
    for table, columns in {**massive.TABLES, **old_prices.TABLES}.items():
        con.execute(f"create table raw.{table} ({columns})")
    return con


def _old(con, ticker, day, close, volume, processed_at, table="old_bars"):
    con.execute(
        f"insert into raw.{table} (ticker, date, open, high, low, close, volume, processed_at) "
        "values (?, ?, ?, ?, ?, ?, ?, ?)",
        [ticker, day, close, close, close, close, volume, processed_at],
    )


def _feed(con, ticker, day, close, volume, fetched_at="2026-12-22 16:00:00+00"):
    con.execute(
        "insert into raw.massive_daily (ticker, day, open, high, low, close, volume, fetched_at) "
        "values (?, ?, ?, ?, ?, ?, ?, ?)",
        [ticker, day, close, close, close, close, volume, fetched_at],
    )


def _split(con, ticker, day, split_from, split_to):
    con.execute(
        "insert into raw.massive_splits (id, ticker, execution_date, split_from, split_to, fetched_at) "
        "values (?, ?, ?, ?, ?, '2026-12-22 16:00:00+00')",
        [f"{ticker}{day}", ticker, day, split_from, split_to],
    )


def _bars(con) -> dict:
    return {
        (t, d): (c, v, s)
        for t, d, c, v, s in con.execute("select ticker, day, close, volume, source from clean.bars").fetchall()
    }


def test_an_old_bar_is_put_back_as_traded_and_its_volume_read_back(con):
    # fetched in August 2025, a year after Apple's 4-for-1 split: adjusted for it, its volume stored as raw bits
    _old(con, "AAPL", "2020-08-27", 125.01, _raw_bits(155_516_384), "2025-08-08 21:38:05")
    _split(con, "AAPL", "2020-08-31", 1, 4)
    # fetched in August 2026: adjusted for the 10-for-1 split of June 2024, not for one after the fetch
    _old(con, "NVDA", "2024-06-07", 120.888, 412_263_200, "2026-08-28 08:09:47")
    _split(con, "NVDA", "2024-06-10", 1, 10)
    _split(con, "NVDA", "2026-09-01", 1, 2)
    bars.build(con)
    found = _bars(con)
    close, volume, source = found["AAPL", date(2020, 8, 27)]
    assert round(close, 2) == 500.04 and volume == 155_516_384 / 4 and source == "old system"
    close, volume, _ = found["NVDA", date(2024, 6, 7)]
    assert round(close, 2) == 1208.88 and volume == 41_226_320


def test_only_stocks_on_trading_days_fetched_after_their_close_are_kept(con):
    _old(con, "X:BTCUSD", "2025-06-02", 105_000.0, 10.0, "2025-08-08 21:38:05")  # crypto
    _old(con, "MSFT", "2025-06-07", 470.0, 100.0, "2025-08-08 21:38:05")  # a Saturday
    _old(con, "ET", "2025-08-08", 17.31, 100.0, "2025-08-08 20:00:00")  # 14:00 in New York: the session still open
    _old(con, "MSFT", "2025-06-06", 470.0, 100.0, "2025-08-08 21:38:05")
    bars.build(con)
    assert set(_bars(con)) == {("MSFT", date(2025, 6, 6))}


def test_a_session_in_both_old_lists_is_taken_from_the_listed_stocks(con):
    _old(con, "SIVB", "2023-03-08", 267.83, 100.0, "2025-08-08 21:38:05")
    _old(con, "SIVB", "2023-03-08", 1.0, 100.0, "2025-08-08 21:38:05", table="old_delisted_bars")
    _old(con, "SIVB", "2023-03-09", 106.04, 100.0, "2025-08-08 21:38:05", table="old_delisted_bars")
    bars.build(con)
    found = _bars(con)
    assert found["SIVB", date(2023, 3, 8)][0] == 267.83 and found["SIVB", date(2023, 3, 9)][0] == 106.04


def test_massive_s_newest_bar_wins_over_the_old_copy(con):
    _old(con, "MSFT", "2025-01-02", 418.58, 16_896_500.0, "2025-08-08 21:38:05")
    _feed(con, "MSFT", "2025-01-02", 418.5, 16_896_469.0, "2026-12-22 15:00:00+00")
    _feed(con, "MSFT", "2025-01-02", 418.58, 16_896_469.0, "2026-12-22 16:00:00+00")  # a correction
    bars.build(con)
    assert _bars(con) == {("MSFT", date(2025, 1, 2)): (418.58, 16_896_469.0, "massive")}


def test_the_build_stops_when_the_old_bars_put_back_disagree_with_massive_s(con):
    _old(con, "AAPL", "2025-01-02", 243.85, 55_740_700.0, "2025-08-08 21:38:05")
    _feed(con, "AAPL", "2025-01-02", 243.85 * 4, 55_740_731.0)  # as if a split were missing
    with pytest.raises(RuntimeError, match="agree with Massive's on too few sessions"):
        bars.build(con)


def test_volumes_that_differ_alone_never_stop_the_build(con):
    _old(con, "AAPL", "2025-01-02", 243.85, 55_740_700.0, "2025-08-08 21:38:05")
    _feed(con, "AAPL", "2025-01-02", 243.85, 58_000_000.0)  # trades reported after the old system's fetch
    bars.build(con)
    assert _bars(con)[("AAPL", date(2025, 1, 2))] == (243.85, 58_000_000.0, "massive")


def test_without_the_old_copy_the_bars_are_massive_s_alone(con):
    con.execute("drop table raw.old_bars")
    _feed(con, "MSFT", "2025-01-02", 418.58, 16_896_469.0)
    bars.build(con)
    assert _bars(con) == {("MSFT", date(2025, 1, 2)): (418.58, 16_896_469.0, "massive")}


def test_without_massive_s_bars_the_bars_are_empty(con):
    con.execute("drop table raw.massive_daily")
    bars.build(con)
    assert _bars(con) == {}


def _exported(folder, rows: dict[str, list[str]], counted: dict[str, int] | None = None):
    """An export on disk as the tool leaves it: each table as Postgres writes it, and a note with its row count."""
    folder.mkdir(parents=True)
    for table, exported in old_prices.FILES.items():
        header = ",".join(c.split(" ", 1)[0] for c in old_prices.TABLES[table].split(", "))
        lines = [header, *rows.get(table, [])]
        with gzip.open(folder / f"{exported}.csv.gz", "wt") as f:
            f.write("\n".join(lines) + "\n")
        note = {"file": f"{exported}.csv.gz", "rows": (counted or {}).get(table, len(lines) - 1)}
        with open(folder / "notes.jsonl", "a") as f:
            f.write(json.dumps(note) + "\n")


def test_the_newest_export_is_loaded_as_exported(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    history = tmp_path / "raw" / "old_system" / "history"
    _exported(history / "20261201T000000Z", {})
    bar = f"2020-08-27,127.14,127.49,123.83,125.01,125.01,{_raw_bits(155_516_384)!r},0,0,0,2025-08-08 21:38:05,AAPL,x"
    _exported(
        history / "20261222T161419Z",
        {"old_bars": [bar], "old_tickers": ['TWTR,"Twitter, Inc.",XNYS,usd,us,stocks,f,,t,,,CS,0001418091,,,,,']},
    )
    con = duckdb.connect()
    old_prices.load(con)
    assert con.execute("select ticker, close, volume from raw.old_bars").fetchall() == [
        ("AAPL", 125.01, _raw_bits(155_516_384))  # the raw bits, as exported: clean reads them back
    ]
    assert con.execute("select name, cik from raw.old_tickers").fetchall() == [("Twitter, Inc.", 1418091)]


def test_an_export_whose_rows_do_not_match_its_note_stops_the_load(tmp_path):
    _exported(tmp_path / "export", {"old_splits": ["E1,AAPL,2020-08-31,1,4,2026-12-15 21:17:54+00"]}, {"old_splits": 2})
    with pytest.raises(RuntimeError, match="raw.old_splits has 1 rows, but its export wrote 2"):
        old_prices.load(duckdb.connect(), tmp_path / "export")


def test_without_an_export_the_load_says_how_to_make_one(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with pytest.raises(RuntimeError, match="export_old_prices.py"):
        old_prices.load(duckdb.connect())


def test_massive_s_splits_are_fetched_once_from_2003(monkeypatch, con):
    asked = []
    monkeypatch.setattr(massive, "fetch_events", lambda kind, since: asked.append((kind, since)) or [])
    massive.history(con)
    assert asked == [("splits", date(2003, 1, 1))]
    assert massive.HISTORY_FROM <= datetime(2003, 9, 10).date()  # the old copy's first session
