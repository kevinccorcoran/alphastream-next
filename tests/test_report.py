"""The report views, and the dollars they show at today's prices."""

from datetime import date
from pathlib import Path

import duckdb

from engine import clean, price_index, report


def _with_fundamentals():
    """A warehouse holding an empty clean.fundamentals, as the clean build makes it."""
    con = duckdb.connect()
    numbers = ", ".join(f"{c} double" for c in [*clean.CONCEPTS, "free_cash_flow", *(f"{m}_real" for m in clean.MONEY)])
    con.execute(f"""create schema clean; create table clean.fundamentals (
        cik integer, name varchar, ticker varchar, exchange varchar, industry varchar, type varchar, quarter_end date,
        fiscal_year integer, fiscal_quarter varchar, version integer, public_at timestamptz, {numbers})""")
    return con


def _views(con) -> set[str]:
    found = con.execute("select schema_name || '.' || view_name from duckdb_views() where not internal").fetchall()
    return {name for (name,) in found}


def test_each_view_waits_for_the_table_it_reads():
    con = duckdb.connect()
    report.build(con)
    assert not con.execute("select * from duckdb_schemas() where schema_name = 'report'").fetchall()
    con = _with_fundamentals()
    report.build(con)
    assert {"report.fundamentals_latest", "report.fundamentals_trailing_years"} <= _views(con)
    assert "report.ratios_latest" in _views(con)  # worked out from the newest numbers, no ratios table needed


def test_each_view_is_built_in_a_file_named_after_it():
    con = _with_fundamentals()
    con.execute("create schema raw; create table raw.price_index (month date, value double, fetched_at timestamptz)")
    report.build(con)
    files = {p.stem for p in Path(report.__file__).parent.glob("*.py") if p.name != "__init__.py"}
    assert {name.removeprefix("report.") for name in _views(con)} == files


def test_views_no_longer_built_are_dropped_wherever_a_warehouse_has_them():
    con = _with_fundamentals()
    con.execute("create schema features; create schema report")
    for name in report.DROPPED:
        con.execute(f"create view {name} as select 1 as x")
    report.build(con)
    assert not _views(con) & set(report.DROPPED)
    assert {name.split(".")[0] for name in _views(con)} == {"report"}


def _with_a_year(con, twin=1.2):
    """Company 1's twelve months to 2024-09-30: 100 of revenue a quarter, and at the year end 1,000 of assets and 50
    shares. Each money figure's twin in 2012 dollars is it times twin."""
    for quarter in ("2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30"):
        con.execute(
            "insert into clean.fundamentals (cik, quarter_end, version, public_at, revenue, total_assets, shares, "
            "revenue_real, total_assets_real) values (1, ?, 1, ?, 100, 1000, 50, ?, ?)",
            [quarter, quarter, 100 * twin, 1000 * twin],
        )


def _with_prices(con, base=200.0, today=300.0, at="2026-11-30"):
    """The price index at base in the twins' month and at today in today's month: prices rose by half."""
    con.execute("create schema if not exists raw")
    con.execute(f"create table if not exists raw.price_index ({price_index.TABLE})")
    con.executemany(
        "insert into raw.price_index values (?, ?, ?)",
        [(price_index.BASE_OF, base, at), (price_index.DOLLARS_OF, today, at)],
    )


def _today(con, statement: str, line: str):
    return con.execute(
        f"select {line}, round({line}_today, 6), todays_dollars_month from report.{statement}_trailing_years"
    ).fetchone()


MONTH = date.fromisoformat(price_index.DOLLARS_OF)


def test_a_year_raises_its_quarters_twins_to_today_s_prices():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con)
    report.build(con)
    # four quarters of 120 in 2012 dollars, raised by half: 720. The year end's 1,200 of assets: 1,800
    assert _today(con, "income_statement", "revenue") == (400, 720, MONTH)
    assert _today(con, "balance_sheet", "total_assets") == (1000, 1800, MONTH)
    assert _today(con, "fundamentals", "revenue") == (400, 720, MONTH)  # the year carries the same as its statements
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "shares" in columns and "shares_today" not in columns  # a count of shares is no money


def test_today_s_dollars_are_whole_dollars():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con, today=301.0)  # prices rose 50.5%: each quarter's 120 is 180.6 today
    report.build(con)
    found = con.execute(
        "select revenue_today, typeof(revenue_today) from report.income_statement_trailing_years"
    ).fetchone()
    assert found == (722, "BIGINT")  # 722.4 for the year, rounded once
    assert _today(con, "balance_sheet", "total_assets")[1] == 1806


def test_a_corrected_month_counts_at_its_newest_value():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con, today=280.0)
    _with_prices(con, today=300.0, at="2026-12-01")  # corrected the next day
    report.build(con)
    assert _today(con, "income_statement", "revenue")[1] == 720


def test_a_quarter_without_its_twin_leaves_the_year_without_today_s_dollars():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con)
    con.execute("update clean.fundamentals set revenue_real = null where quarter_end = '2024-03-31'")
    report.build(con)
    assert _today(con, "income_statement", "revenue")[:2] == (400, None)


def test_without_the_price_index_today_s_dollars_stay_empty():
    con = _with_fundamentals()
    _with_a_year(con)
    report.build(con)
    assert _today(con, "income_statement", "revenue")[:2] == (400, None)


def test_the_price_rise_view_is_gone():
    con = _with_fundamentals()
    con.execute("create schema report; create view report.price_rise as select 1 as x")
    report.build(con)
    assert "report.price_rise" not in _views(con)
