from datetime import date

import duckdb
import pytest

from engine import clean, features, pool, price_index, report, sec, targets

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
    numbers = ", ".join(f"{c} double" for c in [*clean.CONCEPTS, "free_cash_flow", *(f"{m}_real" for m in clean.MONEY)])
    con.execute(f"""create schema clean; create table clean.fundamentals (
        cik integer, name varchar, ticker varchar, exchange varchar, industry varchar, type varchar, quarter_end date,
        fiscal_year integer, fiscal_quarter varchar, version integer, public_at timestamptz, {numbers})""")
    con.executemany(f"insert into clean.fundamentals ({', '.join(COLUMNS)}) values (?, ?, ?, ?, ?, ?, ?, ?)", ROWS)
    con.execute(f"create table clean.pool ({pool.TABLE})")
    con.execute(f"create table clean.subsidiaries ({pool.SUBSIDIARIES})")
    _list(con, 1, 2, 3)
    features.build(con)
    report.build(con)
    return con


def _row(con, cik, quarter_end, version=1):
    return con.execute(
        "select ttm_net_income, round(return_on_equity, 4), round(revenue_growth, 4) "
        "from features.ratios_as_known where cik = ? and quarter_end = ? and version = ?",
        [cik, quarter_end, version],
    ).fetchone()


def test_twelve_months_add_four_quarters_and_return_on_equity_uses_the_average_equity(con):
    # 20 + 10 + 10 + 10, over (500 + 400) / 2. Revenue grew 120 against 100 a year earlier
    assert _row(con, 1, date(2025, 3, 31)) == (50, round(50 / 450, 4), 0.2)


def test_a_row_never_sees_a_restatement_made_public_after_it(con):
    assert _row(con, 1, date(2025, 3, 31))[0] == 50  # Q4's first version, public then
    assert _row(con, 1, date(2024, 12, 31), version=2)[0] == 60  # the restated Q4 counts from its own date


def _growth(con, cik, quarter_end, version=1):
    return con.execute(
        "select round(revenue_growth, 4), round(ttm_revenue_growth, 4) from features.ratios_as_known "
        "where cik = ? and quarter_end = ? and version = ?",
        [cik, quarter_end, version],
    ).fetchone()


# Two years of quarters: 100 a quarter in the first year, then 110, 120, 130 and 140
TWO_YEARS = [
    ("2023-06-30", "2023-08-01", 100),
    ("2023-09-30", "2023-11-01", 100),
    ("2023-12-31", "2024-02-15", 100),
    ("2024-03-31", "2024-05-01", 100),
    ("2024-06-30", "2024-08-01", 110),
    ("2024-09-30", "2024-11-01", 120),
    ("2024-12-31", "2025-02-15", 130),
    ("2025-03-31", "2025-05-01", 140),
]


def _add(con, cik, quarters):
    """A company's quarters, each a first version: (quarter end, public at, revenue)."""
    con.executemany(
        "insert into clean.fundamentals (cik, quarter_end, version, public_at, revenue) values (?, ?, 1, ?, ?)",
        [(cik, quarter_end, public_at, revenue) for quarter_end, public_at, revenue in quarters],
    )


def test_twelve_month_growth_compares_the_last_four_quarters_with_the_four_before(con):
    _add(con, 4, TWO_YEARS)
    features.build(con)
    # the quarter: 140 against 100 a year earlier. The twelve months: 110 + 120 + 130 + 140 against 400
    assert _growth(con, 4, date(2025, 3, 31)) == (0.4, 0.25)
    assert _growth(con, 4, date(2024, 12, 31)) == (0.3, None)  # only three quarters in the year before


def test_twelve_month_growth_uses_the_year_before_as_it_was_known_then(con):
    _add(con, 4, [*TWO_YEARS, ("2025-06-30", "2025-08-01", 150)])
    # the quarter to 2023-09-30 is restated from 100 to 150 after the 2025-03-31 quarter went public
    con.execute(
        "insert into clean.fundamentals (cik, quarter_end, version, public_at, revenue) "
        "values (4, '2023-09-30', 2, '2025-06-01', 150)"
    )
    features.build(con)
    assert _growth(con, 4, date(2025, 3, 31))[1] == 0.25  # public before the restatement: it never sees it
    # public after it: 120 + 130 + 140 + 150 against the restated 150 + 100 + 100 + 110
    assert _growth(con, 4, date(2025, 6, 30))[1] == round(540 / 460 - 1, 4)


def test_twelve_month_growth_stays_empty_when_the_year_before_misses_a_quarter(con):
    # the quarter to 2023-12-31 is missing, and an older quarter stands where the eighth would be
    _add(con, 4, [("2023-03-31", "2023-05-01", 100), *(q for q in TWO_YEARS if q[0] != "2023-12-31")])
    features.build(con)
    assert _growth(con, 4, date(2025, 3, 31)) == (0.4, None)  # the quarter a year back is there: its growth holds


def _real(con, cik, quarter_end):
    return con.execute(
        "select ttm_revenue_real, round(revenue_growth_real, 4), round(ttm_revenue_growth_real, 4) "
        "from features.ratios_as_known where cik = ? and quarter_end = ?",
        [cik, quarter_end],
    ).fetchone()


def test_size_and_growth_in_2012_dollars_come_from_each_quarter_s_twin(con):
    _add(con, 4, TWO_YEARS)
    # prices doubled over the two years: each quarter of the first year counts twice, of the second once
    con.execute(
        "update clean.fundamentals set revenue_real = revenue * (case when quarter_end < '2024-04-01' "
        "then 2 else 1 end) where cik = 4"
    )
    features.build(con)
    # 110 + 120 + 130 + 140 against the year before's four 100s counted twice: 500 against 800
    assert _real(con, 4, date(2025, 3, 31)) == (500, round(140 / 200 - 1, 4), round(500 / 800 - 1, 4))
    assert _growth(con, 4, date(2025, 3, 31)) == (0.4, 0.25)  # as filed, unchanged


def test_a_quarter_without_its_twin_has_no_size_or_growth_in_2012_dollars(con):
    _add(con, 4, TWO_YEARS)
    con.execute("update clean.fundamentals set revenue_real = revenue where cik = 4 and quarter_end <> '2024-12-31'")
    features.build(con)
    assert _real(con, 4, date(2025, 3, 31)) == (None, 0.4, None)  # the quarter itself has its twin


def test_a_twin_from_prices_out_after_its_report_stops_the_build(con):
    _add(con, 4, [("2025-06-30", "2025-06-30", 150)])  # public on its last day, before June's prices came out
    con.execute("update clean.fundamentals set revenue_real = revenue where cik = 4")
    _add(
        con,
        5,
        [
            ("2024-03-31", "2024-05-01", 100),
            ("2024-06-30", "2024-08-01", 100),
            ("2024-09-30", "2024-11-01", 100),
            ("2024-12-31", "2025-02-15", 100),
        ],
    )
    con.execute("update clean.fundamentals set revenue_real = revenue where cik = 5")
    con.execute("update clean.fundamentals set public_at = '2024-12-31' where cik = 5 and quarter_end = '2024-12-31'")
    with pytest.raises(RuntimeError, match="prices that came out after"):
        features.build(con)


def test_twelve_month_growth_stays_empty_against_a_year_of_negative_revenue(con):
    _add(con, 4, [(end, public_at, -10 if end < "2024-06-30" else revenue) for end, public_at, revenue in TWO_YEARS])
    features.build(con)
    assert _growth(con, 4, date(2025, 3, 31))[1] is None  # 500 against minus 40 is no growth rate


def test_a_missing_quarter_or_negative_equity_leaves_the_ratio_empty(con):
    assert _row(con, 2, date(2025, 3, 31))[0] is None
    assert _row(con, 3, date(2025, 3, 31))[1] is None


def test_each_row_shows_the_company_type_and_industry(con):
    con.execute(
        "update clean.fundamentals set type = case cik when 3 then 'reit' else 'ordinary' end, "
        "industry = case cik when 3 then 'Real Estate Investment Trusts' else 'Semiconductors & Related Devices' end"
    )
    features.build(con)
    assert con.execute("select distinct cik, type, industry from features.ratios_as_known order by cik").fetchall() == [
        (1, "ordinary", "Semiconductors & Related Devices"),
        (2, "ordinary", "Semiconductors & Related Devices"),
        (3, "reit", "Real Estate Investment Trusts"),
    ]


def test_the_latest_view_counts_years_back_from_each_company_s_newest_quarter(con):
    rows = con.execute(
        "select strftime(quarter_end, '%Y-%m-%d'), version, years_ago from report.ratios_latest "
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
        "select strftime(quarter_end, '%Y-%m-%d'), years_ago from report.ratios_latest "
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


def test_a_complete_year_adds_up_its_quarters_and_takes_the_year_end_balance(con):
    con.execute(
        "update clean.fundamentals set revenue_real = revenue, net_income_real = net_income, "
        "total_assets_real = total_assets"
    )
    rows = con.execute(
        "select cik, years_ago, complete, revenue_real, net_income_real, total_assets_real "
        "from report.fundamentals_trailing_years "
        "order by cik, years_ago"
    ).fetchall()
    years = {(cik, y): rest for cik, y, *rest in rows}
    assert years[(1, 0)] == [True, 420, 70, 1200]  # 100 + 100 + 100 + 120; Q4's restated 30 counts
    assert years[(1, 1)] == [False, None, None, 1000]  # one quarter: no sums, the year end's balance
    assert years[(2, 0)] == [False, None, None, 1000]  # a quarter missing: no sums rather than three quarters


def test_each_statement_counted_back_by_years_has_its_own_numbers(con):
    def columns(view):
        found = con.execute(
            "select column_name from information_schema.columns where table_schema = 'report' and table_name = ?",
            [view],
        ).fetchall()
        return {c for (c,) in found}

    assert {"net_income_real", "revenue_real", "real_dollars_month"} <= columns("income_statement_trailing_years")
    assert "eps_diluted" not in columns("income_statement_trailing_years")  # does not add up across quarters
    assert {"total_assets_real", "equity_real", "shares"} <= columns("balance_sheet_trailing_years")
    assert {"operating_cash_flow_real", "free_cash_flow_real"} <= columns("cash_flow_trailing_years")


def _list(con, *ciks, listed_from="2000-01-01", listed_until=None):
    """Companies in the pool, listed over these dates."""
    con.executemany(
        "insert into clean.pool (cik, in_pool, listed_from, listed_until) values (?, true, ?, ?)",
        [(cik, listed_from, listed_until) for cik in ciks],
    )


def _rank(con, cik, day):
    """A company's row on a decision date: the quarter and version used, its revenue, rank and how many it was
    ranked among. None when the company is not in that day's pool."""
    return con.execute(
        "select strftime(quarter_end, '%Y-%m-%d'), version, ttm_revenue, ttm_revenue_rank, ttm_revenue_among "
        "from features.ranks where cik = ? and decision_date = ?",
        [cik, day],
    ).fetchone()


def test_decision_dates_are_month_ends_from_the_first_month_with_numbers(con):
    days = [d for (d,) in con.execute("select distinct decision_date from features.ranks order by 1").fetchall()]
    assert days[:3] == [date(2024, 4, 30), date(2024, 5, 31), date(2024, 6, 30)]  # the first went public 2024-05-01 UTC
    assert days[-1] <= date.today() and len(days) == len(set(days))


def test_each_figure_is_ranked_against_that_day_s_pool_and_an_empty_one_is_not(con):
    # 2025-05-31: company 1 has 420 over its last four quarters, company 3 has 400, company 2 missed a quarter
    assert _rank(con, 1, date(2025, 5, 31)) == ("2025-03-31", 1, 420, 1.0, 2)
    assert _rank(con, 3, date(2025, 5, 31)) == ("2025-03-31", 1, 400, 0.0, 2)
    assert _rank(con, 2, date(2025, 5, 31)) == ("2025-03-31", 1, None, None, 2)  # in the pool, not in the rank


def test_no_rank_uses_a_row_public_after_its_date(con):
    # 2025-03-31: Q1 2025 is not public yet, so company 1 is ranked on Q4 2024 as first filed
    assert _rank(con, 1, date(2025, 3, 31))[:2] == ("2024-12-31", 1)
    # once Q1 2025 is public, its newest quarter counts, even after Q4 2024's restatement goes public later
    assert _rank(con, 1, date(2025, 6, 30))[:2] == ("2025-03-31", 1)
    late = con.execute(
        "select count(*) from features.ranks "
        "where public_at >= timezone('America/New_York', (decision_date + 1)::timestamp)"
    ).fetchone()[0]
    assert late == 0


def test_a_filing_counts_on_the_day_it_went_public_in_new_york(con):
    quarters = [(end, public_at, 100) for end, public_at, _ in TWO_YEARS]
    _add(con, 5, [*quarters, ("2025-06-30", "2025-08-01 03:30+00", 100)])  # 23:30 on July 31 in New York
    _add(con, 6, [*quarters, ("2025-06-30", "2025-08-01 04:30+00", 100)])  # half past midnight on August 1
    _list(con, 5, 6)
    features.build(con)
    assert _rank(con, 5, date(2025, 7, 31))[0] == "2025-06-30"
    assert _rank(con, 6, date(2025, 7, 31))[0] == "2025-03-31"
    assert _rank(con, 6, date(2025, 8, 31))[0] == "2025-06-30"


def test_a_delisted_company_is_ranked_before_it_left_and_absent_after(con):
    con.execute("update clean.pool set listed_until = '2025-04-10' where cik = 3")
    con.execute("update clean.pool set listed_from = '2024-09-01' where cik = 2")
    features.build(con)
    assert _rank(con, 3, date(2025, 3, 31)) == ("2024-12-31", 1, 400, 0.0, 2)  # ranked while it traded
    assert _rank(con, 3, date(2025, 4, 30)) is None  # gone from the pool after it left
    assert _rank(con, 2, date(2024, 8, 31)) is None  # not listed yet
    assert _rank(con, 2, date(2024, 9, 30)) is not None


def test_a_company_outside_the_pool_is_never_ranked(con):
    con.execute("update clean.pool set in_pool = false where cik = 3")
    features.build(con)
    assert con.execute("select count(*) from features.ranks where cik = 3").fetchone()[0] == 0


def _filed(con, reports):
    """The SEC's list of filings, each report (accession, the companies it was filed under, the day) with its figures
    under the first company named in the SEC's tables."""
    con.execute("create schema if not exists raw")
    for table in ("sec_filings", "sec_facts"):
        con.execute(f"create table if not exists raw.{table} ({sec.TABLES[table]})")
    for accn, ciks, day in reports:
        con.executemany(
            "insert into raw.sec_filings (cik, accession_number, filing_date, form) values (?, ?, ?, '10-Q')",
            [(cik, accn, day) for cik in ciks],
        )
        con.execute("insert into raw.sec_facts (cik, accn) values (?, ?)", [ciks[0], accn])


def test_a_subsidiary_or_a_duplicate_is_ranked_only_before_its_day(con, monkeypatch):
    quarters = [(end, public_at, 100) for end, public_at, _ in TWO_YEARS]
    for cik in (8, 9, 10):
        _add(con, cik, quarters)
    _list(con, 8, 9, 10)
    days = [public_at for _, public_at, _ in TWO_YEARS]  # each company files a report on each of these days
    # company 8 files alone until August 2024, then each report with company 1, which holds their figures
    _filed(con, [(f"8/{day}", [8] if day < "2024-08-01" else [1, 8], day) for day in days])
    # company 9 files one report of 2024 with company 1, and every other one alone
    _filed(con, [(f"9/{day}", [1, 9] if day == "2024-05-01" else [9], day) for day in days])
    monkeypatch.setattr(targets, "POOL_DUPLICATES", {10: 1})  # company 10 reports company 1's figures
    pool.subsidiaries(con)
    features.build(con)
    assert _rank(con, 8, date(2024, 7, 31)) is not None  # ranked while it filed alone
    later = "select count(*) from features.ranks where cik = ? and decision_date >= ?"
    assert con.execute(later, [8, date(2024, 8, 1)]).fetchone() == (0,)  # and never from its first joint report on
    assert con.execute("select count(*) from features.ranks where cik = 10").fetchone() == (0,)  # never ranked
    assert _rank(con, 9, date(2025, 5, 31)) is not None  # one joint report makes no subsidiary
    # 2025-05-31: company 1 is ranked among itself, 3 and 9, as company 2 missed a quarter. 8 and 10 no longer count
    assert _rank(con, 1, date(2025, 5, 31)) == ("2025-03-31", 1, 420, 1.0, 3)


def test_a_company_taken_out_of_the_ranks_is_never_ranked_and_keeps_its_figures(con, monkeypatch):
    quarters = [(end, public_at, 100) for end, public_at, _ in TWO_YEARS]
    for cik in (8, 9):
        _add(con, cik, quarters)
    _list(con, 8, 9)
    _filed(con, [])
    monkeypatch.setattr(targets, "RANKS_TAKEN_OUT", {8: "Faulty Co"})  # #188: most of its core figures are faulty
    pool.subsidiaries(con)
    features.build(con)
    assert con.execute("select count(*) from features.ranks where cik = 8").fetchone() == (0,)
    assert _rank(con, 9, date(2025, 5, 31)) is not None
    # its figures stay, and so do its ratios
    assert con.execute("select count(*) from features.ratios_as_known where cik = 8").fetchone()[0] > 0


def test_the_ranks_stop_when_the_clean_layer_has_no_list_of_subsidiaries_yet(con):
    con.execute("drop table clean.subsidiaries")
    with pytest.raises(RuntimeError, match="JOB=clean-build"):
        features.build(con)


def test_five_size_groups_by_revenue_and_a_rank_inside_each(con):
    # ten more companies, each with a steady revenue of 10 to 100 a quarter
    for n in range(10, 20):
        _add(con, n, [(end, public_at, (n - 9) * 10) for end, public_at, _ in TWO_YEARS])
    _list(con, *range(10, 20))
    features.build(con)
    rows = con.execute(
        "select cik, size_group, ttm_revenue_size_rank, ttm_revenue_size_among, ttm_revenue_among "
        "from features.ranks where decision_date = '2025-05-31' and cik >= 10 order by cik"
    ).fetchall()
    # twelve companies have revenue, so the groups hold 3, 3, 2, 2 and 2. Companies 3 (400) and 1 (420) are near the top
    assert [g for _, g, *_ in rows] == [1, 1, 1, 2, 2, 2, 3, 3, 4, 5]
    assert rows[0][2:] == (0.0, 3, 12)
    assert rows[2][2:] == (1.0, 3, 12)
    assert _rank(con, 2, date(2025, 5, 31))[2] is None
    assert con.execute(
        "select size_group, ttm_revenue_size_rank from features.ranks where cik = 2 and decision_date = '2025-05-31'"
    ).fetchone() == (None, None)


def test_a_doubled_pool_row_stops_the_build(con):
    _list(con, 1)
    with pytest.raises(duckdb.ConstraintException):
        features.build(con)


def test_a_quarter_dated_after_the_day_it_went_public_is_never_the_newest_one(con):
    quarters = [(end, public_at, 100) for end, public_at, _ in TWO_YEARS]
    # a filing in June 2024 carries a figure dated the end of 2030: left alone, it would be the newest quarter until 2031
    _add(con, 7, [*quarters, ("2030-12-31", "2024-06-15", None)])
    _list(con, 7)
    features.build(con)
    assert _rank(con, 7, date(2024, 6, 30))[0] == "2024-03-31"
    assert _rank(con, 7, date(2025, 5, 31))[:3] == ("2025-03-31", 1, 400)  # its real quarters still count
    assert con.execute("select count(*) from features.ranks where quarter_end > decision_date").fetchone()[0] == 0


def test_a_company_whose_newest_quarter_is_too_old_gets_no_rank_and_stays_in_the_pool(con):
    # its newest quarter ends 2025-04-04: 210 days before 2025-10-31, 240 before 2025-11-30. Its next report counts again
    quarters = [(end, public_at, 100) for end, public_at, _ in TWO_YEARS[:-1]]
    _add(con, 8, [*quarters, ("2025-04-04", "2025-05-01", 100), ("2025-12-31", "2026-02-15", 100)])
    _list(con, 8)
    features.build(con)
    assert features.NEWEST_AT_MOST_DAYS == 210
    assert _rank(con, 8, date(2025, 10, 31))[:3] == ("2025-04-04", 1, 400)
    assert _rank(con, 8, date(2025, 11, 30)) == (None, None, None, None, 0)  # in the pool, with no quarter or rank
    assert _rank(con, 8, date(2026, 2, 28))[0] == "2025-12-31"
    # the others' newest quarter ends 2025-03-31: ranked 183 days on, not 214 days on
    assert _rank(con, 1, date(2025, 9, 30)) == ("2025-03-31", 1, 420, 1.0, 3)
    assert _rank(con, 1, date(2025, 10, 31)) == (None, None, None, None, 1)
    old = con.execute(
        "select count(*) from features.ranks where decision_date - quarter_end > ?", [features.NEWEST_AT_MOST_DAYS]
    ).fetchone()[0]
    assert old == 0


def test_the_ranks_start_at_the_first_month_set_in_targets(con, monkeypatch):
    monkeypatch.setattr(targets, "RANKS_FROM", "2024-09-30")
    features.build(con)
    first = con.execute("select min(decision_date) from features.ranks").fetchone()[0]
    assert first == date(2024, 9, 30)  # the numbers start in April 2024, the ranks only from the month set
    assert _rank(con, 1, date(2024, 9, 30)) is not None


def test_a_twins_month_whose_prices_came_out_after_the_first_decision_date_stops_the_build(con, monkeypatch):
    monkeypatch.setattr(price_index, "BASE_OF", "2012-09-01")  # out on 2012-10-16, after 2012-09-30
    with pytest.raises(RuntimeError, match="came out after the first decision date"):
        features.build(con)


def test_the_latest_ratios_use_every_quarter_s_newest_numbers(con):
    # Q4 2024's net income was restated from 10 to 30 after Q1 2025 went public
    assert _row(con, 1, date(2025, 3, 31))[0] == 50  # the model's row: Q4 as known then, 20 + 10 + 10 + 10
    con.execute("update clean.fundamentals set net_income_real = net_income")
    latest = "select ttm_net_income_real from report.ratios_latest where cik = 1 and quarter_end = '2025-03-31'"
    assert con.execute(latest).fetchone() == (70,)  # for looking: Q4's newest, 20 + 30 + 10 + 10


def test_the_table_s_old_name_is_dropped_wherever_a_warehouse_still_has_it(con):
    con.execute("create table features.ratios as select 1 as x")  # its name until 2026-11-30
    features.build(con)
    held = {
        name
        for (name,) in con.execute("select table_name from duckdb_tables() where schema_name = 'features'").fetchall()
    }
    assert held == {"ratios_as_known", "ranks"}
