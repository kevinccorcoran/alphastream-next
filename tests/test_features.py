from datetime import date

import duckdb
import pytest

from engine import features

COLUMNS = ["cik", "quarter_end", "version", "public_at", "revenue", "net_income", "equity", "total_assets"]
# Five quarters, then Q4 2024's net income is restated after Q1 2025 went public
ROWS = [
    (1, "2024-03-31", 1, "2024-05-01", 100, 10, 400, 1000),
    (1, "2024-06-30", 1, "2024-08-01", 100, 10, 420, 1050),
    (1, "2024-09-30", 1, "2024-11-01", 100, 10, 440, 1100),
    (1, "2024-12-31", 1, "2025-02-15", 100, 10, 460, 1150),
    (1, "2025-03-31", 1, "2025-05-01", 120, 20, 500, 1200),
    (1, "2024-12-31", 2, "2025-06-01", 100, 30, 460, 1150),
    # a company that skipped a quarter, and one with negative equity
    (2, "2024-03-31", 1, "2024-05-01", 100, 10, 400, 1000),
    (2, "2024-09-30", 1, "2024-11-01", 100, 10, 400, 1000),
    (2, "2024-12-31", 1, "2025-02-15", 100, 10, 400, 1000),
    (2, "2025-03-31", 1, "2025-05-01", 100, 10, 400, 1000),
    (3, "2024-03-31", 1, "2024-05-01", 100, 10, -50, 1000),
    (3, "2024-06-30", 1, "2024-08-01", 100, 10, -50, 1000),
    (3, "2024-09-30", 1, "2024-11-01", 100, 10, -50, 1000),
    (3, "2024-12-31", 1, "2025-02-15", 100, 10, -50, 1000),
    (3, "2025-03-31", 1, "2025-05-01", 100, 10, -50, 1000),
]


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    con.execute("""create schema clean; create table clean.fundamentals (
        cik integer, name varchar, ticker varchar, type varchar, industry varchar, quarter_end date, fiscal_year integer, fiscal_quarter varchar,
        version integer, public_at timestamptz, revenue double, gross_profit double, operating_income double,
        net_income double, free_cash_flow double, interest_expense double, equity double, total_assets double,
        current_assets double, current_liabilities double, current_debt double, long_term_debt double)""")
    con.executemany(f"insert into clean.fundamentals ({', '.join(COLUMNS)}) values (?, ?, ?, ?, ?, ?, ?, ?)", ROWS)
    features.build(con)
    return con


def _row(con, cik, quarter_end, version=1):
    return con.execute(
        "select ttm_net_income, round(return_on_equity, 4), round(revenue_growth, 4) "
        "from features.ratios where cik = ? and quarter_end = ? and version = ?",
        [cik, quarter_end, version],
    ).fetchone()


def test_twelve_months_add_four_quarters_and_return_on_equity_uses_the_average_equity(con):
    # 20 + 10 + 10 + 10, over (500 + 400) / 2. Revenue grew 120 against 100 a year earlier
    assert _row(con, 1, date(2025, 3, 31)) == (50, round(50 / 450, 4), 0.2)


def test_a_row_never_sees_a_restatement_made_public_after_it(con):
    assert _row(con, 1, date(2025, 3, 31))[0] == 50  # Q4's first version, public then
    assert _row(con, 1, date(2024, 12, 31), version=2)[0] == 60  # the restated Q4 counts from its own date


def test_a_missing_quarter_or_negative_equity_leaves_the_ratio_empty(con):
    assert _row(con, 2, date(2025, 3, 31))[0] is None
    assert _row(con, 3, date(2025, 3, 31))[1] is None


def test_each_row_shows_the_company_type_and_industry(con):
    con.execute(
        "update clean.fundamentals set type = case cik when 3 then 'reit' else 'ordinary' end, "
        "industry = case cik when 3 then 'Real Estate Investment Trusts' else 'Semiconductors & Related Devices' end"
    )
    features.build(con)
    assert con.execute("select distinct cik, type, industry from features.ratios order by cik").fetchall() == [
        (1, "ordinary", "Semiconductors & Related Devices"),
        (2, "ordinary", "Semiconductors & Related Devices"),
        (3, "reit", "Real Estate Investment Trusts"),
    ]


def test_the_latest_view_counts_years_back_from_each_company_s_newest_quarter(con):
    rows = con.execute(
        "select strftime(quarter_end, '%Y-%m-%d'), version, years_ago from features.ratios_latest "
        "where cik = 1 order by quarter_end desc"
    ).fetchall()
    assert rows == [
        ("2025-03-31", 1, 0),
        ("2024-12-31", 2, 0),  # the newest version only
        ("2024-09-30", 1, 0),
        ("2024-06-30", 1, 0),
        ("2024-03-31", 1, 1),
    ]


def test_a_missing_quarter_does_not_shift_the_older_years(con):
    # company 2 skipped the quarter to 2024-06-30: its 2024-03-31 quarter still belongs to a year earlier
    rows = con.execute(
        "select strftime(quarter_end, '%Y-%m-%d'), years_ago from features.ratios_latest "
        "where cik = 2 order by quarter_end desc"
    ).fetchall()
    assert rows == [("2025-03-31", 0), ("2024-12-31", 0), ("2024-09-30", 0), ("2024-03-31", 1)]


def test_a_doubled_row_stops_the_build(con):
    con.execute(
        "insert into clean.fundamentals (cik, quarter_end, version, public_at) "
        "values (1, '2025-03-31', 1, '2025-05-01')"
    )
    with pytest.raises(duckdb.ConstraintException):
        features.build(con)
