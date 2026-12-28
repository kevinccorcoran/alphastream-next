"""clean.returns: each session's return with its splits and dividends, from the stock's last bar, tied to the pool's
member that held the ticker that day."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import duckdb
import pytest

from engine import bars, massive, old_prices, pool, returns


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    con.execute("create schema raw")
    con.execute("create schema clean")
    for table, columns in {**massive.TABLES, **old_prices.TABLES}.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    return con


def _bar(con, ticker, day, close):
    con.execute(
        "insert into raw.massive_daily (ticker, day, open, high, low, close, volume, fetched_at) "
        "values (?, ?, ?, ?, ?, ?, 1000, '2026-12-22 16:00:00+00')",
        [ticker, day, close, close, close, close],
    )


def _split(con, ticker, day, split_from, split_to):
    con.execute(
        "insert into raw.massive_splits (id, ticker, execution_date, split_from, split_to, fetched_at) "
        "values (?, ?, ?, ?, ?, '2026-12-22 16:00:00+00')",
        [f"{ticker}{day}", ticker, day, split_from, split_to],
    )


def _dividend(con, id, ticker, day, cash, currency="USD"):
    con.execute(
        "insert into raw.massive_dividends (id, ticker, ex_dividend_date, cash_amount, currency, fetched_at) "
        "values (?, ?, ?, ?, ?, '2026-12-22 16:00:00+00')",
        [id, ticker, day, cash, currency],
    )


def _member(con, cik, ticker, listed_from="2000-01-01", listed_until=None):
    con.execute(
        "insert into clean.pool (cik, ticker, listed_from, listed_until, in_pool) values (?, ?, ?, ?, true)",
        [cik, ticker, listed_from, listed_until],
    )


def _returns(con) -> dict:
    bars.build(con)
    returns.build(con)
    rows = con.execute(
        "select ticker, day, cik, prev_day, split, dividend, total_return, look from clean.returns"
    ).fetchall()
    return {
        (t, d): (cik, prev, split, div, None if r is None else round(r, 6), look)
        for t, d, cik, prev, split, div, r, look in rows
    }


def test_a_return_runs_from_the_last_close(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    _bar(con, "ACME", "2025-01-03", 110.0)
    found = _returns(con)
    assert found[("ACME", date(2025, 1, 2))] == (None, None, 1, 0, None, None)  # the first bar has none
    assert found[("ACME", date(2025, 1, 3))] == (None, date(2025, 1, 2), 1, 0, 0.1, None)


def test_a_split_puts_the_last_close_in_today_s_shares(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    _bar(con, "ACME", "2025-01-03", 52.0)
    _split(con, "ACME", "2025-01-03", 1, 2)
    assert _returns(con)[("ACME", date(2025, 1, 3))] == (None, date(2025, 1, 2), 2, 0, 0.04, None)


def test_a_dividend_is_added_once_and_only_in_dollars(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    _bar(con, "ACME", "2025-01-03", 99.0)
    _dividend(con, "a", "ACME", "2025-01-03", 2.0)
    _dividend(con, "b", "ACME", "2025-01-03", 2.0)  # the same dividend listed twice
    _dividend(con, "c", "ACME", "2025-01-03", 50.0, currency="JPY")
    assert _returns(con)[("ACME", date(2025, 1, 3))] == (None, date(2025, 1, 2), 1, 2.0, 0.01, None)


def test_two_dividends_on_a_day_both_count(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    _bar(con, "ACME", "2025-01-03", 97.0)
    _dividend(con, "a", "ACME", "2025-01-03", 2.0)
    _dividend(con, "b", "ACME", "2025-01-03", 1.0)  # a special dividend beside the regular one
    assert _returns(con)[("ACME", date(2025, 1, 3))][3:5] == (3.0, 0.0)


def test_a_session_with_no_bar_is_never_filled_in(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    _bar(con, "ACME", "2025-01-06", 99.0)
    _dividend(con, "a", "ACME", "2025-01-03", 2.0)  # its ex-dividend day has no bar
    found = _returns(con)
    assert set(found) == {("ACME", date(2025, 1, 2)), ("ACME", date(2025, 1, 6))}
    assert found[("ACME", date(2025, 1, 6))] == (None, date(2025, 1, 2), 1, 2.0, 0.01, None)


def test_a_split_the_price_does_not_show_is_left_out_and_marked(con):
    _bar(con, "ACME", "2025-01-02", 5.0)
    _bar(con, "ACME", "2025-01-03", 5.2)
    _split(con, "ACME", "2025-01-03", 10, 1)  # a 1 for 10 reverse split, but the price barely moved
    assert _returns(con)[("ACME", date(2025, 1, 3))] == (None, date(2025, 1, 2), 1, 0, 0.04, returns.NO_SPLIT)


def test_a_jump_with_no_split_is_kept_and_marked(con):
    _bar(con, "ACME", "2025-01-02", 1.0)
    _bar(con, "ACME", "2025-01-03", 4.0)
    assert _returns(con)[("ACME", date(2025, 1, 3))] == (None, date(2025, 1, 2), 1, 0, 3.0, returns.NO_SPLIT_JUMP)


def test_a_return_is_known_when_massive_publishes_the_session(con):
    _bar(con, "ACME", "2025-01-02", 100.0)
    bars.build(con)
    returns.build(con)
    (public_at,) = con.execute("select public_at from clean.returns").fetchone()
    assert public_at == datetime(2025, 1, 2, 20, 15, tzinfo=ZoneInfo("America/New_York"))


def test_a_ticker_is_tied_to_the_member_that_held_it_that_day(con):
    _member(con, 1, "ACME", listed_from="2025-01-03")
    _member(con, 2, None, listed_until="2025-01-03")  # a delisted member: the pool kept no ticker
    con.execute(
        "insert into raw.old_tickers (ticker, cik, list_date, delisted_utc) "
        "values ('GONE', 2, '2010-01-04', '2025-01-03 21:00:00+00'), ('ETF', 99, '2010-01-04', null)"
    )
    con.execute("insert into clean.pool (cik, ticker, in_pool) values (3, 'FUND', false)")  # out of the pool
    for ticker in ("ACME", "GONE", "ETF", "FUND"):
        _bar(con, ticker, "2025-01-02", 10.0)
        _bar(con, ticker, "2025-01-03", 10.0)
    found = {key: row[0] for key, row in _returns(con).items()}
    assert found == {
        ("ACME", date(2025, 1, 2)): None,  # before the member was listed
        ("ACME", date(2025, 1, 3)): 1,
        ("GONE", date(2025, 1, 2)): 2,  # by the old system's list of tickers
        ("GONE", date(2025, 1, 3)): 2,
        ("ETF", date(2025, 1, 2)): None,  # no member
        ("ETF", date(2025, 1, 3)): None,
        ("FUND", date(2025, 1, 2)): None,
        ("FUND", date(2025, 1, 3)): None,
    }


def test_without_the_bars_the_returns_are_empty(con):
    con.execute("drop table raw.massive_daily")
    assert _returns(con) == {}
