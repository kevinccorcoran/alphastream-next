from datetime import date

import duckdb

from engine import clean, price_index, report


def _with_fundamentals():
    """A warehouse holding an empty clean.fundamentals, as the clean build makes it."""
    con = duckdb.connect()
    numbers = ", ".join(f"{c} double" for c in [*clean.CONCEPTS, "free_cash_flow"])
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


def _with_a_year(con):
    """Company 1's twelve months to 2024-09-30: 100 of revenue a quarter, and at the year end 1,000 of assets and 50
    shares."""
    for quarter in ("2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30"):
        con.execute(
            "insert into clean.fundamentals (cik, quarter_end, version, public_at, revenue, total_assets, shares) "
            "values (1, ?, 1, ?, 100, 1000, 50)",
            [quarter, quarter],
        )


def _with_prices(con, months: dict, at: str = "2026-11-30"):
    con.execute("create schema if not exists raw")
    con.execute(f"create table if not exists raw.price_index ({price_index.TABLE})")
    con.executemany("insert into raw.price_index values (?, ?, ?)", [(m, v, at) for m, v in months.items()])


# Prices at 100 from October 2023 to March 2024 and 120 from April to September 2024, so the twelve months to
# September 2024 average 110. The newest month, September 2025, is at 132
PRICES = {
    **{date(2023, m, 1): 100.0 for m in (10, 11, 12)},
    **{date(2024, m, 1): 100.0 if m <= 3 else 120.0 for m in range(1, 10)},
    date(2025, 9, 1): 132.0,
}


def _today(con, statement: str, line: str):
    return con.execute(
        f"select {line}, round({line}_today, 6), todays_dollars_month from report.{statement}_trailing_years"
    ).fetchone()


def test_a_year_s_flows_rise_by_its_average_prices_and_a_balance_by_its_last_month_s():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con, PRICES)
    report.build(con)
    assert _today(con, "income_statement", "revenue") == (400, 480, date(2025, 9, 1))  # 132 over 110
    assert _today(con, "balance_sheet", "total_assets") == (1000, 1100, date(2025, 9, 1))  # 132 over 120
    # the year carries the same today's dollars as its statements
    assert _today(con, "fundamentals", "revenue") == (400, 480, date(2025, 9, 1))
    assert _today(con, "fundamentals", "total_assets") == (1000, 1100, date(2025, 9, 1))
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "shares" in columns and "shares_today" not in columns  # a count of shares is no money


def test_a_month_never_published_takes_the_month_before():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con, {m: v for m, v in PRICES.items() if m != date(2024, 9, 1)})
    report.build(con)
    assert _today(con, "balance_sheet", "total_assets")[1] == 1100  # August's prices, also 120


def test_a_corrected_month_counts_at_its_newest_value():
    con = _with_fundamentals()
    _with_a_year(con)
    _with_prices(con, {**PRICES, date(2025, 9, 1): 130.0})
    _with_prices(con, {date(2025, 9, 1): 132.0}, at="2026-12-01")  # corrected the next day
    report.build(con)
    assert _today(con, "income_statement", "revenue")[1] == 480


def test_without_the_price_index_the_statements_show_the_dollars_as_filed():
    con = _with_fundamentals()
    _with_a_year(con)
    report.build(con)
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "revenue" in columns and "revenue_today" not in columns
    assert "report.price_rise" not in _views(con)
