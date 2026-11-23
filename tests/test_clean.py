import json
import zipfile
from datetime import UTC, date, datetime

import duckdb
import pytest

from engine import clean, pool, report, sec

FETCHED = datetime(2026, 11, 3, tzinfo=UTC)
# A company with a calendar fiscal year: three quarterly reports, the annual report, then a corrected Q2.
FILINGS = [
    ("A1", "10-Q", "2024-03-31", "2024-05-01T20:00:00.000Z", "Q1"),
    ("A2", "10-Q", "2024-06-30", "2024-08-01T20:00:00.000Z", "Q2"),
    ("A3", "10-Q", "2024-09-30", "2024-11-01T20:00:00.000Z", "Q3"),
    ("A4", "10-K", "2024-12-31", "2025-02-15T20:00:00.000Z", "FY"),
    ("A5", "10-Q/A", "2024-06-30", "2025-03-01T20:00:00.000Z", "Q2"),
]
REVENUE = [
    ("A1", "2024-01-01", "2024-03-31", 100),
    ("A2", "2024-04-01", "2024-06-30", 110),
    ("A2", "2024-01-01", "2024-06-30", 210),
    ("A3", "2024-07-01", "2024-09-30", 120),
    ("A3", "2024-01-01", "2024-09-30", 330),
    ("A4", "2024-01-01", "2024-12-31", 460),
    ("A5", "2024-04-01", "2024-06-30", 105),
    ("A5", "2024-01-01", "2024-06-30", 205),
]
CASH_FLOW = [
    ("A1", "2024-01-01", "2024-03-31", 10),
    ("A2", "2024-01-01", "2024-06-30", 25),
    ("A3", "2024-01-01", "2024-09-30", 45),
    ("A4", "2024-01-01", "2024-12-31", 70),
]
ASSETS = [("A1", None, "2024-03-31", 1000), ("A4", None, "2024-12-31", 1200)]
EPS = [
    ("A1", "2024-01-01", "2024-03-31", 1.0),
    ("A2", "2024-04-01", "2024-06-30", 1.1),
    ("A2", "2024-01-01", "2024-06-30", 2.1),
    ("A4", "2024-01-01", "2024-12-31", 4.6),
]
COST = [("A1", "2024-01-01", "2024-03-31", 60)]


def _entries(rows):
    fp = {accn: fp for accn, *_, fp in FILINGS}
    form = {accn: form for accn, form, *_ in FILINGS}
    return [
        {
            **({"start": start} if start else {}),
            "end": end,
            "val": val,
            "accn": accn,
            "fy": 2024,
            "fp": fp[accn],
            "form": form[accn],
            "filed": "2024-05-01",
        }
        for accn, start, end, val in rows
    ]


@pytest.fixture
def con(tmp_path):
    facts = {
        "cik": 1,
        "facts": {
            "us-gaap": {
                "Revenues": {"units": {"USD": _entries(REVENUE)}},
                "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": _entries(CASH_FLOW)}},
                "Assets": {"units": {"USD": _entries(ASSETS)}},
                "EarningsPerShareBasic": {"units": {"USD/shares": _entries(EPS)}},
                "CostOfRevenue": {"units": {"USD": _entries(COST)}},
            },
            "dei": {
                "EntityCommonStockSharesOutstanding": {"units": {"shares": _entries([("A1", None, "2024-04-25", 50)])}}
            },
        },
    }
    return _warehouse(tmp_path, facts)


def _warehouse(tmp_path, facts):
    """A warehouse holding one company: these facts, filed as FILINGS, run through the clean layer."""
    recent = {
        "accessionNumber": [f[0] for f in FILINGS],
        "form": [f[1] for f in FILINGS],
        "reportDate": [f[2] for f in FILINGS],
        "filingDate": [f[3][:10] for f in FILINGS],
        "acceptanceDateTime": [f[3] for f in FILINGS],
    }
    with zipfile.ZipFile(tmp_path / "companyfacts.zip", "w") as z:
        z.writestr("CIK0000000001.json", json.dumps(facts))
    with zipfile.ZipFile(tmp_path / "submissions.zip", "w") as z:
        z.writestr(
            "CIK0000000001.json",
            json.dumps(
                {
                    "name": "Acme",
                    "tickers": ["ACME"],
                    "exchanges": ["NYSE"],
                    "sicDescription": "Widgets",
                    "filings": {"recent": recent, "files": []},
                }
            ),
        )
    con = duckdb.connect()
    con.execute("create schema raw")
    con.execute("set timezone = 'UTC'")
    sec.load_companyfacts(con, tmp_path / "companyfacts.zip", FETCHED)
    sec.load_submissions(con, tmp_path / "submissions.zip", FETCHED, {1})
    clean.build(con)
    return con


def _quarters(con, columns):
    return con.execute(f"select quarter_end, version, {columns} from clean.fundamentals order by 1, 2").fetchall()


def test_q4_is_the_year_minus_nine_months_and_cash_flow_becomes_single_quarters(con):
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "fiscal_quarter, revenue, operating_cash_flow")}
    assert rows[(date(2024, 3, 31), 1)] == ["Q1", 100, 10]
    assert rows[(date(2024, 6, 30), 1)] == ["Q2", 110, 15]
    assert rows[(date(2024, 9, 30), 1)] == ["Q3", 120, 20]
    assert rows[(date(2024, 12, 31), 1)] == ["Q4", 130, 25]


def test_a_correction_is_a_new_version_public_when_it_was_filed(con):
    q2 = [
        row
        for row in _quarters(con, "revenue, operating_cash_flow, strftime(public_at, '%Y-%m-%d')")
        if row[0] == date(2024, 6, 30)
    ]
    assert [tuple(r[1:]) for r in q2] == [(1, 110, 15, "2024-08-01"), (2, 105, 15, "2025-03-01")]


def test_revenue_filed_as_sales_of_goods_or_services_still_counts(tmp_path):
    # no total line: sales of goods alone in Q1, goods and services in Q2, which add up
    goods = [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 110)]
    services = [("A2", "2024-04-01", "2024-06-30", 15)]
    facts = {
        "SalesRevenueGoodsNet": {"units": {"USD": _entries(goods)}},
        "SalesRevenueServicesNet": {"units": {"USD": _entries(services)}},
    }
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": facts}})
    assert [(q, revenue) for q, _, revenue in _quarters(con, "revenue")] == [
        (date(2024, 3, 31), 100),
        (date(2024, 6, 30), 125),
    ]


def _us_gaap(**tags):
    """Facts for _warehouse: each name with its rows as _entries takes them."""
    return {"cik": 1, "facts": {"us-gaap": {tag: {"units": {"USD": _entries(rows)}} for tag, rows in tags.items()}}}


def test_a_stand_in_counts_only_for_a_company_whose_total_it_agrees_with(tmp_path):
    # Q1 files the total and sales of goods side by side, Q2 only sales of goods (with a cost, so Q2 has a row)
    def q2_revenue(goods_in_q1):
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Revenues=[("A1", "2024-01-01", "2024-03-31", 100)],
                SalesRevenueGoodsNet=[
                    ("A1", "2024-01-01", "2024-03-31", goods_in_q1),
                    ("A2", "2024-04-01", "2024-06-30", 110),
                ],
                CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 50)],
            ),
        )
        return {q: revenue for q, _, revenue in _quarters(con, "revenue")}[date(2024, 6, 30)]

    assert q2_revenue(goods_in_q1=100) == 110  # it agreed with the total, so it stands in for it
    assert q2_revenue(goods_in_q1=60) is None  # it was only part of the total, so it is never used


def test_split_lines_add_up_and_operating_expenses_are_worked_out(tmp_path):
    q1 = "2024-01-01", "2024-03-31"
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[("A1", *q1, 100)],
            CostOfGoodsSold=[("A1", *q1, 40)],
            CostOfServices=[("A1", *q1, 20)],
            SellingAndMarketingExpense=[("A1", *q1, 10)],
            GeneralAndAdministrativeExpense=[("A1", *q1, 15)],
            OperatingIncomeLoss=[("A1", *q1, 15)],
        ),
    )
    # cost is goods plus services, not goods alone. Operating expenses are gross profit minus operating income
    assert _quarters(con, "cost_of_revenue, gross_profit, selling_general_admin, operating_expenses") == [
        (date(2024, 3, 31), 1, 60, 40, 25, 25)
    ]


def test_every_stand_in_belongs_to_a_concept_and_a_sum_ranks_above_its_parts():
    assert set(clean.STAND_INS) <= set(clean.CONCEPTS)
    cost = [name for name, _ in clean.names("cost_of_revenue")]
    assert cost.index("us-gaap:CostOfGoodsSold+CostOfServices") < cost.index("us-gaap:CostOfGoodsSold")
    assert [stand_in for _, stand_in in clean.names("revenue")][-3:] == [True, True, True]


def test_balance_sheet_and_the_cover_page_share_count_land_on_their_quarter(con):
    q1 = _quarters(con, "total_assets, shares, strftime(public_at, '%Y-%m-%d %H:%M')")[0]
    assert q1 == (date(2024, 3, 31), 1, 1000, 50, "2024-05-01 20:00")


def test_a_company_is_found_by_its_ticker(con):
    assert con.execute(
        "select distinct name, ticker, exchange, industry from clean.fundamentals where ticker = 'ACME'"
    ).fetchall() == [("Acme", "ACME", "NYSE", "Widgets")]


def test_the_type_comes_from_the_pool_and_stays_empty_without_one(con):
    assert con.execute("select distinct type from clean.fundamentals").fetchall() == [(None,)]
    rows = con.execute("select count(*) from clean.fundamentals").fetchone()
    con.execute(f"create table clean.pool ({pool.TABLE})")
    con.execute("insert into clean.pool (cik, name, type, in_pool) values (1, 'Acme', 'reit', false)")
    clean.build(con)
    assert con.execute("select distinct type from clean.fundamentals").fetchall() == [("reit",)]
    assert con.execute("select count(*) from clean.fundamentals").fetchone() == rows  # one row each, as before


def test_a_company_quarter_and_version_is_one_row(con):
    with pytest.raises(duckdb.ConstraintException):
        con.execute(
            "insert into clean.fundamentals (cik, quarter_end, version) "
            "select cik, quarter_end, version from clean.fundamentals limit 1"
        )


def test_each_statement_has_a_report_view_and_every_number_is_in_one(con):
    numbers = [n for statement in report.STATEMENTS.values() for n in statement]
    assert sorted(numbers) == sorted([*clean.CONCEPTS, "free_cash_flow"])  # each exactly once
    report.build(con)
    assert con.execute("select count(*) from report.fundamentals_latest").fetchone() == (4,)  # each quarter's newest
    q1 = "where quarter_end = '2024-03-31'"
    assert con.execute(f"select revenue from report.income_statement_latest {q1}").fetchone() == (100,)
    assert con.execute(f"select total_assets from report.balance_sheet_latest {q1}").fetchone() == (1000,)
    assert con.execute(f"select operating_cash_flow from report.cash_flow_latest {q1}").fetchone() == (10,)
    for view in ("fundamentals_latest", "income_statement_latest", "balance_sheet_latest", "cash_flow_latest"):
        # one year so far
        assert con.execute(f"select distinct years_ago from report.{view}").fetchall() == [(0,)], view


def test_earnings_per_share_comes_only_from_a_quarter_s_own_figure(con):
    rows = {q: rest for q, v, *rest in _quarters(con, "fiscal_quarter, eps_basic") if v == 1}
    assert [rows[q] for q in sorted(rows)] == [["Q1", 1.0], ["Q2", 1.1], ["Q3", None], ["Q4", None]]


def test_gross_profit_is_worked_out_when_the_filing_leaves_it_out(con):
    assert _quarters(con, "gross_profit")[0] == (date(2024, 3, 31), 1, 40)
