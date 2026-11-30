from datetime import date

import duckdb

from engine import clean, price_index, report


def _with_fundamentals():
    """A warehouse holding an empty clean.fundamentals, as the clean build makes it."""
    con = duckdb.connect()
    numbers = ", ".join(
        f"{c} double" for c in [*clean.CONCEPTS, "free_cash_flow", *(f"{m}_today" for m in clean.MONEY)]
    )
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
    assert "report.ratios_latest" not in _views(con)  # no ratios built yet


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
    shares. Each money figure's twin in today's dollars is it times twin."""
    for quarter in ("2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30"):
        con.execute(
            "insert into clean.fundamentals (cik, quarter_end, version, public_at, revenue, total_assets, shares, "
            "revenue_today, total_assets_today) values (1, ?, 1, ?, 100, 1000, 50, ?, ?)",
            [quarter, quarter, 100 * twin, 1000 * twin],
        )


def _today(con, statement: str, line: str):
    return con.execute(
        f"select {line}, round({line}_today, 6), todays_dollars_month from report.{statement}_trailing_years"
    ).fetchone()


def test_a_year_adds_up_its_quarters_twins_and_takes_the_year_end_balance_s():
    con = _with_fundamentals()
    _with_a_year(con)
    report.build(con)
    month = date.fromisoformat(price_index.DOLLARS_OF)
    assert _today(con, "income_statement", "revenue") == (400, 480, month)
    assert _today(con, "balance_sheet", "total_assets") == (1000, 1200, month)
    # the year carries the same today's dollars as its statements
    assert _today(con, "fundamentals", "revenue") == (400, 480, month)
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "shares" in columns and "shares_today" not in columns  # a count of shares is no money


def test_a_quarter_without_its_twin_leaves_the_year_without_today_s_dollars():
    con = _with_fundamentals()
    _with_a_year(con)
    con.execute("update clean.fundamentals set revenue_today = null where quarter_end = '2024-03-31'")
    report.build(con)
    assert _today(con, "income_statement", "revenue")[:2] == (400, None)


def test_the_price_rise_view_is_gone():
    con = _with_fundamentals()
    con.execute("create schema report; create view report.price_rise as select 1 as x")
    report.build(con)
    assert "report.price_rise" not in _views(con)
