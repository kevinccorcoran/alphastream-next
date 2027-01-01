import gzip
import json
import sys
import zipfile
from datetime import UTC, date, datetime

import duckdb
import pytest

from engine import catalog, checks, clean, data_files, defects, old_pages, pool, price_index, report, sec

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


def _warehouse(tmp_path, facts, pages=None):
    """A warehouse holding one company: these facts, filed as FILINGS, run through the clean layer. pages: the page
    each report prints, by its accession number, read before the build."""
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
    for accn, page in (pages or {}).items():
        path = tmp_path / "pages" / accn / "page.htm.gz"
        path.parent.mkdir(parents=True)
        path.write_bytes(gzip.compress(page.encode()))
        path.with_name("page.htm.gz.json").write_text(json.dumps({"fetched_at": FETCHED.isoformat()}))
        sec.load_page(con, 1, accn, "page.htm", path)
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


def _q4_revenue(tmp_path, monkeypatch, later_filings, later_revenue, tag="Revenues", column="revenue"):
    """Q4 2024's versions of a number, as (value, the day it went public), with these filings and figures added."""
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + later_filings)
    facts = {"cik": 1, "facts": {"us-gaap": {tag: {"units": {"USD": _entries(REVENUE + later_revenue)}}}}}
    con = _warehouse(tmp_path, facts)
    rows = _quarters(con, f"{column}, strftime(public_at, '%Y-%m-%d')")
    return [(value, day) for q, _, value, day in rows if q == date(2024, 12, 31)]


def test_a_year_restated_years_later_is_never_paired_with_the_nine_months_as_first_filed(tmp_path, monkeypatch):
    # HP's fiscal 2014: an amended annual report corrects the year, then two years later a 10-K shows the year
    # restated after a split. No report ever restates the nine months, so the year minus them would be negative
    later = [
        ("B1", "10-K/A", "2024-12-31", "2025-04-01T20:00:00.000Z", "FY"),
        ("B2", "10-K", "2026-12-31", "2027-02-15T20:00:00.000Z", "FY"),
    ]
    revenue = [("B1", "2024-01-01", "2024-12-31", 470), ("B2", "2024-01-01", "2024-12-31", 230)]
    assert _q4_revenue(tmp_path, monkeypatch, later, revenue) == [
        (130, "2025-02-15"),  # the year minus the nine months, both as first filed
        (140, "2025-04-01"),  # a correction in the year's own report counts
    ]  # and the restated year two years on does not: 230 - 330 would be -100


def test_a_year_restated_beside_nine_months_shown_again_unchanged_changes_the_quarter(tmp_path, monkeypatch):
    # next year's reports show this year's nine months again as they were, and the year restated: Q4 alone changed
    later = [
        ("D1", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3"),
        ("D2", "10-K", "2025-12-31", "2026-02-15T20:00:00.000Z", "FY"),
    ]
    revenue = [("D1", "2024-01-01", "2024-09-30", 330), ("D2", "2024-01-01", "2024-12-31", 470)]
    assert _q4_revenue(tmp_path, monkeypatch, later, revenue) == [(130, "2025-02-15"), (140, "2026-02-15")]


def test_a_number_that_can_be_negative_takes_a_restated_year_as_it_comes(tmp_path, monkeypatch):
    # a loss is a number, so net income takes the restated year: only revenue and costs are held back
    later = [("B2", "10-K", "2026-12-31", "2027-02-15T20:00:00.000Z", "FY")]
    restated = [("B2", "2024-01-01", "2024-12-31", 230)]
    assert _q4_revenue(tmp_path, monkeypatch, later, restated, "NetIncomeLoss", "net_income") == [
        (130, "2025-02-15"),
        (-100, "2027-02-15"),
    ]


def test_a_company_new_to_the_market_gets_its_first_q4_from_next_year_s_reports(tmp_path, monkeypatch):
    # listed after its third quarter: its own reports give only the year, next year's Q3 report its nine months
    monkeypatch.setitem(globals(), "REVENUE", [row for row in REVENUE if row[0] == "A4"])
    later = [("E1", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3")]
    assert _q4_revenue(tmp_path, monkeypatch, later, [("E1", "2024-01-01", "2024-09-30", 330)]) == [(130, "2025-11-01")]


def test_a_later_year_s_report_that_corrects_a_figure_still_changes_the_quarter(tmp_path, monkeypatch):
    # L & L Energy: an amended report gives the year a million times too big, a later year's report corrects it
    later = [
        ("F1", "10-K/A", "2024-12-31", "2025-04-01T20:00:00.000Z", "FY"),
        ("F2", "10-K", "2025-12-31", "2026-02-15T20:00:00.000Z", "FY"),
    ]
    revenue = [("F1", "2024-01-01", "2024-12-31", 460_000_000), ("F2", "2024-01-01", "2024-12-31", 470)]
    assert _q4_revenue(tmp_path, monkeypatch, later, revenue) == [
        (130, "2025-02-15"),
        (459_999_670, "2025-04-01"),  # as filed: the company's own amended report
        (140, "2026-02-15"),  # the correction counts: it makes no quarter negative
    ]


def test_a_name_that_gives_zero_loses_to_one_that_gives_the_number(tmp_path):
    # Dow's annual reports file Revenues as 0 beside the real figure under an older name
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[("A4", "2024-01-01", "2024-12-31", 0)],
            SalesRevenueNet=[("A3", "2024-01-01", "2024-09-30", 330), ("A4", "2024-01-01", "2024-12-31", 460)],
        ),
    )
    assert [(q, revenue) for q, _, revenue in _quarters(con, "revenue")] == [(date(2024, 12, 31), 130)]


def test_a_quarter_s_net_income_stays_its_owners_share_once_a_report_gave_it(tmp_path):
    # Walmart's report for its quarter to April 2023 gave 1,673 million for its owners and 1,896 million for the whole
    # group. Its next two reports gave the quarter again only as the group's, in their statements of equity
    group = [("A1", "2024-01-01", "2024-03-31", 1896), ("A2", "2024-01-01", "2024-03-31", 1896),
             ("A3", "2024-01-01", "2024-03-31", 1896)]  # fmt: skip
    facts = _us_gaap(NetIncomeLoss=[("A1", "2024-01-01", "2024-03-31", 1673)], ProfitLoss=group, Revenues=REVENUE)
    rows = _quarters(_warehouse(tmp_path, facts), "net_income")
    assert [income for q, _, income in rows if q == date(2024, 3, 31)] == [1673]


def test_a_quarter_filed_only_as_the_whole_group_s_profit_reads_it(tmp_path):
    # until a report gives the owners' share: then that one
    facts = _us_gaap(
        ProfitLoss=[("A1", "2024-01-01", "2024-03-31", 1896)],
        NetIncomeLoss=[("A2", "2024-01-01", "2024-03-31", 1673)],
        Revenues=REVENUE,
    )
    rows = _quarters(_warehouse(tmp_path, facts), "net_income, strftime(public_at, '%Y-%m-%d')")
    assert [row[2:] for row in rows if row[0] == date(2024, 3, 31)] == [(1896, "2024-05-01"), (1673, "2024-08-01")]


# depreciation and amortization as the cash flow statement gives it, and a note's depreciation of property alone (#292)
WHOLE = [
    ("A1", "2024-01-01", "2024-03-31", 2000),
    ("A2", "2024-01-01", "2024-06-30", 5000),
    ("A3", "2024-01-01", "2024-09-30", 7700),
]


def _depreciation(tmp_path, **names):
    """Each version of each quarter's depreciation and amortization, as (the day it went public, the figure)."""
    facts = _us_gaap(Revenues=REVENUE, **names)
    rows = _versions(tmp_path, facts, "depreciation_amortization")
    return {q: [(day, val) for end, day, val in rows if end == q] for q in {row[0] for row in rows}}


def test_a_quarter_filed_under_a_lesser_name_gives_way_to_its_year_so_far(tmp_path):
    # Bristol-Myers' 10-Q for its quarter to September 2024: 166 million in a note on property, 7,720 million in the
    # cash flow statement for the nine months, 5,128 million for the six before
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=WHOLE,
        Depreciation=[("A3", "2024-07-01", "2024-09-30", 166), ("A3", "2024-01-01", "2024-09-30", 490)],
    )
    assert rows[date(2024, 9, 30)] == [("2024-11-01", 2700)]
    assert rows[date(2024, 6, 30)][-1][1] == 3000


def test_a_lesser_name_that_gives_the_same_year_so_far_is_the_same_line(tmp_path):
    # the report's two names agree on the nine months, so its quarter is that line's: the six months were restated
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=WHOLE,
        Depreciation=[("A3", "2024-07-01", "2024-09-30", 2500), ("A3", "2024-01-01", "2024-09-30", 7700)],
    )
    assert rows[date(2024, 9, 30)] == [("2024-11-01", 2500)]


def test_a_quarter_under_a_lesser_name_stays_where_the_year_so_far_would_leave_nothing_of_a_cost(tmp_path):
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[*WHOLE[:2], ("A3", "2024-01-01", "2024-09-30", 4900)],
        Depreciation=[("A3", "2024-07-01", "2024-09-30", 166)],
    )
    assert rows[date(2024, 9, 30)] == [("2024-11-01", 166)]


def test_a_quarter_gives_way_only_to_a_year_so_far_and_months_of_one_year_s_reports(tmp_path, monkeypatch):
    # next year's second report restates the six months, and none yet restates the nine: the two do not belong together
    later = [("D1", "10-Q", "2025-06-30", "2025-08-01T20:00:00.000Z", "Q2")]
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + later)
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[*WHOLE, ("D1", "2024-01-01", "2024-06-30", 3000)],
        Depreciation=[("A3", "2024-07-01", "2024-09-30", 166)],
    )
    assert rows[date(2024, 9, 30)] == [("2024-11-01", 2700)]


def test_a_revenue_quarter_stays_as_filed_beside_a_year_so_far_under_a_better_name(tmp_path):
    # Triumph's net sales, and the revenues of its guarantors in a note
    facts = _us_gaap(
        Revenues=[("A2", "2024-01-01", "2024-06-30", 30), ("A3", "2024-01-01", "2024-09-30", 50)],
        SalesRevenueNet=[row for row in REVENUE if row[0] in ("A1", "A2", "A3")],
    )
    rows = _quarters(_warehouse(tmp_path, facts), "revenue")
    assert [revenue for q, _, revenue in rows if q == date(2024, 9, 30)] == [120]


def test_a_fourth_quarter_takes_the_year_under_the_name_its_months_have(tmp_path):
    # Ark Restaurants' annual report of 2014 gave 4,596 thousand in a note on property and 4,619 in its cash flow
    # statement, whose line gave the nine months before, 3,384
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[("A4", "2024-01-01", "2024-12-31", 4_596_000)],
        DepreciationAndAmortization=[
            ("A3", "2024-01-01", "2024-09-30", 3_384_000),
            ("A4", "2024-01-01", "2024-12-31", 4_619_000),
        ],
    )
    assert rows[date(2024, 12, 31)] == [("2025-02-15", 1_235_000)]


def test_a_year_under_another_name_that_only_rounds_it_is_the_same_line(tmp_path):
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[("A4", "2024-01-01", "2024-12-31", 4_596_210)],
        DepreciationAndAmortization=[
            ("A3", "2024-01-01", "2024-09-30", 3_384_100),
            ("A4", "2024-01-01", "2024-12-31", 4_600_000),
        ],
    )
    assert rows[date(2024, 12, 31)] == [("2025-02-15", 1_212_110)]


def test_the_months_before_take_the_year_s_name_where_their_filing_gives_it(tmp_path, monkeypatch):
    # the third report gives the nine months both ways, and next year's gives them again only as a note's depreciation
    later = [("D1", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3")]
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + later)
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[
            ("A3", "2024-01-01", "2024-09-30", 3_384),
            ("A4", "2024-01-01", "2024-12-31", 4_619),
        ],
        Depreciation=[("A3", "2024-01-01", "2024-09-30", 500), ("D1", "2024-01-01", "2024-09-30", 500)],
    )
    assert rows[date(2024, 12, 31)] == [("2025-02-15", 1_235)]


def test_a_year_never_moves_to_a_lesser_name_that_is_only_a_part_of_it(tmp_path):
    # Roper's annual report of 2024, in thousands: 812,800 of depreciation and amortization, and 37,100 of depreciation
    # alone, the only line its nine months give. Neither way is the quarter's: it stays as it was
    rows = _depreciation(
        tmp_path,
        DepreciationDepletionAndAmortization=[("A4", "2024-01-01", "2024-12-31", 812_800)],
        Depreciation=[("A3", "2024-01-01", "2024-09-30", 27_900), ("A4", "2024-01-01", "2024-12-31", 37_100)],
    )
    assert rows[date(2024, 12, 31)] == [("2025-02-15", 784_900)]


def test_a_quarter_filed_only_as_the_group_s_profit_stays_beside_the_owners_year_so_far(tmp_path):
    # as #245 chose: #292 leaves net income as it was
    facts = _us_gaap(
        Revenues=REVENUE,
        NetIncomeLoss=[("A2", "2024-01-01", "2024-06-30", 300), ("A3", "2024-01-01", "2024-09-30", 450)],
        ProfitLoss=[("A3", "2024-07-01", "2024-09-30", 170), ("A3", "2024-01-01", "2024-09-30", 500)],
    )
    rows = _versions(tmp_path, facts, "net_income")
    assert [row[1:] for row in rows if row[0] == date(2024, 9, 30)] == [("2024-11-01", 170)]


def test_the_reported_numbers_are_the_same_read_in_one_pass_or_several(tmp_path, monkeypatch):
    # a company's numbers are read on their own, so a pass that holds it gives its rows, and the others none
    facts = _us_gaap(Revenues=REVENUE, NetIncomeLoss=[("A1", "2024-01-01", "2024-03-31", 1673)])
    seen = []
    for passes in (1, 2, 3, 4):
        monkeypatch.setattr(clean, "PASSES", passes)
        (tmp_path / str(passes)).mkdir()
        con = _warehouse(tmp_path / str(passes), facts)
        seen.append(con.sql("select * from clean.reported order by all").fetchall())
    assert seen[0] and all(rows == seen[0] for rows in seen)


def _backwards(facts):
    """The same facts with each name's figures listed the other way round."""
    return {
        **facts,
        "facts": {
            taxonomy: {tag: {"units": {u: rows[::-1] for u, rows in t["units"].items()}} for tag, t in tags.items()}
            for taxonomy, tags in facts["facts"].items()
        },
    }


def _rebuilt(tmp_path, facts, columns):
    """Each quarter's versions as (quarter end, version, these columns). The same raw data is built again on one
    thread, and once more with each name's figures listed the other way round: clean.fundamentals comes out the same
    each time, cell for cell, or the test fails."""

    def fundamentals(con):
        return con.execute("select * from clean.fundamentals order by cik, quarter_end, version").fetchall()

    con = _warehouse(tmp_path, facts)
    first = fundamentals(con)
    con.execute("set threads = 1")
    clean.build(con)
    assert fundamentals(con) == first
    assert fundamentals(_warehouse(tmp_path, _backwards(facts))) == first
    return _quarters(con, columns)


def _net_income(tmp_path, rows):
    """Each quarter's net income versions, {quarter end: [value, ...]}, when the reports give these figures. Built
    twice, the same both times."""
    versions = {}
    for q, _, value in _rebuilt(tmp_path, _us_gaap(NetIncomeLoss=rows), "net_income"):
        versions.setdefault(q, []).append(value)
    return versions


def test_a_quarter_a_filing_gives_twice_is_the_one_that_starts_the_day_after_the_quarter_before(tmp_path):
    # the third quarter report gives net income from 1 July and from 2 July. The second quarter ended on 30 June
    versions = _net_income(tmp_path, REVENUE + [("A3", "2024-07-02", "2024-09-30", 999)])
    assert versions[date(2024, 9, 30)] == [120]
    assert versions[date(2024, 12, 31)] == [130]  # the year less nine months, as before


def test_the_one_that_starts_after_the_quarter_before_wins_though_the_other_is_nearer_a_quarter_long(tmp_path):
    # the second quarter report gives net income from 31 March and from 1 April. The first quarter ended on 31 March,
    # so the quarter is the one from 1 April, though 31 March to 30 June is nearer a quarter's length
    versions = _net_income(tmp_path, REVENUE + [("A2", "2024-03-31", "2024-06-30", 999)])
    assert versions[date(2024, 6, 30)] == [110, 105]


def test_a_quarter_given_twice_with_no_quarter_known_before_it_is_the_one_nearest_a_quarter_long(tmp_path):
    # the company's first report gives net income from 29 December and from 1 January, and nothing came before it:
    # 1 January to 31 March is nearer a quarter's length than 29 December to 31 March
    rows = [("A1", "2023-12-29", "2024-03-31", 999), ("A1", "2024-01-01", "2024-03-31", 100)]
    assert _net_income(tmp_path, rows) == {date(2024, 3, 31): [100]}


def test_a_quarter_known_only_later_never_decides_which_one_a_filing_gave_twice(tmp_path):
    # the first report gives net income from 1 January and from 2 January. The annual report, out a year later, gives
    # a quarter ending on 1 January: when the first report went public, nothing known ended the day before either
    rows = [("A1", "2024-01-01", "2024-03-31", 100), ("A1", "2024-01-02", "2024-03-31", 999)]
    assert _net_income(tmp_path, rows + [("A4", "2023-10-02", "2024-01-01", 50)]) == {date(2024, 3, 31): [100]}


def test_two_filings_that_went_public_at_once_give_the_higher_accession_number_s_figure(tmp_path, monkeypatch):
    # two reports for the third quarter accepted in the same second, each with its own quarter and nine months
    monkeypatch.setitem(
        globals(), "FILINGS", FILINGS + [("A3b", "10-Q", "2024-09-30", "2024-11-01T20:00:00.000Z", "Q3")]
    )
    versions = _net_income(
        tmp_path, REVENUE + [("A3b", "2024-07-01", "2024-09-30", 130), ("A3b", "2024-01-01", "2024-09-30", 340)]
    )
    assert versions[date(2024, 9, 30)] == [130]
    assert versions[date(2024, 12, 31)] == [120]  # the year less the nine months the higher number gave


def test_revenue_below_zero_is_confirmed_by_the_quarters_as_they_read_a_quarter_given_twice(tmp_path):
    # a fourth quarter below zero stays when the months before add up from their own quarters. The third quarter
    # report also gives revenue from 30 June: the quarters read the one from 1 July, and so does that check
    rows = [row for row in REVENUE if row[0] != "A4"]
    rows += [("A4", "2024-01-01", "2024-12-31", 300), ("A3", "2024-06-30", "2024-09-30", 500)]
    rebuilt = _rebuilt(tmp_path, _us_gaap(Revenues=rows), "revenue, strftime(public_at, '%Y-%m-%d')")
    assert [(revenue, day) for q, _, revenue, day in rebuilt if q == date(2024, 12, 31)] == [(-30, "2025-02-15")]


def _revenue_q4(tmp_path, year, **other):
    """Q4 2024's revenue as (value, the day it went public) per version, when the annual report gives the year as
    this under Revenues, with these other names filed beside it."""
    rows = [row for row in REVENUE if row[0] != "A4"] + [("A4", "2024-01-01", "2024-12-31", year)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows, **other))
    rows = _quarters(con, "revenue, strftime(public_at, '%Y-%m-%d')")
    return [(revenue, day) for q, _, revenue, day in rows if q == date(2024, 12, 31)]


def test_revenue_below_zero_stays_when_the_company_s_own_figures_confirm_it(tmp_path):
    # Arvinas's own reports put its fourth quarter of 2023 at -43.1 million: the year below the nine months, each the
    # full figure of its report, both from that year's reports, and the nine months adding up from their quarters
    assert _revenue_q4(tmp_path, 300) == [(-30, "2025-02-15")]


def test_revenue_below_zero_is_not_kept_when_the_quarter_takes_back_more_than_half(tmp_path):
    # a year of 100 after nine months of 330: no real quarter takes back that much, so the year is only a part
    assert _revenue_q4(tmp_path, 100) == []


def test_revenue_below_zero_is_not_kept_when_a_business_was_sold_that_year(tmp_path):
    # Frisch's annual report left out the restaurants it was selling, which its nine months still held
    sold = [("A4", "2024-01-01", "2024-12-31", 5)]
    assert _revenue_q4(tmp_path, 300, IncomeLossFromDiscontinuedOperationsNetOfTax=sold) == []


def test_revenue_below_zero_from_a_part_is_worked_out_again_from_the_full_figure(tmp_path):
    # BNSF's annual reports file Revenues as about 100 million beside the full 23 billion under another name
    full = [("A3", "2024-01-01", "2024-09-30", 330), ("A4", "2024-01-01", "2024-12-31", 460)]
    assert _revenue_q4(tmp_path, 10, RevenueFromContractWithCustomerExcludingAssessedTax=full) == [(130, "2025-02-15")]


Q1 = ("2024-01-01", "2024-03-31")
Q2 = ("2024-04-01", "2024-06-30")


def _revenue(con):
    return {q: revenue for q, _, revenue in _quarters(con, "revenue")}


def test_revenue_below_zero_beside_the_same_figure_above_zero_is_a_slipped_sign(tmp_path):
    # ARKO's 2023 reports give its 2022 quarters under Revenues with a minus sign, and as they were under another name
    con = _warehouse(
        tmp_path,
        _us_gaap(Revenues=[("A2", *Q2, -110)], RevenueFromContractWithCustomerIncludingAssessedTax=[("A2", *Q2, 110)]),
    )
    assert _revenue(con)[date(2024, 6, 30)] == 110


def test_revenue_below_zero_under_a_name_that_is_only_a_part_takes_the_report_s_largest_figure(tmp_path):
    # Mohawk's reports give a small line under Revenues, below zero some quarters, beside its sales of goods
    con = _warehouse(
        tmp_path,
        _us_gaap(Revenues=[("A1", *Q1, 4), ("A2", *Q2, -5)], SalesRevenueGoodsNet=[("A1", *Q1, 100), ("A2", *Q2, 110)]),
    )
    assert _revenue(con)[date(2024, 6, 30)] == 110


def test_revenue_below_zero_stays_when_its_name_is_the_company_s_total(tmp_path):
    # EQT's total revenue counts its hedging losses: below zero one quarter, beside its sales of gas
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[("A1", *Q1, 95), ("A2", *Q2, -50)],
            RevenueFromContractWithCustomerExcludingAssessedTax=[("A1", *Q1, 100), ("A2", *Q2, 100)],
        ),
    )
    assert _revenue(con)[date(2024, 6, 30)] == -50


def test_a_filed_quarter_below_zero_that_mirrors_the_year_so_far_takes_the_year_s(tmp_path):
    # Uni-Pixel's annual reports gave its quarters below zero, while its year so far gives the same above zero
    con = _warehouse(tmp_path, _us_gaap(Revenues=REVENUE + [("A4", "2024-10-01", "2024-12-31", -130)]))
    assert _revenue(con)[date(2024, 12, 31)] == 130


def test_a_filed_quarter_above_zero_stays_when_the_year_so_far_mirrors_it(tmp_path):
    # Movado filed a quarter rightly while its year so far, minus the months before, gave the same below zero
    year = [row for row in REVENUE if row[0] != "A4"] + [("A4", "2024-01-01", "2024-12-31", 200)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=year + [("A4", "2024-10-01", "2024-12-31", 130)]))
    assert _revenue(con)[date(2024, 12, 31)] == 130


def test_a_filed_quarter_above_zero_that_mirrors_a_year_below_zero_takes_the_year_s(tmp_path):
    # Plug Power's first annual report for 2020 gave its fourth quarter as 309 million beside a year of -93 million
    year = [row for row in REVENUE if row[0] != "A4"] + [("A4", "2024-01-01", "2024-12-31", -100)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=year + [("A4", "2024-10-01", "2024-12-31", 430)]))
    assert _revenue(con)[date(2024, 12, 31)] == -430


def _flipped(tmp_path, **other):
    """Q2 2024 as (revenue, cost of revenue, R&D, gross profit, operating income, net income) per version, when the
    Q2 report gives its quarter with every sign turned and the corrected Q2 report gives it again with the right ones."""
    turned = {
        "Revenues": -110,
        "CostOfRevenue": -66,
        "ResearchAndDevelopmentExpense": -30,
        "GrossProfit": -44,
        "OperatingIncomeLoss": -14,
        "NetIncomeLoss": 14,
    }
    turned.update(other)
    right = {"Revenues": 105, "CostOfRevenue": 63, "ResearchAndDevelopmentExpense": 30, "GrossProfit": 42}
    right |= {"OperatingIncomeLoss": 12, "NetIncomeLoss": 10}
    tags = {
        tag: [("A2", *Q2, val)] + ([("A5", *Q2, right[tag])] if tag in right else []) for tag, val in turned.items()
    }
    con = _warehouse(tmp_path, _us_gaap(**tags))
    columns = "revenue, cost_of_revenue, research_and_development, gross_profit, operating_income, net_income"
    return [tuple(rest) for q, _, *rest in _quarters(con, columns) if q == date(2024, 6, 30)]


def test_a_filing_that_gives_revenue_and_every_cost_below_zero_is_turned_back(tmp_path):
    # Genta's quarterly reports gave the whole income statement with its signs turned, profit included
    first, corrected = _flipped(tmp_path)
    assert first == (110, 66, 30, 44, 14, None)  # turned back, and net income not read: its sign cannot be told
    assert corrected == (105, 63, 30, 42, 12, 10)


def test_revenue_below_zero_beside_a_cost_above_zero_is_not_turned(tmp_path):
    # EQT's revenue goes below zero from hedging losses beside costs above zero: one cost above zero turns nothing
    first, _ = _flipped(tmp_path, CostOfRevenue=66)
    assert first == (-110, 66, -30, -44, -14, 14)


NEXT_YEAR = [
    ("G1", "10-Q", "2025-03-31", "2025-05-01T20:00:00.000Z", "Q1"),
    ("G2", "10-Q", "2025-06-30", "2025-08-01T20:00:00.000Z", "Q2"),
    ("G3", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3"),
    ("G4", "10-K", "2025-12-31", "2026-02-15T20:00:00.000Z", "FY"),
]
Q1_2025 = ("2025-01-01", "2025-03-31")
Q2_2025 = ("2025-04-01", "2025-06-30")
Q4_2025 = ("2025-10-01", "2025-12-31")


def _annual_quarters(tmp_path, monkeypatch, annual):
    """Each quarter's revenue versions as (value, the day it went public), when the quarterly reports of 2024 give
    revenue of 100, 110 and 120, those of 2025 give 200, 210 and 220, net income is a tenth of revenue, and the annual
    report for 2025 gives these quarters as (start, end, revenue)."""
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + NEXT_YEAR)
    quarterly = [
        ("A1", *Q1, 100),
        ("A2", *Q2, 110),
        ("A3", "2024-07-01", "2024-09-30", 120),
        ("G1", *Q1_2025, 200),
        ("G2", *Q2_2025, 210),
        ("G3", "2025-07-01", "2025-09-30", 220),
    ]
    rows = quarterly + [("G4", start, end, val) for start, end, val in annual]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows, NetIncomeLoss=[(*row[:3], row[3] / 10) for row in rows]))
    versions = {}
    for q, _, revenue, day in _quarters(con, "revenue, strftime(public_at, '%Y-%m-%d')"):
        versions.setdefault(q, []).append((revenue, day))
    return versions


def test_an_annual_report_that_dates_quarters_a_year_early_gives_only_its_own_last_quarter(tmp_path, monkeypatch):
    # AT&T's annual report for 2019 gave its 2018 quarters under 2017's dates, and its fourth quarter of 2019 rightly
    versions = _annual_quarters(tmp_path, monkeypatch, [(*Q1, 200), (*Q2, 210), (*Q4_2025, 231)])
    assert versions[date(2024, 3, 31)] == [(100, "2024-05-01")]
    assert versions[date(2024, 6, 30)] == [(110, "2024-08-01")]
    assert versions[date(2025, 12, 31)] == [(231, "2026-02-15")]


def test_an_annual_report_that_swaps_its_two_years_gives_no_single_quarter(tmp_path, monkeypatch):
    # Amazon's annual report for 2012 gave its 2012 quarters under 2011's dates and the other way round, its fourth
    # quarter too
    swapped = [(*Q1, 200), (*Q2, 210), (*Q1_2025, 100), (*Q2_2025, 110), (*Q4_2025, 999)]
    versions = _annual_quarters(tmp_path, monkeypatch, swapped)
    assert versions[date(2024, 3, 31)] == [(100, "2024-05-01")]
    assert versions[date(2025, 3, 31)] == [(200, "2025-05-01")]
    assert date(2025, 12, 31) not in versions


def test_an_annual_report_s_restated_quarter_and_a_single_odd_one_are_still_read(tmp_path, monkeypatch):
    # a quarter the annual report restates is a new version. One quarter that matches another year's could be chance
    versions = _annual_quarters(tmp_path, monkeypatch, [(*Q1, 200), (*Q2_2025, 215), (*Q4_2025, 231)])
    assert versions[date(2025, 6, 30)] == [(210, "2025-08-01"), (215, "2026-02-15")]
    assert versions[date(2024, 3, 31)] == [(100, "2024-05-01"), (200, "2026-02-15")]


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


def test_an_industry_s_revenue_name_fills_a_quarter_only_at_a_company_that_has_shown_it_agrees(tmp_path):
    # a contractor's contracts revenue is all its revenue at one company, and a part at most others
    def q2_revenue(contracts_in_q1):
        facts = {"ContractsRevenue": [("A2", "2024-04-01", "2024-06-30", 110)]}
        if contracts_in_q1 is not None:
            facts["ContractsRevenue"].append(("A1", "2024-01-01", "2024-03-31", contracts_in_q1))
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Revenues=[("A1", "2024-01-01", "2024-03-31", 100)],
                CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 50)],
                **facts,
            ),
        )
        return _revenue(con)[date(2024, 6, 30)]

    assert q2_revenue(contracts_in_q1=100) == 110  # it agreed with the company's own total, so it fills the quarter
    assert q2_revenue(contracts_in_q1=98) is None  # within 2% is not enough for such a name
    assert q2_revenue(contracts_in_q1=None) is None  # never given beside the total, so never read


def test_a_revenue_stand_in_within_2_percent_of_the_total_fills_a_quarter_the_company_s_own_names_left_empty(
    tmp_path,
):
    # Quidel and Tredegar gave sales of goods beside their total, within 2% but not always within 1%, and some
    # quarters only sales of goods. Ingredion's sat 5% to 6% above its total on every date giving both
    def q2_revenue(goods_in_q1):
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Revenues=[("A1", "2024-01-01", "2024-03-31", 1000)],
                SalesRevenueGoodsNet=[
                    ("A1", "2024-01-01", "2024-03-31", goods_in_q1),
                    ("A2", "2024-04-01", "2024-06-30", 1100),
                ],
                CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 500)],
            ),
        )
        return {q: revenue for q, _, revenue in _quarters(con, "revenue")}[date(2024, 6, 30)]

    assert q2_revenue(goods_in_q1=1015) == 1100  # 1.5% above the total: the same figure, so it fills the quarter
    assert q2_revenue(goods_in_q1=985) == 1100  # 1.5% below
    assert q2_revenue(goods_in_q1=1050) is None  # 5% above, as Ingredion's: another figure, never used
    assert q2_revenue(goods_in_q1=600) is None  # only a part of the total, never used


def test_a_revenue_stand_in_within_2_percent_never_replaces_a_figure_the_company_s_own_names_gave(tmp_path):
    # sales of goods 1.5% above the total: read for a quarter only until the company's own names give its last day
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[
                ("A1", "2024-01-01", "2024-03-31", 1000),
                ("A3", "2024-07-01", "2024-09-30", 1200),
                ("A3", "2024-01-01", "2024-09-30", 3300),
                ("A4", "2024-01-01", "2024-12-31", 4600),
                ("A5", "2024-04-01", "2024-06-30", 1120),
            ],
            SalesRevenueGoodsNet=[
                ("A1", "2024-01-01", "2024-03-31", 1015),
                ("A2", "2024-04-01", "2024-06-30", 1100),
                ("A3", "2024-01-01", "2024-03-31", 1015),  # Q1 again, after the company's own name gave it
                # the fourth quarter alone, after the year and nine months it is worked out from: Tredegar's annual
                # report of 2013 gave its fourth quarter of 2011 so, 1.3% under the one worked out
                ("A5", "2024-10-01", "2024-12-31", 1280),
            ],
        ),
    )
    found = {}
    for quarter, _, revenue in _quarters(con, "revenue"):
        found.setdefault(quarter, []).append(revenue)
    assert found[date(2024, 3, 31)] == [1000]
    assert found[date(2024, 6, 30)] == [1100, 1120]  # sales of goods until the company's own name gave the quarter
    assert found[date(2024, 12, 31)] == [1300]  # the year less nine months, as the company's own names gave them


def test_a_dropped_revenue_stand_in_fills_a_quarter_where_it_agreed_on_every_date_within_a_year(tmp_path):
    # sales of goods was a part of the total two years before, so the company drops it, but it agreed in the quarter
    # before: a company can file one name as its whole revenue for some years and as a part in others
    def q2_revenue(goods_in_q1, goods_two_years_before):
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Revenues=[("A1", "2024-01-01", "2024-03-31", 1000), ("A1", "2022-01-01", "2022-03-31", 1000)],
                SalesRevenueGoodsNet=[
                    ("A1", "2024-01-01", "2024-03-31", goods_in_q1),
                    ("A1", "2022-01-01", "2022-03-31", goods_two_years_before),
                    ("A2", "2024-04-01", "2024-06-30", 1100),
                ],
                CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 500)],
            ),
        )
        return {q: revenue for q, _, revenue in _quarters(con, "revenue")}[Q2_END]

    assert q2_revenue(goods_in_q1=1000, goods_two_years_before=600) == 1100  # agreed on every date within a year
    assert q2_revenue(goods_in_q1=600, goods_two_years_before=1000) is None  # a part within a year: never used


def test_a_dropped_revenue_stand_in_s_quarter_stays_blank_when_its_year_s_quarters_miss_the_year(tmp_path):
    # the company's own names give the year, and its other quarters each on their own: the fourth from the annual
    # report's quarters. Sales of goods for the second quarter must make the four add up to the year
    def q2_revenue(goods_in_q2, fourth_quarter_filed=True):
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Revenues=[
                    ("A1", "2024-01-01", "2024-03-31", 1000),
                    ("A1", "2022-01-01", "2022-03-31", 1000),
                    ("A3", "2024-07-01", "2024-09-30", 1200),
                    ("A4", "2024-01-01", "2024-12-31", 4600),
                    *([("A4", "2024-10-01", "2024-12-31", 1300)] if fourth_quarter_filed else []),
                ],
                SalesRevenueGoodsNet=[
                    ("A1", "2024-01-01", "2024-03-31", 1000),
                    ("A1", "2022-01-01", "2022-03-31", 600),
                    ("A2", "2024-04-01", "2024-06-30", goods_in_q2),
                ],
                CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 500)],
            ),
        )
        return {q: revenue for q, _, revenue in _quarters(con, "revenue")}[Q2_END]

    assert q2_revenue(goods_in_q2=1100) == 1100  # 1,000 + 1,100 + 1,200 + 1,300 is the year's 4,600
    assert q2_revenue(goods_in_q2=1500) is None  # the four come to 5,000: 9% over the year
    # with the fourth quarter only worked out from the year, the year cannot test it: the dates near it decide
    assert q2_revenue(goods_in_q2=1500, fourth_quarter_filed=False) == 1500


def test_a_revenue_name_in_shown_never_fills_a_quarter_by_the_dates_within_a_year(tmp_path):
    # contracts revenue agreed in the quarter before and was a part two years before. A name in SHOWN is read only
    # where the company agreed on nearly all the dates giving both, never by the dates near one quarter
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[("A1", "2024-01-01", "2024-03-31", 1000), ("A1", "2022-01-01", "2022-03-31", 1000)],
            ContractsRevenue=[
                ("A1", "2024-01-01", "2024-03-31", 1000),
                ("A1", "2022-01-01", "2022-03-31", 600),
                ("A2", "2024-04-01", "2024-06-30", 1100),
            ],
            CostOfRevenue=[("A2", "2024-04-01", "2024-06-30", 500)],
        ),
    )
    assert {q: revenue for q, _, revenue in _quarters(con, "revenue")}[Q2_END] is None


# A rule that judges a figure by the company's other figures counts only the reports public by then (#120): a later
# report changes the judgement from the moment it went public, and never a version before it


def _versions(tmp_path, facts, columns, before=None):
    """Each version of each quarter as (quarter end, the day it went public, these columns), built from these facts,
    or from only those of the filings that went public before the filing named before."""
    if before:
        cutoff = {accn: when for accn, _, _, when, _ in FILINGS}[before]
        earlier = {accn for accn, _, _, when, _ in FILINGS if when < cutoff}
        facts = {
            **facts,
            "facts": {
                taxonomy: {
                    tag: {"units": {u: [r for r in rows if r["accn"] in earlier] for u, rows in t["units"].items()}}
                    for tag, t in tags.items()
                }
                for taxonomy, tags in facts["facts"].items()
            },
        }
        tmp_path = tmp_path / before
        tmp_path.mkdir()
    con = _warehouse(tmp_path, facts)
    return con.execute(
        f"select quarter_end, strftime(public_at, '%Y-%m-%d'), {columns} from clean.fundamentals order by 1, 2"
    ).fetchall()


def _later_report_changes_nothing_before_it(tmp_path, facts, later, columns):
    """Each version of each quarter, as _versions gives them, from every filing. Each one public before the later
    filing is the same as built from only the filings before it, or the test fails."""
    every = _versions(tmp_path, facts, columns)
    day = {accn: when[:10] for accn, _, _, when, _ in FILINGS}[later]
    assert [v for v in every if v[1] < day] == _versions(tmp_path, facts, columns, before=later)
    return every


Q3 = ("2024-07-01", "2024-09-30")


def test_a_stand_in_reads_by_the_reports_public_then_and_a_later_one_empties_it_from_when_it_went_public(tmp_path):
    # sales of goods agreed with the total in the first quarter's report, so it fills the second quarter. The third
    # quarter's report gives it as only a part: from then the company has agreed on half the dates, and drops it
    facts = _us_gaap(
        Revenues=[("A1", *Q1, 100), ("A3", *Q3, 120)],
        SalesRevenueGoodsNet=[("A1", *Q1, 100), ("A2", *Q2, 110), ("A3", *Q3, 60)],
        CostOfRevenue=[("A2", *Q2, 50)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A3", "revenue")
    assert [v for v in every if v[0] == Q2_END] == [(Q2_END, "2024-08-01", 110), (Q2_END, "2024-11-01", None)]


def test_debt_under_another_name_is_read_from_when_the_company_showed_it_agrees(tmp_path):
    # the notes alone in the first quarter's report, and beside the company's own figure only in the second's: the
    # first quarter has no debt until that report went public, and then the notes' figure
    facts = _us_gaap(
        Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)],
        NotesPayableCurrent=[("A1", None, "2024-03-31", 200), ("A2", None, "2024-06-30", 250)],
        DebtCurrent=[("A2", None, "2024-06-30", 250)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A2", "current_debt")
    assert [v for v in every if v[0] == Q1_END] == [(Q1_END, "2024-05-01", None), (Q1_END, "2024-08-01", 200)]


def test_a_revenue_name_is_only_a_part_by_the_reports_public_then(tmp_path):
    # the first quarter's report gives a small loss under Revenues beside sales of goods: by then Revenues is only a
    # part, so the quarter takes sales of goods. The second quarter's report gives Revenues as the whole: from then it
    # is the company's total, the first quarter reads it, and sales of goods, a fifth off it there, is dropped
    facts = _us_gaap(
        Revenues=[("A1", *Q1, -5), ("A2", *Q2, 110)],
        SalesRevenueGoodsNet=[("A1", *Q1, 100), ("A2", *Q2, 110)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A2", "revenue")
    assert [v for v in every if v[0] == Q1_END] == [(Q1_END, "2024-05-01", 100), (Q1_END, "2024-08-01", -5)]


def test_a_dropped_revenue_stand_in_s_quarter_is_graded_by_the_dates_public_then(tmp_path):
    # dropped for a part two years before, sales of goods agreed in the quarter before, so it fills the second
    # quarter. The third quarter's report gives it as a part within a year: from then the quarter is blank
    facts = _us_gaap(
        Revenues=[("A1", *Q1, 1000), ("A1", "2022-01-01", "2022-03-31", 1000), ("A3", *Q3, 1200)],
        SalesRevenueGoodsNet=[
            ("A1", *Q1, 1000),
            ("A1", "2022-01-01", "2022-03-31", 600),
            ("A2", *Q2, 1100),
            ("A3", *Q3, 700),
        ],
        CostOfRevenue=[("A2", *Q2, 500)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A3", "revenue")
    assert [v for v in every if v[0] == Q2_END] == [(Q2_END, "2024-08-01", 1100), (Q2_END, "2024-11-01", None)]


def test_a_dropped_revenue_stand_in_s_quarter_is_tested_by_its_year_once_the_year_is_public(tmp_path):
    # as above, with no part within a year. The annual report gives the year and its fourth quarter: the four
    # quarters come to 5,000, 9% over the year's 4,600, so from then the second quarter is blank
    facts = _us_gaap(
        Revenues=[
            ("A1", *Q1, 1000),
            ("A1", "2022-01-01", "2022-03-31", 1000),
            ("A3", *Q3, 1200),
            ("A4", "2024-01-01", "2024-12-31", 4600),
            ("A4", "2024-10-01", "2024-12-31", 1300),
        ],
        SalesRevenueGoodsNet=[("A1", *Q1, 1000), ("A1", "2022-01-01", "2022-03-31", 600), ("A2", *Q2, 1500)],
        CostOfRevenue=[("A2", *Q2, 500)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A4", "revenue")
    assert [v for v in every if v[0] == Q2_END] == [(Q2_END, "2024-08-01", 1500), (Q2_END, "2025-02-15", None)]


def test_the_count_for_basic_and_diluted_at_once_is_read_until_the_company_s_own_count_shows_another(tmp_path):
    # the second quarter's report gives only the count for both at once. The third's gives the company's own basic
    # count for that quarter, another figure: from then the count for both is not read
    facts = _us_gaap(Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)])
    facts["facts"]["us-gaap"].update(
        {
            BOTH: {"units": {"shares": _entries([("A2", *Q2, 1000)])}},
            BASIC: {"units": {"shares": _entries([("A3", *Q2, 2000)])}},
        }
    )
    every = _later_report_changes_nothing_before_it(
        tmp_path, facts, "A3", "shares_basic_average, shares_diluted_average"
    )
    assert [v for v in every if v[0] == Q2_END] == [
        (Q2_END, "2024-08-01", 1000, 1000),
        (Q2_END, "2024-11-01", 2000, None),
    ]


def test_a_count_worked_out_from_its_own_year_gives_eps_until_a_later_report_moves_it_to_a_later_year(
    tmp_path, monkeypatch
):
    # the third quarter's report gives its nine months only as the count for both at once, the annual report the
    # year: the fourth quarter's count is its own year's, with its EPS. Next year's third quarter report gives the
    # company's own count for those nine months, another figure: from then the count comes from that later year's
    # report, with no EPS, and the diluted count is blank
    later = [("E1", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3")]
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + later)
    year, nine = ("2024-01-01", "2024-12-31"), ("2024-01-01", "2024-09-30")
    facts = _us_gaap(NetIncomeLoss=INCOME)
    facts["facts"]["us-gaap"].update(
        {
            BOTH: {"units": {"shares": _entries([("A3", *nine, 101)])}},
            BASIC: {"units": {"shares": _entries([("A4", *year, 103), ("E1", *nine, 104)])}},
            DILUTED: {"units": {"shares": _entries([("A4", *year, 103)])}},
        }
    )
    columns = "shares_basic_average, shares_diluted_average, eps_basic, eps_diluted"
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "E1", columns)
    fourth = [v[1:] for v in every if v[0] == date(2024, 12, 31)]
    own, moved = (103 * 366 - 101 * 274) / 92, (103 * 366 - 104 * 274) / 92
    assert len(fourth) == 2
    assert fourth[0] == pytest.approx(("2025-02-15", own, own, 130 / own, 130 / own))
    assert fourth[1] == pytest.approx(("2025-11-01", moved, None, None, None))


# Each way a quarter is worked out is chosen at each moment from the figures that then give their periods: a figure
# no filing then gives a readable figure for counts as no figure, as if never filed


def test_a_fourth_quarter_takes_nine_months_worked_out_from_its_quarters_once_no_filing_gives_them(
    tmp_path, monkeypatch
):
    # the third quarter's report gives its nine months only as sales of goods, which agreed with the total in the
    # first quarter: the fourth quarter is the year less them. Next year's first quarter report gives sales of goods
    # as only half the total: from then the nine months is the three quarters added up
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + NEXT_YEAR[:1])
    facts = _us_gaap(
        Revenues=[("A1", *Q1, 1000), ("A2", *Q2, 1100), ("A3", *Q3, 1200), ("A4", "2024-01-01", "2024-12-31", 4600),
                  ("G1", *Q1_2025, 1200)],
        SalesRevenueGoodsNet=[("A1", *Q1, 1000), ("A3", "2024-01-01", "2024-09-30", 3290), ("G1", *Q1_2025, 600)],
    )  # fmt: skip
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "G1", "revenue")
    assert [v for v in every if v[0] == date(2024, 12, 31)] == [
        (date(2024, 12, 31), "2025-02-15", 1310),
        (date(2024, 12, 31), "2025-05-01", 1300),
    ]


def test_a_quarter_two_filings_give_with_different_starts_reads_the_newest_that_still_gives_it(tmp_path, monkeypatch):
    # the second quarter's report gives the quarter only as sales of goods, which agreed with the total in the first
    # quarter. Next year's second quarter report gives the total for it, from a start a day earlier. Its third gives
    # sales of goods for the third quarter as only half the total: the quarter keeps the newer filing's figure
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + NEXT_YEAR[1:3])
    facts = _us_gaap(
        Revenues=[("A1", *Q1, 1000), ("G2", "2024-03-31", "2024-06-30", 1150), ("G3", *Q3, 1200)],
        SalesRevenueGoodsNet=[("A1", *Q1, 1000), ("A2", *Q2, 1100), ("G3", *Q3, 600)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "G3", "revenue")
    assert [v[1:] for v in every if v[0] == Q2_END] == [("2024-08-01", 1100), ("2025-08-01", 1150)]


def test_months_before_worked_out_count_until_a_filing_gives_them(tmp_path):
    # the first quarter's report gave net income and no income tax: the six months' tax is all the second quarter's.
    # The amended second quarter report gives the first quarter's tax: from then the second is the rest
    facts = _us_gaap(
        NetIncomeLoss=FIRST_HALF_INCOME,
        IncomeTaxExpenseBenefit=[("A2", "2024-01-01", "2024-06-30", 12), ("A5", *Q1, 3)],
    )
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A5", "income_tax")
    assert [v[1:] for v in every if v[0] == Q2_END] == [("2024-08-01", 12), ("2025-03-01", 9)]


def test_a_quarter_s_count_is_worked_out_from_when_no_filing_gives_its_own(tmp_path):
    # the second quarter's report gives the quarter's count only as the count for both at once. The third quarter's
    # report gives the company's own count for the six months, and another first quarter count than the second
    # quarter's report did: from then the count for both is not read, and the second quarter's is worked out
    facts = _us_gaap(Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)])
    facts["facts"]["us-gaap"].update(
        {
            BOTH: {"units": {"shares": _entries([("A2", *Q2, 1000), ("A2", *Q1, 980)])}},
            BASIC: {"units": {"shares": _entries([("A1", *Q1, 980), ("A3", "2024-01-01", "2024-06-30", 995),
                                                  ("A3", *Q1, 900)])}},
        }
    )  # fmt: skip
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A3", "shares_basic_average")
    second = [v[1:] for v in every if v[0] == Q2_END]
    assert len(second) == 2
    assert second[0] == ("2024-08-01", 1000)
    assert second[1] == pytest.approx(("2024-11-01", (995 * 182 - 900 * 91) / 91))


def test_a_count_is_worked_out_another_way_from_when_a_piece_of_the_first_stops_giving_its_period(tmp_path):
    # the third quarter's count is worked out from its nine months and the six months, given only as the count for
    # both at once. The annual report gives another first quarter count than the second quarter's report did: from
    # then the count for both is not read, and the third quarter's comes from the first and second quarters
    facts = _us_gaap(Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)])
    facts["facts"]["us-gaap"].update(
        {
            BOTH: {"units": {"shares": _entries([("A2", "2024-01-01", "2024-06-30", 1005), ("A2", *Q1, 1000)])}},
            BASIC: {"units": {"shares": _entries([("A1", *Q1, 1000), ("A3", *Q2, 1030),
                                                  ("A3", "2024-01-01", "2024-09-30", 1020), ("A4", *Q1, 950)])}},
        }
    )  # fmt: skip
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "A4", "shares_basic_average")
    third = [v[1:] for v in every if v[0] == Q3_END]
    assert len(third) == 2
    assert third[0] == pytest.approx(("2024-11-01", (1020 * 274 - 1005 * 182) / 92))
    assert third[1] == pytest.approx(("2025-02-15", (1020 * 274 - (950 + 1030) * 91) / 92))


def test_a_count_two_filings_give_with_different_starts_reads_the_newest_that_still_gives_it(tmp_path, monkeypatch):
    # the second quarter's report gives the quarter's count only as the count for both at once. Next year's second
    # quarter report gives the company's own basic count for it, from a start a day earlier. Its third gives another
    # first quarter count than the second quarter's report did: the quarter keeps the newer filing's count
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + NEXT_YEAR[1:3])
    facts = _us_gaap(Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)])
    facts["facts"]["us-gaap"].update(
        {
            BOTH: {"units": {"shares": _entries([("A2", *Q2, 1000), ("A2", *Q1, 990)])}},
            BASIC: {"units": {"shares": _entries([("A1", *Q1, 990), ("G2", "2024-03-31", "2024-06-30", 1005),
                                                  ("G3", *Q1, 900)])}},
        }
    )  # fmt: skip
    every = _later_report_changes_nothing_before_it(tmp_path, facts, "G3", "shares_basic_average")
    assert [v[1:] for v in every if v[0] == Q2_END] == [
        ("2024-08-01", 1000),
        ("2025-08-01", 1005),
        ("2025-11-01", 1005),
    ]


def test_a_quarter_s_count_is_never_worked_out_before_a_later_filing_gives_its_own(tmp_path):
    # the second quarter's report gives the six months' count, so the quarter's could be worked out. The amended
    # report gives the quarter's own. Counts worked out before the quarter's own was filed matched it in under 90% of
    # cases, too few for a rule to fill: the quarter has no count until the amended report
    facts = _us_gaap(Assets=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)])
    facts["facts"]["us-gaap"].update(
        {BASIC: {"units": {"shares": _entries([("A1", *Q1, 980), ("A2", "2024-01-01", "2024-06-30", 995),
                                               ("A5", *Q2, 1012)])}}}
    )  # fmt: skip
    every = _versions(tmp_path, facts, "shares_basic_average")
    assert [v[1:] for v in every if v[0] == Q2_END] == [("2024-08-01", None), ("2025-03-01", 1012)]


def _per_unit(tmp_path, **names):
    """Basic and diluted earnings per share and basic average shares in each version of each quarter, for a company
    filing these names, each given as its unit and its rows."""
    facts = {"us-gaap": {tag: {"units": {unit: _entries(rows)}} for tag, (unit, rows) in names.items()}}
    con = _warehouse(tmp_path, {"cik": 1, "facts": facts})
    found = {}
    for quarter, _, *figures in _quarters(con, "eps_basic, eps_diluted, shares_basic_average"):
        found.setdefault(quarter, []).append(tuple(figures))
    return found


def test_a_partnership_that_files_per_unit_gets_earnings_per_share_and_average_units(tmp_path):
    # Enterprise Products Partners files its earnings and average units per unit, never per share
    found = _per_unit(
        tmp_path,
        NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax=(
            "USD/shares",
            [("A1", "2024-01-01", "2024-03-31", 0.65), ("A2", "2024-04-01", "2024-06-30", -0.12)],
        ),
        NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted=(
            "USD/shares",
            [("A1", "2024-01-01", "2024-03-31", 0.64)],
        ),
        WeightedAverageLimitedPartnershipUnitsOutstanding=("shares", [("A1", "2024-01-01", "2024-03-31", 2170)]),
    )
    assert found[Q1_END] == [(0.65, 0.64, 2170)]
    assert found[Q2_END] == [(-0.12, None, None)]  # a loss per unit fills its quarter too


def test_per_share_figures_beside_a_per_unit_one_stand_and_are_never_replaced_by_it(tmp_path):
    found = _per_unit(
        tmp_path,
        EarningsPerShareBasic=("USD/shares", [("A1", "2024-01-01", "2024-03-31", 0.65)]),
        NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax=(
            "USD/shares",
            [
                ("A1", "2024-01-01", "2024-03-31", 0.65),
                ("A2", "2024-04-01", "2024-06-30", 0.70),
                ("A5", "2024-01-01", "2024-03-31", 0.60),  # the first quarter again, per unit, in a later report
            ],
        ),
    )
    assert found[Q1_END] == [(0.65, None, None)]
    assert found[Q2_END] == [(0.70, None, None)]  # per unit where it is all there is


def test_a_year_per_share_leaves_its_fourth_quarter_per_unit_to_fill(tmp_path):
    # Mammoth Energy's annual reports give the year per share and the fourth quarter per unit. A rate cannot be
    # subtracted, so the year gives no quarter's: the fourth quarter reads the per unit figure
    found = _per_unit(
        tmp_path,
        Revenues=("USD", REVENUE),
        EarningsPerShareBasic=(
            "USD/shares",
            [("A1", "2024-01-01", "2024-03-31", 0.65), ("A4", "2024-01-01", "2024-12-31", -2.81)],
        ),
        EarningsPerShareDiluted=("USD/shares", [("A4", "2024-01-01", "2024-12-31", -2.81)]),
        NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax=(
            "USD/shares",
            [("A4", "2024-10-01", "2024-12-31", -1.57)],
        ),
        NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted=(
            "USD/shares",
            [("A4", "2024-10-01", "2024-12-31", -1.57)],
        ),
    )
    assert found[Q1_END] == [(0.65, None, None)]
    assert found[date(2024, 12, 31)] == [(-1.57, -1.57, None)]


def test_eps_from_continuing_operations_fills_a_quarter_whose_report_shows_no_business_sold(tmp_path):
    # VeriSign's 10-Q for its quarter to June 2020 gives its EPS only from continuing operations. Beside a business sold
    # that is not the company's EPS, so there it stays blank
    found = _per_unit(
        tmp_path,
        Revenues=("USD", [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 110)]),
        IncomeLossFromContinuingOperationsPerBasicShare=(
            "USD/shares",
            [("A1", "2024-01-01", "2024-03-31", 1.32), ("A2", "2024-04-01", "2024-06-30", 0.50)],
        ),
        IncomeLossFromContinuingOperationsPerDilutedShare=("USD/shares", [("A1", "2024-01-01", "2024-03-31", 1.30)]),
        IncomeLossFromDiscontinuedOperationsNetOfTaxPerBasicShare=(
            "USD/shares",
            [("A2", "2024-04-01", "2024-06-30", 0.10)],
        ),
        NetIncomeLoss=("USD", [("A1", "2024-01-01", "2024-03-31", 132)]),
        WeightedAverageNumberOfSharesOutstandingBasic=("shares", [("A1", "2024-01-01", "2024-03-31", 100)]),
    )
    assert found[Q1_END] == [(1.32, 1.30, 100)]
    assert found[Q2_END] == [(None, None, None)]


def test_a_partnership_s_eps_per_unit_for_basic_and_diluted_at_once_fills_both(tmp_path):
    # Natural Resource Partners gives its EPS per limited and general partner unit, for basic and diluted at once
    found = _per_unit(
        tmp_path,
        NetIncomeLossPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasicAndDiluted=(
            "USD/shares",
            [("A1", "2024-01-01", "2024-03-31", 0.32)],
        ),
        NetIncomeLoss=("USD", [("A1", "2024-01-01", "2024-03-31", 32)]),
        WeightedAverageLimitedPartnershipUnitsOutstanding=("shares", [("A1", "2024-01-01", "2024-03-31", 100)]),
    )
    assert found[Q1_END] == [(0.32, 0.32, 100)]


def test_eps_s_own_names_stand_and_eps_from_continuing_operations_fills_only_where_they_agreed(tmp_path):
    def eps(continuing_in_q1):
        return _per_unit(
            tmp_path,
            Revenues=("USD", [("A2", "2024-04-01", "2024-06-30", 110)]),  # so Q2 has a row
            EarningsPerShareBasic=("USD/shares", [("A1", "2024-01-01", "2024-03-31", 1.00)]),
            IncomeLossFromContinuingOperationsPerBasicShare=(
                "USD/shares",
                [("A1", "2024-01-01", "2024-03-31", continuing_in_q1), ("A2", "2024-04-01", "2024-06-30", 0.90)],
            ),
            NetIncomeLoss=("USD", [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 90)]),
            WeightedAverageNumberOfSharesOutstandingBasic=(
                "shares",
                [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 100)],
            ),
        )

    agreed = eps(continuing_in_q1=1.00)
    assert agreed[Q1_END] == [(1.00, None, 100)]
    assert agreed[Q2_END] == [(0.90, None, 100)]
    disagreed = eps(continuing_in_q1=1.10)  # net of preferred dividends, say, in one and not the other
    assert disagreed[Q1_END] == [(1.00, None, 100)]
    assert disagreed[Q2_END] == [(None, None, 100)]


def test_a_continuing_or_per_unit_eps_is_read_only_for_its_report_s_dates_where_income_over_count_agrees(tmp_path):
    # Orexigen's 10-Q to March 2012 gave its quarter to December 2011, which it prints nowhere. Brainstorm filed its
    # loss per share as 0.12, and SecureWorks its (0.02) as -20: net income over the average count says otherwise
    q1, q2, q3 = ("2024-01-01", "2024-03-31"), ("2024-04-01", "2024-06-30"), ("2024-07-01", "2024-09-30")
    found = _per_unit(
        tmp_path,
        IncomeLossFromContinuingOperationsPerBasicShare=(
            "USD/shares",
            [
                ("A1", *q1, 1.32),
                ("A2", *q1, 9.99),  # the 10-Q to June prints no first quarter, though its income over count agrees
                ("A2", *q2, 0.12),  # a loss
                ("A3", *q3, -20),  # (0.02)
            ],
        ),
        NetIncomeLoss=("USD", [("A1", *q1, 132), ("A2", *q1, 999), ("A2", *q2, -12), ("A3", *q3, -2)]),
        WeightedAverageNumberOfSharesOutstandingBasic=(
            "shares",
            [("A1", *q1, 100), ("A2", *q1, 100), ("A2", *q2, 100), ("A3", *q3, 100)],
        ),
    )
    # the 10-Q to June makes a second version of the first quarter, its net income restated, but never its EPS
    assert found[Q1_END] == [(1.32, None, 100), (1.32, None, 100)]
    assert found[Q2_END] == [(None, None, 100)]
    assert found[Q3_END] == [(None, None, 100)]


def _investments(tmp_path, **names):
    """Short-term investments in each version of each quarter, for a company filing these names beside its assets."""
    assets = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100), ("A3", None, "2024-09-30", 1200)]
    con = _warehouse(tmp_path, _us_gaap(Assets=assets, **names))
    found = {}
    for quarter, _, held in _quarters(con, "short_term_investments"):
        found.setdefault(quarter, []).append(held)
    return found


Q1_END, Q2_END, Q3_END = date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30)


def test_the_older_short_term_investments_name_fills_a_date_and_ours_wins_beside_it(tmp_path):
    # Apple filed its securities to sell within a year under the older name, 2008 to its 2018 annual report
    def held(older_in_q1):
        return _investments(
            tmp_path,
            ShortTermInvestments=[("A1", None, "2024-03-31", 200)],
            AvailableForSaleSecuritiesCurrent=[
                ("A1", None, "2024-03-31", older_in_q1),
                ("A2", None, "2024-06-30", 250),
            ],
        )

    agreed = held(older_in_q1=199)
    assert agreed[Q1_END] == [200]  # within 1% beside our name, which wins
    assert agreed[Q2_END] == [250]  # the older name where it is all there is
    assert held(older_in_q1=80)[Q2_END] == [None]  # only a part of this company's total, so it is never used


def test_the_older_name_never_replaces_a_figure_our_names_gave_for_its_date(tmp_path):
    # Motorola Solutions gave 246 million under our name for 2014's year end, then a later report 0 under the older one
    ours_first = _investments(
        tmp_path,
        ShortTermInvestments=[("A1", None, "2024-03-31", 200)],
        AvailableForSaleSecuritiesCurrent=[("A4", None, "2024-03-31", 150)],
    )
    assert ours_first[Q1_END] == [200]
    older_first = _investments(
        tmp_path,
        AvailableForSaleSecuritiesCurrent=[("A1", None, "2024-03-31", 150)],
        ShortTermInvestments=[("A4", None, "2024-03-31", 200)],
    )
    assert older_first[Q1_END] == [150, 200]  # what was public first, then our name's figure
    back_again = _investments(
        tmp_path,
        AvailableForSaleSecuritiesCurrent=[("A1", None, "2024-03-31", 150), ("A4", None, "2024-03-31", 150)],
        ShortTermInvestments=[("A2", None, "2024-03-31", 200)],
    )
    assert back_again[Q1_END] == [150, 200]


def test_the_older_name_s_zero_or_below_is_no_figure(tmp_path):
    # Conformis's later report gave 0 under the older name over 28.2 million, and HCA's gave figures below zero
    assert _investments(tmp_path, AvailableForSaleSecuritiesCurrent=[("A2", None, "2024-06-30", 0)])[Q2_END] == [None]
    below = _investments(tmp_path, AvailableForSaleSecuritiesCurrent=[("A2", None, "2024-06-30", -250)])
    assert below[Q2_END] == [None]
    slip = _investments(
        tmp_path, AvailableForSaleSecuritiesCurrent=[("A2", None, "2024-06-30", 250), ("A5", None, "2024-06-30", 0)]
    )
    assert slip[Q2_END] == [250]
    ours = _investments(
        tmp_path,
        ShortTermInvestments=[("A1", None, "2024-03-31", 0)],
        AvailableForSaleSecuritiesCurrent=[("A1", None, "2024-03-31", 200), ("A2", None, "2024-06-30", 250)],
    )
    assert ours[Q1_END] == [0]  # our own zero stands
    assert ours[Q2_END] == [None]  # and the pair counts against the older name


def _revenue_versions(tmp_path, **names):
    """Revenue in each version of each quarter, for a company filing these names."""
    found = {}
    for quarter, _, revenue in _quarters(_warehouse(tmp_path, _us_gaap(**names)), "revenue"):
        found.setdefault(quarter, []).append(revenue)
    return found


def test_a_utility_that_files_only_its_operating_revenue_gets_revenue(tmp_path):
    # DTE Energy files its revenue only as a utility's operating revenue
    operating = [("A1", "2024-01-01", "2024-03-31", 500), ("A2", "2024-04-01", "2024-06-30", 450)]
    assert _revenue_versions(tmp_path, RegulatedAndUnregulatedOperatingRevenue=operating) == {
        Q1_END: [500],
        Q2_END: [450],
    }


def test_revenues_beside_an_industry_name_keeps_revenues(tmp_path):
    found = _revenue_versions(
        tmp_path,
        Revenues=[("A1", "2024-01-01", "2024-03-31", 500)],
        RegulatedAndUnregulatedOperatingRevenue=[
            ("A1", "2024-01-01", "2024-03-31", 503),
            ("A2", "2024-04-01", "2024-06-30", 450),
        ],
    )
    assert found[Q1_END] == [500]  # within 1% beside Revenues, which wins
    assert found[Q2_END] == [450]  # the industry name where it is all there is


def test_an_industry_name_never_replaces_a_figure_revenues_gave_for_its_date(tmp_path):
    # AES's annual reports repeat its quarters under its utility name, some of them restated
    found = _revenue_versions(
        tmp_path,
        Revenues=[("A1", "2024-01-01", "2024-03-31", 500)],
        ElectricUtilityRevenue=[("A4", "2024-01-01", "2024-03-31", 480)],
    )
    assert found[Q1_END] == [500]


def test_a_shipping_company_that_files_only_its_marine_services_gets_revenue_where_its_own_names_give_none(tmp_path):
    # GulfMark Offshore files its revenue only as marine services. Like the other industry names they only fill a date
    marine = [("A1", "2024-01-01", "2024-03-31", 500), ("A2", "2024-04-01", "2024-06-30", 450)]
    assert _revenue_versions(tmp_path, MarineServicesRevenue=marine) == {Q1_END: [500], Q2_END: [450]}
    # beside the company's own total they agreed, so they fill its gap, but never replace a figure it gave
    beside = _revenue_versions(
        tmp_path,
        Revenues=[("A1", "2024-01-01", "2024-03-31", 502)],
        MarineServicesRevenue=[
            ("A1", "2024-01-01", "2024-03-31", 500),
            ("A2", "2024-04-01", "2024-06-30", 450),
            ("A4", "2024-01-01", "2024-03-31", 480),
        ],
    )
    assert beside == {Q1_END: [502], Q2_END: [450]}


def test_the_older_name_is_never_read_for_a_day_after_its_report_went_public(tmp_path):
    # Penumbra's second quarter report gave its June figure a second time, dated September
    early = _investments(tmp_path, AvailableForSaleSecuritiesCurrent=[("A2", None, "2024-09-30", 156)])
    assert early[Q3_END] == [None]


def _dividends(tmp_path, **names):
    """Dividends paid in each version of each quarter, for a company filing these names beside its assets."""
    assets = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100), ("A3", None, "2024-09-30", 1200)]
    con = _warehouse(tmp_path, _us_gaap(Assets=assets, **names))
    found = {}
    for quarter, _, paid in _quarters(con, "dividends_paid"):
        found.setdefault(quarter, []).append(paid)
    return found


def test_a_company_that_files_only_ordinary_dividends_gets_dividends_paid(tmp_path):
    # Johnson & Johnson files the dividends it pays only as ordinary dividends, for the year so far
    ordinary = [("A1", "2024-01-01", "2024-03-31", 30), ("A2", "2024-01-01", "2024-06-30", 65)]
    assert _dividends(tmp_path, PaymentsOfOrdinaryDividends=ordinary) == {Q1_END: [30], Q2_END: [35], Q3_END: [None]}


def test_ordinary_dividends_count_only_for_a_company_whose_own_figure_they_agree_with(tmp_path):
    def q2(ordinary_in_q1):
        return _dividends(
            tmp_path,
            PaymentsOfDividends=[("A1", "2024-01-01", "2024-03-31", 30)],
            PaymentsOfOrdinaryDividends=[
                ("A1", "2024-01-01", "2024-03-31", ordinary_in_q1),
                ("A2", "2024-01-01", "2024-06-30", 65),
            ],
        )

    agreed = q2(ordinary_in_q1=30)
    assert agreed[Q1_END] == [30]  # the company's own name wins beside it
    assert agreed[Q2_END] == [35]  # the six months less the first quarter, where it is all there is
    assert q2(ordinary_in_q1=20)[Q2_END] == [None]  # only a part of this company's dividends, so never read


def test_ordinary_dividends_never_replace_a_figure_the_company_s_own_names_gave(tmp_path):
    found = _dividends(
        tmp_path,
        PaymentsOfDividends=[("A1", "2024-01-01", "2024-03-31", 30)],
        PaymentsOfOrdinaryDividends=[("A1", "2024-01-01", "2024-03-31", 30), ("A4", "2024-01-01", "2024-03-31", 33)],
    )
    assert found[Q1_END] == [30]


def _debt(tmp_path, **names):
    """Current and long-term debt in each version of each quarter, for a company filing these names beside its
    assets."""
    assets = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100), ("A3", None, "2024-09-30", 1200)]
    con = _warehouse(tmp_path, _us_gaap(Assets=assets, **names))
    found = {}
    for quarter, _, current, long_term in _quarters(con, "current_debt, long_term_debt"):
        found.setdefault(quarter, []).append((current, long_term))
    return found


def test_debt_under_another_name_fills_a_quarter_once_the_company_has_shown_it_agrees(tmp_path):
    # Oracle's annual reports give its debt due within a year beside its notes, its quarterly reports only the notes
    def q2(notes_in_q1):
        found = _debt(
            tmp_path,
            DebtCurrent=[("A1", None, "2024-03-31", 200)],
            NotesPayableCurrent=[("A1", None, "2024-03-31", notes_in_q1), ("A2", None, "2024-06-30", 250)],
            LongTermDebtNoncurrent=[("A1", None, "2024-03-31", 900)],
            LongTermNotesPayable=[("A1", None, "2024-03-31", 900), ("A2", None, "2024-06-30", 950)],
        )
        assert found[Q1_END] == [(200, 900)]  # the company's own names win beside them
        return found[Q2_END]

    assert q2(notes_in_q1=200) == [(250, 950)]  # the notes agreed with its own figure, so they fill the quarter
    assert q2(notes_in_q1=120) == [(None, 950)]  # only a part of this company's debt, so they are never read


def test_debt_under_another_name_is_never_read_at_a_company_that_never_showed_it_agrees(tmp_path):
    # notes alone may be only a part: no name came within 1% of the company's own figure on half the dates giving both
    alone = _debt(tmp_path, NotesPayableCurrent=[("A2", None, "2024-06-30", 250)])
    assert alone[Q2_END] == [(None, None)]
    zeros = _debt(
        tmp_path,
        DebtCurrent=[("A1", None, "2024-03-31", 0)],
        NotesPayableCurrent=[("A1", None, "2024-03-31", 0), ("A2", None, "2024-06-30", 250)],
    )
    assert zeros[Q2_END] == [(None, None)]  # a zero beside a zero shows nothing


def test_a_like_name_fills_a_quarter_only_once_the_company_has_shown_twice_it_agrees(tmp_path):
    # NiSource's 10-Q for the quarter to 2011-09-30 gives its net property, plant and equipment, 11,548.7 million,
    # only under a utility's name for it. Over all companies that name agreed with the figure beside it on 264 of
    # 1,289 dates, as a part at most of them. At NiSource it agreed on 17 of 18
    def q3(beside):
        ends = [("A1", "2024-03-31"), ("A2", "2024-06-30"), ("A3", "2024-09-30")]
        con = _warehouse(
            tmp_path,
            _us_gaap(
                Assets=[(accn, None, end, 20_000.0) for accn, end in ends],
                PropertyPlantAndEquipmentNet=[(accn, None, end, 11_200.0) for accn, end, _ in beside],
                PublicUtilitiesPropertyPlantAndEquipmentNet=[
                    *[(accn, None, end, val) for accn, end, val in beside],
                    ("A3", None, "2024-09-30", 11_548.7),
                ],
            ),
        )
        return {q: ppe for q, _, ppe in _quarters(con, "property_plant_equipment")}[Q3_END]

    agreed = [("A1", "2024-03-31", 11_200.0), ("A2", "2024-06-30", 11_200.0)]
    assert q3(agreed) == 11_548.7  # it came within 1% of the company's own figure twice, so it fills the quarter
    assert q3(agreed[:1]) is None  # once shows too little
    assert q3([("A1", "2024-03-31", 4_000.0), ("A2", "2024-06-30", 4_100.0)]) is None  # a part here: never read


def test_a_like_name_counts_beside_the_company_s_own_figure_in_another_filing_from_when_both_are_public(tmp_path):
    # NiSource's 10-Qs give its net equipment only under a utility's name for it, its 10-Ks under both names. A like
    # name agrees with the company's own figure for the same date wherever it is filed, from the moment both are
    # public: here the amended second quarter's report, in March 2025
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Assets=[(accn, None, end, 20_000.0) for accn, end in (("A1", "2024-03-31"), ("A3", "2024-09-30"))],
            PropertyPlantAndEquipmentNet=[("A5", None, "2024-03-31", 11_200.0), ("A5", None, "2024-06-30", 11_300.0)],
            PublicUtilitiesPropertyPlantAndEquipmentNet=[
                ("A1", None, "2024-03-31", 11_200.0),
                ("A2", None, "2024-06-30", 11_300.0),
                ("A3", None, "2024-09-30", 11_548.7),
            ],
        ),
    )
    third = [(v, ppe) for q, v, ppe in _quarters(con, "property_plant_equipment") if q == Q3_END]
    assert third == [(1, None), (2, 11_548.7)]  # blank as known in November 2024, filled from March 2025


def test_a_like_name_only_fills_a_blank_and_never_changes_a_figure_that_stands(tmp_path, pages_of_2024):
    # Vitro Biopharma's annual report for October 2010 printed its accounts payable, 44,429, only on its page. A later
    # annual report gave that date 23,031 under accounts payable, a like name the company had shown agrees, and the
    # related parties' 21,398 apart. A like name only fills a blank: the page's figure stands, in every version
    agreed = [("A2", None, "2024-06-30", 30_000.0), ("A3", None, "2024-09-30", 31_000.0)]
    con = _warehouse(
        tmp_path,
        _us_gaap(AccountsPayableCurrent=agreed, AccountsPayable=[*agreed, ("A4", None, "2024-03-31", 23_031.0)]),
    )
    _page_figures(con, "A1", [("accounts_payable", "2024-03-31", 0, 44_429)])
    clean.build(con)
    assert [(v, ap) for q, v, ap in _quarters(con, "accounts_payable") if q == Q1_END] == [(1, 44_429)]
    # nor does it change a figure another name of the number gave: receivables under the older name stand
    agreed = [("A2", None, "2024-06-30", 300.0), ("A3", None, "2024-09-30", 310.0)]
    con = _warehouse(
        tmp_path,
        _us_gaap(
            AccountsReceivableNetCurrent=agreed,
            AccountsAndOtherReceivablesNetCurrent=[*agreed, ("A4", None, "2024-03-31", 120.0)],
            AccountsReceivableNet=[("A1", None, "2024-03-31", 100.0)],
        ),
    )
    assert [(v, r) for q, v, r in _quarters(con, "receivables") if q == Q1_END] == [(1, 100.0)]


def test_two_debt_lines_with_different_figures_are_two_parts_and_neither_is_read(tmp_path):
    def q2(credit_line, credit_line_in_q1=None):
        before = [("A1", None, "2024-03-31", credit_line_in_q1)] if credit_line_in_q1 is not None else []
        return _debt(
            tmp_path,
            DebtCurrent=[("A1", None, "2024-03-31", 200)],
            NotesPayableCurrent=[("A1", None, "2024-03-31", 200), ("A2", None, "2024-06-30", 250)],
            LinesOfCreditCurrent=[*before, ("A2", None, "2024-06-30", credit_line)],
        )[Q2_END]

    # the credit line agreed with the company's own figure too: notes beside a credit line, each only a part
    assert q2(credit_line=100, credit_line_in_q1=200) == [(None, None)]
    # a credit line the company does not read, never shown to agree or one that disagreed, takes nothing from notes
    # it agreed on
    assert q2(credit_line=100) == [(250, None)]
    assert q2(credit_line=100, credit_line_in_q1=50) == [(250, None)]
    assert q2(credit_line=250, credit_line_in_q1=200) == [(250, None)]  # the same figure under two names
    # long-term debt still takes any other name with another figure for a second part
    long_term = _debt(
        tmp_path,
        LongTermDebtNoncurrent=[("A1", None, "2024-03-31", 900)],
        LongTermNotesPayable=[("A1", None, "2024-03-31", 900), ("A2", None, "2024-06-30", 950)],
        LongTermLineOfCredit=[("A2", None, "2024-06-30", 100)],
    )
    assert long_term[Q2_END] == [(None, None)]


def test_debt_under_another_name_never_replaces_a_figure_the_company_s_own_names_gave(tmp_path):
    found = _debt(
        tmp_path,
        DebtCurrent=[("A1", None, "2024-03-31", 200), ("A4", None, "2024-06-30", 260)],
        NotesPayableCurrent=[
            ("A1", None, "2024-03-31", 200),
            ("A2", None, "2024-06-30", 250),
            ("A4", None, "2024-03-31", 210),  # the first quarter again, after the company's own name gave it
        ],
    )
    assert found[Q1_END] == [(200, None)]
    assert found[Q2_END] == [(250, None), (260, None)]  # the notes until the company's own name gave the quarter


def _counts(tmp_path, **names):
    """Basic and diluted average shares in each version of each quarter, for a company filing these names beside its
    assets."""
    assets = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100), ("A3", None, "2024-09-30", 1200)]
    facts = _us_gaap(Assets=assets)
    facts["facts"]["us-gaap"].update({tag: {"units": {"shares": _entries(rows)}} for tag, rows in names.items()})
    con = _warehouse(tmp_path, facts)
    found = {}
    for quarter, _, basic, diluted in _quarters(con, "shares_basic_average, shares_diluted_average"):
        found.setdefault(quarter, []).append((basic, diluted))
    return found


BASIC = "WeightedAverageNumberOfSharesOutstandingBasic"
DILUTED = "WeightedAverageNumberOfDilutedSharesOutstanding"
BOTH = "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"


def test_the_count_for_basic_and_diluted_at_once_fills_both_counts_at_every_company(tmp_path):
    # read as the EPS for both at once is: whatever the company gave beside it in other periods
    def q2(both_in_q1):
        found = _counts(
            tmp_path,
            **{BASIC: [("A1", "2024-01-01", "2024-03-31", 1000)], DILUTED: [("A1", "2024-01-01", "2024-03-31", 1000)]},
            **{BOTH: [("A1", "2024-01-01", "2024-03-31", both_in_q1), ("A2", "2024-04-01", "2024-06-30", 1100)]},
        )
        assert found[Q1_END] == [(1000, 1000)]  # the company's own names win beside it
        return found[Q2_END]

    assert q2(both_in_q1=1000) == [(1100, 1100)]
    assert q2(both_in_q1=1200) == [(1100, 1100)]  # it disagreed beside them in the first quarter
    alone = _counts(tmp_path, **{BOTH: [("A2", "2024-04-01", "2024-06-30", 1100)]})
    assert alone[Q2_END] == [(1100, 1100)]  # never given beside them


def test_the_count_for_basic_and_diluted_at_once_only_fills_a_count_the_company_left_blank(tmp_path):
    found = _counts(
        tmp_path,
        **{BASIC: [("A2", "2024-04-01", "2024-06-30", 1100)]},
        **{BOTH: [("A2", "2024-04-01", "2024-06-30", 1100), ("A3", "2024-04-01", "2024-06-30", 1105)]},
    )
    # a later report's figure fills only the diluted count: the basic stays the company's own
    assert found[Q2_END] == [(1100, 1100), (1100, 1105)]


def test_the_count_for_basic_and_diluted_at_once_is_never_read_apart_from_the_company_s_own(tmp_path):
    def q2(**names):
        return _counts(
            tmp_path,
            **{
                tag: [("A2" if tag == BOTH else accn, "2024-04-01", "2024-06-30", val)]
                for tag, (accn, val) in names.items()
            },
        )[Q2_END]

    # beside the company's own basic count, another figure is not both counts at once
    assert q2(**{BASIC: ("A2", 1000), BOTH: (None, 1200)}) == [(1000, None)]
    assert q2(**{DILUTED: ("A2", 1000), BOTH: (None, 995)}) == [(995, 1000)]  # within 1%
    # nor from the moment the company's own count for the period, given later, shows another figure: until then it
    # fills both, as the reports public then gave nothing against it (#120)
    assert q2(**{BASIC: ("A3", 2000), BOTH: (None, 1000)}) == [(1000, 1000), (2000, None)]
    # nor anywhere in a filing that gives one such figure: Ernexa's annual report of 2012 gave its counts in thousands
    thousands = [("A3", "2024-04-01", "2024-06-30", 1), ("A3", "2024-07-01", "2024-09-30", 1.1)]
    found = _counts(tmp_path, **{BASIC: [("A2", "2024-04-01", "2024-06-30", 1000)], BOTH: thousands})
    assert found[Q3_END] == [(None, None)]
    # nor from one on another share basis than the company's own count over more quarters to the same day
    found = _counts(
        tmp_path, **{BASIC: [("A3", "2024-01-01", "2024-09-30", 1000)], BOTH: [("A3", "2024-07-01", "2024-09-30", 1)]}
    )
    assert found[Q3_END] == [(None, None)]
    # nor beside a partnership's units, which stand in for its basic count
    units = "WeightedAverageLimitedPartnershipUnitsOutstanding"
    found = _counts(
        tmp_path,
        **{units: [("A2", "2024-04-01", "2024-06-30", 1000)], BOTH: [("A3", "2024-04-01", "2024-06-30", 42000)]},
    )
    assert found[Q2_END] == [(1000, None)]


def _assets(tmp_path, **names):
    """Total assets in each version of each quarter, for a company filing these names."""
    con = _warehouse(tmp_path, _us_gaap(**names))
    found = {}
    for quarter, _, held in _quarters(con, "total_assets"):
        found.setdefault(quarter, []).append(held)
    return found


def test_a_company_that_files_only_its_balance_sheet_s_bottom_line_gets_total_assets(tmp_path):
    # CPS Technologies and Fonar file the total of their liabilities and equity, never total assets
    bottom = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)]
    assert _assets(tmp_path, LiabilitiesAndStockholdersEquity=bottom) == {Q1_END: [1000], Q2_END: [1100]}


def test_total_assets_beside_the_bottom_line_keep_their_own_figure(tmp_path):
    found = _assets(
        tmp_path,
        Assets=[("A1", None, "2024-03-31", 1000)],
        LiabilitiesAndStockholdersEquity=[("A1", None, "2024-03-31", 1005), ("A2", None, "2024-06-30", 1100)],
    )
    assert found[Q1_END] == [1000]  # within 1% beside total assets, which win
    assert found[Q2_END] == [1100]  # the bottom line where it is all there is


def test_the_bottom_line_never_replaces_total_assets_the_company_gave_for_its_date(tmp_path):
    found = _assets(
        tmp_path,
        Assets=[("A1", None, "2024-03-31", 1000)],
        LiabilitiesAndStockholdersEquity=[("A4", None, "2024-03-31", 950), ("A4", None, "2024-12-31", 1200)],
    )
    assert found[Q1_END] == [1000]
    assert found[date(2024, 12, 31)] == [1200]


def _liabilities(tmp_path, **names):
    """Total liabilities in each version of each quarter, for a company filing these names."""
    con = _warehouse(tmp_path, _us_gaap(**names))
    found = {}
    for quarter, _, owed in _quarters(con, "total_liabilities"):
        found.setdefault(quarter, []).append(owed)
    return found


def test_total_liabilities_a_company_gives_no_total_for_are_its_bottom_line_less_its_equity(tmp_path):
    bottom = [("A1", None, "2024-03-31", 1000)]
    plain = _liabilities(
        tmp_path, LiabilitiesAndStockholdersEquity=bottom, StockholdersEquity=[("A1", None, "2024-03-31", 300)]
    )
    assert plain[Q1_END] == [700]
    # minority interests are no liability, and equity with them ranks above equity without
    minority = _liabilities(
        tmp_path,
        LiabilitiesAndStockholdersEquity=bottom,
        StockholdersEquity=[("A1", None, "2024-03-31", 300)],
        MinorityInterest=[("A1", None, "2024-03-31", 50)],
    )
    assert minority[Q1_END] == [650]
    fullest = _liabilities(
        tmp_path,
        LiabilitiesAndStockholdersEquity=bottom,
        StockholdersEquity=[("A1", None, "2024-03-31", 300)],
        StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest=[("A1", None, "2024-03-31", 350)],
        TemporaryEquityCarryingAmountAttributableToParent=[("A1", None, "2024-03-31", 100)],
    )
    assert fullest[Q1_END] == [550]  # less temporary equity too


def test_a_filed_total_wins_and_a_company_keeps_the_worked_out_one_only_where_it_agreed(tmp_path):
    def owed(total_in_q1):
        return _liabilities(
            tmp_path,
            Liabilities=[("A1", None, "2024-03-31", total_in_q1)],
            LiabilitiesAndStockholdersEquity=[("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)],
            StockholdersEquity=[("A1", None, "2024-03-31", 300), ("A2", None, "2024-06-30", 350)],
        )

    agreed = owed(total_in_q1=700)
    assert agreed[Q1_END] == [700]
    assert agreed[Q2_END] == [750]  # no total filed, so worked out
    disagreed = owed(total_in_q1=600)
    assert disagreed[Q1_END] == [600]  # the total it filed stands
    assert disagreed[Q2_END] == [None]  # its lines did not add up to its total, so they are never used


def test_a_worked_out_total_never_replaces_one_the_company_filed_for_its_date(tmp_path):
    later = _liabilities(
        tmp_path,
        Liabilities=[("A1", None, "2024-03-31", 700)],
        LiabilitiesAndStockholdersEquity=[("A4", None, "2024-03-31", 1000)],
        StockholdersEquity=[("A4", None, "2024-03-31", 250)],
    )
    assert later[Q1_END] == [700, 700]  # the later report's equity makes a second version, without its 750


def _cost(tmp_path, cost_in_q1=None, gross_in_q2=80):
    """Cost of revenue by quarter, for a company giving revenue and gross profit for Q1 and Q2, and a cost for Q1."""
    q1, q2 = ("2024-01-01", "2024-03-31"), ("2024-04-01", "2024-06-30")
    names = {
        "Revenues": [("A1", *q1, 100), ("A2", *q2, 110)],
        "GrossProfit": [("A1", *q1, 70), ("A2", *q2, gross_in_q2)],
    }
    if cost_in_q1 is not None:
        names["CostOfRevenue"] = [("A1", *q1, cost_in_q1)]
    con = _warehouse(tmp_path, _us_gaap(**names))
    return {quarter: cost for quarter, _, cost in _quarters(con, "cost_of_revenue")}


def test_cost_of_revenue_a_filing_leaves_out_is_revenue_minus_gross_profit(tmp_path):
    assert _cost(tmp_path) == {Q1_END: 30, Q2_END: 30}  # it never gave a cost, so none disagreed


def test_a_company_keeps_worked_out_cost_only_where_its_own_cost_agreed(tmp_path):
    assert _cost(tmp_path, cost_in_q1=30) == {Q1_END: 30, Q2_END: 30}
    # its gross profit is not revenue less its own cost, so revenue less gross profit is never its cost
    assert _cost(tmp_path, cost_in_q1=20) == {Q1_END: 20, Q2_END: None}


def test_worked_out_cost_is_only_above_zero(tmp_path):
    assert _cost(tmp_path, gross_in_q2=110)[Q2_END] is None
    assert _cost(tmp_path, gross_in_q2=120)[Q2_END] is None


# Five reports a parent (company 1) files together with its subsidiary (company 2): both list each one
JOINT = [
    ("J1", "10-Q", "2024-03-31", "2024-05-01T20:00:00.000Z", "Q1"),
    ("J2", "10-Q", "2024-06-30", "2024-08-01T20:00:00.000Z", "Q2"),
    ("J3", "10-Q", "2024-09-30", "2024-11-01T20:00:00.000Z", "Q3"),
    ("J4", "10-K", "2024-12-31", "2025-02-15T20:00:00.000Z", "FY"),
    ("J5", "10-Q", "2025-03-31", "2025-05-01T20:00:00.000Z", "Q1"),
]


def _joint_warehouse(tmp_path, holds, dated=None):
    """Two companies' joint reports, built, with the SEC's tables putting each report's figures, the parent's assets of
    1,000 and up, under the company holds names for it. dated: a report's date in the SEC's index when that is not its
    quarter's end. Such a report also gives its quarter's revenue, so its own figures say where its period ends."""
    dated = dated or {}
    facts = {1: {"Assets": [], "Revenues": []}, 2: {"Assets": [], "Revenues": []}}
    for i, (accn, form, end, accepted, fp) in enumerate(JOINT):
        row = {
            "end": end,
            "val": 1000 + 100 * i,
            "accn": accn,
            "fy": 2024,
            "fp": fp,
            "form": form,
            "filed": accepted[:10],
        }
        facts[holds[accn]]["Assets"].append(row)
        if accn in dated:
            facts[holds[accn]]["Revenues"].append({**row, "start": f"{end[:5]}{int(end[5:7]) - 2:02d}-01", "val": 50})
    recent = {
        "accessionNumber": [f[0] for f in JOINT],
        "form": [f[1] for f in JOINT],
        "reportDate": [dated.get(f[0], f[2]) for f in JOINT],
        "filingDate": [f[3][:10] for f in JOINT],
        "acceptanceDateTime": [f[3] for f in JOINT],
    }
    with zipfile.ZipFile(tmp_path / "companyfacts.zip", "w") as z:
        for cik, tags in facts.items():
            doc = {"cik": cik, "facts": {"us-gaap": {t: {"units": {"USD": rows}} for t, rows in tags.items() if rows}}}
            z.writestr(f"CIK{cik:010d}.json", json.dumps(doc))
    with zipfile.ZipFile(tmp_path / "submissions.zip", "w") as z:
        for cik, name in ((1, "Parent"), (2, "Subsidiary")):
            doc = {
                "name": name,
                "tickers": [],
                "exchanges": [],
                "sicDescription": "Power",
                "filings": {"recent": recent, "files": []},
            }
            z.writestr(f"CIK{cik:010d}.json", json.dumps(doc))
    con = duckdb.connect()
    con.execute("create schema raw")
    con.execute("set timezone = 'UTC'")
    sec.load_companyfacts(con, tmp_path / "companyfacts.zip", FETCHED)
    sec.load_submissions(con, tmp_path / "submissions.zip", FETCHED, {1, 2})
    clean.build(con)
    return con


def _joint(tmp_path, holds):
    """Each company's quarters and total assets, when the SEC's tables put each joint report's figures under the
    company holds names for it."""
    found = {1: {}, 2: {}}
    for cik, quarter, assets in (
        _joint_warehouse(tmp_path, holds)
        .execute(
            "select cik, quarter_end, total_assets from clean.fundamentals qualify version = max(version) over "
            "(partition by cik, quarter_end) order by 1, 2"
        )
        .fetchall()
    ):
        found[cik][quarter] = assets
    return found


def test_a_joint_report_s_figures_go_to_the_company_usually_holding_them(tmp_path):
    # Duke Energy's quarter to June 2026 sat under Duke Energy Progress, which had held none of their reports before
    misfiled = _joint(tmp_path, {"J1": 1, "J2": 1, "J3": 1, "J4": 1, "J5": 2})
    assert misfiled[1][date(2025, 3, 31)] == 1400  # the parent's own quarter, read under the parent
    assert misfiled[2] == {}  # and nothing under the subsidiary
    # with too few reports to tell who usually holds them, each keeps what the SEC gave it
    unsure = _joint(tmp_path, {"J1": 1, "J2": 1, "J3": 2, "J4": 2, "J5": 2})
    assert sorted(unsure[2]) == [date(2024, 9, 30), date(2024, 12, 31), date(2025, 3, 31)]


def test_the_map_dates_each_report_by_its_owner_s_figures_as_the_build_does(tmp_path):
    # the index dates the parent's March quarter a month late. Its figures, which the SEC put under the subsidiary,
    # end in March: the build dates the report by them, under the parent, and the map's check of the forms must too
    con = _joint_warehouse(tmp_path, {"J1": 1, "J2": 1, "J3": 1, "J4": 1, "J5": 2}, dated={"J5": "2025-04-30"})
    quarters = con.execute("select distinct cik, quarter_end from clean.fundamentals order by 1, 2").fetchall()
    assert quarters[-1] == (1, date(2025, 3, 31))
    forms = next(f for f in catalog.filters(con) if f["name"] == "clean.fundamentals")
    assert con.execute(forms["breaks"]).fetchone()[0] == 0


def test_the_moves_and_the_subsidiaries_read_one_test_of_who_holds_a_joint_report_s_figures(tmp_path):
    def found(holds):
        con = _joint_warehouse(tmp_path, holds)
        con.execute(f"create table clean.pool ({pool.TABLE})")
        con.execute("insert into clean.pool (cik, in_pool) values (1, true), (2, true)")
        pool.subsidiaries(con)
        moved = con.execute(f"select * from ({clean.joint_reports()}) order by all").fetchall()
        return moved, con.execute("select cik, parent_cik, since from clean.subsidiaries").fetchall()

    # the parent holds four of their five reports: its report the SEC put under the subsidiary moves to it, as before,
    # and the subsidiary, which filed all of its reports with it, is one from its first
    assert found({"J1": 1, "J2": 1, "J3": 1, "J4": 1, "J5": 2}) == ([("J5", 2, 1, False)], [(2, 1, date(2024, 5, 1))])
    # neither holds most of them: nothing moves, and neither is the other's subsidiary
    assert found({"J1": 1, "J2": 1, "J3": 2, "J4": 2, "J5": 2}) == ([], [])


def _co_filed(tmp_path, reports, members, files=None):
    """Each company's quarters, built from JOINT's five reports with a pool. reports: for each report, the companies
    that file it and the one the SEC's tables put its figures under, or None. members: the companies in the pool. The
    others are outside it, as co-filers of a member's reports. files: the companies the last report's own data file
    was read under, if any."""
    facts, filed = {}, {}
    for i, ((accn, form, end, accepted, fp), (filers, holder)) in enumerate(zip(JOINT, reports, strict=True)):
        row = {"end": end, "val": 1000 + 100 * i, "accn": accn, "fy": 2024, "fp": fp, "form": form}
        facts.setdefault(holder, []).append({**row, "filed": accepted[:10]})
        for cik in filers:
            filed.setdefault(cik, []).append((accn, form, end, accepted))
    with zipfile.ZipFile(tmp_path / "companyfacts.zip", "w") as z:
        for cik in filed:
            doc = {"facts": {"us-gaap": {"Assets": {"units": {"USD": facts.get(cik, [])}}}}}
            z.writestr(f"CIK{cik:010d}.json", json.dumps(doc))
    with zipfile.ZipFile(tmp_path / "submissions.zip", "w") as z:
        for cik, reports_ in filed.items():
            recent = {
                "accessionNumber": [accn for accn, *_ in reports_],
                "form": [form for _, form, *_ in reports_],
                "reportDate": [end for _, _, end, _ in reports_],
                "acceptanceDateTime": [at for *_, at in reports_],
                "filingDate": [at[:10] for *_, at in reports_],
            }
            z.writestr(f"CIK{cik:010d}.json", json.dumps({"name": f"Company {cik}", "filings": {"recent": recent}}))
    con = duckdb.connect()
    con.execute("create schema raw")
    con.execute("set timezone = 'UTC'")
    sec.load_companyfacts(con, tmp_path / "companyfacts.zip", FETCHED)
    sec.load_submissions(con, tmp_path / "submissions.zip", FETCHED, set(filed))
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    for cik in filed:
        con.execute("insert into clean.pool (cik, type, in_pool) values (?, 'ordinary', ?)", [cik, cik in members])
    if files:
        con.execute(f"create table raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")
        accn, form, end, accepted, fp = JOINT[-1]
        rows = [(None, None, None, None), ("Revenues", "2025-01-01", end, 500), ("Assets", None, end, 1500)]
        for cik in files:
            for tag, start, end_, val in rows:
                con.execute(
                    "insert into raw.sec_file_facts values (?, ?, 'joint_htm.xml', ?, ?, 'USD', ?, ?, ?, '-3', 2024, "
                    "?, ?, ?, ?)",
                    [cik, accn, tag and "us-gaap", tag, start, end_, val, fp, form, accepted[:10], FETCHED],
                )
    clean.build(con)
    found = {}
    for cik, quarter in con.execute(
        "select distinct cik, quarter_end from clean.fundamentals order by 1, 2"
    ).fetchall():
        found.setdefault(cik, []).append(quarter)
    return found


ALL_FIVE = [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2024, 12, 31), date(2025, 3, 31)]


def test_a_co_filer_outside_the_pool_gives_its_figures_to_the_member(tmp_path):
    # NextEra's quarter to September 2026 sat under Florida Power & Light, outside the pool. NextEra held the rest
    nextera = _co_filed(tmp_path, [({1, 2}, 1)] * 4 + [({1, 2}, 2)], members={1})
    assert nextera == {1: ALL_FIVE}
    # FirstEnergy's sat under FirstEnergy Pennsylvania Electric, outside the pool, the first report the two filed
    # together. FirstEnergy holds the joint reports it files with Jersey Central Power & Light, a member
    firstenergy = _co_filed(tmp_path, [({1, 3}, 1)] * 4 + [({1, 2, 3}, 2)], members={1, 3})
    assert firstenergy == {1: ALL_FIVE}


def test_a_joint_report_s_figures_never_go_to_a_company_outside_the_pool(tmp_path):
    # Prologis's reports sit under Prologis Inc., a REIT outside the pool. Its partnership, a member, holds two
    prologis = _co_filed(tmp_path, [({1, 2}, 2)] * 4 + [({1, 2}, 1)], members={1})
    assert prologis == {1: [date(2025, 3, 31)]}  # the partnership keeps its own, and the REIT's are not read


def test_a_data_file_s_figures_under_a_company_outside_the_pool_are_not_read(tmp_path):
    # FirstEnergy's 10-Q of July 2026: the SEC's tables hold none of its figures. Its data file, read under each
    # company that filed it, gives the member its quarter, and the co-filer outside the pool none
    firstenergy = _co_filed(tmp_path, [({1, 2}, 1)] * 4 + [({1, 2}, None)], members={1}, files={1, 2})
    assert firstenergy == {1: ALL_FIVE}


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
    assert clean.names("short_term_investments")[-1] == ("us-gaap:AvailableForSaleSecuritiesCurrent", True)
    assert clean.names("total_assets")[-1] == ("us-gaap:LiabilitiesAndStockholdersEquity", True)
    assert clean.names("shares_basic_average")[-1] == (f"us-gaap:{clean.PER_UNIT['shares_basic_average']}", True)
    # EPS's first stand-in is #179's per unit name, then its other names per unit, then from continuing operations
    assert all(clean.names(c)[2] == (f"us-gaap:{clean.PER_UNIT[c]}", True) for c in clean.CONTINUING)
    assert all(clean.names(c)[-1] == (f"us-gaap:{clean.CONTINUING[c][-1]}", True) for c in clean.CONTINUING)
    assert set(clean.FILLS_BELOW_ZERO) <= set(clean.FILLS_ONLY_NAMES)
    assert all(clean.CONCEPTS[c][0] == "stock" and c in clean.STAND_INS for c in clean.FILLS_ONLY)
    assert all(name in clean.STAND_INS[c] for c, names in clean.FILLS_ONLY_NAMES.items() for name in names)
    assert set(clean.NEAR_FILLS) <= set(clean.STAND_INS)
    assert clean.STAND_IN_TOLERANCE < clean.NEAR_TOLERANCE
    assert all(name in clean.STAND_INS[c] for c, names in clean.SHOWN.items() for name in names)
    assert all(name in clean.STAND_INS[c] for c, names in clean.EVERYWHERE.items() for name in names)
    assert not set(clean.CURRENT_DEBT) & set(clean.NONCURRENT_DEBT)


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
    con.execute("insert into clean.pool (cik, name, type, in_pool) values (1, 'Acme', 'reit', true)")
    clean.build(con)
    assert con.execute("select distinct type from clean.fundamentals").fetchall() == [("reit",)]
    assert con.execute("select count(*) from clean.fundamentals").fetchone() == rows  # one row each, as before


def test_a_company_quarter_and_version_is_one_row(con):
    with pytest.raises(duckdb.ConstraintException):
        con.execute(
            "insert into clean.fundamentals (cik, quarter_end, version) "
            "select cik, quarter_end, version from clean.fundamentals limit 1"
        )


def test_every_number_belongs_to_exactly_one_statement():
    numbers = [n for statement in report.STATEMENTS.values() for n in statement]
    assert sorted(numbers) == sorted([*clean.CONCEPTS, "free_cash_flow"])


def test_the_report_layer_shows_each_quarter_s_newest_version(con):
    report.build(con)
    con.execute("update clean.fundamentals set revenue_real = revenue")
    newest = "select quarter_end, version, revenue_real from report.fundamentals_latest order by 1"
    assert con.execute(newest).fetchall()[:2] == [(date(2024, 3, 31), 1, 100), (date(2024, 6, 30), 2, 105)]
    assert con.execute("select distinct years_ago from report.fundamentals_latest").fetchall() == [(0,)]  # one year


def test_earnings_per_share_never_comes_from_a_longer_period_s_per_share_figure(con):
    # the year's 4.6 less its quarters' is no quarter's figure: with no share counts filed, Q3 and Q4 stay blank
    rows = {q: rest for q, v, *rest in _quarters(con, "fiscal_quarter, eps_basic") if v == 1}
    assert [rows[q] for q in sorted(rows)] == [["Q1", 1.0], ["Q2", 1.1], ["Q3", None], ["Q4", None]]


# Net income to the nine months and the year, so the fourth quarter's is 130
INCOME = [("A3", "2024-01-01", "2024-09-30", 330), ("A4", "2024-01-01", "2024-12-31", 460)]


def _shares(tmp_path, counts, income=INCOME, kind="basic"):
    """Each quarter's newest average share count and EPS, basic or diluted, for a company that files these counts."""
    tag = {
        "basic": "WeightedAverageNumberOfSharesOutstandingBasic",
        "diluted": "WeightedAverageNumberOfDilutedSharesOutstanding",
    }
    facts = _us_gaap(NetIncomeLoss=income)
    facts["facts"]["us-gaap"][tag[kind]] = {"units": {"shares": _entries(counts)}}
    rows = _quarters(_warehouse(tmp_path, facts), f"shares_{kind}_average, eps_{kind}")
    return {q: (count, eps) for q, _, count, eps in rows}  # the last version of each quarter


def test_a_fourth_quarter_s_share_count_is_worked_out_from_its_year_and_its_eps_from_net_income(tmp_path):
    # Apple's annual reports give no quarter to September: the year's count times its 366 days, less each quarter's
    # times its days, over the fourth quarter's 92
    counts = [
        ("A1", "2024-01-01", "2024-03-31", 100),
        ("A2", "2024-04-01", "2024-06-30", 102),
        ("A3", "2024-07-01", "2024-09-30", 104),
        ("A4", "2024-01-01", "2024-12-31", 103),
    ]
    count, eps = _shares(tmp_path, counts)[date(2024, 12, 31)]
    assert count == pytest.approx((103 * 366 - 100 * 91 - 102 * 91 - 104 * 92) / 92)
    assert eps == pytest.approx(130 / count)
    # a quarter with income works out its diluted count and EPS the same way
    (tmp_path / "diluted").mkdir()
    assert _shares(tmp_path / "diluted", counts, kind="diluted")[date(2024, 12, 31)] == pytest.approx((count, eps))


def test_a_quarter_with_a_loss_takes_its_basic_count_as_its_diluted_count(tmp_path):
    # the year counts the options of its quarters with income, so the year less them would give the fourth quarter,
    # a loss of 30, options it never counted: 106 shares. It counts none, so its diluted count is its basic count
    quarters = [
        ("A1", "2024-01-01", "2024-03-31"),
        ("A2", "2024-04-01", "2024-06-30"),
        ("A3", "2024-07-01", "2024-09-30"),
    ]
    year = ("A4", "2024-01-01", "2024-12-31")
    income = [("A3", "2024-01-01", "2024-09-30", 330), (*year, 300)]
    basic = [(*q, 100) for q in quarters] + [(*year, 100)]
    diluted = [(*q, 104) for q in quarters] + [(*year, 104.5)]
    facts = _us_gaap(NetIncomeLoss=income)
    counts = {
        "WeightedAverageNumberOfSharesOutstandingBasic": basic,
        "WeightedAverageNumberOfDilutedSharesOutstanding": diluted,
    }
    for tag, rows in counts.items():
        facts["facts"]["us-gaap"][tag] = {"units": {"shares": _entries(rows)}}
    con = _warehouse(tmp_path, facts)
    columns = "shares_basic_average, shares_diluted_average, eps_basic, eps_diluted"
    fourth = [rest for q, _, *rest in _quarters(con, columns) if q == date(2024, 12, 31)][-1]
    assert fourth == pytest.approx([100, 100, -0.3, -0.3])


def test_only_share_counts_are_read_over_more_than_one_quarter(tmp_path):
    # no quarter is worked out from a longer period's EPS, so it stays unread, as before
    year, gaap = ("A4", "2024-01-01", "2024-12-31"), {}
    for tag in ("WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfDilutedSharesOutstanding"):
        gaap[tag] = {"units": {"shares": _entries([("A1", "2024-01-01", "2024-03-31", 100), (*year, 103)])}}
    for tag in ("EarningsPerShareBasic", "EarningsPerShareDiluted"):
        gaap[tag] = {"units": {"USD/shares": _entries([(*year, 4.5)])}}
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": gaap}})
    longer = con.execute(
        "select distinct concept from clean.reported where kind = 'average' and nq > 1 order by 1"
    ).fetchall()
    assert longer == [("shares_basic_average",), ("shares_diluted_average",)]


def test_a_quarter_given_only_in_its_year_so_far_takes_its_count_from_it(tmp_path):
    counts = [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-01-01", "2024-06-30", 101)]
    assert _shares(tmp_path, counts)[date(2024, 6, 30)][0] == pytest.approx((101 * 182 - 100 * 91) / 91)


def test_a_worked_out_share_count_stays_blank_after_a_split_or_with_a_quarter_missing(tmp_path):
    # a 4 for 1 split in the fourth quarter: the year on the new basis, its quarters on the old
    split = [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 100),
             ("A3", "2024-07-01", "2024-09-30", 100), ("A4", "2024-01-01", "2024-12-31", 400)]  # fmt: skip
    assert _shares(tmp_path, split)[date(2024, 12, 31)] == (None, None)
    missing = [r for r in split if r[0] != "A2"][:2] + [("A4", "2024-01-01", "2024-12-31", 100)]  # no second quarter
    (tmp_path / "missing").mkdir()
    assert _shares(tmp_path / "missing", missing)[date(2024, 12, 31)] == (None, None)


def _q4_counts(tmp_path, monkeypatch, counts, later_filings=(), outstanding=()):
    """Q4 2024's versions of the average share counts and EPS, as (basic, diluted, basic EPS, diluted EPS, the day it
    went public), for a company that files these counts under both names, with these filings added."""
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + list(later_filings))
    facts = _us_gaap(NetIncomeLoss=INCOME)
    for tag in ("WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfDilutedSharesOutstanding"):
        facts["facts"]["us-gaap"][tag] = {"units": {"shares": _entries(counts)}}
    if outstanding:
        facts["facts"]["us-gaap"]["CommonStockSharesOutstanding"] = {"units": {"shares": _entries(outstanding)}}
    columns = "shares_basic_average, shares_diluted_average, eps_basic, eps_diluted, strftime(public_at, '%Y-%m-%d')"
    return [tuple(rest) for q, _, *rest in _quarters(_warehouse(tmp_path, facts), columns) if q == date(2024, 12, 31)]


def test_a_basic_count_its_own_year_never_gives_is_read_from_the_first_later_year_s_reports(tmp_path, monkeypatch):
    # listed after its third quarter: its own reports give the year, next year's Q3 report its nine months. The fourth
    # quarter's basic count is worked out once that report is out. Its EPS and diluted count are not: they matched the
    # company's own too rarely worked out so
    later = [("E1", "10-Q", "2025-09-30", "2025-11-01T20:00:00.000Z", "Q3")]
    counts = [("A4", "2024-01-01", "2024-12-31", 103), ("E1", "2024-01-01", "2024-09-30", 102)]
    versions = _q4_counts(tmp_path, monkeypatch, counts, later)
    assert versions[0] == (None, None, None, None, "2025-02-15")  # the year alone: as main read it
    assert versions[-1] == pytest.approx(((103 * 366 - 102 * 274) / 92, None, None, None, "2025-11-01"))
    # its own year's reports come first: the nine months they gave stands beside a later year's other figure
    (tmp_path / "own").mkdir()
    own = [("A3", "2024-01-01", "2024-09-30", 101), *counts]
    worked = (103 * 366 - 101 * 274) / 92
    assert _q4_counts(tmp_path / "own", monkeypatch, own, later)[-1] == pytest.approx(
        (worked, worked, 130 / worked, 130 / worked, "2025-02-15")
    )


def test_a_basic_count_s_months_before_may_start_a_few_days_off_its_year_s_start(tmp_path, monkeypatch):
    # the nine months filed from 30 December, the year from 1 January: they count as from the year's start. Its EPS
    # and diluted count are not worked out
    counts = [("A3", "2023-12-30", "2024-09-30", 101), ("A4", "2024-01-01", "2024-12-31", 103)]
    worked = (103 * 366 - 101 * 274) / 92
    assert _q4_counts(tmp_path, monkeypatch, counts)[-1] == pytest.approx((worked, None, None, None, "2025-02-15"))
    # further off is another period
    (tmp_path / "far").mkdir()
    far = [("A3", "2023-12-20", "2024-09-30", 101), counts[1]]
    assert _q4_counts(tmp_path / "far", monkeypatch, far)[-1][:4] == (None, None, None, None)


def test_a_basic_count_with_many_new_shares_is_kept_between_the_shares_outstanding_at_both_ends(tmp_path, monkeypatch):
    # the nine months' count 100, the year's 120: the fourth quarter's, 180, is over AVERAGE_STEP from 100. The shares
    # outstanding went from 110 to 200 in the quarter, so it stands. Its EPS and diluted count are not worked out
    counts = [("A3", "2024-01-01", "2024-09-30", 100), ("A4", "2024-01-01", "2024-12-31", 120)]
    worked = (120 * 366 - 100 * 274) / 92
    outstanding = [("A3", None, "2024-09-30", 110), ("A4", None, "2024-12-31", 200)]
    versions = _q4_counts(tmp_path, monkeypatch, counts, outstanding=outstanding)
    assert versions[-1] == pytest.approx((worked, None, None, None, "2025-02-15"))
    # not between them, it stays blank
    (tmp_path / "outside").mkdir()
    outside = [outstanding[0], ("A4", None, "2024-12-31", 150)]
    assert _q4_counts(tmp_path / "outside", monkeypatch, counts, outstanding=outside)[-1][:4] == (None,) * 4


def test_gross_profit_is_worked_out_when_the_filing_leaves_it_out(con):
    assert _quarters(con, "gross_profit")[0] == (date(2024, 3, 31), 1, 40)


# PepsiCo's year: three 12 week quarters and a fourth of 16. Its nine months, 36 weeks, is 23 days short of three
# quarters of 91 days
WEEKS = [
    ("W1", "10-Q", "2024-03-23", "2024-04-20T20:00:00.000Z", "Q1"),
    ("W2", "10-Q", "2024-06-15", "2024-07-13T20:00:00.000Z", "Q2"),
    ("W3", "10-Q", "2024-09-07", "2024-10-05T20:00:00.000Z", "Q3"),
    ("W4", "10-K", "2024-12-28", "2025-02-15T20:00:00.000Z", "FY"),
]


def test_a_year_of_12_week_quarters_and_one_of_16_gets_its_fourth_quarter_and_third_quarter_cash_flow(
    tmp_path, monkeypatch
):
    monkeypatch.setitem(globals(), "FILINGS", WEEKS)
    start = "2023-12-31"
    revenue = [
        ("W1", start, "2024-03-23", 100),
        ("W2", "2024-03-24", "2024-06-15", 110),
        ("W2", start, "2024-06-15", 210),
        ("W3", "2024-06-16", "2024-09-07", 120),
        ("W3", start, "2024-09-07", 330),  # 36 weeks
        ("W4", start, "2024-12-28", 490),
    ]
    cash_flow = [
        ("W1", start, "2024-03-23", 10),
        ("W2", start, "2024-06-15", 25),
        ("W3", start, "2024-09-07", 45),
        ("W4", start, "2024-12-28", 80),
    ]
    con = _warehouse(tmp_path, _us_gaap(Revenues=revenue, NetCashProvidedByUsedInOperatingActivities=cash_flow))
    assert _quarters(con, "revenue, operating_cash_flow") == [
        (date(2024, 3, 23), 1, 100, 10),
        (date(2024, 6, 15), 1, 110, 15),
        (date(2024, 9, 7), 1, 120, 20),  # the nine months minus the half year
        (date(2024, 12, 28), 1, 160, 35),  # the year minus the nine months: the 16 week quarter
    ]


def _share_count_row(tmp_path, monkeypatch, indexed, figures_end, elsewhere=()):
    """The quarter end of the row that holds Q3's report's cover page share count, when the SEC's index dates that
    report at indexed and its balance sheet and quarter's revenue end on figures_end. elsewhere: more revenue rows."""
    filings = [(accn, form, indexed if accn == "A3" else day, at, fp) for accn, form, day, at, fp in FILINGS]
    monkeypatch.setitem(globals(), "FILINGS", filings)
    end = date.fromisoformat(figures_end)
    start = date(end.year, end.month - 2, 1).isoformat()
    facts = _us_gaap(
        Revenues=[row for row in REVENUE if row[0] != "A3"] + [("A3", start, figures_end, 120), *elsewhere],
        Assets=[("A3", None, figures_end, 1100)],
    )
    facts["facts"]["dei"] = {
        "EntityCommonStockSharesOutstanding": {"units": {"shares": _entries([("A3", None, "2024-10-25", 48)])}}
    }
    con = _warehouse(tmp_path, facts)
    return sorted({q for q, _, shares in _quarters(con, "shares") if shares == 48})


def test_a_report_the_index_misdates_takes_the_day_its_own_figures_end(tmp_path, monkeypatch):
    # Kadant's third quarter report of 2011 is indexed 2011-10-26, the day it was signed. Its figures end 2011-10-01
    assert _share_count_row(tmp_path, monkeypatch, "2024-10-26", "2024-09-30") == [date(2024, 9, 30)]


def test_a_report_keeps_its_index_date_when_its_figures_end_on_another_report_s_day(tmp_path, monkeypatch):
    # a few third quarter reports carry only the second quarter's figures, under that quarter's dates
    assert _share_count_row(tmp_path, monkeypatch, "2024-09-30", "2024-06-30") == [date(2024, 9, 30)]


def test_a_report_keeps_its_index_date_when_its_figures_end_over_a_quarter_back(tmp_path, monkeypatch):
    # Taylor Devices' report for its quarter to 2012-02-29 gives only figures dated 2011-05-31
    assert _share_count_row(tmp_path, monkeypatch, "2024-09-30", "2023-12-31") == [date(2024, 9, 30)]


def test_a_report_keeps_its_index_date_when_the_company_s_other_figures_end_that_day(tmp_path, monkeypatch):
    # Tallgrass's report for its first quarter of 2013 gives figures to its listing day, 2013-05-17, while its other
    # reports give the quarter to 2013-03-31 its index names
    elsewhere = [("A4", "2024-07-01", "2024-09-30", 120)]
    assert _share_count_row(tmp_path, monkeypatch, "2024-09-30", "2024-10-15", elsewhere) == [date(2024, 9, 30)]


INVESTING = "NetCashProvidedByUsedInInvestingActivities"
FINANCING = "NetCashProvidedByUsedInFinancingActivities"
CHANGE = (
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect"
)
YEAR_2024 = ("2024-01-01", "2024-12-31")
# The three years before: each a first quarter, a half year, nine months and a year, like 2024's
EARLIER = [
    (f"{letter}{n}", form, f"{year}-{end}", f"{year + (n == 4)}-{public}T20:00:00.000Z", fp)
    for letter, year in (("D", 2021), ("E", 2022), ("F", 2023))
    for n, (form, end, public, fp) in enumerate(
        [("10-Q", "03-31", "05-01", "Q1"), ("10-Q", "06-30", "08-01", "Q2"), ("10-Q", "09-30", "11-01", "Q3"),
         ("10-K", "12-31", "02-15", "FY")], start=1)
]  # fmt: skip


def _cash_flow(tmp_path, monkeypatch, later, number="NetCashProvidedByUsedInOperatingActivities", rows=CASH_FLOW,
               earlier=False, assets=ASSETS, pages=None, **lines):  # fmt: skip
    """The warehouse, and each quarter's versions of the number as (value, the day it went public), when 2024's
    reports give these rows and the reports of 2025 (NEXT_YEAR) give these later ones. earlier: the three years before
    are filed too. lines: other lines of the cash flow statement, by their SEC names. pages: the page each report
    prints. These figures are two digits long, so a page's line is found here by a number that short."""
    if pages:
        monkeypatch.setattr("engine.pages.DIGITS", 1)
    monkeypatch.setitem(globals(), "FILINGS", (EARLIER if earlier else []) + FILINGS + NEXT_YEAR)
    con = _warehouse(tmp_path, _us_gaap(**{number: rows + later}, Assets=assets, **lines), pages)
    versions = {}
    column = {"NetIncomeLoss": "net_income", "Revenues": "revenue"}.get(number, "operating_cash_flow")
    for q, _, value, day in _quarters(con, f"{column}, strftime(public_at, '%Y-%m-%d')"):
        versions.setdefault(q, []).append((value, day))
    return con, versions


def _bad(con):
    return con.execute("select kind, fix, accn, val, against from clean.bad_figures order by all").fetchall()


def _adds_up(accn, period, operating, investing=-30, financing=-20):
    """The other lines of a report's cash flow statement for a period, adding up with this cash from operations."""
    return {
        INVESTING: [(accn, *period, investing)],
        FINANCING: [(accn, *period, financing)],
        CHANGE: [(accn, *period, operating + investing + financing)],
    }


def test_a_sign_its_own_report_shows_turned_is_turned_back(tmp_path, monkeypatch):
    # PVH's report for the nine months to October 2021 gave its cash from operations as -583.2 million. Its investing,
    # financing and change in cash add up only with 583.2 million
    rows = [row for row in CASH_FLOW if row[0] != "A3"] + [("A3", "2024-01-01", "2024-09-30", -45)]
    lines = _adds_up("A3", ("2024-01-01", "2024-09-30"), 45)
    con, cash = _cash_flow(tmp_path, monkeypatch, [], rows=rows, **lines)
    assert cash[date(2024, 9, 30)] == [(20, "2024-11-01")]  # the nine months turned back, less the half year
    assert cash[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong sign", "turned back", "A3", -45, 45)]


def test_a_figure_filed_again_with_its_sign_turned_by_its_own_report_is_turned_back(tmp_path, monkeypatch):
    # Edgewell's annual report for 2025 gave its cash from operations for 2023 as -216.1 million, after 216.1 million.
    # The 2025 report's own lines for 2023 add up only with 216.1 million
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G4", *YEAR_2024, -70)], **_adds_up("G4", YEAR_2024, 70))
    assert cash[date(2024, 12, 31)] == [(25, "2025-02-15")]  # the year as first filed, minus its nine months
    assert _bad(con) == [("wrong sign", "turned back", "G4", -70, 70)]


def test_a_figure_filed_again_with_its_sign_turned_is_left_out_when_the_first_report_bears_it_out(
    tmp_path, monkeypatch
):
    # Spirit AeroSystems' annual report for 2022 gave its cash from operations as -394.6 million, and its own lines
    # add up to that. A quarterly report of 2024 gave the year as 394.6 million, with no lines to test it by
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], **_adds_up("A4", YEAR_2024, 70))
    assert cash[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong sign", "left out", "G3", -70, 70)]


def test_a_later_copy_its_own_report_bears_out_is_the_correction(tmp_path, monkeypatch):
    # Heidrick & Struggles' report for the first quarter of 2020 gave its cash from operations as 165.6 million. The
    # next year's report gave -165.6 million, which its own lines add up to
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G4", *YEAR_2024, -70)], **_adds_up("G4", YEAR_2024, -70))
    assert cash[date(2024, 12, 31)] == [(25, "2025-02-15"), (-115, "2026-02-15")]  # used as filed, then corrected
    assert _bad(con) == []


def test_a_figure_filed_again_with_its_sign_turned_that_no_report_settles_is_emptied(tmp_path, monkeypatch):
    # Cinemark's report for the third quarter of 2023 gave its net income for the nine months as -206.2 million. The
    # next year's report gave 206.2 million. Net income has no lines that show its sign, so it cannot be known
    con, income = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], "NetIncomeLoss")
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15"), (None, "2025-11-01")]  # and so its fourth quarter
    assert income[date(2024, 9, 30)] == [(20, "2024-11-01")]  # the quarters before it stand
    assert _bad(con) == [("wrong sign", "emptied", "G3", -70, 70)]


def _printed(label, figure):
    """A report page that prints one line of its statement."""
    return f"<table><tr><td>{label}</td><td>$</td><td>{figure}</td></tr></table>"


def test_a_net_income_figure_its_printed_page_shows_turned_is_turned_back(tmp_path, monkeypatch):
    # Bionano Genomics' annual report for 2018 tagged its first quarter's net income as 3,847,362 above zero and
    # printed it under "Net Loss". Here a quarterly report of 2025 gives 2024 as -70 and prints a profit of 70
    pages = {"G3": _printed("Net income (loss)", "70")}
    con, income = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], "NetIncomeLoss", pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]  # the year stands, and so its fourth quarter
    assert _bad(con) == [("wrong sign", "turned back", "G3", -70, 70)]


def test_a_net_income_figure_no_report_turned_is_not_read_from_its_page(tmp_path, monkeypatch):
    # Avaya's annual report for 2020 prints 2,977 under "Net loss" for a period that earned it. No other report gave
    # that figure with the other sign, so the page alone turns nothing
    pages = {"A4": _printed("Net loss", "70")}
    con, income = _cash_flow(tmp_path, monkeypatch, [], "NetIncomeLoss", pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == []


def test_a_later_net_income_figure_its_printed_page_bears_out_is_the_correction(tmp_path, monkeypatch):
    # DocGo's report of 2022 gave its first quarter of 2021 as a loss of 2.0 million, after the profit of 2.0 million
    # its shell company had filed: each page printed its own, so the later one is the company's history now
    pages = {"G3": _printed("Net loss", "(70)")}
    con, income = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], "NetIncomeLoss", pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15"), (-115, "2025-11-01")]
    assert _bad(con) == []


def test_two_pages_that_print_net_income_at_one_size_each_with_its_own_sign_settle_nothing(tmp_path, monkeypatch):
    # one company's report printed a quarter's 28,313 as a profit, and its next year's report printed (28,313)
    pages = {"A4": _printed("Net income", "70"), "G3": _printed("Net loss", "(70)")}
    con, income = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], "NetIncomeLoss", pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15"), (None, "2025-11-01")]
    assert _bad(con) == [("wrong sign", "emptied", "G3", -70, 70)]


def test_a_net_income_figure_filed_again_turned_is_left_out_when_the_first_page_bears_it_out(tmp_path, monkeypatch):
    # Crumbs Bake Shop's annual report printed its 2012 loss as (7,695,067). A quarterly report of 2014 tagged the year
    # as 7.7 million above zero, from a sentence its page gives no figure for
    pages = {"A4": _printed("Net income", "70"), "G3": "<p>Revenue grew.</p>"}
    con, income = _cash_flow(tmp_path, monkeypatch, [("G3", *YEAR_2024, -70)], "NetIncomeLoss", pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong sign", "left out", "G3", -70, 70)]


def test_an_emptied_half_year_empties_the_two_quarters_worked_out_from_it(tmp_path, monkeypatch):
    # the second quarter is the half year less the first quarter, and the third is the nine months less the half year
    con, income = _cash_flow(tmp_path, monkeypatch, [("G2", "2024-01-01", "2024-06-30", -25)], "NetIncomeLoss")
    assert income[date(2024, 3, 31)] == [(10, "2024-05-01")]
    assert income[date(2024, 6, 30)] == [(15, "2024-08-01"), (None, "2025-08-01")]
    assert income[date(2024, 9, 30)] == [(20, "2024-11-01"), (None, "2025-08-01")]
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]  # the year less the nine months: neither is in doubt
    assert _bad(con) == [("wrong sign", "emptied", "G2", -25, 25)]


def test_a_quarter_filed_again_with_its_sign_turned_is_worked_out_from_the_year_so_far(tmp_path, monkeypatch):
    # Interpublic's report for 2016 gave its fourth quarter's net income as -336.9 million, the next year's as
    # 336.9 million. The year less nine months says which: 317.6 million
    income = CASH_FLOW + [("A4", "2024-10-01", "2024-12-31", -30)]
    con, q4 = _cash_flow(tmp_path, monkeypatch, [("G4", "2024-10-01", "2024-12-31", 30)], "NetIncomeLoss", income)
    assert q4[date(2024, 12, 31)] == [(-30, "2025-02-15"), (25, "2026-02-15")]  # as filed, then from the year
    assert _bad(con) == [("wrong sign", "emptied", "G4", 30, -30)]


def test_a_figure_filed_again_as_it_was_first_filed_is_never_bad(tmp_path, monkeypatch):
    # Edgewell's report for 2026 turned 2024's cash from operations back to the figure it first filed
    year = [("G3", *YEAR_2024, -70), ("G4", *YEAR_2024, 70)]
    con, cash = _cash_flow(tmp_path, monkeypatch, year)
    assert cash[date(2024, 12, 31)] == [(25, "2025-02-15"), (None, "2025-11-01"), (25, "2026-02-15")]
    assert _bad(con) == [("wrong sign", "emptied", "G3", -70, 70)]


FIRST_QUARTER = ("2024-01-01", "2024-03-31")
EXACT = [row for row in CASH_FLOW if row[0] != "A1"] + [("A1", *FIRST_QUARTER, 10.25)]


def test_a_copy_that_rounds_a_figure_with_its_sign_turned_is_left_out(tmp_path, monkeypatch):
    # Energy Focus's annual report gave a loss of 1,027,000 dollars for 2025. Its next quarterly report gave that
    # year as 1,000,000 above zero: a figure from the notes, where a loss is written as a number
    con, income = _cash_flow(tmp_path, monkeypatch, [("G1", *FIRST_QUARTER, -10)], "NetIncomeLoss", EXACT)
    assert income[date(2024, 3, 31)] == [(10.25, "2024-05-01")]  # the exact figure stands
    assert income[date(2024, 6, 30)] == [(14.75, "2024-08-01")]
    assert _bad(con) == [("wrong sign", "left out", "G1", -10, 10.25)]


def test_a_later_copy_is_not_held_against_one_that_only_rounds_a_figure(tmp_path, monkeypatch):
    # Energy Focus's report after that gave the year as -1,000,000: rounded still, with the sign of the exact figure
    later = [("G1", *FIRST_QUARTER, -10), ("G2", *FIRST_QUARTER, 10)]
    con, income = _cash_flow(tmp_path, monkeypatch, later, "NetIncomeLoss", EXACT)
    assert income[date(2024, 3, 31)] == [(10.25, "2024-05-01"), (10, "2025-08-01")]
    assert _bad(con) == [("wrong sign", "left out", "G1", -10, 10.25)]


def test_a_figure_filed_again_a_thousand_times_smaller_is_left_out(tmp_path, monkeypatch):
    # Magnachip's reports for 2026 gave its cash from operations for the first quarter of 2025 as a thousandth
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G1", "2024-01-01", "2024-03-31", 0.01)])
    assert cash[date(2024, 3, 31)] == [(10, "2024-05-01")]
    assert cash[date(2024, 6, 30)] == [(15, "2024-08-01")]  # the half year still less the first quarter as filed
    assert _bad(con) == [("wrong scale", "left out", "G1", 0.01, 10)]


def test_a_figure_filed_again_a_thousand_times_larger_is_the_correction(tmp_path, monkeypatch):
    # Harley-Davidson's annual report for 2013 gave its fourth quarter of 2012's net income as 70.6 million,
    # a thousand times the figure filed the year before
    first = [("A4", "2024-10-01", "2024-12-31", 0.07)]
    con, income = _cash_flow(tmp_path, monkeypatch, [("G4", "2024-10-01", "2024-12-31", 70)], "NetIncomeLoss", first)
    assert income[date(2024, 12, 31)] == [(0.07, "2025-02-15"), (70, "2026-02-15")]  # used as filed, then corrected
    assert _bad(con) == []


def test_a_figure_far_above_the_company_s_assets_is_left_out(tmp_path, monkeypatch):
    # L & L Energy's amended annual report gave its cash from operations as 30 trillion dollars
    year = [row for row in CASH_FLOW if row[0] != "A4"] + [("A4", *YEAR_2024, 30e12)]
    con, cash = _cash_flow(tmp_path, monkeypatch, [], rows=year)
    assert cash[date(2024, 12, 31)] == [(None, "2025-02-15")]  # the quarter stays empty
    assert _bad(con) == [("wrong scale", "left out", "A4", 30e12, 1200)]


def test_a_figure_from_a_report_a_thousand_times_too_big_is_held_against_the_report_before(tmp_path, monkeypatch):
    # Dyadic's report for the first quarter of 2022 gave total assets of 18.5 billion dollars, after 21 million the
    # quarter before, and cash from operations of -2,850 million: far above the assets of the report before.
    # The next year's report gave -2.85 million, which stands: a figure found too big is no yardstick for it
    assets = [("F4", None, "2023-12-31", 21e6), ("A1", None, "2024-03-31", 18.5e9), ("G1", None, "2025-03-31", 17e6)]
    rows = [("A1", "2024-01-01", "2024-03-31", -2.85e9)]
    later = [("G1", "2024-01-01", "2024-03-31", -2.85e6)]
    con, cash = _cash_flow(tmp_path, monkeypatch, later, rows=rows, earlier=True, assets=assets)
    assert cash[date(2024, 3, 31)] == [(None, "2024-05-01"), (-2.85e6, "2025-05-01")]  # empty, then the right figure
    assert _bad(con) == [("wrong scale", "left out", "A1", -2.85e9, 21e6)]  # against the assets of the report before


def test_a_company_that_grew_a_hundredfold_is_not_a_report_a_thousand_times_too_big(tmp_path, monkeypatch):
    # a shell that merges with a large business loses billions against assets far above its report before
    assets = [("A1", None, "2024-03-31", 20e6), ("A4", None, "2024-12-31", 21e6), ("G1", None, "2025-03-31", 2.1e9)]
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G1", *Q1_2025, -2.85e9)], assets=assets)
    assert cash[date(2025, 3, 31)] == [(-2.85e9, "2025-05-01")]
    assert _bad(con) == []


def test_a_small_company_s_loss_above_its_assets_is_not_bad(tmp_path, monkeypatch):
    # many small companies lose more in a year than they own: only a figure above a billion dollars is checked
    year = [row for row in CASH_FLOW if row[0] != "A4"] + [("A4", *YEAR_2024, -5e6)]
    con, cash = _cash_flow(tmp_path, monkeypatch, [], rows=year)
    assert cash[date(2024, 12, 31)] == [(-5e6 - 45, "2025-02-15")]
    assert _bad(con) == []


def test_a_quarter_filed_as_the_year_so_far_is_worked_out_from_the_year_so_far(tmp_path, monkeypatch):
    # Spirit AeroSystems filed its second and third quarters of 2016 as the six and nine months
    quarters = [("A2", "2024-04-01", "2024-06-30", 25), ("A3", "2024-07-01", "2024-09-30", 45)]
    con, cash = _cash_flow(tmp_path, monkeypatch, [], rows=CASH_FLOW + quarters)
    assert {q: versions for q, versions in cash.items()} == {
        date(2024, 3, 31): [(10, "2024-05-01")],
        date(2024, 6, 30): [(15, "2024-08-01")],
        date(2024, 9, 30): [(20, "2024-11-01")],
        date(2024, 12, 31): [(25, "2025-02-15")],
    }
    assert _bad(con) == [("wrong dates", "left out", "A2", 25, 25), ("wrong dates", "left out", "A3", 45, 45)]


def test_a_quarter_that_is_the_year_so_far_after_months_of_zero_is_not_bad(tmp_path, monkeypatch):
    # a company with no cash moving in its first quarter has a second quarter equal to its half year
    rows = [("A1", "2024-01-01", "2024-03-31", 0), ("A2", "2024-01-01", "2024-06-30", 25)]
    con, cash = _cash_flow(tmp_path, monkeypatch, [], rows=rows + [("A2", "2024-04-01", "2024-06-30", 25)])
    assert cash[date(2024, 6, 30)] == [(25, "2024-08-01")]
    assert _bad(con) == []


def test_a_zero_filed_over_a_figure_is_left_out(tmp_path, monkeypatch):
    # Dentsply Sirona's amended annual report for 2021 gave its first quarter's cash from operations as zero,
    # after 49 million
    con, cash = _cash_flow(tmp_path, monkeypatch, [("G1", "2024-01-01", "2024-03-31", 0)])
    assert cash[date(2024, 3, 31)] == [(10, "2024-05-01")]
    assert _bad(con) == [("zero over a figure", "left out", "G1", 0, 10)]


def test_revenue_s_sign_is_left_to_the_clean_layer(tmp_path, monkeypatch):
    # revenue filed again with its sign turned is settled against the report's costs in the clean layer, not here
    con, revenue = _cash_flow(tmp_path, monkeypatch, [("G4", *YEAR_2024, -460)], "Revenues", REVENUE)
    assert _bad(con) == []


def test_revenue_filed_again_a_thousand_times_smaller_is_left_out(tmp_path, monkeypatch):
    # Plexus's reports for 2025 gave its quarters of 2024 as about a thousandth of the 1 billion each first filed
    con, revenue = _cash_flow(tmp_path, monkeypatch, [("G1", "2024-01-01", "2024-03-31", 0.1)], "Revenues", REVENUE)
    assert revenue[date(2024, 3, 31)] == [(100, "2024-05-01")]
    assert _bad(con) == [("wrong scale", "left out", "G1", 0.1, 100)]


# A seller with revenue of about 2 billion a quarter and assets of 100 million, as fuel, grocery and gold sellers have
THIN_MARGINS = [
    ("A1", "2024-01-01", "2024-03-31", 2.0e9),
    ("A2", "2024-04-01", "2024-06-30", 2.1e9),
    ("A3", "2024-07-01", "2024-09-30", 2.2e9),
    ("A4", *YEAR_2024, 8.6e9),
]
THIN_ASSETS = [("A1", None, "2024-03-31", 1e8), ("A2", None, "2024-06-30", 1e8), ("A3", None, "2024-09-30", 1e8),
               ("A4", None, "2024-12-31", 1e8)]  # fmt: skip


def test_revenue_far_above_assets_stands_when_the_company_s_own_revenue_was_as_large(tmp_path, monkeypatch):
    # Murphy USA sells about ten times its assets a year, A-Mark about twenty-five times
    con, revenue = _cash_flow(tmp_path, monkeypatch, [], "Revenues", THIN_MARGINS, assets=THIN_ASSETS)
    assert revenue[date(2024, 6, 30)] == [(2.1e9, "2024-08-01")]
    assert _bad(con) == []


def test_revenue_far_above_assets_and_its_own_year_before_is_left_out(tmp_path, monkeypatch):
    # MKS's report for the first quarter of 2018 gave its revenue as 554 billion dollars, after about 500 million a
    # quarter. The quarter is worked out from the half year instead
    rows = [("A1", "2024-01-01", "2024-03-31", 500e6), ("A2", "2024-04-01", "2024-06-30", 554e9),
            ("A2", "2024-01-01", "2024-06-30", 1.054e9)]  # fmt: skip
    assets = [("A1", None, "2024-03-31", 2.5e9), ("A2", None, "2024-06-30", 2.5e9)]
    con, revenue = _cash_flow(tmp_path, monkeypatch, [], "Revenues", rows, assets=assets)
    assert revenue[date(2024, 6, 30)] == [(554e6, "2024-08-01")]
    assert _bad(con) == [("wrong scale", "left out", "A2", 554e9, 2.5e9)]


# Prices at 100 in the first quarter of 2024, 105 in April, none published for May, 120 in June, 120 in the third
# quarter, 125 in the fourth, 140 in January and February 2025, and 150 in March 2025: the twins' month in these tests
PRICES = {
    **{f"2024-{m:02d}-01": 100.0 for m in (1, 2, 3)},
    "2024-04-01": 105.0,
    "2024-06-01": 120.0,
    **{f"2024-{m:02d}-01": 120.0 for m in (7, 8, 9)},
    **{f"2024-{m:02d}-01": 125.0 for m in (10, 11, 12)},
    "2025-01-01": 140.0,
    "2025-02-01": 140.0,
    "2025-03-01": 150.0,
}


def _priced(con, monkeypatch, prices=PRICES, base="2025-03-01"):
    """Rebuild the clean layer with this price index, every twin at the prices of the month base."""
    monkeypatch.setattr(price_index, "BASE_OF", base)
    con.execute(f"create table raw.price_index ({price_index.TABLE})")
    con.executemany("insert into raw.price_index values (?, ?, '2026-11-30')", list(prices.items()))
    clean.build(con)


def test_each_figure_in_dollars_has_a_twin_at_one_month_s_prices(con, monkeypatch):
    _priced(con, monkeypatch)
    twins = "round(revenue_real, 6), round(operating_cash_flow_real, 6), round(total_assets_real, 6)"
    rows = {(q, v): rest for q, v, *rest in _quarters(con, twins)}
    assert rows[(date(2024, 3, 31), 1)] == [150, 15, 1500]  # 150 over the quarter's 100; the balance at March's 100
    # April 105, May never published so April's again, June 120: 110 on average
    assert rows[(date(2024, 6, 30), 1)][0] == 150
    assert round(rows[(date(2024, 6, 30), 2)][0], 6) == round(105 * 150 / 110, 6)  # the corrected version too
    assert rows[(date(2024, 12, 31), 1)][0] == 156 and rows[(date(2024, 12, 31), 1)][2] == 1440  # at 125
    columns = {c for (c,) in con.execute("select column_name from information_schema.columns").fetchall()}
    assert "shares_real" not in columns and "eps_basic_real" not in columns  # shares and per share stay as they are


def test_a_quarter_whose_prices_are_not_out_yet_has_no_twin(con, monkeypatch):
    _priced(con, monkeypatch, {m: v for m, v in PRICES.items() if m <= "2024-11-01"}, base="2024-11-01")
    rows = {q: twin for q, v, twin in _quarters(con, "round(revenue_real, 6)") if v == 1}
    assert rows[date(2024, 9, 30)] == 125  # its prices are out: 120 at 125 over 120
    assert rows[date(2024, 12, 31)] is None  # December's are not


def test_without_the_price_index_every_twin_is_empty(con):
    assert con.execute("select count(revenue_real), count(revenue) from clean.fundamentals").fetchone() == (0, 5)


def test_a_report_out_before_its_quarter_s_last_month_ended_has_no_twin(tmp_path, monkeypatch):
    # the first quarter's report went public on the quarter's last day, before March's prices could come out
    monkeypatch.setattr(
        sys.modules[__name__], "FILINGS", [("A1", "10-Q", "2024-03-31", "2024-03-31T21:00:00.000Z", "Q1"), *FILINGS[1:]]
    )
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": {"USD": _entries(REVENUE)}}}}})
    _priced(con, monkeypatch)
    rows = {q: twin for q, v, twin in _quarters(con, "round(revenue_real, 6)") if v == 1}
    assert rows[date(2024, 3, 31)] is None
    assert rows[date(2024, 6, 30)] == 150  # out in August, after June's prices


def test_a_zero_filed_over_revenue_stands(tmp_path, monkeypatch):
    # bluebird bio's revenue for 2020, 250.7 million, became zero when its oncology business left in 2021
    con, revenue = _cash_flow(tmp_path, monkeypatch, [("G1", "2024-01-01", "2024-03-31", 0)], "Revenues", REVENUE)
    assert revenue[date(2024, 3, 31)] == [(100, "2024-05-01"), (0, "2025-05-01")]
    assert _bad(con) == []


def test_revenue_filed_again_smaller_stands_when_its_report_shows_a_business_sold(tmp_path, monkeypatch):
    # RiskOn's revenue for the nine months of 2021 fell from 19.1 million to 17 thousand when its businesses went to
    # discontinued operations
    sold = {"IncomeLossFromDiscontinuedOperationsNetOfTax": [("G1", "2024-01-01", "2024-03-31", 5)]}
    later = [("G1", "2024-01-01", "2024-03-31", 0.1)]
    con, revenue = _cash_flow(tmp_path, monkeypatch, later, "Revenues", REVENUE, **sold)
    assert revenue[date(2024, 3, 31)] == [(100, "2024-05-01"), (0.1, "2025-05-01")]
    assert _bad(con) == []


def test_revenue_filed_again_smaller_after_a_report_a_thousand_times_too_big_stands(tmp_path, monkeypatch):
    # Dyadic's report for the first quarter of 2022 gave its revenue as 648 million, beside assets of 18.5 billion after
    # 21 million the quarter before. The next year's report gave the true 0.65 million
    assets = [("F4", None, "2023-12-31", 21e6), ("A1", None, "2024-03-31", 18.5e9), ("G1", None, "2025-03-31", 17e6)]
    rows, later = [("A1", "2024-01-01", "2024-03-31", 648e6)], [("G1", "2024-01-01", "2024-03-31", 648e3)]
    con, revenue = _cash_flow(tmp_path, monkeypatch, later, "Revenues", rows, earlier=True, assets=assets)
    assert revenue[date(2024, 3, 31)] == [(648e6, "2024-05-01"), (648e3, "2025-05-01")]
    assert _bad(con) == []


Q4_2024 = ("2024-10-01", "2024-12-31")


def test_a_quarter_no_report_turned_is_turned_back_when_its_page_and_the_year_so_far_agree(tmp_path, monkeypatch):
    # Eco-Stim's fourth quarters: a loss filed as a profit that no report ever turned. Here the annual report gives
    # its fourth quarter as -25 and prints a profit of 25, and the year less the nine months is 25
    pages = {"A4": _printed("Net income", "25")}
    rows = CASH_FLOW + [("A4", *Q4_2024, -25)]
    con, income = _cash_flow(tmp_path, monkeypatch, [], "NetIncomeLoss", rows=rows, pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong sign", "turned back", "A4", -25, 25)]


def test_a_year_no_report_turned_is_turned_back_when_its_page_and_its_quarters_agree(tmp_path, monkeypatch):
    # here the annual report gives the year as -70 and prints a profit of 70, while the nine months and the fourth
    # quarter it gives add up to 70
    pages = {"A4": _printed("Net income", "70")}
    rows = [row for row in CASH_FLOW if row[0] != "A4"] + [("A4", *YEAR_2024, -70), ("A4", *Q4_2024, 25)]
    con, income = _cash_flow(tmp_path, monkeypatch, [], "NetIncomeLoss", rows=rows, pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong sign", "turned back", "A4", -70, 70)]


def test_a_page_the_company_s_other_figures_do_not_bear_out_turns_nothing(tmp_path, monkeypatch):
    # Avaya's annual report for 2020 prints 2,977 under "Net loss" for a period that earned it. Here the fourth quarter
    # is 25, as the year less the nine months, and the page prints it under "Net loss"
    pages = {"A4": _printed("Net loss", "25")}
    rows = CASH_FLOW + [("A4", *Q4_2024, 25)]
    con, income = _cash_flow(tmp_path, monkeypatch, [], "NetIncomeLoss", rows=rows, pages=pages)
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == []


THREE_QUARTERS = [
    ("A1", "2024-01-01", "2024-03-31", 100),
    ("A2", "2024-04-01", "2024-06-30", 110),
    ("A3", "2024-07-01", "2024-09-30", 120),
    ("A4", "2024-01-01", "2024-12-31", 460),
]


def test_a_fourth_quarter_is_the_year_less_its_three_quarters_when_no_nine_months_is_filed(tmp_path):
    # about 3,200 full years since 2012 gave their three quarters one by one and no nine months, so their fourth
    # quarter read blank
    con = _warehouse(tmp_path, _us_gaap(Revenues=THREE_QUARTERS))
    assert [(q, v) for q, _, v in _quarters(con, "revenue")] == [
        (date(2024, 3, 31), 100), (date(2024, 6, 30), 110), (date(2024, 9, 30), 120), (date(2024, 12, 31), 130)
    ]  # fmt: skip


# Acme's next year, whose reports give the year before beside it: the second quarter of 2024 a second time
LAST_YEAR_BESIDE = [
    ("B1", "10-Q", "2025-03-31", "2025-05-01T20:00:00.000Z", "Q1"),
    ("B2", "10-Q", "2025-06-30", "2025-08-01T20:00:00.000Z", "Q2"),
]


def _no_second_quarter(monkeypatch, *others):
    """Acme with no report for its second quarter of 2024, as Hertz filed none for its first three of 2014."""
    monkeypatch.setitem(
        globals(), "FILINGS", [f for f in FILINGS if f[2] != "2024-06-30"] + [*LAST_YEAR_BESIDE, *others]
    )


def test_a_quarter_no_report_is_dated_on_is_read_from_the_later_report_that_gives_it(tmp_path, monkeypatch):
    _no_second_quarter(monkeypatch)
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B2", "2024-04-01", "2024-06-30", 20),
        ("B2", "2025-04-01", "2025-06-30", 50),
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    rows = _quarters(con, "fiscal_year, fiscal_quarter, net_income, strftime(public_at, '%Y-%m-%d')")
    # public when the report of a year later was, never when the quarter's own would have been
    assert [r for r in rows if r[0] == date(2024, 6, 30)] == [(date(2024, 6, 30), 1, 2024, "Q2", 20, "2025-08-01")]
    assert [r[0] for r in rows] == [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2025, 6, 30)]


def test_a_quarter_no_report_is_dated_on_is_worked_out_from_totals_once_the_last_is_public(tmp_path, monkeypatch):
    # the six months of 2024 come a year later, and less the first quarter give the second
    _no_second_quarter(monkeypatch)
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B2", "2024-01-01", "2024-06-30", 32),
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    rows = _quarters(con, "net_income, strftime(public_at, '%Y-%m-%d')")
    assert [r for r in rows if r[0] == date(2024, 6, 30)] == [(date(2024, 6, 30), 1, 22, "2025-08-01")]


@pytest.mark.parametrize("six_months, stands", [(30, True), (30.2, True), (45, False)])
def test_a_quarter_no_report_is_dated_on_stays_blank_where_its_reports_disagree(
    tmp_path, monkeypatch, six_months, stands
):
    # the later report gives the quarter as 20 million. Its six months less the first quarter's 10 gives it too, or not
    _no_second_quarter(monkeypatch)
    m = 1_000_000
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10 * m),
        ("A3", "2024-07-01", "2024-09-30", 30 * m),
        ("B2", "2024-04-01", "2024-06-30", 20 * m),
        ("B2", "2024-01-01", "2024-06-30", six_months * m),
    ]
    revenue = [(accn, start, end, 500 * m) for accn, start, end, _ in income[:3]]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income, Revenues=revenue))
    rows = [r[2:] for r in _quarters(con, "revenue, net_income") if r[0] == date(2024, 6, 30)]
    assert rows == [(500 * m, 20 * m if stands else None)]
    why = "select found_by from clean.faulty_records where figure = 'net_income' and quarter_end = '2024-06-30'"
    assert con.execute(why).fetchall() == ([] if stands else [("reports disagree",)])


def test_one_unit_of_rounding_is_no_disagreement(tmp_path, monkeypatch):
    # Herc's second quarter of 2014: 72 million, and 71 from two figures each rounded to the million
    _no_second_quarter(monkeypatch)
    m = 1_000_000
    income = [
        ("A1", "2024-01-01", "2024-03-31", -67 * m),
        ("A3", "2024-07-01", "2024-09-30", 30 * m),
        ("B2", "2024-04-01", "2024-06-30", 72 * m),
        ("B2", "2024-01-01", "2024-06-30", 4 * m),
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    assert [r[2] for r in _quarters(con, "net_income") if r[0] == date(2024, 6, 30)] == [72 * m]


def test_a_quarter_with_its_own_report_keeps_its_figure_whatever_the_totals_give(tmp_path):
    # the rule for disagreeing reports judges only a quarter no report is dated on
    rows = [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 110)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=[*rows, ("A2", "2024-01-01", "2024-06-30", 300)]))
    assert (date(2024, 6, 30), 1, 110) in _quarters(con, "revenue")


@pytest.mark.parametrize(
    "start, end",
    [
        ("2023-10-01", "2023-12-31"),  # before the first report: a history no report of its own opens
        ("2024-05-20", "2024-08-19"),  # the day the company was bought, as Immucor's on 2011-08-19: off the quarters
    ],
)
def test_no_row_for_a_period_outside_the_reports_or_off_their_quarters(tmp_path, monkeypatch, start, end):
    _no_second_quarter(monkeypatch)
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B2", start, end, 20),
        ("B2", "2025-04-01", "2025-06-30", 50),
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    assert [r[0] for r in _quarters(con, "net_income")] == [date(2024, 3, 31), date(2024, 9, 30), date(2025, 6, 30)]


def test_a_balance_alone_makes_no_row(tmp_path, monkeypatch):
    _no_second_quarter(monkeypatch)
    income = [("A1", "2024-01-01", "2024-03-31", 10), ("A3", "2024-07-01", "2024-09-30", 30)]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income, Assets=[("B2", None, "2024-06-30", 900)]))
    assert date(2024, 6, 30) not in [r[0] for r in _quarters(con, "total_assets")]


def test_a_quarter_no_report_is_dated_on_has_no_name_where_it_does_not_fit_its_neighbors(tmp_path, monkeypatch):
    # the first quarter's own report calls itself the second: the quarter after it would take that name again
    _no_second_quarter(monkeypatch)
    monkeypatch.setitem(globals(), "FILINGS", [(*f[:4], "Q2") if f[0] == "A1" else f for f in FILINGS])
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B2", "2024-04-01", "2024-06-30", 20),
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    assert [(r[0], *r[2:]) for r in _quarters(con, "fiscal_year, fiscal_quarter, net_income")] == [
        (date(2024, 3, 31), 2024, "Q2", 10),
        (date(2024, 6, 30), None, None, 20),
        (date(2024, 9, 30), 2024, "Q3", 30),
    ]


def test_one_day_is_taken_for_a_quarter_given_on_two(tmp_path, monkeypatch):
    # Forestar's third quarter of 2018: one report ended it on 29 September, another, with more figures, on the 30th
    _no_second_quarter(monkeypatch)
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B1", "2024-04-01", "2024-06-29", 19),
        ("B2", "2024-04-01", "2024-06-30", 20),
    ]
    revenue = [("B2", "2024-04-01", "2024-06-30", 200)]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income, Revenues=revenue))
    between = [r[::2] for r in _quarters(con, "net_income") if date(2024, 3, 31) < r[0] < date(2024, 9, 30)]
    assert between == [(date(2024, 6, 30), 20)]


def test_a_corrected_quarter_changes_the_fourth_quarter_from_the_moment_it_went_public(tmp_path):
    # the amended second quarter of 2025-03-01 gives 105: the fourth quarter becomes 460 less 325
    rows = THREE_QUARTERS + [("A5", "2024-04-01", "2024-06-30", 105)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows))
    q4 = [
        (v, day)
        for q, _, v, day in _quarters(con, "revenue, strftime(public_at, '%Y-%m-%d')")
        if q == date(2024, 12, 31)
    ]
    assert q4 == [(130, "2025-02-15"), (135, "2025-03-01")]


def test_a_filed_nine_months_still_makes_the_fourth_quarter(con):
    # every fourth quarter worked out from nine months stays as it is
    assert _quarters(con, "revenue")[-1][2] == 130


def test_no_nine_months_is_worked_out_from_quarters_with_a_gap(tmp_path):
    # the third quarter starts a day late: not three quarters in a row
    rows = [r if r[0] != "A3" else ("A3", "2024-07-02", "2024-09-30", 120) for r in THREE_QUARTERS]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows))
    assert date(2024, 12, 31) not in [q for q, *_ in _quarters(con, "revenue")]


def test_a_fourth_quarter_is_the_year_less_six_months_and_the_third_quarter_when_no_nine_months_is_filed(tmp_path):
    rows = [r for r in THREE_QUARTERS if r[0] != "A2"] + [("A2", "2024-01-01", "2024-06-30", 210)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows))
    assert [(q, v) for q, _, v in _quarters(con, "revenue")] == [
        (date(2024, 3, 31), 100), (date(2024, 6, 30), 110), (date(2024, 9, 30), 120), (date(2024, 12, 31), 130)
    ]  # fmt: skip


def test_a_fourth_quarter_from_three_quarters_that_comes_out_below_zero_stays_blank(tmp_path):
    # a year of 300 after three quarters of 330: the year is only a part, or the quarters were restated apart from it
    rows = [r if r[0] != "A4" else ("A4", "2024-01-01", "2024-12-31", 300) for r in THREE_QUARTERS]
    con = _warehouse(tmp_path, _us_gaap(Revenues=rows))
    assert date(2024, 12, 31) not in [q for q, *_ in _quarters(con, "revenue")]


def test_a_cash_flow_fourth_quarter_from_three_quarters_stays_blank_with_no_nine_months_of_its_own(tmp_path):
    # Aspen's quarterly reports tagged year to date figures as single quarters: added up, they put its fourth quarter
    # to June 2024 at 91.1 million, where its reports imply 154.9 million
    con = _warehouse(tmp_path, _us_gaap(NetCashProvidedByUsedInOperatingActivities=THREE_QUARTERS))
    assert date(2024, 12, 31) not in [q for q, *_ in _quarters(con, "operating_cash_flow")]


def test_a_cash_flow_fourth_quarter_from_three_quarters_stands_where_its_own_nine_months_agrees(tmp_path):
    # Synaptics' annual report gave its year from 26 June 2016, its third quarter's report the nine months from 1 July:
    # 46.3 million, what its three quarters add up to
    rows = THREE_QUARTERS + [("A3", "2023-12-28", "2024-09-30", 330)]
    con = _warehouse(tmp_path, _us_gaap(NetCashProvidedByUsedInOperatingActivities=rows))
    assert [(q, v) for q, _, v in _quarters(con, "operating_cash_flow")][-1] == (date(2024, 12, 31), 130)


def test_a_cash_flow_fourth_quarter_from_three_quarters_stays_blank_where_its_own_nine_months_disagrees(tmp_path):
    # Exelon's quarters of 2009 mixed two kinds of depreciation: they added up to 1,743 million, its own nine months
    # from two days earlier to 1,935 million
    rows = THREE_QUARTERS + [("A3", "2023-12-28", "2024-09-30", 345)]
    con = _warehouse(tmp_path, _us_gaap(NetCashProvidedByUsedInOperatingActivities=rows))
    assert date(2024, 12, 31) not in [q for q, *_ in _quarters(con, "operating_cash_flow")]


def _buybacks(tmp_path, buybacks, operating=CASH_FLOW, **other):
    """Each quarter's newest buybacks, for a company that files these buybacks and cash from operations."""
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=operating, PaymentsForRepurchaseOfCommonStock=buybacks, **other
    )
    rows = _quarters(_warehouse(tmp_path, facts), "buybacks")
    return {q: v for q, _, v in rows}  # the last version of each quarter


def test_a_quarter_after_one_whose_statement_left_the_line_out_takes_its_year_so_far(tmp_path):
    # Boston Scientific's report for its first quarter of 2026 filed its cash flow with no buybacks, its six months
    # 2.0 billion. The first quarter made none: the second is the six months, and the first stays blank
    buybacks = [
        ("A2", "2024-01-01", "2024-06-30", 200),
        ("A3", "2024-01-01", "2024-09-30", 260),
        ("A4", "2024-01-01", "2024-12-31", 300),
    ]
    assert _buybacks(tmp_path, buybacks) == {
        date(2024, 3, 31): None, date(2024, 6, 30): 200, date(2024, 9, 30): 60, date(2024, 12, 31): 40
    }  # fmt: skip


def test_a_third_quarter_is_its_nine_months_less_the_quarters_before_that_gave_the_line(tmp_path):
    # the second quarter's report filed its cash flow with no buybacks, so no six months: the first quarter's 50 is all
    buybacks = [("A1", "2024-01-01", "2024-03-31", 50), ("A3", "2024-01-01", "2024-09-30", 120)]
    assert _buybacks(tmp_path, buybacks) == {
        date(2024, 3, 31): 50, date(2024, 6, 30): None, date(2024, 9, 30): 70, date(2024, 12, 31): None
    }  # fmt: skip


def test_another_line_a_quarter_s_statement_left_out_stays_blank_after_it(tmp_path):
    # counting capex a quarter left out as nothing matched only 40 of 46 quarters companies gave themselves: under 90%
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=CASH_FLOW,
        PaymentsToAcquirePropertyPlantAndEquipment=[("A2", "2024-01-01", "2024-06-30", 200)],
    )
    rows = _quarters(_warehouse(tmp_path, facts), "capex")
    assert {q: v for q, _, v in rows}[date(2024, 6, 30)] is None


FIRST_HALF_INCOME = [("A1", "2024-01-01", "2024-03-31", 40), ("A2", "2024-04-01", "2024-06-30", 50)]


def test_income_tax_after_a_quarter_whose_income_statement_left_it_out_takes_its_year_so_far(tmp_path):
    # the first quarter's report gave net income and no income tax: a company with no tax that quarter. Its six
    # months' tax of 12 is all the second quarter's
    facts = _us_gaap(NetIncomeLoss=FIRST_HALF_INCOME, IncomeTaxExpenseBenefit=[("A2", "2024-01-01", "2024-06-30", 12)])
    rows = _quarters(_warehouse(tmp_path, facts), "income_tax")
    assert {q: v for q, _, v in rows}[date(2024, 6, 30)] == 12


def test_income_tax_stays_blank_after_a_quarter_that_filed_only_its_cash_flow(tmp_path):
    # the first quarter's report gave its cash flow but no net income: whether its income statement left the tax out
    # cannot be told, so neither can the second quarter's tax
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=CASH_FLOW,
        NetIncomeLoss=FIRST_HALF_INCOME[1:],
        IncomeTaxExpenseBenefit=[("A2", "2024-01-01", "2024-06-30", 12)],
    )
    rows = _quarters(_warehouse(tmp_path, facts), "income_tax")
    assert {q: v for q, _, v in rows}[date(2024, 6, 30)] is None


def test_a_quarter_stays_blank_when_a_report_before_it_filed_no_statement(tmp_path):
    # no cash from operations for the first quarter: its buybacks cannot be told, so neither can the second quarter's
    operating = [r for r in CASH_FLOW if r[0] != "A1"]
    revenue = [("A2", "2024-04-01", "2024-06-30", 110)]  # so the second quarter has a row
    quarters = _buybacks(tmp_path, [("A2", "2024-01-01", "2024-06-30", 200)], operating, Revenues=revenue)
    assert quarters[date(2024, 6, 30)] is None


def test_a_later_report_s_cash_flow_for_a_quarter_before_never_stands_in_for_its_own_report(tmp_path):
    # CBIZ's report for its first quarter of 2026 holds no figures in the SEC's tables. Its second quarter's report gave
    # the first quarter's cash flow too, but whether the first quarter's own statement left buybacks out cannot be told
    operating = [("A2", "2024-01-01", "2024-03-31", 10), *(r for r in CASH_FLOW if r[0] != "A1")]
    quarters = _buybacks(tmp_path, [("A2", "2024-01-01", "2024-06-30", 200)], operating)
    assert quarters[date(2024, 6, 30)] is None


def test_a_quarter_before_counts_as_nothing_when_its_own_report_s_data_file_filed_its_statement(tmp_path):
    # the first quarter's own report holds no figures in the SEC's tables, but its own data file gave its cash flow,
    # with no buybacks: the second quarter's buybacks are all of its six months
    operating = [("A2", "2024-01-01", "2024-03-31", 10), *(r for r in CASH_FLOW if r[0] != "A1")]
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=operating,
        PaymentsForRepurchaseOfCommonStock=[("A2", "2024-01-01", "2024-06-30", 200)],
    )
    con = _warehouse(tmp_path, facts)
    _file_figures(
        con,
        "A1",
        [
            ("NetCashProvidedByUsedInOperatingActivities", "2024-01-01", "2024-03-31", 10),
            ("Assets", None, "2024-03-31", 900),
        ],
    )
    clean.build(con)
    assert {q: v for q, _, v in _quarters(con, "buybacks")}[date(2024, 6, 30)] == 200


def test_a_quarter_before_counts_as_nothing_from_when_its_own_report_filed_its_statement(tmp_path, monkeypatch):
    # the first quarter's own report gave its cash flow only in an amendment of March 2025, restated from what the
    # second quarter's report gave for it: the second quarter's buybacks wait for the amendment
    amended = ("A6", "10-Q/A", "2024-03-31", "2025-03-05T20:00:00.000Z", "Q1")
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + [amended])
    operating = [("A2", "2024-01-01", "2024-03-31", 10), ("A6", "2024-01-01", "2024-03-31", 12),
                 *(r for r in CASH_FLOW if r[0] != "A1")]  # fmt: skip
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=operating,
        PaymentsForRepurchaseOfCommonStock=[("A2", "2024-01-01", "2024-06-30", 200)],
    )
    rows = _quarters(_warehouse(tmp_path, facts), "buybacks, strftime(public_at, '%Y-%m-%d')")
    assert [row[2:] for row in rows if row[0] == date(2024, 6, 30)] == [(None, "2024-08-01"), (200, "2025-03-05")]


def test_a_figure_for_a_day_after_its_report_went_public_is_never_read(tmp_path, monkeypatch):
    # Energy Focus's report of August 2012 gave figures for the quarter ending December 2019. Once a real report
    # covered that quarter, the slip stood as its first version, seven years early
    monkeypatch.setitem(globals(), "FILINGS", FILINGS + NEXT_YEAR)
    facts = _us_gaap(Revenues=REVENUE + [("A1", *Q4_2025, 999), ("G4", *Q4_2025, 130)],
                     Assets=ASSETS + [("A1", None, Q4_2025[1], 5000)])  # fmt: skip
    con = _warehouse(tmp_path, facts)
    rows = _quarters(con, "revenue, total_assets, strftime(public_at, '%Y-%m-%d')")
    assert [row[2:] for row in rows if row[0] == date(2025, 12, 31)] == [(130, None, "2026-02-15")]
    assert not con.execute(f"""
        select count(*) from clean.fundamentals
        where quarter_end > timezone('{clean.ZONE}', public_at)::date""").fetchone()[0]


QUARTERS_FILED = CASH_FLOW + [("A2", "2024-04-01", "2024-06-30", 15), ("A3", "2024-07-01", "2024-09-30", 20)]


def test_six_or_nine_months_net_income_the_size_of_its_year_s_is_left_out_when_its_quarters_show_another(
    tmp_path, monkeypatch
):
    # Spirit AeroSystems' reports of May and August 2025 gave 2024's whole loss as a profit of that size for its six
    # and nine months, whose quarters add up to other figures, so its fourth quarter read twice the year's loss
    later = [("G1", "2024-01-01", "2024-06-30", -70), ("G2", "2024-01-01", "2024-09-30", 70)]
    con, income = _cash_flow(tmp_path, monkeypatch, later, "NetIncomeLoss", rows=QUARTERS_FILED)
    assert income == {
        date(2024, 3, 31): [(10, "2024-05-01")],
        date(2024, 6, 30): [(15, "2024-08-01")],
        date(2024, 9, 30): [(20, "2024-11-01")],
        date(2024, 12, 31): [(25, "2025-02-15")],
    }
    assert _bad(con) == [("wrong dates", "left out", "G1", -70, 70), ("wrong dates", "left out", "G2", 70, 70)]


def test_months_the_size_of_the_year_s_stand_when_their_own_quarters_add_up_to_them(tmp_path, monkeypatch):
    # SunEdison's report of August 2013 restated its half year of 2012 to a loss of 175.8 million, the size of a year
    # public by then, and gave the two quarters again, which add up to it
    later = [("G2", "2024-01-01", "2024-03-31", 30), ("G2", "2024-04-01", "2024-06-30", 40),
             ("G2", "2024-01-01", "2024-06-30", 70)]  # fmt: skip
    con, income = _cash_flow(tmp_path, monkeypatch, later, "NetIncomeLoss", rows=QUARTERS_FILED)
    assert income[date(2024, 6, 30)] == [(15, "2024-08-01"), (40, "2025-08-01")]
    assert _bad(con) == []


def test_months_the_size_of_the_year_s_are_left_out_when_they_replace_another_figure_and_a_quarter_is_not_filed(
    tmp_path, monkeypatch
):
    # GrafTech's annual report of February 2021 gave 2018's nine months as the whole year's 854.2 million, after 624.6
    con, income = _cash_flow(tmp_path, monkeypatch, [("G2", "2024-01-01", "2024-09-30", 70)], "NetIncomeLoss")
    assert income[date(2024, 12, 31)] == [(25, "2025-02-15")]
    assert _bad(con) == [("wrong dates", "left out", "G2", 70, 70)]


def test_months_the_size_of_the_year_s_stand_with_nothing_to_test_them_by(tmp_path, monkeypatch):
    # Graf Global lost 45 dollars in 2023, all of it in its first half, and gave that half year only a year later
    rows = [("A1", "2024-01-01", "2024-03-31", 70), ("A4", *YEAR_2024, 70)]
    con, income = _cash_flow(
        tmp_path, monkeypatch, [("G2", "2024-01-01", "2024-06-30", 70)], "NetIncomeLoss", rows=rows
    )
    assert income[date(2024, 6, 30)] == [(0, "2025-08-01")]
    assert _bad(con) == []


def test_nine_months_that_equal_a_year_filed_after_them_are_not_bad(tmp_path, monkeypatch):
    # a fourth quarter that earned nothing: the nine months came first, so nothing then showed them wrong
    year = [row for row in CASH_FLOW if row[0] != "A4"] + [("A4", *YEAR_2024, 45)]
    con, income = _cash_flow(tmp_path, monkeypatch, [], "NetIncomeLoss", rows=year)
    assert income[date(2024, 12, 31)] == [(0, "2025-02-15")]
    assert _bad(con) == []


def _file_figures(con, accn, rows):
    """Acme's report accn as its own data file gives it, read: one row saying so, then each (tag, start, end, value)."""
    con.execute(f"create table if not exists raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")
    form, filed, fp = next((form, at[:10], fp) for a, form, _, at, fp in FILINGS if a == accn)
    for tag, start, end, val in [(None, None, None, None), *rows]:
        con.execute(
            "insert into raw.sec_file_facts values (1, ?, 'acme_htm.xml', ?, ?, 'USD', ?, ?, ?, '-3', 2024, ?, ?, ?, ?)",
            [accn, tag and "us-gaap", tag, start, end, val, fp, form, filed, FETCHED],
        )


def test_a_report_the_sec_s_tables_hold_none_of_is_read_from_its_own_data_file(tmp_path):
    # Clorox's annual report of August 2026: the SEC's tables hold none of its figures, its own data file holds them
    facts = {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": {"USD": _entries(
        [r for r in REVENUE if r[0] != "A3"])}}}}}  # fmt: skip
    con = _warehouse(tmp_path, facts)
    assert date(2024, 9, 30) not in {q for q, *_ in _quarters(con, "revenue")}
    _file_figures(
        con,
        "A3",
        [
            ("Revenues", "2024-07-01", "2024-09-30", 120),
            ("Revenues", "2024-01-01", "2024-09-30", 330),
            ("Assets", None, "2024-09-30", 1100),
        ],
    )
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "fiscal_quarter, revenue, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 9, 30), 1)] == ["Q3", 120, "2024-11-01"]  # public when its report was
    assert rows[(date(2024, 12, 31), 1)] == ["Q4", 130, "2025-02-15"]  # and the year less its nine months follows


def test_a_report_the_sec_s_tables_hold_any_figure_of_is_read_from_them_alone(con):
    _file_figures(con, "A3", [("Revenues", "2024-07-01", "2024-09-30", 999), ("Assets", None, "2024-09-30", 5)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, total_assets")}
    assert rows[(date(2024, 9, 30), 1)] == [120, None]


def test_a_data_file_gives_only_the_period_its_report_covers(tmp_path):
    # Stardust Power's data file of May 2024 gave its first quarter of 2023 with the sign turned: an earlier period
    # stays as the reports that gave it before
    facts = {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": {"USD": _entries(
        [r for r in REVENUE if r[0] != "A3"])}}}}}  # fmt: skip
    con = _warehouse(tmp_path, facts)
    _file_figures(
        con,
        "A3",
        [
            ("Revenues", "2024-07-01", "2024-09-30", 120),
            ("Revenues", "2024-01-01", "2024-09-30", 330),
            ("Revenues", "2024-01-01", "2024-03-31", -100),
            ("Assets", None, "2024-09-30", 1100),
        ],
    )
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 3, 31), 1)] == [100, "2024-05-01"]  # as its own report gave it
    assert date(2024, 3, 31) not in {q for (q, v) in rows if v > 1}  # and no version from the data file
    assert rows[(date(2024, 9, 30), 1)] == [120, "2024-11-01"]


OWN_RETAINED = "RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax"


def _own_retained(con, accn, rows):
    """Acme's report accn as its data file gives its retained earnings under names of its own, read: one row saying so,
    then each (name, end, value), under the company's prefix, acme."""
    con.execute(f"create table if not exists raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")
    form, filed, fp = next((form, at[:10], fp) for a, form, _, at, fp in FILINGS if a == accn)
    for tag, end, val in [(None, None, None), *rows]:
        con.execute(
            "insert into raw.sec_file_facts values (1, ?, 'acme_htm.xml', ?, ?, 'USD', null, ?, ?, '-3', 2024, ?, ?, ?, ?)",
            [accn, tag and "acme", tag, end, val, fp, form, filed, FETCHED],
        )


def _retained_by_own_names(tmp_path):
    """Acme's balance sheets give equity each quarter, and retained earnings by the standard name in March and
    December. Its data files give it under names of its own: June's on its own date and March's, September's twice
    on its own date, December's beside the standard name, and the corrected June's only the part before the period's
    loss, as Gain Therapeutics' did."""
    equity = [(accn, None, end, 900) for accn, _, end, *_ in FILINGS[:4]]
    retained = [("A1", None, "2024-03-31", -500), ("A4", None, "2024-12-31", -300)]
    con = _warehouse(tmp_path, _us_gaap(StockholdersEquity=equity, RetainedEarningsAccumulatedDeficit=retained))
    _own_retained(con, "A2", [(OWN_RETAINED, "2024-06-30", -410), (OWN_RETAINED, "2024-03-31", -999)])
    _own_retained(con, "A3", [(OWN_RETAINED, "2024-09-30", -380), (f"{OWN_RETAINED}Other", "2024-09-30", -1)])
    _own_retained(con, "A4", [(OWN_RETAINED, "2024-12-31", -999)])
    _own_retained(
        con, "A5", [("RetainedEarningsAccumulatedDeficitExcludingCurrentPeriodEarningsLoss", "2024-06-30", -9)]
    )
    return con


def test_a_report_s_retained_earnings_under_a_name_of_the_company_s_own_fills_its_quarter_from_its_data_file(tmp_path):
    # Microsoft's 10-Q for its quarter to September 2011 gave its retained deficit only as
    # msft:RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax
    con = _retained_by_own_names(tmp_path)
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "retained_earnings, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 6, 30), 1)] == [-410, "2024-08-01"]  # public when its report was
    assert rows[(date(2024, 3, 31), 1)] == [-500, "2024-05-01"]  # a day not its report's own: not read
    assert rows[(date(2024, 9, 30), 1)] == [None, "2024-11-01"]  # two such lines that day: neither is read
    assert rows[(date(2024, 12, 31), 1)] == [-300, "2025-02-15"]  # the standard name given: the own name is not read
    assert (date(2024, 6, 30), 2) not in rows  # a name for a part of it, the deficit before the period's loss: not read


def test_282_s_problem_is_a_blank_retained_earnings_its_report_s_data_file_gives_under_the_company_s_own_name(tmp_path):
    con = _retained_by_own_names(tmp_path)
    clean.build(con)
    found = f"select quarter_end, version from clean.fundamentals where {defects.PROBLEMS[282].where}"
    assert con.execute(found).fetchall() == []  # built with the fix, none
    con.execute("update clean.fundamentals set retained_earnings = null where quarter_end = '2024-06-30'")
    assert con.execute(found).fetchall() == [(date(2024, 6, 30), 1)]  # as before it: June's blank, and only June's


OWN_COUNT = "WeightedAverageNumberSharesOutstandingBasicAndDiluted"
QUARTER = {"A1": ("2024-01-01", "2024-03-31"), "A2": ("2024-04-01", "2024-06-30"), "A3": ("2024-07-01", "2024-09-30")}


def _own_counts(con, accn, rows, fy=2024):
    """Acme's report accn as its data file gives its average share counts under names of its own, read for them: one
    row saying so, then each (name, start, end, value), under the company's prefix, acme. fy: the fiscal year the data
    file names."""
    con.execute(f"create table if not exists raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")
    form, filed, fp = next((form, at[:10], fp) for a, form, _, at, fp in FILINGS if a == accn)
    for tag, start, end, val in [(None, None, None, None), *rows]:
        con.execute(
            "insert into raw.sec_file_facts values (1, ?, 'acme_htm.xml', ?, ?, ?, ?, ?, ?, '0', ?, ?, ?, ?, ?)",
            [accn, "acme" if tag else data_files.AVERAGE_SHARES, tag, tag and "shares", start, end, val, fy, fp, form,
             filed, FETCHED],
        )  # fmt: skip


def _counts_by_own_names(tmp_path, income=(1000, 1100, 1200), eps=(1.0, 1.1, 1.2)):
    """Acme's statements give net income and an EPS for basic and diluted at once each quarter, and an average count
    only for March. Its data files give counts under names of its own: March's another one, June's the one its EPS is
    worked on, under a fiscal year a year later than the SEC's tables give, and September's one it is not, and one
    with its participating securities."""
    gaap = {
        "NetIncomeLoss": {
            "units": {"USD": _entries([(a, *QUARTER[a], v) for a, v in zip(QUARTER, income, strict=True)])}
        },
        "EarningsPerShareBasicAndDiluted": {
            "units": {"USD/shares": _entries([(a, *QUARTER[a], v) for a, v in zip(QUARTER, eps, strict=True)])}
        },
        BOTH: {"units": {"shares": _entries([("A1", *QUARTER["A1"], 1000)])}},
    }
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": gaap}})
    _own_counts(con, "A1", [(OWN_COUNT, *QUARTER["A1"], 999)])
    _own_counts(con, "A2", [(OWN_COUNT, *QUARTER["A2"], 1000)], fy=2025)
    participating = "WeightedAverageNumberOfSharesIncludingParticipatingSecuritiesBasic"
    _own_counts(con, "A3", [(OWN_COUNT, *QUARTER["A3"], 2000), (participating, *QUARTER["A3"], 1000)])
    return con


def test_a_report_s_average_count_under_a_name_of_the_company_s_own_fills_its_quarter_where_it_gives_the_eps(tmp_path):
    # Hudson Pacific's 10-Q for its quarter to June 2013 gave its count, 56,075,747, only as
    # hpp:WeightedAverageNumberSharesOutstandingBasicAndDiluted
    con = _counts_by_own_names(tmp_path)
    clean.build(con)
    columns = "shares_basic_average, shares_diluted_average, strftime(public_at, '%Y-%m-%d'), fiscal_year"
    rows = {(q, v): rest for q, v, *rest in _quarters(con, columns)}
    # net income over it gives the EPS: both bases. The quarter keeps the fiscal year the SEC's tables give
    assert rows[(date(2024, 6, 30), 1)] == [1000, 1000, "2024-08-01", 2024]
    assert rows[(date(2024, 3, 31), 1)] == [1000, 1000, "2024-05-01", 2024]  # the statements give a count: not read
    # net income over it gives half the EPS, and a count with participating securities is one EPS is not worked on
    assert rows[(date(2024, 9, 30), 1)] == [None, None, "2024-11-01", 2024]


def test_an_average_count_under_a_name_of_the_company_s_own_is_not_read_beside_an_eps_too_coarse_to_check_it(tmp_path):
    # to the cent, an EPS of 0.05 gives a count back only within 10%
    con = _counts_by_own_names(tmp_path, income=(1000, 50, 1200), eps=(1.0, 0.05, 1.2))
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "shares_basic_average, shares_diluted_average")}
    assert rows[(date(2024, 6, 30), 1)] == [None, None]


def test_an_average_count_under_a_name_of_the_company_s_own_is_not_read_where_a_report_gives_another_share_basis(
    tmp_path,
):
    # Valhi's data files gave its counts from before its split of 2012 under a name of its own, and its later reports
    # gave the same quarters three times as many shares under the standard name for basic and diluted at once
    gaap = {
        "NetIncomeLoss": {"units": {"USD": _entries([("A2", *QUARTER["A2"], 1100)])}},
        "EarningsPerShareBasicAndDiluted": {"units": {"USD/shares": _entries([("A2", *QUARTER["A2"], 1.1)])}},
        BOTH: {"units": {"shares": _entries([("A5", *QUARTER["A2"], 3000)])}},
    }
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": gaap}})
    _own_counts(con, "A2", [(OWN_COUNT, *QUARTER["A2"], 1000)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "shares_basic_average, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 6, 30), 1)] == [None, "2024-08-01"]  # net income over it gives the EPS, but not read


def test_a_count_for_the_year_so_far_under_a_name_of_the_company_s_own_gives_its_quarter_as_a_standard_one_does(
    tmp_path,
):
    half = ("2024-01-01", "2024-06-30")
    gaap = {
        "NetIncomeLoss": {"units": {"USD": _entries([("A1", *QUARTER["A1"], 100), ("A2", *half, 212)])}},
        "EarningsPerShareBasic": {"units": {"USD/shares": _entries([("A1", *QUARTER["A1"], 1.0), ("A2", *half, 2.1)])}},
        BASIC: {"units": {"shares": _entries([("A1", *QUARTER["A1"], 100)])}},
    }
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": gaap}})
    _own_counts(con, "A2", [("WeightedAverageNumberOfSharesOutstandingBasic", *half, 101)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "shares_basic_average, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 6, 30), 1)] == [pytest.approx((101 * 182 - 100 * 91) / 91), "2024-08-01"]
    con.execute("update clean.fundamentals set shares_basic_average = null where quarter_end = '2024-06-30'")
    found = f"select quarter_end from clean.fundamentals where {defects.PROBLEMS[286].where}"
    assert con.execute(found).fetchall() == []  # #286's problem: the year so far's count is not the quarter's own


def test_286_s_problem_is_a_blank_average_count_its_report_s_data_file_gives_under_the_company_s_own_name(tmp_path):
    con = _counts_by_own_names(tmp_path)
    clean.build(con)
    found = f"select quarter_end, version from clean.fundamentals where {defects.PROBLEMS[286].where}"
    assert con.execute(found).fetchall() == []  # built with the fix, none
    con.execute("update clean.fundamentals set shares_basic_average = null where quarter_end = '2024-06-30'")
    assert con.execute(found).fetchall() == [(date(2024, 6, 30), 1)]  # as before it: June's blank, and only June's


def _page_figures(con, accn, rows):
    """Acme's report accn as its old printed page gives it, read: one row saying so, then each (figure, end, days,
    value), and how it was read where it was worked out. days: 0 for a balance sheet date."""
    con.execute(f"create table if not exists raw.sec_old_page_figures ({sec.TABLES['sec_old_page_figures']})")
    for figure, end, days, val, *how in [(None, None, None, None), *rows]:
        con.execute(
            "insert into raw.sec_old_page_figures values (1, ?, 'acme10q.htm', ?, ?, ?, ?, 1, 0, ?, null, ?, ?)",
            [accn, figure, val, end, days, figure, how[0] if how else None, FETCHED],
        )


def _year_before(con):
    """Acme's annual report for 2023, so a page's three months of cash from operations to March 2024 are its year so
    far."""
    con.execute("""insert into raw.sec_filings select * replace ('A0' as accession_number, date '2023-12-31' as
                   report_date, date '2024-02-15' as filing_date) from raw.sec_filings where accession_number = 'A4'""")


def test_an_old_report_s_printed_page_fills_its_quarter_from_when_it_was_filed(tmp_path, pages_of_2024):
    # the reports before a company's first with figures in the SEC's tables printed their figures only on the page
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    # its balance sheet is headed March 29, a few days before the report's own date
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("total_assets", "2024-03-29", 0, 1000)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("revenue", "2024-06-30", 182, 210)])
    _page_figures(con, "A3", [("revenue", "2024-09-30", 91, 120), ("revenue", "2024-09-30", 274, 330)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, total_assets, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 3, 31), 1)] == [100, 1000, "2024-05-01"]  # public when its report was
    assert rows[(date(2024, 6, 30), 1)] == [110, None, "2024-08-01"]
    assert rows[(date(2024, 6, 30), 2)] == [105, None, "2025-03-01"]  # a later report takes over from its own time
    assert rows[(date(2024, 9, 30), 1)] == [120, None, "2024-11-01"]
    assert rows[(date(2024, 12, 31), 1)] == [130, None, "2025-02-15"]  # the year less the page's nine months


def test_a_page_the_sec_s_index_dates_the_day_it_was_filed_stands_on_the_period_it_gives(tmp_path, pages_of_2024):
    # The SEC's index dates Pool Corp's 10-Q for its quarter to 30 September 2007 on 30 October, a day before it was
    # filed. Its page gives the quarter to 30 September: its figures stand there, named by the company's year end, and
    # no quarter stands on the day it was filed (#335)
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    con.execute("update raw.sec_filings set report_date = filing_date - 1 where accession_number = 'A1'")
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("total_assets", "2024-03-31", 0, 1000)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "fiscal_year, fiscal_quarter, revenue, total_assets")}
    assert rows[(date(2024, 3, 31), 1)] == [2024, "Q1", 100, 1000]
    assert date(2024, 4, 30) not in {q for q, _ in rows}


def test_a_10_q_page_s_cash_flow_counts_its_year_from_an_annual_page_s_own_period(tmp_path, pages_of_2024):
    # The annual report for 2023 is indexed on the day it was filed, and its page gives the year to 31 December. The
    # quarterly page's three months of cash from operations to March 2024 are its year so far from that year end, so
    # they are read (clean.CASH_FLOW_LINES). Counted from the day it was filed, they would not be
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    con.execute("""insert into raw.sec_filings select * replace ('A0' as accession_number, date '2024-02-15' as
                   report_date, date '2024-02-15' as filing_date) from raw.sec_filings where accession_number = 'A4'""")
    _page_figures(con, "A0", [("revenue", "2023-12-31", 365, 400)])
    _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10)])
    clean.build(con)
    assert [v for q, _, v in _quarters(con, "operating_cash_flow") if q == date(2024, 3, 31)] == [10]


def test_a_page_s_retained_earnings_by_a_name_learned_later_fills_as_one_by_a_name_known_first(tmp_path, pages_of_2024):
    # Microsoft's "Retained deficit, including accumulated other comprehensive income": read by a name the reader
    # learned later, it fills its quarter as one read by a name known first, since its reading test passed
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    later = old_pages.LATER_NAME
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("retained_earnings", "2024-03-31", 0, -500, later)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("retained_earnings", "2024-06-30", 0, -400)])
    clean.build(con)
    got = {q: rest for q, v, *rest in _quarters(con, "retained_earnings")}
    assert got[date(2024, 3, 31)] == [-500]
    assert got[date(2024, 6, 30)] == [-400]


def test_a_page_read_again_in_another_unit_fills_its_quarter_as_read_now(tmp_path, pages_of_2024):
    # sec-load-old-page-units replaced a page it now reads in another unit, as Martin Marietta's "(add 000)": the
    # page's rows as they were stay in raw.sec_old_page_replaced, which the clean layer does not read
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("total_assets", "2024-03-31", 0, 1000)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("total_assets", "2024-06-30", 0, 1100)])
    con.execute(f"create table raw.sec_old_page_replaced ({sec.TABLES['sec_old_page_replaced']})")
    con.execute(
        "insert into raw.sec_old_page_replaced select *, now() from raw.sec_old_page_figures where accession_number = 'A1'"
    )
    con.execute("update raw.sec_old_page_figures set val = val * 1000 where accession_number = 'A1'")
    clean.build(con)
    got = {q: rest for q, v, *rest in _quarters(con, "revenue, total_assets") if v == 1}
    assert got[date(2024, 3, 31)] == [100_000, 1_000_000]  # as read now
    assert got[date(2024, 6, 30)] == [110, 1100]


def _sheet(con, accn, end, scale=1, **figures):
    """Acme's balance sheet for a day on its old printed page: its lines, each as printed times scale."""
    lines = {"total_assets": 1000, "cash": 100, "equity": 600, "total_liabilities": 400, **figures}
    _page_figures(con, accn, [(figure, end, 0, val * scale) for figure, val in lines.items()])


@pytest.mark.parametrize("scale", [1e3, 1e-3, 1e6, 1e-6])
def test_a_page_s_balance_sheet_a_thousand_times_off_its_neighbours_is_read_in_their_unit(
    tmp_path, pages_of_2024, scale
):
    # lululemon's of February 2008 prints total assets of 155,092,142, read in another table's thousands: 155 billion,
    # beside 141 million before it and 159 million after it. Its revenue, read right, stays, and so do its shares
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    _sheet(con, "A1", "2024-03-31")
    _sheet(con, "A2", "2024-06-30", scale)
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("shares", "2024-06-30", 0, 50)])
    _sheet(con, "A3", "2024-09-30", total_assets=1200)
    clean.build(con)
    got = {q: rest for q, v, *rest in _quarters(con, "total_assets, cash, equity, total_liabilities") if v == 1}
    assert got[date(2024, 6, 30)] == pytest.approx([1000, 100, 600, 400])
    assert got[date(2024, 3, 31)] == [1000, 100, 600, 400]  # and its neighbours stay
    assert got[date(2024, 9, 30)] == [1200, 100, 600, 400]
    assert {q: rest for q, v, *rest in _quarters(con, "revenue, shares") if v == 1}[date(2024, 6, 30)] == [110, 50]


def test_a_page_s_balance_sheet_is_held_against_the_sec_s_tables_too(tmp_path, pages_of_2024):
    # Gas Natural's of December 2010: the report after it is in the SEC's tables
    after = {"Assets": 1100, "CashAndCashEquivalentsAtCarryingValue": 90, "StockholdersEquity": 700}
    con = _warehouse(tmp_path, _us_gaap(**{tag: [("A3", None, "2024-09-30", val)] for tag, val in after.items()}))
    _sheet(con, "A1", "2024-03-31")
    _sheet(con, "A2", "2024-06-30", 1000)
    clean.build(con)
    got = {q: rest for q, v, *rest in _quarters(con, "total_assets, cash, equity") if v == 1}
    assert got[date(2024, 6, 30)] == [1000, 100, 600]


@pytest.mark.parametrize(
    "case, before, page, after",
    [
        # a new company's first money, as Arrow Resources': its other lines stay in line
        ("first money", {"total_assets": 1, "cash": 1}, {}, {"total_assets": 1, "cash": 1}),
        # another table read as the balance sheet, as Laureate's: in the unit beside it, still more than twice as big
        ("another table", {}, {"total_assets": 2800e3, "cash": 100e3, "equity": 600e3, "total_liabilities": 400e3}, {}),
        # off on one side only: the company may have changed
        ("one side", {}, {"total_assets": 1e6, "cash": 1e5, "equity": 6e5, "total_liabilities": 4e5}, None),
    ],
)
def test_a_page_s_balance_sheet_stays_as_read_unless_the_company_s_own_show_it_misread(
    tmp_path, pages_of_2024, case, before, page, after
):
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    _sheet(con, "A1", "2024-03-31", **before)
    _sheet(con, "A2", "2024-06-30", **page)
    if after is not None:
        _sheet(con, "A3", "2024-09-30", **after)
    clean.build(con)
    got = {q: rest for q, v, *rest in _quarters(con, "total_assets, cash") if v == 1}
    assert got[date(2024, 6, 30)] == [page.get("total_assets", 1000), page.get("cash", 100)], case


def test_a_quarter_its_first_report_leaves_unnamed_is_named_from_the_company_s_year_end(tmp_path, pages_of_2024):
    # Microsoft's quarters before its first data file came only on printed pages, so the SEC names them nothing. Each
    # one's place is counted back from the end of its fiscal year, the annual report's date, and the year is numbered
    # as the company's named quarters number theirs: here the annual report's, fiscal 2024
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110)])
    _page_figures(con, "A3", [("revenue", "2024-09-30", 91, 120)])
    clean.build(con)
    names = {q: rest for q, v, *rest in _quarters(con, "fiscal_year, fiscal_quarter")}
    assert names == {
        date(2024, 3, 31): [2024, "Q1"],
        date(2024, 6, 30): [2024, "Q2"],
        date(2024, 9, 30): [2024, "Q3"],
        date(2024, 12, 31): [2024, "Q4"],
    }


def test_an_unnamed_quarter_s_year_is_numbered_as_the_company_numbers_its_named_quarters(tmp_path, pages_of_2024):
    # Home Depot names the year to 31 January 2010 its fiscal 2009. A company that names its year by the one before,
    # here the year to 31 December 2024 as 2023, has its unnamed quarters numbered the same way
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    for entry in facts["facts"]["us-gaap"]["Revenues"]["units"]["USD"]:
        entry["fy"] = 2023
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])
    clean.build(con)
    names = {q: rest for q, v, *rest in _quarters(con, "fiscal_year, fiscal_quarter")}
    assert names[date(2024, 3, 31)] == [2023, "Q1"]


def test_a_page_s_other_income_statement_lines_fill_as_its_core_figures_do(tmp_path, pages_of_2024):
    # each fills its quarter from the page's filing until a filing first gives it, and gross profit and operating
    # expenses are worked out from them as from a filing's lines
    facts = _us_gaap(
        Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")], CostOfRevenue=[("A5", "2024-04-01", "2024-06-30", 66)]
    )
    con = _warehouse(tmp_path, facts)
    first = [("revenue", 100), ("cost_of_revenue", 60), ("research_and_development", 10), ("operating_income", 20)]
    _page_figures(con, "A1", [(figure, "2024-03-31", 91, val) for figure, val in [*first, ("income_tax", 5)]])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("cost_of_revenue", "2024-06-30", 91, 65)])
    clean.build(con)
    columns = (
        "revenue, cost_of_revenue, gross_profit, research_and_development, operating_expenses, operating_income, "
        "income_tax, strftime(public_at, '%Y-%m-%d')"
    )
    rows = {(q, v): rest for q, v, *rest in _quarters(con, columns)}
    assert rows[(date(2024, 3, 31), 1)] == [100, 60, 40, 10, 20, 20, 5, "2024-05-01"]
    assert rows[(date(2024, 6, 30), 1)] == [110, 65, 45, None, None, None, None, "2024-08-01"]
    # a later report takes over from its own time
    assert rows[(date(2024, 6, 30), 2)] == [105, 66, 39, None, None, None, None, "2025-03-01"]


def test_a_page_s_cost_of_revenue_gives_way_once_a_filing_gives_the_quarter_s_gross_profit(tmp_path, pages_of_2024):
    # from then the cost is worked out from that gross profit, as it was before the page gave it, so the quarter adds
    # up: AGX's report a year on gave its quarter's gross profit restated, and no cost
    facts = _us_gaap(
        Revenues=[("A3", "2024-07-01", "2024-09-30", 120)],
        GrossProfit=[("A3", "2024-07-01", "2024-09-30", 50), ("A5", "2024-04-01", "2024-06-30", 50)],
    )
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("cost_of_revenue", "2024-06-30", 91, 65)])
    clean.build(con)
    columns = "revenue, cost_of_revenue, gross_profit, strftime(public_at, '%Y-%m-%d')"
    rows = {(q, v): rest for q, v, *rest in _quarters(con, columns)}
    assert rows[(date(2024, 6, 30), 1)] == [110, 65, 45, "2024-08-01"]
    assert rows[(date(2024, 6, 30), 2)] == [110, 60, 50, "2025-03-01"]  # not the page's 65 beside 50


def test_a_company_whose_filings_never_give_gross_profit_works_out_cost_from_its_pages(tmp_path, pages_of_2024):
    # MIPS Technologies' filings never gave revenue and gross profit for one quarter, so they alone could not decide
    # whether its cost is worked out. Its pages give both, and no cost: with them it never gave all three, so its cost
    # is revenue less gross profit
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")])
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("gross_profit", "2024-03-31", 91, 40)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, gross_profit, cost_of_revenue")}
    assert rows[(date(2024, 3, 31), 1)] == [100, 40, 60]


def test_a_printed_page_is_read_only_for_a_report_nothing_else_gives_the_figures_of(con, tmp_path, pages_of_2024):
    _page_figures(con, "A3", [("revenue", "2024-09-30", 91, 999), ("total_assets", "2024-09-30", 0, 5)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, total_assets")}
    assert rows[(date(2024, 9, 30), 1)] == [120, None]  # the SEC's tables hold the report's figures
    facts = {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": {"USD": _entries(
        [r for r in REVENUE if r[0] != "A3"])}}}}}  # fmt: skip
    (tmp_path / "file").mkdir()
    con = _warehouse(tmp_path / "file", facts)
    _file_figures(con, "A3", [("Revenues", "2024-07-01", "2024-09-30", 120), ("Assets", None, "2024-09-30", 1100)])
    _page_figures(con, "A3", [("revenue", "2024-09-30", 91, 999)])
    clean.build(con)
    assert [v for q, _, v in _quarters(con, "revenue") if q == date(2024, 9, 30)] == [120]  # its data file does


def test_a_printed_page_counts_as_no_filed_statement(tmp_path, pages_of_2024):
    # a page is read for a few lines only: the first quarter's page gave net income, and whether its statement gave
    # income tax cannot be told. So neither can how much of the six months' tax is the second quarter's
    facts = _us_gaap(
        NetIncomeLoss=FIRST_HALF_INCOME[1:], IncomeTaxExpenseBenefit=[("A2", "2024-01-01", "2024-06-30", 12)]
    )
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("net_income", "2024-03-31", 91, 40)])
    clean.build(con)
    rows = {q: rest for q, _, *rest in _quarters(con, "net_income, income_tax")}
    assert rows[date(2024, 3, 31)] == [40, None]
    assert rows[date(2024, 6, 30)] == [50, None]


def test_a_printed_page_filed_under_two_companies_is_not_read(tmp_path, pages_of_2024):
    # a report filed by a parent with its subsidiaries: whose figures its first statements give cannot be told
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] != "A1"]))
    con.execute(
        "insert into raw.sec_filings select * replace (2 as cik) from raw.sec_filings where accession_number = 'A1'"
    )
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])
    clean.build(con)
    assert date(2024, 3, 31) not in {q for q, *_ in _quarters(con, "revenue")}


def test_a_printed_page_from_before_a_new_name_or_the_end_of_a_shell_is_not_read(tmp_path, pages_of_2024):
    # after a reverse merger the company's first reports with figures give the history of the company that merged in:
    # its pages from before the change give the shell's
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A3", "A4")])
    renamed = """update raw.sec_companies set header = json_merge_patch(header, '{"formerNames": [{"name": "Shell",
                 "from": "2019-01-01T00:00:00.000Z", "to": "2024-05-15T00:00:00.000Z"}]}')"""
    shell_ended = """insert into raw.sec_filings (cik, accession_number, filing_date, form, items)
                     values (1, 'B1', '2024-05-15', '8-K', '2.01,5.06,9.01')"""
    for change in (renamed, shell_ended):
        (tmp_path / change[:6]).mkdir()
        con = _warehouse(tmp_path / change[:6], facts)
        con.execute(change)
        _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])
        _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110)])
        clean.build(con)
        revenue = {q: v for q, version, v in _quarters(con, "revenue") if version == 1}
        assert date(2024, 3, 31) not in revenue  # its page is from before the change
        assert revenue[date(2024, 6, 30)] == 110  # and this one from after it


@pytest.mark.parametrize(
    "former, now, same",
    [
        ("KFORCE  INC", "KFORCE INC", True),
        ("THESTREET COM", "THESTREET, INC.", True),
        ("APOGEE ENTERPRISES INC", "APOGEE ENTERPRISES, INC.", True),
        ("Shire Ltd.", "Shire plc", True),
        ("BUCKEYE PARTNERS L P", "BUCKEYE PARTNERS, L.P.", True),
        ("American Railcar Industries, Inc./DE", "American Railcar Industries, Inc.", True),
        ("STREEAMLINE HEALTH SOLUTIONS INC.", "STREAMLINE HEALTH SOLUTIONS INC.", True),
        ("BRUSH ENGINEERED MATERIALS INC", "MATERION Corp", False),
        ("ZONAGEN INC", "REPROS THERAPEUTICS INC.", False),
        ("DANA CORP", "DANA HOLDING CORP", False),
    ],
)
def test_a_rename_only_changes_spelling_spacing_or_legal_form_when_the_letters_stay(former, now, same):
    con = duckdb.connect()
    con.execute("create schema raw")
    con.execute("create table raw.sec_companies (cik integer, name varchar, header json)")
    header = {"formerNames": [{"name": former, "from": "2001-01-01T00:00:00.000Z", "to": "2011-08-02T00:00:00.000Z"}]}
    con.execute("insert into raw.sec_companies values (1, ?, ?)", [now, json.dumps(header)])
    assert con.execute(f"select day, same from ({clean.renames()})").fetchall() == [(date(2011, 8, 2), same)]


def test_a_printed_page_from_before_a_rename_that_keeps_the_name_is_read(tmp_path, pages_of_2024):
    # Kforce's former name, "KFORCE  INC" with two spaces, ended two days before its first report in the SEC's tables
    # and barred its pages back to 2006. A shell's new name still bars the pages from before it: here Shell became ACME
    # INC, which then became Acme, the name it has now
    facts = _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A3", "A4")])
    con = _warehouse(tmp_path, facts)
    con.execute("""update raw.sec_companies set header = json_merge_patch(header, '{"formerNames": [
                       {"name": "Shell", "from": "2019-01-01T00:00:00.000Z", "to": "2024-05-15T00:00:00.000Z"},
                       {"name": "ACME  INC", "from": "2024-05-15T00:00:00.000Z", "to": "2024-08-15T00:00:00.000Z"}]}')""")
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110)])
    clean.build(con)
    revenue = {q: v for q, version, v in _quarters(con, "revenue") if version == 1}
    assert date(2024, 3, 31) not in revenue  # its page is from before the new name
    assert revenue[date(2024, 6, 30)] == 110  # this one only from before ACME INC became Acme


# Figures of one quarter and the name the SEC's tables give each: a page prints them, and a later report gives them again
PRINTED = {"revenue": 100, "cost_of_revenue": 60, "gross_profit": 40, "operating_income": 30, "pretax_income": 25,
           "income_tax": 5, "net_income": 20}  # fmt: skip


def _given_new_name(tmp_path, day, again, by="A3"):
    """Acme, called Shell up to day. again: for each earlier report, the share of its quarter's figures (PRINTED) that
    the later report by gives them at: 1 repeats them, and 0.5 gives another company's. The tables hold by's and A4's."""
    facts = {"Revenues": [r for r in REVENUE if r[0] in ("A3", "A4")]}
    for figure, val in PRINTED.items():
        facts.setdefault(clean.CONCEPTS[figure][2][0].split(":")[1], []).extend(
            (by, *QUARTER[accn], val * share)
            for accn, shares in again.items()
            for f, share in shares.items()
            if f == figure
        )
    con = _warehouse(tmp_path, _us_gaap(**facts))
    con.execute(f"""update raw.sec_companies set header = json_merge_patch(header, '{{"formerNames": [{{"name": "Shell",
                    "from": "2019-01-01T00:00:00.000Z", "to": "{day}T00:00:00.000Z"}}]}}')""")
    return con


def _pages_read(con):
    """The reports whose printed page the clean layer reads."""
    return sorted(
        r[0] for r in con.execute(f"select distinct accn from ({clean.page_facts(clean.files_held(con))})").fetchall()
    )


def _prints(con, accn, figures=PRINTED):
    _page_figures(con, accn, [(f, QUARTER[accn][1], 91, PRINTED[f]) for f in figures])


@pytest.mark.parametrize(
    "shares, read",
    [
        ({"revenue": 1, "net_income": 1}, True),  # as Apple's reports repeat Apple Computer's
        ({"revenue": 1.004, "net_income": 1}, True),  # rounded another way
        ({"revenue": 1}, False),  # one alone could be chance
        ({"revenue": 0.5, "net_income": 0.5}, False),  # as Vivendi's games business over Activision's
        ({"revenue": 1, "net_income": 1, "income_tax": 0.5}, False),  # two of three
        ({**dict.fromkeys(PRINTED, 1), "income_tax": 0.5}, True),  # six of seven: one restated
    ],
)
def test_a_page_from_before_a_new_name_is_read_once_later_reports_repeat_its_figures(
    tmp_path, pages_of_2024, shares, read
):
    con = _given_new_name(tmp_path, "2024-05-15", {"A1": shares})
    _prints(con, "A1")
    assert _pages_read(con) == (["A1"] if read else [])


def test_a_quarter_from_before_a_new_name_stands_as_its_page_gave_it_the_day_it_was_filed(tmp_path, pages_of_2024):
    # Apple's quarters from December 2005 to December 2006 were missing: its pages say Apple Computer
    con = _given_new_name(tmp_path, "2024-05-15", {"A1": {"revenue": 1, "net_income": 1}})
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("net_income", "2024-03-31", 91, 20),
                              ("total_assets", "2024-03-31", 0, 1000)])  # fmt: skip
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "revenue, total_assets, strftime(public_at, '%Y-%m')")}
    assert rows[(date(2024, 3, 31), 1)] == [100, 1000, "2024-05"]


def test_later_pages_show_a_new_name_is_one_company_by_their_year_so_far(tmp_path, pages_of_2024):
    # the six months to June less its own three are the quarter before the new name
    con = _given_new_name(tmp_path, "2024-05-15", {})
    _prints(con, "A1")
    half = [("revenue", 91, 110), ("revenue", 182, 210), ("net_income", 91, 22), ("net_income", 182, 42)]
    _page_figures(con, "A2", [(figure, "2024-06-30", days, val) for figure, days, val in half])
    assert _pages_read(con) == ["A1", "A2"]
    con.execute("update raw.sec_old_page_figures set val = val * 2 where days = 182")
    assert _pages_read(con) == ["A2"]


def test_a_report_for_a_time_before_the_new_name_does_not_show_it_is_one_company(tmp_path, pages_of_2024):
    # Neonode was taken over in 2007: a report filed after that, but for a quarter before it, still gave the old
    # company's figures. Here A2, for the quarter to June, is filed in December, after the new name of July
    con = _given_new_name(tmp_path, "2024-07-15", {"A1": dict.fromkeys(PRINTED, 1)}, by="A2")
    con.execute("""update raw.sec_filings set filing_date = '2024-12-02', acceptance_datetime = '2024-12-02T16:00:00Z'
                   where accession_number = 'A2'""")
    _prints(con, "A1")
    assert _pages_read(con) == []


def test_the_end_of_a_shell_bars_its_pages_whatever_later_reports_repeat(tmp_path, pages_of_2024):
    con = _given_new_name(tmp_path, "2024-05-15", {"A1": dict.fromkeys(PRINTED, 1)})
    con.execute("""insert into raw.sec_filings (cik, accession_number, filing_date, form, items)
                   values (1, 'B1', '2024-05-15', '8-K', '2.01,5.06,9.01')""")
    _prints(con, "A1")
    assert _pages_read(con) == []


@pytest.mark.parametrize("other, read", [("A1", ["A2"]), ("A2", [])])
def test_a_page_later_reports_repeat_none_of_stays_barred_with_those_before_it(
    tmp_path, pages_of_2024, monkeypatch, other, read
):
    # another company's page, from before a merger under the old name: the new name is one company's all the same
    monkeypatch.setattr(clean, "NEW_NAME_SHARE", 0.7)
    own = "A2" if other == "A1" else "A1"
    again = {own: dict.fromkeys(PRINTED, 1), other: {"revenue": 0.5, "net_income": 0.5}}
    con = _given_new_name(tmp_path, "2024-08-15", again)
    _prints(con, "A1")
    _prints(con, "A2")
    assert _pages_read(con) == read


def _renamed_from_acme_inc(tmp_path):
    """Acme, called "ACME  INC" with two spaces up to 2024-08-15, with its report A2's page read."""
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A3", "A4")]))
    con.execute("""update raw.sec_companies set header = json_merge_patch(header, '{"formerNames": [
                       {"name": "ACME  INC", "from": "2019-01-01T00:00:00.000Z", "to": "2024-08-15T00:00:00.000Z"}]}')""")
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110)])
    return con


@pytest.mark.parametrize("report_date, read", [("2024-06-30", True), ("2024-07-30", False)])
def test_a_page_dated_at_its_filing_stays_barred_by_a_rename_that_keeps_the_name(
    tmp_path, pages_of_2024, report_date, read
):
    # TheStreet's 10-Q for its quarter to 2010-09-30 is dated 2010-11-03 in the SEC's list, two days before it was
    # filed. The bar is judged by the date the SEC's list gives, though the page is now dated by its own period
    # (#335). Here A2 is filed on 2024-08-01
    con = _renamed_from_acme_inc(tmp_path)
    con.execute(f"update raw.sec_filings set report_date = '{report_date}' where accession_number = 'A2'")
    clean.build(con)
    revenue = [v for q, version, v in _quarters(con, "revenue") if version == 1]
    assert (110 in revenue) == read


def test_a_company_still_barred_keeps_its_pages_barred_by_a_rename_that_keeps_the_name(
    tmp_path, pages_of_2024, monkeypatch
):
    # The reader takes a note's statement of Apogee's discontinued businesses for its income statement (#314)
    monkeypatch.setattr(clean, "STILL_BARRED", {1: "Acme: the reader misreads its income statements"})
    con = _renamed_from_acme_inc(tmp_path)
    clean.build(con)
    assert 110 not in [v for q, version, v in _quarters(con, "revenue") if version == 1]


def test_only_pages_filed_in_the_years_the_reading_test_checks_are_read(tmp_path, monkeypatch):
    monkeypatch.setattr(clean, "PAGES_BEFORE", "2024-10-01")
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100)])  # filed in May 2024
    _page_figures(con, "A3", [("revenue", "2024-09-30", 91, 120)])  # filed in November
    clean.build(con)
    revenue = {q: v for q, version, v in _quarters(con, "revenue") if version == 1}
    assert revenue[date(2024, 3, 31)] == 100
    assert date(2024, 9, 30) not in revenue


@pytest.mark.parametrize("holder", [1, 2])
def test_no_page_is_read_that_printed_the_statements_of_a_company_it_files_with(tmp_path, pages_of_2024, holder):
    # Spire Missouri files its reports with its parent's, whose figures the SEC's tables hold. Its old report of 2010
    # printed its parent's statements first: its total assets were its parent's for that day
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] not in ("A1", "A2")]))
    for joint in ("J1", "J2", "J3", "J4"):
        for cik in (1, 2):
            con.execute(f"""insert into raw.sec_filings select * replace ({cik} as cik, '{joint}' as accession_number)
                            from raw.sec_filings where accession_number = 'A2'""")
        con.execute(
            f"insert into raw.sec_facts select * replace ({holder} as cik, '{joint}' as accn) from raw.sec_facts limit 1"
        )
    con.execute("""insert into raw.sec_facts select * replace (2 as cik, 'J1' as accn, 'Assets' as tag,
                                                               date '2024-03-31' as period_end, 1000 as val)
                   from raw.sec_facts limit 1""")
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("total_assets", "2024-03-31", 0, 1000)])
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110), ("total_assets", "2024-06-30", 0, 1000)])
    clean.build(con)
    quarters = {q for q, *_ in _quarters(con, "revenue")}
    # read when its own company usually holds the figures of the reports the two file together
    assert (date(2024, 3, 31) in quarters) == (holder == 1)
    assert date(2024, 6, 30) in quarters  # its own total assets


def test_a_later_report_s_copy_is_never_judged_by_a_printed_page_s(tmp_path, pages_of_2024):
    # the figures read from Xenonics' pages of 2011 were a thousand times those its later reports gave: a page and a
    # later report that disagree are a restatement, so the later copy takes over
    cash = "NetCashProvidedByUsedInOperatingActivities"
    con = _warehouse(tmp_path, _us_gaap(**{cash: [("A4", "2024-01-01", "2024-03-31", 10)]}))
    _year_before(con)
    _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10_000)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "operating_cash_flow, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 3, 31), 1)] == [10_000, "2024-05-01"]
    assert rows[(date(2024, 3, 31), 2)] == [10, "2025-02-15"]


def test_a_later_report_s_copy_is_judged_by_the_filings_before_it_as_without_the_page(tmp_path, pages_of_2024):
    # the annual report gives the page's figure again and the amended report a thousandth of it: the amended copy is
    # left out against the annual report's, as it was before the page was read
    cash = "NetCashProvidedByUsedInOperatingActivities"
    copies = [("A4", "2024-01-01", "2024-03-31", 10_000), ("A5", "2024-01-01", "2024-03-31", 10)]
    con = _warehouse(tmp_path, _us_gaap(**{cash: copies}))
    _year_before(con)
    _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10_000)])
    clean.build(con)
    assert [v for q, _, v in _quarters(con, "operating_cash_flow") if q == date(2024, 3, 31)] == [10_000]


def test_a_later_report_s_figure_stands_whatever_a_printed_page_gave(tmp_path, pages_of_2024):
    # Designer Brands' page for its quarter to April 2011 printed a profit of 38.4 million, and its annual report of
    # 2012 gave a loss of 38.1 million for it: the page only fills the quarter until then
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=[("A4", "2024-01-01", "2024-03-31", -38_123_000)]))
    _page_figures(con, "A1", [("net_income", "2024-03-31", 91, 38_402_000)])
    clean.build(con)
    assert [v for q, _, v in _quarters(con, "net_income") if q == date(2024, 3, 31)] == [38_402_000, -38_123_000]


def test_no_filing_s_count_for_basic_and_diluted_at_once_is_judged_by_a_printed_page_s(tmp_path, pages_of_2024):
    # Zion Oil's annual report of 2012 gave its counts of 2010 after a rights offering, a few percent above those its
    # page of 2010 printed: a restatement, so its counts stay read
    facts = _us_gaap(Assets=[("A3", None, "2024-09-30", 1200)])
    both = [("A3", "2024-01-01", "2024-03-31", 1100), ("A3", "2024-07-01", "2024-09-30", 1200)]
    facts["facts"]["us-gaap"][BOTH] = {"units": {"shares": _entries(both)}}
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("shares_basic_average", "2024-03-31", 91, 1000)])
    clean.build(con)
    counts = {q: rest for q, _, *rest in _quarters(con, "shares_basic_average, shares_diluted_average")}
    assert counts[date(2024, 9, 30)] == [1200, 1200]


def test_a_page_never_changes_what_the_filings_give(tmp_path, pages_of_2024):
    # International Game Technology's pages of 2009 gave its net income under the best name, and its later reports
    # gave those quarters only as the group's profit: the later reports read as they do without the page, which fills
    # the quarter only until the first of them
    con = _warehouse(tmp_path, _us_gaap(ProfitLoss=[("A4", "2024-01-01", "2024-03-31", 30)]))
    _page_figures(con, "A1", [("net_income", "2024-03-31", 91, 40)])
    clean.build(con)
    assert [v for q, _, v in _quarters(con, "net_income") if q == date(2024, 3, 31)] == [40, 30]


def test_a_filing_s_copy_of_a_page_s_figure_stays_read(tmp_path, pages_of_2024):
    # CA's first data file came with a 10-Q/A that added the figures to its 10-Q of days before, whose page is read:
    # the amendment's copy of the same figure stays, so its statement counts as filed, as without the page
    cash = "NetCashProvidedByUsedInOperatingActivities"
    facts = _us_gaap(**{cash: [("A1", "2024-01-01", "2024-03-31", 10)]})
    facts["facts"]["us-gaap"][cash]["units"]["USD"][0].update(accn="A1A", form="10-Q/A", filed="2024-05-06")
    con = _warehouse(tmp_path, facts)
    _year_before(con)
    con.execute("""insert into raw.sec_filings select * replace ('A1A' as accession_number, '10-Q/A' as form,
                   date '2024-05-06' as filing_date, '2024-05-06T20:00:00.000Z' as acceptance_datetime)
                   from raw.sec_filings where accession_number = 'A1'""")
    _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10)])
    clean.build(con)
    read = "select accn from clean.reported where concept = 'operating_cash_flow' order by public_at"
    assert con.execute(read).fetchall() == [("A1",), ("A1A",)]


def test_a_page_s_misread_figures_are_left_out_as_bad_figures(tmp_path, pages_of_2024):
    # Brightpoint's pages of 2008 gave its EPS times a thousand as its net income: the reader took the EPS line. And a
    # count read in thousands as shares is a thousand times off the page's own net income over its EPS
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    _page_figures(con, "A1", [("revenue", "2024-03-31", 91, 100), ("net_income", "2024-03-31", 91, 120),
                              ("eps_basic", "2024-03-31", 91, 0.12)])  # fmt: skip
    _page_figures(con, "A2", [("net_income", "2024-06-30", 91, 2_000_000), ("eps_basic", "2024-06-30", 91, 0.5),
                              ("shares_basic_average", "2024-06-30", 91, 4_000)])  # fmt: skip
    clean.build(con)
    first = {q: rest for q, v, *rest in _quarters(con, "revenue, net_income, shares_basic_average") if v == 1}
    assert first[date(2024, 3, 31)] == [100, None, None]
    assert first[date(2024, 6, 30)] == [None, 2_000_000, None]
    bad = "select concept, kind, fix, val, against from clean.bad_figures order by concept"
    assert con.execute(bad).fetchall() == [
        ("net_income", checks.EPS_AS_INCOME, checks.LEFT_OUT, 120, 0.12),
        ("shares_basic_average", checks.COUNT_OFF, checks.LEFT_OUT, 4_000, 4_000_000),
    ]


def test_a_page_s_total_liabilities_only_fill(tmp_path, pages_of_2024):
    # later reports seldom print the total again: a page's, printed or its bottom line less equity, would stand over
    # every later balance sheet. The figure read from Abbott's page for 2007 was 1.0 billion, and its later reports
    # work out 21.9 billion
    bottom = [("A4", None, "2024-03-31", 1000), ("A4", None, "2024-06-30", 1100)]
    equity = [("A4", None, "2024-03-31", 450), ("A4", None, "2024-06-30", 500)]
    con = _warehouse(tmp_path, _us_gaap(LiabilitiesAndStockholdersEquity=bottom, StockholdersEquity=equity))
    _page_figures(
        con,
        "A1",
        [("total_assets", "2024-03-31", 0, 1000), ("total_liabilities", "2024-03-31", 0, 600, "worked out")],
    )
    _page_figures(con, "A2", [("total_assets", "2024-06-30", 0, 1100), ("total_liabilities", "2024-06-30", 0, 650)])
    clean.build(con)
    liabilities = {}
    for q, _, v in _quarters(con, "total_liabilities"):
        liabilities.setdefault(q, []).append(v)
    assert liabilities[date(2024, 3, 31)] == [600, 550]
    assert liabilities[date(2024, 6, 30)] == [650, 600]  # printed, it still only fills


def test_a_page_s_printed_total_liabilities_fills_where_the_company_s_worked_out_totals_disagreed(
    tmp_path, pages_of_2024
):
    # the test of a company's worked-out totals judges only those. Emmis's agreed with its filed ones in 58 of 70
    # quarters, and the totals its pages printed were dropped with them (#325)
    filed = [("A4", None, "2024-03-31", 700), ("A4", None, "2024-06-30", 800)]
    bottom = [("A4", None, "2024-03-31", 1000), ("A4", None, "2024-06-30", 1100)]
    equity = [("A4", None, "2024-03-31", 450), ("A4", None, "2024-06-30", 500)]
    facts = _us_gaap(Liabilities=filed, LiabilitiesAndStockholdersEquity=bottom, StockholdersEquity=equity)
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A1", [("total_assets", "2024-03-31", 0, 1000), ("total_liabilities", "2024-03-31", 0, 600)])
    _page_figures(
        con,
        "A2",
        [("total_assets", "2024-06-30", 0, 1100), ("total_liabilities", "2024-06-30", 0, 650, "worked out")],
    )
    # the third quarter's page prints a balance sheet of a month and a half before the date its report is filed under
    _page_figures(con, "A3", [("total_assets", "2024-08-15", 0, 1150), ("total_liabilities", "2024-08-15", 0, 640)])
    clean.build(con)
    liabilities = {}
    for q, _, v in _quarters(con, "total_liabilities"):
        liabilities.setdefault(q, []).append(v)
    # its worked-out totals agreed with its filed ones on no date: 550 against 700, 600 against 800
    assert liabilities[date(2024, 3, 31)] == [600, 700]  # printed, it fills until the filed total comes
    assert liabilities[date(2024, 6, 30)] == [None, 800]  # worked out from the page, the test drops it
    assert set(liabilities[date(2024, 9, 30)]) == {None}  # printed for another date, the test drops it too


def test_a_10_q_page_s_cash_flow_is_read_only_over_its_year_so_far(tmp_path, pages_of_2024):
    # a 10-Q's cash flow statement gives the year so far. The reader took Domino's two fiscal quarters to June 2010
    # for three months: as the quarter's own figure it stood over the later report's year so far
    cash = "NetCashProvidedByUsedInOperatingActivities"
    con = _warehouse(tmp_path, _us_gaap(**{cash: [("A5", "2024-01-01", "2024-06-30", 25)]}))
    _year_before(con)
    _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10)])  # its year so far
    _page_figures(con, "A2", [("operating_cash_flow", "2024-06-30", 91, 25), ("total_assets", "2024-06-30", 0, 1100)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "operating_cash_flow, strftime(public_at, '%Y-%m-%d')")}
    assert rows[(date(2024, 3, 31), 1)] == [10, "2024-05-01"]
    assert rows[(date(2024, 6, 30), 1)] == [None, "2024-08-01"]
    assert rows[(date(2024, 6, 30), 2)] == [15, "2025-03-01"]  # the later report's six months less the first quarter


def test_a_page_s_other_lines_fill_their_columns_its_cash_flow_over_the_year_so_far(tmp_path, pages_of_2024):
    # a page gives its balance sheet's and cash flow statement's other lines too. A 10-Q's cash flow statement gives
    # the year so far: the second quarter's capital spending is its six months less the first quarter's, never the
    # three months the reader may take beside them, and free cash flow follows it
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in REVENUE if r[0] in ("A4", "A5")]))
    _year_before(con)
    first = [("operating_cash_flow", "2024-03-31", 91, 10), ("capex", "2024-03-31", 91, 4)]
    _page_figures(
        con, "A1", [*first, ("current_assets", "2024-03-31", 0, 500), ("long_term_debt", "2024-03-31", 0, 300)]
    )
    six_months = [("operating_cash_flow", "2024-06-30", 182, 25), ("capex", "2024-06-30", 182, 9)]
    _page_figures(con, "A2", [*six_months, ("capex", "2024-06-30", 91, 6), ("current_assets", "2024-06-30", 0, 550)])
    clean.build(con)
    rows = {(q, v): rest for q, v, *rest in _quarters(con, "capex, free_cash_flow, current_assets, long_term_debt")}
    assert rows[(date(2024, 3, 31), 1)] == [4, 6, 500, 300]
    assert rows[(date(2024, 6, 30), 1)] == [5, 10, 550, None]


def test_a_page_s_buybacks_are_the_quarter_before_only_where_it_prints_them(tmp_path, pages_of_2024):
    # the reader gives buybacks only from a line it can tell is them. A first quarter's page that gives none says
    # nothing of that quarter's buybacks, so the second quarter's cannot be told from the six months either
    facts = _us_gaap(
        NetCashProvidedByUsedInOperatingActivities=[("A2", "2024-01-01", "2024-06-30", 25)],
        PaymentsForRepurchaseOfCommonStock=[("A2", "2024-01-01", "2024-06-30", 12)],
    )
    for buybacks, second in (([], None), ([("buybacks", "2024-03-31", 91, 5)], 7)):
        (tmp_path / str(second)).mkdir()
        con = _warehouse(tmp_path / str(second), facts)
        _year_before(con)
        _page_figures(con, "A1", [("operating_cash_flow", "2024-03-31", 91, 10), *buybacks])
        clean.build(con)
        rows = {q: rest for q, _, *rest in _quarters(con, "operating_cash_flow, buybacks")}
        assert rows[date(2024, 6, 30)] == [15, second]


def test_no_eps_is_worked_out_over_a_share_count_of_zero(tmp_path):
    # FuboTV's report of February 2026 gives its fourth quarter of 2024's basic count as 0. The quarter has a loss, so
    # its diluted count is its basic count, 0, and its diluted EPS over it read minus infinity
    quarters = [
        ("A1", "2024-01-01", "2024-03-31"),
        ("A2", "2024-04-01", "2024-06-30"),
        ("A3", "2024-07-01", "2024-09-30"),
    ]
    year = ("A4", "2024-01-01", "2024-12-31")
    income = [("A3", "2024-01-01", "2024-09-30", 330), (*year, 300)]
    basic = [(*q, 100) for q in quarters] + [(*year, 100), ("A5", "2024-10-01", "2024-12-31", 0)]
    diluted = [(*q, 104) for q in quarters] + [(*year, 104.5)]
    facts = _us_gaap(NetIncomeLoss=income)
    counts = {
        "WeightedAverageNumberOfSharesOutstandingBasic": basic,
        "WeightedAverageNumberOfDilutedSharesOutstanding": diluted,
    }
    for tag, rows in counts.items():
        facts["facts"]["us-gaap"][tag] = {"units": {"shares": _entries(rows)}}
    con = _warehouse(tmp_path, facts)
    columns = "shares_basic_average, shares_diluted_average, eps_basic, eps_diluted"
    fourth = [rest for q, _, *rest in _quarters(con, columns) if q == date(2024, 12, 31)][-1]
    assert fourth == [None, None, None, None]
    found = "select figure, ticket, val from clean.faulty_records where found_by = 'not above zero' order by all"
    assert con.execute(found).fetchall() == [("shares_basic_average", 251, 0.0), ("shares_diluted_average", 251, 0.0)]


def test_a_share_count_in_thousands_is_corrected_and_one_with_no_eps_beside_it_emptied_with_its_eps(tmp_path):
    # Hub Group gave its average counts in thousands as shares. Each quarterly report's EPS beside its net income
    # shows it: the count is corrected. The fourth quarter's count, worked out from the year's, has no EPS of its own
    # to show it, and the EPS worked out over it read 337. Both are emptied and kept as faulty under #260
    quarters = [
        ("A1", "2024-01-01", "2024-03-31"),
        ("A2", "2024-04-01", "2024-06-30"),
        ("A3", "2024-07-01", "2024-09-30"),
    ]
    nine, year = ("A3", "2024-01-01", "2024-09-30"), ("A4", "2024-01-01", "2024-12-31")
    income = [(*q, v) for q, v in zip(quarters, (9.831e6, 10e6, 12.617e6), strict=True)]
    income += [(*nine, 32.448e6), (*year, 45e6)]
    eps = [(*q, v) for q, v in zip(quarters, (0.26, 0.27, 0.34), strict=True)]
    basic = [(*q, v) for q, v in zip(quarters, (37_373, 37_300, 37_118), strict=True)]
    basic += [(*nine, 37_264), (*year, 37_250)]
    facts = _us_gaap(NetIncomeLoss=income)
    facts["facts"]["us-gaap"]["EarningsPerShareBasic"] = {"units": {"USD/shares": _entries(eps)}}
    facts["facts"]["us-gaap"]["WeightedAverageNumberOfSharesOutstandingBasic"] = {"units": {"shares": _entries(basic)}}
    con = _warehouse(tmp_path, facts)
    newest = {q: rest for q, _, *rest in _quarters(con, "shares_basic_average, eps_basic")}
    assert newest[date(2024, 3, 31)] == [37_373_000, 0.26]
    assert newest[date(2024, 9, 30)] == [37_118_000, 0.34]
    assert newest[date(2024, 12, 31)] == [None, None]
    found = "select figure, quarter_end, ticket from clean.faulty_records where found_by = 'too small' order by all"
    assert con.execute(found).fetchall() == [
        ("eps_basic", date(2024, 12, 31), 260),
        ("shares_basic_average", date(2024, 12, 31), 260),
    ]


def test_a_10_kt_s_quarter_has_a_row_with_its_balance_sheet_and_the_months_its_10_q_leaves(tmp_path, monkeypatch):
    # the company moves its year end from June to December: a 10-Q for July to September, then a 10-KT for the six
    # months to December, which give the quarter to December less the 10-Q's three months
    monkeypatch.setitem(
        globals(),
        "FILINGS",
        [
            ("B1", "10-K", "2024-06-30", "2024-08-20T20:00:00.000Z", "FY"),
            ("B2", "10-Q", "2024-09-30", "2024-11-01T20:00:00.000Z", "Q1"),
            ("B3", "10-KT", "2024-12-31", "2025-03-01T20:00:00.000Z", "FY"),
        ],
    )
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[
                ("B1", "2023-07-01", "2024-06-30", 400),
                ("B2", "2024-07-01", "2024-09-30", 100),
                ("B3", "2024-07-01", "2024-12-31", 230),
            ],
            Assets=[
                ("B1", None, "2024-06-30", 1000),
                ("B2", None, "2024-09-30", 1100),
                ("B3", None, "2024-12-31", 1200),
            ],
        ),
    )
    rows = {q: rest for q, v, *rest in _quarters(con, "fiscal_year, fiscal_quarter, revenue, total_assets") if v == 1}
    assert rows[date(2024, 12, 31)] == [2024, "Q4", 130, 1200]
    assert rows[date(2024, 9, 30)] == [2024, "Q1", 100, 1100]


def test_a_quarter_a_transition_report_names_by_its_own_period_is_named_from_the_company_s_year_ends(
    tmp_path, monkeypatch
):
    # Genie Energy's 10-QT for the quarter to 31 December 2011 names it T1, where a 10-Q names Q1 to Q4. The quarter is
    # named as the company's year ends place it: here one quarter after the year end of its 10-K, in fiscal 2025
    monkeypatch.setitem(
        globals(),
        "FILINGS",
        [
            ("D1", "10-K", "2024-09-30", "2024-11-20T20:00:00.000Z", "FY"),
            ("D2", "10-QT", "2024-12-31", "2025-02-10T20:00:00.000Z", "T1"),
        ],
    )
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[("D1", "2023-10-01", "2024-09-30", 400), ("D2", "2024-10-01", "2024-12-31", 110)],
            Assets=[("D1", None, "2024-09-30", 1000), ("D2", None, "2024-12-31", 1100)],
        ),
    )
    rows = {q: rest for q, v, *rest in _quarters(con, "fiscal_year, fiscal_quarter, revenue, total_assets") if v == 1}
    assert rows[date(2024, 12, 31)] == [2025, "Q1", 110, 1100]
    assert rows[date(2024, 9, 30)][:2] == [2024, "Q4"]


def test_a_transition_report_dated_a_day_from_a_10_q_adds_no_quarter_of_its_own(tmp_path, monkeypatch):
    # Pilgrim's Pride filed a 10-Q to 26 December 2009 and a 10-QT to the 27th on the same day, with the same figures:
    # one quarter, not two
    monkeypatch.setitem(
        globals(),
        "FILINGS",
        [
            ("P1", "10-K", "2024-09-28", "2024-11-20T20:00:00.000Z", "FY"),
            ("P2", "10-Q", "2024-12-28", "2025-02-04T20:00:00.000Z", "Q1"),
            ("P3", "10-QT", "2024-12-29", "2025-02-04T20:00:00.000Z", "Q1"),
        ],
    )
    con = _warehouse(
        tmp_path,
        _us_gaap(
            Revenues=[
                ("P1", "2023-10-01", "2024-09-28", 400),
                ("P2", "2024-09-29", "2024-12-28", 110),
                ("P3", "2024-09-29", "2024-12-29", 110),
            ],
            Assets=[
                ("P1", None, "2024-09-28", 1000),
                ("P2", None, "2024-12-28", 1100),
                ("P3", None, "2024-12-29", 1100),
            ],
        ),
    )
    rows = {q: rest for q, v, *rest in _quarters(con, "revenue, total_assets") if v == 1}
    assert rows == {date(2024, 9, 28): [None, 1000], date(2024, 12, 28): [110, 1100]}


# The SEC's tables give a few transition reports' figures under the form 10-K, as Mama's Creations' 10-KT to January 2014
@pytest.mark.parametrize("tagged", ["10-KT", "10-K"])
def test_a_transition_report_s_months_that_are_no_quarter_leave_its_flow_blank_for_a_cause_of_its_own(
    tmp_path, monkeypatch, tagged
):
    # Mosaic moved its year end from May to December: its 10-KT gives seven months, which less its 10-Q's three months
    # to August leave four, no quarter
    monkeypatch.setitem(
        globals(),
        "FILINGS",
        [
            ("C1", "10-K", "2024-05-31", "2024-07-20T20:00:00.000Z", "FY"),
            ("C2", "10-Q", "2024-08-31", "2024-10-01T20:00:00.000Z", "Q1"),
            ("C3", "10-KT", "2024-12-31", "2025-02-20T20:00:00.000Z", "FY"),
        ],
    )
    facts = _us_gaap(
        NetIncomeLoss=[
            ("C1", "2023-06-01", "2024-05-31", 400),
            ("C2", "2024-06-01", "2024-08-31", 100),
            ("C3", "2024-06-01", "2024-12-31", 240),
        ],
        Assets=[
            ("C1", None, "2024-05-31", 1000),
            ("C2", None, "2024-08-31", 1100),
            ("C3", None, "2024-12-31", 1200),
        ],
    )
    for tag in facts["facts"]["us-gaap"].values():
        for entry in tag["units"]["USD"]:
            entry["form"] = tagged if entry["accn"] == "C3" else entry["form"]
    con = _warehouse(tmp_path, facts)
    rows = {q: rest for q, v, *rest in _quarters(con, "net_income, total_assets") if v == 1}
    assert rows[date(2024, 12, 31)] == [None, 1200]
    found = con.execute(
        "select found_by, ticket from clean.faulty_records where quarter_end = '2024-12-31' and figure = 'net_income'"
    ).fetchall()
    assert found == [("transition period", 329)]
