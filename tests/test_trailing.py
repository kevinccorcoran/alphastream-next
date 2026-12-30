"""clean.fundamentals_trailing on hand-made companies: the twelve months ending at each quarter, as they could be known
when it went public."""

from datetime import date

import duckdb
import pytest

from engine import clean, features, trailing

COLUMNS = [
    "cik",
    "quarter_end",
    "version",
    "public_at",
    "revenue",
    "net_income",
    "total_assets",
    "shares",
    "revenue_real",
    "net_income_real",
    "total_assets_real",
    "eps_basic",
]
ROWS = [
    # Company 1: five quarters. Then Q4 2024's net income is restated, after Q1 2025 went public, and Q1 2025's
    # revenue a month later
    (1, "2024-03-31", 1, "2024-05-01", 100, 10, 1000, 50, 120, 12, 1200, 0.2),
    (1, "2024-06-30", 1, "2024-08-01", 100, 10, 1050, 50, 120, 12, 1260, 0.2),
    (1, "2024-09-30", 1, "2024-11-01", 100, 10, 1100, 50, 120, 12, 1320, 0.2),
    (1, "2024-12-31", 1, "2025-02-15", 100, 10, 1150, 50, 120, 12, 1380, 0.2),
    (1, "2025-03-31", 1, "2025-05-01", 120, 20, 1200, 60, 132, 22, 1320, 0.4),
    (1, "2024-12-31", 2, "2025-06-01", 100, 30, 1150, 50, 120, 36, 1380, 0.6),
    (1, "2025-03-31", 2, "2025-07-01", 121, 20, 1200, 60, 133, 22, 1320, 0.4),
    # Company 2 skipped the quarter to June 2024
    (2, "2024-03-31", 1, "2024-05-01", 100, 10, 1000, 50, 120, 12, 1200, 0.2),
    (2, "2024-09-30", 1, "2024-11-01", 100, 10, 1000, 50, 120, 12, 1200, 0.2),
    (2, "2024-12-31", 1, "2025-02-15", 100, 10, 1000, 50, 120, 12, 1200, 0.2),
    (2, "2025-03-31", 1, "2025-05-01", 100, 10, 1000, 50, 120, 12, 1200, 0.2),
]


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    numbers = ", ".join(f"{c} double" for c in [*clean.CONCEPTS, "free_cash_flow", *(f"{m}_real" for m in clean.MONEY)])
    con.execute(f"""create schema clean; create table clean.fundamentals (
        cik integer, name varchar, ticker varchar, exchange varchar, industry varchar, type varchar, quarter_end date,
        fiscal_year integer, fiscal_quarter varchar, version integer, public_at timestamptz, {numbers})""")
    marks = ", ".join("?" for _ in COLUMNS)
    con.executemany(f"insert into clean.fundamentals ({', '.join(COLUMNS)}) values ({marks})", ROWS)
    trailing.build(con)
    return con


def _row(con, cik, quarter_end, version=1, figures="complete, revenue, net_income"):
    return con.execute(
        f"select {figures} from clean.fundamentals_trailing where cik = ? and quarter_end = ? and version = ?",
        [cik, quarter_end, version],
    ).fetchone()


def test_a_figure_that_adds_up_is_the_last_four_quarters(con):
    assert _row(con, 1, date(2024, 12, 31)) == (True, 400, 40)
    assert _row(con, 1, date(2025, 3, 31)) == (True, 420, 50)  # 100 + 100 + 100 + 120, and 10 + 10 + 10 + 20


def test_a_row_never_sees_a_correction_made_public_after_it_and_the_next_version_does(con):
    assert _row(con, 1, date(2025, 3, 31))[2] == 50  # Q4's first 10: its restated 30 went public a month later
    assert _row(con, 1, date(2024, 12, 31), version=2)[2] == 60  # the restated Q4, from its own date
    assert _row(con, 1, date(2025, 3, 31), version=2) == (True, 421, 70)  # public after it, so it reads the 30


def test_a_balance_and_the_shares_are_the_quarter_end_s(con):
    assert _row(con, 1, date(2025, 3, 31), figures="total_assets, shares") == (1200, 60)
    assert _row(con, 1, date(2024, 3, 31), figures="total_assets, shares") == (1000, 50)  # with no year behind it too


def test_the_2012_dollars_add_up_the_four_twins_and_a_balance_takes_the_quarter_end_s(con):
    figures = "revenue_real, net_income_real, total_assets_real"
    assert _row(con, 1, date(2024, 12, 31), figures=figures) == (480, 48, 1380)
    assert _row(con, 1, date(2025, 3, 31), figures=figures) == (492, 58, 1320)  # 120 + 120 + 120 + 132


def test_a_quarter_without_its_twin_leaves_the_year_without_2012_dollars(con):
    con.execute("update clean.fundamentals set revenue_real = null where cik = 1 and quarter_end = '2024-06-30'")
    trailing.build(con)
    assert _row(con, 1, date(2024, 12, 31), figures="revenue, revenue_real, net_income_real") == (400, None, 48)


def test_a_year_missing_a_quarter_has_no_sums_and_keeps_its_balance(con):
    figures = "complete, revenue, revenue_real, total_assets"
    assert _row(con, 1, date(2024, 9, 30), figures=figures) == (False, None, None, 1100)  # three quarters so far
    # the four quarters to March 2025 start a year back, not nine months: one is missing
    assert _row(con, 2, date(2025, 3, 31), figures=figures) == (False, None, None, 1000)


def test_it_has_the_rows_and_the_columns_of_clean_fundamentals(con):
    def columns(table):
        return [c for (c, *_) in con.execute(f"describe clean.{table}").fetchall()]

    keys = "select cik, quarter_end, version, public_at from clean."
    assert con.execute(f"{keys}fundamentals_trailing except {keys}fundamentals").fetchall() == []
    assert con.execute("select count(*) from clean.fundamentals_trailing").fetchone()[0] == len(ROWS)
    # the same columns in the same order, with complete after the row's own, and without what does not add up
    averages = {"eps_basic", "eps_diluted", "shares_basic_average", "shares_diluted_average"}
    expected = [c for c in columns("fundamentals") if c not in averages]
    expected.insert(expected.index("public_at") + 1, "complete")
    assert columns("fundamentals_trailing") == expected == trailing.columns()


def test_a_doubled_row_stops_the_build_and_the_last_table_stays(con):
    con.execute(
        "insert into clean.fundamentals (cik, quarter_end, version, public_at) select 1, '2024-03-31', 1, now()"
    )
    with pytest.raises(RuntimeError, match="double a company's quarter and version"):
        trailing.build(con)
    assert con.execute("select count(*) from clean.fundamentals_trailing").fetchone()[0] == len(ROWS)


def test_a_row_that_would_read_a_later_number_stops_the_build(con, monkeypatch):
    # each earlier quarter as it stood at or after the row, the wrong way round: Q1 2025 would read Q4's restated 30
    monkeypatch.setattr(trailing, "KNOWN", "p{n}.public_at >= v.public_at")
    with pytest.raises(RuntimeError, match="use numbers that went public after them"):
        trailing.build(con)
    assert _row(con, 1, date(2025, 3, 31))[2] == 50  # the last table stays


def test_it_agrees_with_the_features_layer_on_twelve_month_revenue_and_profit(con):
    features.build(con)
    differ, compared = con.execute("""
        select count(*) filter (where t.cik is null or r.cik is null
                                   or t.revenue is distinct from r.ttm_revenue
                                   or t.net_income is distinct from r.ttm_net_income
                                   or t.revenue_real is distinct from r.ttm_revenue_real
                                   or t.net_income_real is distinct from r.ttm_net_income_real),
               count(t.revenue)
        from clean.fundamentals_trailing t
        full join features.ratios_as_known r using (cik, quarter_end, version)""").fetchone()
    assert (differ, compared) == (0, 4)  # four rows have a full year behind them
