"""The report views, and the 2012 dollars they show beside each money line."""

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


def _real(con, statement: str, line: str):
    return con.execute(
        f"select {line}, {line}_real, real_dollars_month from report.{statement}_trailing_years"
    ).fetchone()


MONTH = date.fromisoformat(price_index.BASE_OF)


def test_a_year_adds_up_its_quarters_twins_in_2012_dollars():
    con = _with_fundamentals()
    _with_a_year(con)
    report.build(con)
    # four quarters of 120 in 2012 dollars: 480. The year end's 1,000 of assets: 1,200
    assert _real(con, "income_statement", "revenue") == (400, 480, MONTH)
    assert _real(con, "balance_sheet", "total_assets") == (1000, 1200, MONTH)
    assert _real(con, "fundamentals", "revenue") == (400, 480, MONTH)  # the year carries the same as its statements
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "shares" in columns and "shares_real" not in columns  # a count of shares is no money
    assert not {c for c in columns if c.endswith("_today")}  # one inflation-free figure, under one name


def test_2012_dollars_are_whole_dollars():
    con = _with_fundamentals()
    _with_a_year(con, twin=1.2014)  # each quarter's 100 is 120.14 in 2012 dollars
    report.build(con)
    found = con.execute(
        "select revenue_real, typeof(revenue_real) from report.income_statement_trailing_years"
    ).fetchone()
    assert found == (481, "BIGINT")  # 480.56 for the year, rounded once
    assert _real(con, "balance_sheet", "total_assets")[1] == 1201


def test_a_quarter_without_its_twin_leaves_the_year_without_2012_dollars():
    con = _with_fundamentals()
    _with_a_year(con)
    con.execute("update clean.fundamentals set revenue_real = null where quarter_end = '2024-03-31'")
    report.build(con)
    assert _real(con, "income_statement", "revenue")[:2] == (400, None)


def test_the_price_rise_view_is_gone():
    con = _with_fundamentals()
    con.execute("create schema report; create view report.price_rise as select 1 as x")
    report.build(con)
    assert "report.price_rise" not in _views(con)
