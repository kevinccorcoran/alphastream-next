from datetime import UTC, date, datetime, timedelta

import duckdb
import pytest
from test_clean import _entries, _page_figures, _warehouse

from engine import clean, faulty

ENDS = [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2024, 12, 31)]


def _con(values=(), facts=(), reported=()):
    """clean's tables, empty but for clean.concepts, these clean.quarter_values rows (cik, concept, quarter end,
    public_at, val), these facts (cik, taxonomy:tag, unit, start, end, val), each filed in a 10-Q, and these
    clean.reported numbers (cik, concept, start, end, val), each from its own year's report: the one for the period it
    ends, dated that day (report_dates), unless a sixth value gives the end of the later report it came from."""
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    con.execute("create schema clean")
    con.execute(
        "create table clean.concepts (concept varchar, kind varchar, unit varchar, taxonomy varchar, tag varchar, "
        "priority integer, stand_in boolean)"
    )
    con.executemany(
        "insert into clean.concepts values (?, ?, ?, ?, ?, ?, ?)",
        [
            (concept, kind, unit, *name.split(":"), priority, stand_in)
            for concept, (kind, unit, _) in clean.CONCEPTS.items()
            for priority, (name, stand_in) in enumerate(clean.names(concept))
        ],
    )
    con.execute(
        "create table clean.quarter_values (cik integer, concept varchar, q_end date, public_at timestamptz, val double)"
    )
    if values:
        con.executemany("insert into clean.quarter_values values (?, ?, ?, ?, ?)", values)
    con.execute(
        "create table clean.reported (cik integer, concept varchar, kind varchar, period_start date, period_end date, "
        "nq integer, val double, public_at timestamptz, years_later integer, accn varchar, form varchar)"
    )
    reports = set()
    for cik, concept, start, end, val, *later in reported:
        report = later[0] if later else end
        reports.add((cik, f"{cik}-{report}", report))
        nq = round((end - start).days / clean.QUARTER_DAYS)
        # which year's report gave it, counted from its own, as the clean layer counts it
        later_by = int(((report - end).days + 45) // 365.25)
        con.execute(
            "insert into clean.reported values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '10-Q')",
            [
                cik,
                concept,
                clean.CONCEPTS[concept][0],
                start,
                end,
                nq,
                val,
                _public(report),
                later_by,
                f"{cik}-{report}",
            ],
        )
    # the SEC's tables, empty: the checks on share counts read the names a filing gave an EPS under there
    con.execute("create schema raw")
    con.execute(
        "create table raw.sec_facts (cik integer, taxonomy varchar, tag varchar, unit varchar, period_start date, "
        "period_end date, val double, accn varchar)"
    )
    con.execute(
        "create table raw.sec_filings (cik integer, accession_number varchar, acceptance_datetime varchar, "
        "form varchar)"
    )
    con.execute("create temp table report_dates (cik integer, accession_number varchar, report_date date)")
    if reports:
        con.executemany("insert into report_dates values (?, ?, ?)", sorted(reports))
    con.execute(
        "create temp table facts (cik integer, taxonomy varchar, tag varchar, unit varchar, period_start date, "
        "period_end date, val double, form varchar)"
    )
    for cik, name, unit, start, end, val in facts:
        con.execute(
            "insert into facts values (?, ?, ?, ?, ?, ?, ?, '10-Q')", [cik, *name.split(":"), unit, start, end, val]
        )
    return con


def _public(end):
    return datetime(end.year, end.month, end.day, tzinfo=UTC) + timedelta(days=30)


def _wrong(values):
    """The wrong figures these net income and total assets versions hold, and net income as clean.fundamentals reads it."""
    con = _con(values)
    faulty.leave_out_wrong(con)
    wrong = con.execute("select cik, q_end, found_by from wrong_figures order by all").fetchall()
    kept = con.execute(
        "select cik, q_end, public_at::date, val from kept_values where concept = 'net_income' order by all"
    ).fetchall()
    return wrong, kept


def _versions(cik, end, *vals):
    """A quarter's net income, each version filed a month after the one before."""
    return [(cik, "net_income", end, _public(end) + timedelta(days=31 * i), v) for i, v in enumerate(vals)]


def test_the_statements_hold_every_figure_in_clean_s_order_each_with_its_own_ticket():
    assert faulty.FIGURES == tuple(clean.CONCEPTS)
    assert set(faulty.CORE) <= set(faulty.FIGURES) and set(faulty.SIMILAR_NAMES) == set(faulty.FIGURES)
    assert {f for f in faulty.FIGURES if isinstance(faulty.TICKETS.get(f), int)} == set(faulty.FIGURES)
    assert len({faulty.TICKETS[f] for f in faulty.FIGURES}) == len(faulty.FIGURES)


def test_a_ticket_is_the_check_s_for_its_figure_else_the_figure_s():
    assert faulty.ticket("too big", "net_income") == 78
    assert faulty.ticket("missing between", "net_income") == 77
    assert faulty.ticket("left out", "net_income") == 199
    assert faulty.ticket("per share", "eps_basic") == 200


def test_a_figure_a_thousand_times_too_big_is_emptied_from_its_version_until_filed_again():
    q1, q2, q3 = ENDS[:3]
    for cik, assets in ((1, 5e7), (2, 5e9)):  # the second company's assets are larger than the figure
        values = _versions(cik, q1, 1e6) + _versions(cik, q2, 1.2e6) + _versions(cik, q3, 9e8, 1.1e6)
        values += [(cik, "total_assets", end, _public(end), assets) for end in (q1, q2, q3)]
        wrong, kept = _wrong(values)
        if cik == 1:
            assert wrong == [(1, q3, "too big")]
            assert kept[-2:] == [
                (1, q3, _public(q3).date(), None),
                (1, q3, (_public(q3) + timedelta(days=31)).date(), 1.1e6),
            ]
        else:
            assert wrong == []


def test_a_sign_turned_that_no_check_on_the_filings_judged_is_emptied():
    q1 = ENDS[0]
    values = _versions(1, q1, 2e6, -1.98e6) + _versions(2, q1, 2e6, -2e6) + _versions(3, q1, 2e6, -1.9e6)
    wrong, kept = _wrong(values)
    # the second company's turn is one the checks on the filings judged, the third's is a different size
    assert wrong == [(1, q1, "sign turned")]
    assert [v for cik, *_, v in kept if cik == 1] == [2e6, None]


def _blanks(companies, facts=(), reported=()):
    """clean.faulty_records for these companies' four quarters of 2024: each core figure a million unless the
    company's {(figure, quarter): value} gives it, the rest blank. Their revenue, cost and gross profit are
    clean.quarter_values as well."""
    con = _con(facts=facts, reported=reported)
    figures = ", ".join(f"{f} double" for f in faulty.FIGURES)
    con.execute(
        "create table clean.fundamentals (cik integer, quarter_end date, version integer, public_at timestamptz, "
        f"fiscal_year integer, fiscal_quarter varchar, {figures})"
    )
    for cik, given in companies.items():
        for n, end in enumerate(ENDS, 1):
            row = {f: 1e6 for f in faulty.CORE} | {f: v for (f, q), v in given.items() if q == n}
            con.execute(
                f"insert into clean.fundamentals (cik, quarter_end, version, public_at, fiscal_year, fiscal_quarter, "
                f"{', '.join(row)}) values (?, ?, 1, ?, 2024, ?, {', '.join('?' * len(row))})",
                [cik, end, _public(end), f"Q{n}", *row.values()],
            )
    con.execute(
        "insert into clean.quarter_values select cik, concept, quarter_end, public_at, val from clean.fundamentals "
        "unpivot (val for concept in (revenue, cost_of_revenue, gross_profit))"
    )
    faulty.leave_out_wrong(con)
    faulty.build(con)
    return {
        (cik, figure, q): rest
        for cik, figure, q, *rest in con.execute(
            "select cik, figure, quarter(quarter_end), found_by, ticket, action, fix_ticket, similar_name, "
            "remove_ticker from clean.faulty_records"
        ).fetchall()
    }


def test_each_faulty_blank_is_kept_with_its_cause_ticket_and_action_and_an_expected_one_is_not():
    q1, q2, q3, q4 = ENDS
    acme = {
        ("revenue", 2): None,
        ("net_income", 3): None,
        # cost of revenue is the revenue less the gross profit
        ("gross_profit", 1): 4e5,
        ("cost_of_revenue", 1): 6e5,
        ("gross_profit", 4): 4e5,
        # cash from operations filed for the half year only, beside a first quarter's statement without it
        ("operating_cash_flow", 1): None,
        ("operating_cash_flow", 2): None,
        ("investing_cash_flow", 1): -5e5,
        ("investing_cash_flow", 2): -5e5,
        ("total_assets", 4): None,
        ("shares", 3): None,
        # capex for the year and its three quarters before the fourth, with no nine months
        **{("capex", n): 1e5 for n in (1, 2, 3)},
    }
    # a fourth quarter's basic count and EPS from its year's count, less the three quarters before; and a six months'
    # buybacks after a first quarter whose cash flow left them out. The clean layer works each out, so one left blank
    # waits on no fix: it is a record removed
    counts = {("shares_basic_average", 4): None, ("eps_basic", 4): None}
    split = {("shares_basic_average", 4): None}  # its year's count is on a new basis: four times the quarters
    # a company with no figures for seven of its core figures
    bare = {
        (f, n): None for f in faulty.CORE[3:7] + ("pretax_income", "retained_earnings", "shares") for n in range(1, 5)
    }
    start = q1.replace(month=1, day=1)
    count = "us-gaap:WeightedAverageNumberOfSharesOutstandingBasic"
    quarters = [(end - timedelta(days=days - 1), end) for end, days in zip(ENDS[:3], (91, 91, 92), strict=True)]
    facts = [
        (1, "us-gaap:NetCashProvidedByUsedInOperatingActivities", "USD", start, q2, 9e5),
        (1, "us-gaap:LiabilitiesAndStockholdersEquity", "USD", None, q4, 3e6),
        (1, "acme:SharesOutstandingClassA", "shares", None, q3, 5e6),
        (3, "us-gaap:PaymentsForRepurchaseOfCommonStock", "USD", start, q2, 5e5),
        *[(cik, count, "shares", s, e, 1e6) for cik in (3, 4) for s, e in quarters],
        (3, count, "shares", start, q4, 1e6),
        (4, count, "shares", start, q4, 4e6),
    ]
    reported = [
        *[(1, "capex", s, e, 1e5) for s, e in quarters],
        (1, "capex", start, q4, 5e5),
        (3, "operating_cash_flow", start, q1, 1e6),
        (3, "buybacks", start, q2, 5e5),
        *[(cik, "shares_basic_average", s, e, 1e6) for cik in (3, 4) for s, e in quarters],
        (3, "shares_basic_average", start, q4, 1e6),
        (4, "shares_basic_average", start, q4, 4e6),
    ]
    rows = _blanks({1: acme, 2: bare, 3: counts, 4: split}, facts, reported)
    assert rows[(1, "revenue", 2)] == ["left out", 189, "remove record", None, None, False]
    assert rows[(1, "net_income", 3)] == ["missing between", 77, "remove record", None, None, False]
    assert rows[(1, "operating_cash_flow", 1)] == ["before first filed", 204, "remove record", None, None, False]
    # no fix works out cash from operations from its year so far
    assert rows[(1, "operating_cash_flow", 2)] == ["year to date", 204, "remove record", None, None, False]
    # the clean layer reads the bottom line as total assets' own name, so it is no like name to look at
    assert rows[(1, "total_assets", 4)] == ["liabilities and equity", 220, "remove record", None, None, False]
    assert rows[(1, "capex", 4)] == ["fourth quarter", 111, "remove record", None, None, False]
    assert rows[(3, "shares_basic_average", 4)] == ["per share", 202, "remove record", None, None, False]
    assert rows[(3, "eps_basic", 4)] == ["left out", 200, "remove record", None, None, False]
    assert rows[(3, "buybacks", 2)] == ["year to date", 211, "remove record", None, None, False]
    # a count worked out far above the quarters before it is a split: the fix leaves it blank
    assert rows[(4, "shares_basic_average", 4)] == ["per share", 202, "remove record", None, None, False]
    assert rows[(1, "shares", 3)] == ["left out", 228, "look", None, "acme:SharesOutstandingClassA", False]
    # a figure beyond the core that the company never gives, and one its filed statement leaves out, are expected: so
    # is cost of revenue left out beside revenue above gross profit, which the clean layer works out as their difference
    assert (1, "inventory", 1) not in rows and (1, "cost_of_revenue", 2) not in rows
    assert (1, "cost_of_revenue", 4) not in rows
    assert rows[(2, "eps_basic", 1)] == ["never filed", 200, "remove record", None, None, True]


def test_a_blank_filed_only_under_another_name_the_clean_layer_did_not_read_is_kept_with_that_reason():
    q1, q2, q3, q4 = ENDS
    second, year = (q2 - timedelta(days=90), q2), (q1.replace(month=1, day=1), q4)
    facts = [
        # notes payable for the first quarter's last day, debt the company never showed agrees with its own figure
        (1, "us-gaap:NotesPayableCurrent", "USD", None, q1, 5e5),
        (1, "us-gaap:NotesPayableCurrent", "USD", None, q2, 0),  # a zero under it says nothing
        # ordinary dividends for the second quarter and the year, a part of the dividends at this company
        (1, "us-gaap:PaymentsOfOrdinaryDividends", "USD", *second, 2e5),
        (1, "us-gaap:PaymentsOfOrdinaryDividends", "USD", *year, 8e5),
        # sales of goods for the second quarter, a part of revenue at this company, and beside it a like name the
        # clean layer never reads
        (2, "us-gaap:SalesRevenueGoodsNet", "USD", *second, 4e5),
        (3, "us-gaap:SalesRevenueGoodsNet", "USD", *second, 4e5),
        (3, "acme:ProductNetSales", "USD", *second, 4e5),
        # a year of dividends the clean layer read, as only the annual report gives it
        (4, "us-gaap:PaymentsOfOrdinaryDividends", "USD", *year, 8e5),
    ]
    reported = [(4, "dividends_paid", *year, 8e5)]
    rows = _blanks({1: {}, 2: {("revenue", 2): None}, 3: {("revenue", 2): None}, 4: {}}, facts, reported)
    assert rows[(1, "current_debt", 1)] == ["other name", 222, "remove record", None, None, False]
    assert rows[(1, "dividends_paid", 2)] == ["other name", 210, "remove record", None, None, False]
    assert rows[(1, "dividends_paid", 4)] == ["other name", 210, "remove record", None, None, False]
    assert rows[(2, "revenue", 2)] == ["other name", 189, "remove record", None, None, False]
    # the like name may give it: faulty until looked at
    assert rows[(3, "revenue", 2)] == ["other name", 189, "look", None, "acme:ProductNetSales", False]
    # beyond the core, a zero under another name, or none, is expected, and so is a year only the annual report gives
    assert (1, "current_debt", 2) not in rows and (1, "current_debt", 3) not in rows
    assert (4, "dividends_paid", 4) not in rows


def test_a_like_name_looked_at_and_found_to_be_another_line_leaves_its_blank_to_the_other_rules():
    # A SPAC's payment for the shares its holders redeem is no buyback, and a broker's clearing fees are one kind of
    # revenue: neither is a like name to look at (ANOTHER_LINE). Blank buybacks, beyond the core figures, are
    # expected, and blank revenue is a record removed. An IFRS name has not been looked at yet
    second = (ENDS[1] - timedelta(days=90), ENDS[1])
    facts = [
        (1, "us-gaap:PaymentsForRepurchaseOfInitialPublicOffering", "USD", *second, 5e7),
        (2, "us-gaap:ClearingFeesRevenue", "USD", *second, 4e5),
        (3, "ifrs-full:ProfitLossAttributableToOrdinaryEquityHoldersOfParentEntity", "USD", *second, 3e5),
    ]
    rows = _blanks({1: {}, 2: {("revenue", 2): None}, 3: {("net_income", 2): None}}, facts)
    assert [key for key in rows if key[:2] == (1, "buybacks")] == []
    assert rows[(2, "revenue", 2)] == ["left out", 189, "remove record", None, None, False]
    ifrs = "ifrs-full:ProfitLossAttributableToOrdinaryEquityHoldersOfParentEntity"
    assert rows[(3, "net_income", 2)] == ["missing between", 77, "look", None, ifrs, False]


def test_a_like_name_dropped_over_all_companies_is_looked_at_where_it_agreed_with_the_company_s_own(monkeypatch):
    # NiSource's 10-Q for the quarter to 2011-09-30 gives net property, plant and equipment of 11,548.7 million only
    # under a utility's name for it. Over all companies that name agreed with the figure beside it on 264 of 1,289
    # dates, so it is dropped as another line; at NiSource it agreed on 17 of 18, so there it is the company's own
    monkeypatch.setattr(faulty, "SIMILAR_PAIRS", 3)
    q1, q2, q3, q4 = ENDS
    ppe, name = "property_plant_equipment", "us-gaap:PublicUtilitiesPropertyPlantAndEquipmentNet"
    facts = [
        (1, name, "USD", None, q1, 11_200e6),
        (1, name, "USD", None, q2, 11_300e6),
        (1, name, "USD", None, q3, 11_548.7e6),
        # another company files it as a part of its equipment
        *[(2, name, "USD", None, end, 4e6) for end in ENDS],
    ]
    rows = _blanks({1: {(ppe, 1): 11_200e6, (ppe, 2): 11_300e6}, 2: {(ppe, n): 9e6 for n in (1, 2, 3)}}, facts)
    assert rows[(1, ppe, 3)] == ["left out", 217, "look", None, name, False]
    # where it disagreed, the blank is expected, as a line the company leaves out beyond the core figures
    assert (2, ppe, 4) not in rows


def test_a_sum_only_the_annual_report_gives_is_looked_at_where_a_quarterly_report_gives_a_like_name():
    # 3M's 10-Qs for 2015 give its interest as interest and debt expense, 31, 35 and 38 million, and its annual report
    # gives the year's interest expense. Kept as only yearly, the three quarters went unlooked at
    q1, q2, q3, q4 = ENDS
    start = q1.replace(month=1, day=1)
    quarters = [(end - timedelta(days=days - 1), end) for end, days in zip(ENDS[:3], (91, 91, 92), strict=True)]
    name = "us-gaap:InterestAndDebtExpense"
    facts = [
        *[(1, name, "USD", s, e, v) for (s, e), v in zip(quarters, (31e6, 35e6, 38e6), strict=True)],
        (1, "us-gaap:InterestExpense", "USD", start, q4, 140e6),
    ]
    rows = _blanks({1: {}}, facts, [(1, "interest_expense", start, q4, 140e6)])
    looked = ["only yearly", 196, "look", None, name, False]
    assert [rows[(1, "interest_expense", n)] for n in (1, 2, 3)] == [looked] * 3
    assert (1, "interest_expense", 4) not in rows  # no like name for the fourth: still expected


def test_an_airline_s_inventory_line_fills_where_the_company_gives_no_inventory_of_its_own(tmp_path):
    # An airline's fuel, parts and supplies, all the inventory Delta files. Beside companies' own inventory it agreed
    # 77% of the time, short of 90%, so it only fills a date the company's own names leave blank
    airline = [("A1", None, "2024-03-31", 300), ("A2", None, "2024-06-30", 320), ("A4", None, "2024-12-31", 350)]
    names = {
        "Assets": {"units": {"USD": _entries([(accn, None, end, 1000) for accn, _, end, _ in airline])}},
        "AirlineRelatedInventoryNet": {"units": {"USD": _entries(airline)}},
    }

    def inventory(name, own):
        (tmp_path / name).mkdir()
        given = {"InventoryNet": {"units": {"USD": _entries(own)}}} if own else {}
        con = _warehouse(tmp_path / name, {"cik": 1, "facts": {"us-gaap": names | given}})
        found = con.execute("select inventory from clean.fundamentals order by quarter_end, version").fetchall()
        records = con.execute(
            "select quarter_end, found_by, action, ticket from clean.faulty_records where figure = 'inventory' "
            "order by all"
        ).fetchall()
        return [v for (v,) in found], records

    # a company that gives no inventory of its own reads it on every date, with no faulty record
    assert inventory("alone", []) == ([300, 320, 350], [])
    # United's own inventory beside it disagreed: the company test drops it from that filing on, and the company's own
    # figure stands. The quarter it filled before gets a version then with that figure emptied, and the quarter it
    # alone gives after stays blank, faulty, as one another name gives
    assert inventory("beside", [("A2", None, "2024-06-30", 310)]) == (
        [300, None, 310, None],
        [
            (date(2024, 3, 31), "emptied", "remove record", 215),
            (date(2024, 12, 31), "other name", "remove record", 215),
        ],
    )


def test_cost_of_revenue_blank_beside_revenue_and_gross_profit_is_kept_with_its_reason_or_expected():
    # revenue less gross profit disagreed with the cost the company filed beside them, so no fix fills its blanks
    disagreed = {
        ("gross_profit", 1): 4e5,
        ("cost_of_revenue", 1): 5e5,
        ("gross_profit", 2): 4e5,
        ("gross_profit", 3): 1e6,  # equal to revenue: no cost
        ("gross_profit", 4): 1.2e6,  # above revenue
    }
    second = (ENDS[1] - timedelta(days=90), ENDS[1])
    # the third company's annual report alone gives its cost: what revenue and gross profit show comes first
    year = (ENDS[0].replace(month=1, day=1), ENDS[3])
    facts = [
        (2, "acme:CostOfGoodsSoldProducts", "USD", *second, 6e5),
        (3, "us-gaap:CostOfRevenue", "USD", *year, 5e5),
    ]
    rows = _blanks({1: disagreed, 2: disagreed, 3: {("gross_profit", 4): 1.2e6}}, facts)
    assert rows[(1, "cost_of_revenue", 2)] == ["cost disagreed", 174, "remove record", None, None, False]
    assert (1, "cost_of_revenue", 3) not in rows
    assert rows[(1, "cost_of_revenue", 4)] == ["gross profit tops revenue", 174, "remove record", None, None, False]
    # a name like the cost's, filed for the quarter, may give it: faulty until looked at
    assert rows[(2, "cost_of_revenue", 2)] == [
        "cost disagreed",
        174,
        "look",
        None,
        "acme:CostOfGoodsSoldProducts",
        False,
    ]
    assert rows[(3, "cost_of_revenue", 4)] == ["gross profit tops revenue", 174, "remove record", None, None, False]
    assert {(cik, q) for cik, figure, q in rows if figure == "cost_of_revenue"} == {
        (1, 2),
        (1, 4),
        (2, 2),
        (2, 4),
        (3, 4),
    }


def test_a_quarter_whose_six_months_is_filed_with_no_months_before_is_a_year_to_date_whatever_its_year_shows():
    # capex for the six months and the year, and for no quarter: the year looks like the annual report's alone, but the
    # second quarter's report gave its six months, after a first quarter whose cash flow left capex out. The year so
    # far fills no capex (clean.ANCHORS), so the second quarter stays blank, and is kept
    q1, q2, _, q4 = ENDS
    start = q1.replace(month=1, day=1)
    capex = "us-gaap:PaymentsToAcquirePropertyPlantAndEquipment"
    facts = [(5, capex, "USD", start, q2, 2e5), (5, capex, "USD", start, q4, 5e5)]
    reported = [(5, "operating_cash_flow", start, q1, 1e6), (5, "capex", start, q2, 2e5), (5, "capex", start, q4, 5e5)]
    rows = _blanks({5: {}}, facts, reported)
    assert rows[(5, "capex", 2)] == ["year to date", 207, "remove record", None, None, False]
    # the other quarters are the company as it is: no quarterly report gave them
    assert [key for key in rows if key[1] == "capex"] == [(5, "capex", 2)]


def test_a_payment_after_a_quarter_whose_own_report_filed_no_cash_flow_is_a_record_removed():
    # the first quarter's cash flow came only in the second quarter's report: whether the first quarter's own report
    # left the buybacks out cannot be told, so the clean build leaves the second quarter blank (OWN_REPORT_DAYS), and no
    # fix fills it
    q1, q2, _, _ = ENDS
    start = q1.replace(month=1, day=1)
    facts = [(6, "us-gaap:PaymentsForRepurchaseOfCommonStock", "USD", start, q2, 5e5)]
    reported = [(6, "operating_cash_flow", start, q1, 1e6, q2), (6, "buybacks", start, q2, 5e5)]
    rows = _blanks({6: {}}, facts, reported)
    assert rows[(6, "buybacks", 2)] == ["year to date", 211, "remove record", None, None, False]


def test_a_fourth_quarter_whose_quarters_only_the_annual_report_gives_is_a_fourth_quarter_never_only_yearly():
    # FTE Networks filed no quarterly report for 2019: its annual report gave the year's cash from operations and its
    # first three quarters, and no nine months. The build works out no fourth quarter of a cash flow line from its
    # quarters alone (clean.CASH_FLOW_LINES), so it stays blank: faulty, as #111 counts it, not the company as it is
    q4 = ENDS[3]
    start = ENDS[0].replace(month=1, day=1)
    cash = "us-gaap:NetCashProvidedByUsedInOperatingActivities"
    quarters = [(end - timedelta(days=days - 1), end) for end, days in zip(ENDS[:3], (91, 91, 92), strict=True)]
    vals = (-1e6, -2e6, -3e6)
    facts = [
        *((7, cash, "USD", s, e, v) for (s, e), v in zip(quarters, vals, strict=True)),
        (7, cash, "USD", start, q4, -4e6),
    ]
    reported = [
        *((7, "operating_cash_flow", s, e, v, q4) for (s, e), v in zip(quarters, vals, strict=True)),
        (7, "operating_cash_flow", start, q4, -4e6),
    ]
    rows = _blanks({7: {("operating_cash_flow", n): None for n in range(1, 5)}}, facts, reported)
    assert rows[(7, "operating_cash_flow", 4)] == ["fourth quarter", 111, "remove record", None, None, False]


def test_a_count_emptied_in_one_version_is_kept_in_the_quarter_s_newest_while_its_blank_stands_there(tmp_path):
    # The second quarter's report gave its average count in thousands, a thousand times below the first quarter's: it is
    # emptied. Its amended report changed the revenue and gave no count, so the newest version still holds the blank,
    # and its record stands there too
    count = [("A1", "2024-01-01", "2024-03-31", 37_118_000), ("A2", "2024-04-01", "2024-06-30", 37_208)]
    revenue = [("A1", "2024-01-01", "2024-03-31", 100), ("A2", "2024-04-01", "2024-06-30", 110)]
    revenue += [("A5", "2024-04-01", "2024-06-30", 105)]
    facts = {
        "cik": 1,
        "facts": {
            "us-gaap": {
                "WeightedAverageNumberOfSharesOutstandingBasic": {"units": {"shares": _entries(count)}},
                "Revenues": {"units": {"USD": _entries(revenue)}},
            }
        },
    }
    con = _warehouse(tmp_path, facts)
    second = date(2024, 6, 30)
    assert con.execute(
        "select version, revenue, shares_basic_average from clean.fundamentals where quarter_end = ? order by version",
        [second],
    ).fetchall() == [(1, 110, None), (2, 105, None)]
    assert con.execute(
        "select version, found_by, ticket, action, val from clean.faulty_records "
        "where quarter_end = ? and figure = 'shares_basic_average' order by version",
        [second],
    ).fetchall() == [(1, "too small", 260, "remove record", 37_208), (2, "too small", 260, "remove record", 37_208)]


def test_a_filing_s_count_only_a_page_shows_in_thousands_is_corrected_where_the_filings_kept_it(
    tmp_path, pages_of_2024
):
    # Provectus's report for its first quarter of 2011 printed a loss of 5.0 million dollars beside an EPS of -0.05, 100
    # million shares, and an average count of 97,991,375. An annual report two years on gave that quarter's count as
    # 97,991, in thousands. Nothing in the filings shows it too small, so their build kept it. The page's EPS beside its
    # net income shows the factor, and the count is corrected from the annual report's version on
    count = [("A4", "2024-01-01", "2024-03-31", 97_991)]
    facts = {
        "cik": 1,
        "facts": {"us-gaap": {"WeightedAverageNumberOfSharesOutstandingBasic": {"units": {"shares": _entries(count)}}}},
    }
    con = _warehouse(tmp_path, facts)
    first = date(2024, 3, 31)

    def counts():
        return con.execute(
            "select version, shares_basic_average from clean.fundamentals where quarter_end = ? order by version",
            [first],
        ).fetchall()

    assert counts() == [(1, 97_991)]
    page = [("net_income", "2024-03-31", 91, -5_004_494), ("eps_basic", "2024-03-31", 91, -0.05)]
    _page_figures(con, "A1", [*page, ("shares_basic_average", "2024-03-31", 91, 97_991_375)])
    clean.build(con)
    assert counts() == [(1, 97_991_375), (2, 97_991_000)]
    # corrected, it is no longer wrong: no record
    assert con.execute(
        "select count(*) from clean.faulty_records where figure = 'shares_basic_average'"
    ).fetchone() == (0,)


def test_a_wrong_figure_is_emptied_in_the_numbers_and_kept_with_its_value(tmp_path):
    rows = [
        ("A1", "2024-01-01", "2024-03-31", 1e6),
        ("A2", "2024-04-01", "2024-06-30", 2e6),
        ("A5", "2024-04-01", "2024-06-30", -1.98e6),
    ]
    con = _warehouse(tmp_path, {"cik": 1, "facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": _entries(rows)}}}}})
    second = date(2024, 6, 30)
    assert con.execute(
        "select version, net_income from clean.fundamentals where quarter_end = ? order by version", [second]
    ).fetchall() == [(1, 2e6), (2, None)]
    assert con.execute(
        "select version, found_by, ticket, action, val from clean.faulty_records "
        "where quarter_end = ? and figure = 'net_income'",
        [second],
    ).fetchall() == [(2, "sign turned", 75, "remove record", -1.98e6)]


def test_a_wrong_figure_whose_version_the_pages_left_the_same_as_the_one_before_is_kept_in_that_one(
    tmp_path, pages_of_2024
):
    # The second quarter's report printed its total assets only on its page. Its amended report gave the same total
    # assets in the SEC's tables, and its shares as 0, which is emptied. Once the page fills, the amended report's
    # version changes nothing and is dropped. The count stays blank, and its record stands in the version before
    second = "2024-06-30"
    facts = {
        "cik": 1,
        "facts": {
            "us-gaap": {
                "Assets": {"units": {"USD": _entries([("A5", None, second, 1000)])}},
                "CommonStockSharesOutstanding": {"units": {"shares": _entries([("A5", None, second, 0)])}},
            }
        },
    }
    con = _warehouse(tmp_path, facts)
    _page_figures(con, "A2", [("total_assets", second, 0, 1000)])
    clean.build(con)
    q2 = date(2024, 6, 30)
    assert con.execute(
        "select version, total_assets, shares from clean.fundamentals where quarter_end = ?", [q2]
    ).fetchall() == [(1, 1000, None)]
    assert con.execute(
        "select version, public_at::date, found_by, action, val from clean.faulty_records "
        "where quarter_end = ? and figure = 'shares'",
        [q2],
    ).fetchall() == [(1, date(2025, 3, 1), "not above zero", "remove record", 0)]


def test_a_share_count_at_or_below_zero_is_emptied():
    q1 = ENDS[0]
    values = [
        (1, "shares_basic_average", q1, _public(q1), 0.0),
        (1, "shares_diluted_average", q1, _public(q1), -5.0),
        (1, "shares", q1, _public(q1), 0.0),
        (2, "shares_basic_average", q1, _public(q1), 100.0),
    ]
    con = _con(values)
    faulty.leave_out_wrong(con)
    assert con.execute("select cik, concept, found_by from wrong_figures order by all").fetchall() == [
        (1, "shares", "not above zero"),
        (1, "shares_basic_average", "not above zero"),
        (1, "shares_diluted_average", "not above zero"),
    ]
    assert con.execute("select cik, concept, val from kept_values order by all").fetchall() == [
        (1, "shares", None),
        (1, "shares_basic_average", None),
        (1, "shares_diluted_average", None),
        (2, "shares_basic_average", 100.0),
    ]
    assert faulty.ticket("not above zero", "shares_diluted_average") == 251


def _too_small(values, eps=(), facts=(), filings=()):
    """The too small rows of wrong_figures (cik, figure, quarter end, public_at, factor), and the share counts and EPS
    kept_values holds, from these clean.quarter_values rows and these EPS a filing gives for their quarter (cik,
    figure, quarter end, val), each filed in its quarter's own report. And these rows of the SEC's tables: facts
    (cik, taxonomy:tag, start, end, val, accn) and filings (cik, accn, public_at, form)."""
    values = [*values, *((cik, figure, end, _public(end), val) for cik, figure, end, val in eps)]
    reported = [(cik, figure, end - timedelta(days=90), end, val) for cik, figure, end, val in eps]
    con = _con(values, reported=reported)
    for cik, name, start, end, val, accn in facts:
        con.execute(
            "insert into raw.sec_facts values (?, ?, ?, 'USD/shares', ?, ?, ?, ?)",
            [cik, *name.split(":"), start, end, val, accn],
        )
    for cik, accn, at, form in filings:
        con.execute("insert into raw.sec_filings values (?, ?, ?, ?)", [cik, accn, at.isoformat(), form])
    faulty.leave_out_wrong(con)
    wrong = con.execute(
        "select cik, concept, q_end, public_at::date, factor from wrong_figures where found_by = 'too small' "
        "order by all"
    ).fetchall()
    kept = con.execute(
        "select cik, concept, q_end, public_at::date, val from kept_values where concept like 'shares%' "
        "or concept like 'eps%' order by all"
    ).fetchall()
    return wrong, kept


def test_a_share_count_its_eps_shows_in_thousands_or_millions_is_corrected_by_that_factor():
    # Hub Group's report for its third quarter of 2010 gave its average counts in thousands, Dollar Tree's reports
    # for 2010 in millions: their net income over their EPS is a thousand or a million times the count. LogicMark's
    # counts after its reverse split of 1 for 750 are far below its quarter before, but its EPS bears them out
    q3, q4 = ENDS[2:]
    at = _public(q4)
    values = [
        (1, "net_income", q4, at, 12.617e6),
        (1, "shares_basic_average", q4, at, 37_118.0),
        (1, "shares_diluted_average", q4, at, 37_288.0),
        (2, "net_income", q4, at, 1.2e8),
        (2, "shares_basic_average", q4, at, 127.5),
        (2, "shares_diluted_average", q4, at, 128.25),
        (3, "shares_basic_average", q3, _public(q3), 7_995_555.0),
        (3, "net_income", q4, at, -1_518_805.0),
        (3, "shares_basic_average", q4, at, 427.0),
        (3, "shares_diluted_average", q4, at, 427.0),
    ]
    eps = [(1, "eps_basic", q4, 0.34), (1, "eps_diluted", q4, 0.34), (2, "eps_basic", q4, 0.95)]
    eps += [(2, "eps_diluted", q4, 0.94), (3, "eps_basic", q4, -3_732.56), (3, "eps_diluted", q4, -3_732.56)]
    wrong, kept = _too_small(values, eps)
    assert wrong == [
        (1, "shares_basic_average", q4, at.date(), 1e3),
        (1, "shares_diluted_average", q4, at.date(), 1e3),
        (2, "shares_basic_average", q4, at.date(), 1e6),
        (2, "shares_diluted_average", q4, at.date(), 1e6),
    ]
    counts = [(cik, figure, end, val) for cik, figure, end, _, val in kept if figure.startswith("shares")]
    assert counts == [
        (1, "shares_basic_average", q4, 37_118_000.0),
        (1, "shares_diluted_average", q4, 37_288_000.0),
        (2, "shares_basic_average", q4, 127_500_000.0),
        (2, "shares_diluted_average", q4, 128_250_000.0),
        (3, "shares_basic_average", q3, 7_995_555.0),
        (3, "shares_basic_average", q4, 427.0),
        (3, "shares_diluted_average", q4, 427.0),
    ]
    assert faulty.ticket("too small", "shares") == faulty.ticket("too small", "eps_basic") == 260


def _off_scale(eps, income=29e6, count=100e6, shares=None, later=None):
    """A quarter's basic EPS as each quarterly report in turn gave it, a year apart, beside this net income and average
    count: what the check on its scale finds, as (val, factor), and the EPS kept_values holds. shares: the company's
    shares outstanding a year on. later: the dates of the reports after the quarter's own, when not a year apart."""
    end, later = ENDS[0], later or [date(2025 + i, 3, 31) for i in range(len(eps) - 1)]
    values = [(1, "net_income", end, _public(end), income)]
    if count is not None:
        values.append((1, "shares_basic_average", end, _public(end), count))
    if shares is not None:
        values.append((1, "shares", later[0] if later else end, _public(later[0] if later else end), shares))
    start = end - timedelta(days=90)
    reported = []
    for report, val in zip([end, *later], eps, strict=True):
        values.append((1, "eps_basic", end, _public(report), val))
        reported.append((1, "eps_basic", start, end, val, report))
    con = _con(values, reported=reported)
    faulty.leave_out_wrong(con)
    found = "select val, factor from wrong_figures where found_by = 'EPS off scale' order by public_at"
    kept = "select val from kept_values where concept = 'eps_basic' order by public_at"
    return con.execute(found).fetchall(), [val for (val,) in con.execute(kept).fetchall()]


@pytest.mark.parametrize(
    "first, later, factor, count",
    [
        (0.29, 29.0, 1 / 100, 100e6),  # in cents, as Ultralife's 14.0 for 0.14
        (0.29, 0.0029, 100, 100e6),  # a hundredth, as Aircastle's 0.0034 for 0.34
        (0.29, 290.0, 1 / 1e3, 100e9),  # beside a count a thousand times too big, as Amyris's
        (0.28, 290.0, 1 / 1e3, 100e6),  # the earlier one a cent off, as Thermo Fisher's 520,000 after 0.53
        (0.28, 290_000.0, 1 / 1e6, 100e6),
        (0.28, 289.42, 1 / 1e3, 100e6),  # worked out finer than printed, as Geeknet's -389.42
    ],
)
def test_an_eps_off_scale_is_corrected_where_an_earlier_filing_gave_the_figure(first, later, factor, count):
    found, kept = _off_scale([first, later], count=count)
    assert found == [(later, pytest.approx(factor))]
    assert kept == [first, pytest.approx(later * factor)]


@pytest.mark.parametrize(
    "eps",
    [
        290_000.0,  # Halliburton's 0.29, tagged in millions
        290.0,
        29.0,
        0.0029,
        100e6,  # the share count itself
    ],
)
def test_an_eps_off_scale_that_no_earlier_filing_shows_is_emptied(eps):
    assert _off_scale([eps]) == ([(eps, None)], [None])
    # a later filing's right one stands, and the version before it stays empty: nothing showed the figure by then
    assert _off_scale([eps, 0.29]) == ([(eps, None)], [None, 0.29])


def test_an_eps_that_is_the_share_count_is_found_by_the_shares_outstanding_before_a_filing_gives_the_count():
    # United States Antimony's 10-Q for March 2021 gave 92,711,336 as its EPS and no average count of its own
    assert _off_scale([92_711_336.0], count=None, shares=106e6) == ([(92_711_336.0, None)], [None])
    assert _off_scale([92_711_336.0], count=None) == ([], [92_711_336.0])  # nothing shows it


@pytest.mark.parametrize(
    "eps, count, shares",
    [
        ([0.29], 100e6, None),  # it meets net income
        ([0.29, 28.89], 100e6, 100e6),  # uneven: on the shares of after a reverse split, as Interpace's -29.89
        ([0.29, 29.0], 100e6, 1.1e6),  # a whole number by chance, but the shares show the split, as Guardion's
        ([6.42], 45e9, None),  # its count is a thousand times too big, as Twist's beside -6.42
        ([0.01], 0.3e6, None),  # a cent: no figure in cents read as dollars
        ([0.001], 145e6, None),  # a hundred times it is 0.10, nowhere near net income over the count, 0.20
    ],
)
def test_an_eps_a_split_or_a_wrong_count_explains_stands(eps, count, shares):
    assert _off_scale(eps, count=count, shares=shares) == ([], eps)


@pytest.mark.parametrize("later", [290.0, 290_000.0, 100e6])
def test_an_eps_a_thousand_times_off_after_a_right_one_is_left_to_the_fix_that_lets_the_right_one_stand(later):
    # REX American's 2,890 after 2.89: a later report's EPS that does not fit, #297's
    assert _off_scale([0.29, later]) == ([], [0.29, later])


def test_an_eps_a_quarterly_report_gives_for_an_earlier_quarter_of_its_own_year_is_emptied_never_corrected():
    # Catalent's 10-Q for March 2023 gave its quarter to December 2022 as 440,000, in the page's hidden data alone. Its
    # 10-Q for that quarter printed 0.45, and so did the one a year on: no page prints 0.44
    eps = [0.45, 440_000.0]
    assert _off_scale(eps, income=80e6, count=181e6, later=[ENDS[1]]) == ([(440_000.0, None)], [0.45, None])
    # the same figure in the report a year on, which prints that quarter, is corrected
    found, kept = _off_scale(eps, income=80e6, count=181e6)
    assert found == [(440_000.0, pytest.approx(1e-6))]
    assert kept == [0.45, pytest.approx(0.44)]


def test_an_eps_off_scale_counts_under_its_ticket():
    assert faulty.ticket("EPS off scale", "eps_basic") == faulty.ticket("EPS off scale", "eps_diluted") == 309


def test_an_eps_a_filing_gave_only_from_continuing_operations_judges_a_share_count_once_its_own_names_give_it():
    # #323 fills a quarter's EPS from continuing operations, and changes no share count: the count judged beside it
    # is judged as before. A company whose own report gave its EPS only so, beside a count in thousands, keeps that
    # count. Another's count in thousands in its next year's report is corrected there, where that report gave the
    # same EPS under its own name: before #323 it was the first EPS of the quarter
    q4 = ENDS[3]
    at, later = _public(q4), _public(q4) + timedelta(days=365)
    start = q4 - timedelta(days=90)
    continuing = "us-gaap:IncomeLossFromContinuingOperationsPerBasicShare"
    values = [
        (1, "net_income", q4, at, 12.617e6),
        (1, "shares_basic_average", q4, at, 37_118.0),
        (2, "net_income", q4, at, -2_826_000.0),
        (2, "shares_basic_average", q4, at, 143_685_000.0),
        (2, "shares_basic_average", q4, later, 143_685.0),
    ]
    facts = [
        (1, continuing, start, q4, 0.34, f"1-{q4}"),
        (2, continuing, start, q4, -0.02, f"2-{q4}"),
        (2, "us-gaap:EarningsPerShareBasic", start, q4, -0.02, "2-later"),
    ]
    wrong, kept = _too_small(
        values, [(1, "eps_basic", q4, 0.34), (2, "eps_basic", q4, -0.02)], facts, [(2, "2-later", later, "10-Q")]
    )
    assert wrong == [(2, "shares_basic_average", q4, later.date(), 1e3)]
    counts = [(cik, day, val) for cik, figure, end, day, val in kept if figure == "shares_basic_average"]
    assert counts == [(1, at.date(), 37_118.0), (2, at.date(), 143_685_000.0), (2, later.date(), 143_685_000.0)]


def test_a_share_count_with_no_eps_far_below_its_quarter_before_is_emptied_with_the_eps_worked_out_over_it():
    # Hub Group's fourth quarter of 2021: no filing gives its own EPS, and its count worked out from its year in
    # thousands is a thousand times below its third quarter's, as that quarter's EPS corrects it. The count and the EPS
    # over it are emptied, until a later version of the count is whole again
    q3, q4 = ENDS[2:]
    first, later = _public(q4), _public(q4) + timedelta(days=365)
    values = [
        (1, "net_income", q3, _public(q3), 12.617e6),
        (1, "shares_basic_average", q3, _public(q3), 37_118.0),
        (1, "net_income", q4, first, 12.552e6),
        (1, "shares_basic_average", q4, first, 37_208.25),
        (1, "eps_basic", q4, first, 12.552e6 / 37_208.25),
        (1, "shares_basic_average", q4, later, 37_208_250.0),
        (1, "eps_basic", q4, later, 12.552e6 / 37_208_250),
        # a subsidiary's 1,000 shares, the same as its quarter before
        (2, "shares_basic_average", q3, _public(q3), 1_000.0),
        (2, "shares_basic_average", q4, first, 1_000.0),
        # a count a thousand times below its quarter before, beside shares outstanding near it: a reverse split
        (3, "shares_basic_average", q3, _public(q3), 5e7),
        (3, "shares_basic_average", q4, first, 5e4),
        (3, "shares", q4, first, 5.01e4),
    ]
    wrong, kept = _too_small(values, [(1, "eps_basic", q3, 0.34)])
    assert wrong == [
        (1, "eps_basic", q4, first.date(), None),
        (1, "shares_basic_average", q3, _public(q3).date(), 1e3),
        (1, "shares_basic_average", q4, first.date(), None),
    ]
    fourth = [(figure, day, val) for cik, figure, end, day, val in kept if cik == 1 and end == q4]
    assert fourth == [
        ("eps_basic", first.date(), None),
        ("eps_basic", later.date(), 12.552e6 / 37_208_250),
        ("shares_basic_average", first.date(), None),
        ("shares_basic_average", later.date(), 37_208_250.0),
    ]
    assert [val for cik, *_, val in kept if cik != 1] == [1_000.0, 1_000.0, 5.01e4, 5e7, 5e4]
