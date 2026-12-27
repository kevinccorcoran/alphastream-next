"""Reading the core figures from an old report's printed page."""

from datetime import date

from engine import old_pages

# Small pages shaped like the reports read on 2026-12-23 and 2026-12-24


def _table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


def _statement(title, unit, *rows):
    return f"<p>ACME CORP</p><p>{title}</p><p>{unit}</p>" + _table(*rows)


def _figures(page, form, report_date, *more):
    found = old_pages.read([page, *more], form, report_date)
    return {(f.figure, f.end, f.days): f.val for f in found}


QUARTER_HEADS = (
    ["", "Three Months Ended", "", "Nine Months Ended", ""],
    ["", "September 30,", "", "September 30,", ""],
    ["", "2008", "2007", "2008", "2007"],
)

INCOME_10Q = _statement(
    "CONSOLIDATED STATEMENTS OF OPERATIONS",
    "(In thousands, except per share data)",
    *QUARTER_HEADS,
    ["Total revenue", "$ 15,061", "$ 13,762", "$ 44,421", "$ 37,946"],
    ["Income before income taxes", "5,895", "5,575", "17,136", "15,246"],
    ["Net income", "$ 4,373", "$ 4,289", "$ 12,866", "$ 11,535"],
    ["Earnings per share:", "", "", "", ""],
    ["Basic", "$ 0.49", "$ 0.46", "$ 1.43", "$ 1.23"],
    ["Diluted", "$ 0.48", "$ 0.45", "$ 1.42", "$ 1.21"],
    ["Weighted average shares outstanding:", "", "", "", ""],
    ["Basic", "8,961", "9,346", "8,980", "9,385"],
    ["Diluted", "9,047", "9,454", "9,061", "9,517"],
)

Q3, YTD = (date(2008, 9, 30), 91), (date(2008, 9, 30), 274)


def test_a_quarterly_report_gives_the_quarter_and_the_year_to_date_in_whole_units():
    got = _figures(INCOME_10Q, "10-Q", date(2008, 9, 30))
    assert got[("revenue", *Q3)] == 15_061_000
    assert got[("revenue", *YTD)] == 44_421_000
    assert got[("net_income", *Q3)] == 4_373_000
    assert got[("pretax_income", *YTD)] == 17_136_000
    assert got[("eps_basic", *Q3)] == 0.49
    assert got[("eps_diluted", *YTD)] == 1.42
    # "except per share data" leaves the share counts in thousands: net income over earnings per share says so
    assert got[("shares_basic_average", *Q3)] == 8_961_000
    assert ("revenue", date(2007, 9, 30), 91) not in got  # last year's columns are not this report's


def test_columns_are_read_by_their_headings_not_their_place():
    # Mega Matrix printed the nine months before the three months, and last year before this year
    page = (
        "<p>STATEMENTS OF OPERATIONS</p><table>"
        "<tr><td></td><td colspan=4>Nine Months Ended September 30,</td>"
        "<td colspan=4>Three Months Ended September 30,</td></tr>"
        "<tr><td></td><td colspan=2>2005</td><td colspan=2>2006</td><td colspan=2>2005</td><td colspan=2>2006</td></tr>"
        "<tr><td>Net loss</td><td>(1,200</td><td>)</td><td>(2,500</td><td>)</td><td>(300</td><td>)</td>"
        "<td>(900</td><td>)</td></tr></table>"
    )
    got = _figures(page, "10-Q", date(2006, 9, 30))
    assert got[("net_income", date(2006, 9, 30), 274)] == -2_500
    assert got[("net_income", date(2006, 9, 30), 91)] == -900


def test_a_bracket_closed_in_the_next_cell_is_a_loss():
    page = _statement(
        "CONSOLIDATED STATEMENTS OF OPERATIONS",
        "(In thousands)",
        ["", "Year Ended December 31,", ""],
        ["", "2009", "2008"],
        ["Revenues", "$ 1,000", "$ 900"],
        ["Loss before income taxes", "(8,257", ")", "(1,187", ")"],
        ["Net loss", "$ (8,300", ")", "$ (1,200", ")"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    assert got[("pretax_income", date(2009, 12, 31), 365)] == -8_257_000
    assert got[("net_income", date(2009, 12, 31), 365)] == -8_300_000


def test_statements_in_an_annual_report_exhibit_are_read():
    main = "<p>Item 8. Financial Statements</p><p>Incorporated by reference to the Annual Report (Exhibit 13).</p>"
    exhibit = _statement(
        "CONSOLIDATED STATEMENTS OF INCOME",
        "(Dollars in millions)",
        ["", "2007", "2006", "2005"],
        ["Net sales", "$ 2,289.5", "$ 2,110.9", "$ 1,970.1"],
        ["Earnings before income taxes", "175.2", "158.1", "141.0"],
        ["Net earnings", "$ 112.0", "$ 102.3", "$ 89.4"],
    )
    got = _figures(main, "10-K", date(2007, 12, 31), exhibit)
    assert got[("revenue", date(2007, 12, 31), 365)] == 2_289_500_000
    assert got[("net_income", date(2007, 12, 31), 365)] == 112_000_000


def test_a_restated_column_beside_this_years_does_not_move_it():
    # Flux marked its prior year "(Restated)": this year's column is still the one read
    page = _statement(
        "CONSOLIDATED STATEMENTS OF OPERATIONS",
        "(In thousands)",
        ["", "Year Ended December 31,", ""],
        ["", "2006", "2005"],
        ["", "", "(Restated)"],
        ["Revenue", "4,100", "3,000"],
        ["Net loss", "(700", ")", "(1,900", ")"],
    )
    got = _figures(page, "10-K", date(2006, 12, 31))
    assert got[("net_income", date(2006, 12, 31), 365)] == -700_000


def test_a_52_week_year_is_a_year():
    page = _statement(
        "CONSOLIDATED STATEMENTS OF EARNINGS",
        "(In thousands)",
        ["", "52 Weeks Ended", "53 Weeks Ended"],
        ["", "December 27, 2008", "December 29, 2007"],
        ["Net sales", "$ 1,971,680", "$ 1,880,710"],
        ["Net earnings", "$ 131,288", "$ 94,724"],
    )
    got = _figures(page, "10-K", date(2008, 12, 27))
    assert got[("net_income", date(2008, 12, 27), 364)] == 131_288_000


BALANCE = _statement(
    "CONSOLIDATED BALANCE SHEETS",
    "(In millions)",
    ["", "September 30, 2008", "June 30, 2008"],
    ["Cash and equivalents", "$ 10,337", "$ 10,339"],
    ["Total assets", "$ 66,224", "$ 72,793"],
    ["Total current liabilities", "$ 21,370", "$ 29,886"],
    ["Long-term liabilities", "10,153", "6,621"],
    ["Commitments and contingencies", "", ""],
    ["Stockholders' equity:", "", ""],
    ["Common stock and paid-in capital", "62,591", "62,849"],
    ["Retained deficit", "(27,890", ")", "(26,563", ")"],
    ["Total stockholders' equity", "34,701", "36,286"],
    ["Total liabilities and stockholders' equity", "$ 66,224", "$ 72,793"],
)


def test_total_liabilities_with_no_line_of_its_own_is_the_bottom_line_less_equity():
    # Microsoft printed no total liabilities: 66,224 less 34,701
    got = _figures(BALANCE, "10-Q", date(2008, 9, 30))
    end = date(2008, 9, 30)
    assert got[("total_assets", end, 0)] == 66_224_000_000
    assert got[("equity", end, 0)] == 34_701_000_000
    assert got[("total_liabilities", end, 0)] == 31_523_000_000
    assert got[("retained_earnings", end, 0)] == -27_890_000_000
    assert got[("cash", end, 0)] == 10_337_000_000


def test_retained_earnings_by_a_name_learned_later_is_read_where_the_page_prints_no_other():
    # Microsoft's quarters of 2006 to 2008 named its line with the other comprehensive income it holds, as its data
    # files of 2009 and 2010 give its retained earnings
    named = BALANCE.replace(
        "Retained deficit<", "Retained deficit, including accumulated other comprehensive income of $1,364 and $1,229<"
    )
    found = {f.figure: f for f in old_pages.read([named], "10-Q", date(2008, 9, 30)) if f.end == date(2008, 9, 30)}
    assert found["retained_earnings"].val == -27_890_000_000
    assert found["retained_earnings"].how == old_pages.LATER_NAME
    assert found["equity"].how == "equity"
    # a deficit printed with no brackets is one by its name
    staged = BALANCE.replace("Retained deficit<", "Deficit accumulated during the exploration stage<").replace(
        "(27,890</td><td>)", "27,890</td><td>"
    )
    assert _figures(staged, "10-Q", date(2008, 9, 30))[("retained_earnings", date(2008, 9, 30), 0)] == -27_890_000_000
    # a name the reader knew first is read as before
    assert {f.how for f in old_pages.read([BALANCE], "10-Q", date(2008, 9, 30)) if f.figure == "retained_earnings"} == {
        "retained_earnings"
    }


def test_a_line_by_a_name_learned_later_beside_another_part_gives_no_retained_earnings():
    # a deficit before the exploration stage and one during it: neither line alone is the company's
    parts = BALANCE.replace(
        "<tr><td>Retained deficit</td>",
        "<tr><td>Deficit accumulated prior to the exploration stage</td><td>(1,000</td><td>)</td><td>(1,000</td><td>)"
        "</td></tr><tr><td>Deficit accumulated during the exploration stage</td>",
    ).replace("(27,890</td>", "(26,890</td>")
    got = _figures(parts, "10-Q", date(2008, 9, 30))
    assert ("retained_earnings", date(2008, 9, 30), 0) not in got
    assert got[("equity", date(2008, 9, 30), 0)] == 34_701_000_000
    # Arbitron's retained earnings were its earnings since its spin-off less what it paid its parent before
    spun = BALANCE.replace(
        "<tr><td>Retained deficit</td>",
        "<tr><td>Net distributions to parent prior to March 30, 2001 spin-off</td><td>(1,000</td><td>)</td>"
        "<td>(1,000</td><td>)</td></tr><tr><td>Retained earnings subsequent to spin-off</td>",
    ).replace("(27,890</td>", "(26,890</td>")
    assert ("retained_earnings", date(2008, 9, 30), 0) not in _figures(spun, "10-Q", date(2008, 9, 30))


def test_a_balance_sheet_that_does_not_balance_gives_nothing():
    page = BALANCE.replace("$ 66,224</td><td>$ 72,793</td></tr></table>", "$ 66,000</td><td>$ 72,793</td></tr></table>")
    got = _figures(page, "10-Q", date(2008, 9, 30))
    assert not [k for k in got if k[2] == 0]


def test_net_income_is_the_owners_share_after_a_noncontrolling_line():
    page = _statement(
        "CONSOLIDATED STATEMENTS OF INCOME",
        "(In millions)",
        ["", "2009", "2008"],
        ["Revenues", "6,205", "6,821"],
        ["Income before income taxes", "351", "460"],
        ["Net income", "235", "310"],
        ["Less: net income attributable to noncontrolling interests", "11", "14"],
        ["Net income attributable to CMS Energy", "224", "296"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    assert got[("net_income", date(2009, 12, 31), 365)] == 224_000_000


def test_two_revenue_lines_and_no_total_give_no_revenue():
    page = _statement(
        "CONSOLIDATED STATEMENTS OF OPERATIONS",
        "(In thousands)",
        ["", "2009", "2008"],
        ["Product revenue", "5,000", "4,000"],
        ["Service revenue", "2,000", "1,500"],
        ["Net income", "800", "600"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    assert ("revenue", date(2009, 12, 31), 365) not in got
    assert got[("net_income", date(2009, 12, 31), 365)] == 800_000


def test_shares_outstanding_come_from_the_common_stock_line_at_the_balance_sheet_date():
    assert old_pages.outstanding_counts(
        "Common stock, $0.001 par value, 75,000,000 shares authorized, 3,978,348 and 3,620,000 shares issued and "
        "outstanding at June 30, 2010 and December 31, 2009, respectively"
    ) == [(3_978_348, date(2010, 6, 30), None), (3_620_000, date(2009, 12, 31), None)]
    # issued counts are not outstanding counts
    assert [
        n
        for n, _, _ in old_pages.outstanding_counts(
            "Common stock, $0.01 par value, 200,000,000 shares authorized, 14,373,185 issued and 14,349,635 outstanding "
            "at September 30, 2016 and 13,572,989 issued and 13,566,050 outstanding at December 31, 2015"
        )
    ] == [14_349_635, 13_566_050]
    assert old_pages.outstanding_counts("Class A common stock, 1,000 shares outstanding") == []


def test_a_page_from_before_a_rename_or_a_shell_change_may_be_another_company():
    # InVivo Therapeutics: its third quarter of 2010 page is Design Source's, renamed on 2010-10-05
    assert old_pages.another_company(date(2010, 9, 30), date(2011, 8, 15), [date(2010, 10, 5)], [])
    # Summer Energy: renamed in 2012, after its first data file: the later reports keep Castwell Precast's history
    assert not old_pages.another_company(date(2010, 6, 30), date(2011, 8, 15), [date(2012, 3, 30)], [])
    assert old_pages.another_company(date(2010, 6, 30), date(2011, 8, 15), [], [date(2011, 1, 10)])


def test_share_counts_with_no_earnings_per_share_to_settle_their_unit_are_left_blank():
    # Parlux printed its dollars in thousands and its share counts whole. With no earnings per share, nothing says which
    page = _statement(
        "CONSOLIDATED STATEMENTS OF OPERATIONS",
        "(In thousands, except per share data)",
        ["", "Three Months Ended June 30,", ""],
        ["", "2010 (a)", "2009 (a)"],
        ["Net sales", "$ 30,532", "$ 31,113"],
        ["Income before income taxes", "380", "1,511"],
        ["Net income", "$ 232", "$ 937"],
        ["Basic", "$ 0.00", "$ 0.05"],
        ["Weighted average number of shares outstanding:", "", ""],
        ["Basic", "20,475,801", "20,343,005"],
    )
    got = _figures(page, "10-Q", date(2010, 6, 30))
    quarter = (date(2010, 6, 30), 91)
    assert got[("net_income", *quarter)] == 232_000  # a year with a footnote mark still heads its column
    assert ("shares_basic_average", *quarter) not in got


DEC_2009 = (date(2009, 12, 31), 0)


def test_add_000_is_thousands():
    # Martin Marietta heads its statements of 2009 "(add 000)": its balance sheet "Assets (add 000)"
    page = "<p>CONSOLIDATED BALANCE SHEETS at December 31</p>" + _table(
        ["Assets (add 000)", "2009", "2008"],
        ["Cash and cash equivalents", "$ 263,591", "$ 37,794"],
        ["Total Current Assets", "856,860", "665,031"],
        ["Total Assets", "$ 3,239,283", "$ 3,032,502"],
        ["Liabilities and Equity (add 000, except parenthetical share data)", "", ""],
        ["Total Current Liabilities", "373,553", "348,639"],
        ["Total Liabilities", "1,832,872", "1,965,242"],
        ["Retained earnings", "1,058,698", "1,044,417"],
        ["Total Shareholders' Equity", "1,365,240", "1,021,704"],
        ["Noncontrolling interests", "41,171", "45,556"],
        ["Total Equity", "1,406,411", "1,067,260"],
        ["Total Liabilities and Equity", "$ 3,239,283", "$ 3,032,502"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    assert got[("total_assets", *DEC_2009)] == 3_239_283_000
    assert got[("cash", *DEC_2009)] == 263_591_000


AVISTA_BALANCE = (
    ["", "2006", "2005"],
    ["Cash and cash equivalents", "$ 28,242", "$ 25,917"],
    ["Total current assets", "1,032,274", "1,770,368"],
    ["Total assets", "$4,056,508", "$4,948,494"],
    ["Total current liabilities", "945,209", "1,729,888"],
    ["Total liabilities", "3,139,662", "4,177,366"],
    ["Retained earnings", "219,192", "173,829"],
    ["Total stockholders' equity", "916,846", "771,128"],
    ["Total liabilities and stockholders' equity", "$4,056,508", "$4,948,494"],
)


def test_a_unit_below_a_title_set_in_a_table_of_its_own_is_the_statements_unit():
    # Avista sets its balance sheet's title in a table of its own, then "Dollars in thousands" above the figures
    page = (
        _table(["CONSOLIDATED BALANCE SHEETS"], ["Avista Corporation"])
        + "<p>As of December 31</p><p>Dollars in thousands</p>"
        + _table(*AVISTA_BALANCE)
    )
    got = _figures(page, "10-K", date(2006, 12, 31))
    assert got[("total_assets", date(2006, 12, 31), 0)] == 4_056_508_000


def test_a_unit_above_the_figures_counts_when_the_title_reads_as_none():
    # Knoll prints its title of March 2011 "BALANCE SH EETS", which reads as no title: the statement starts at the
    # table of contents above it, and its unit is in the lines just above its figures
    page = (
        "<p>KNOLL, INC.</p><p>TABLE OF CONTENTS FOR FORM 10-Q</p>"
        + _table(
            ["Item", "Page"],
            ["PART I — FINANCIAL INFORMATION", ""],
            ["1. Condensed Consolidated Financial Statements:", ""],
            ["Condensed Consolidated Balance Sheets at March 31, 2011 and December 31, 2010", "3"],
            ["Condensed Consolidated Statements of Operations for the three months ended March 31, 2011 and 2010", "4"],
        )
        + "<p>KNOLL, INC.</p><p>CONDENSED CONSOLIDATED BALANCE SH EETS</p><p>(Unaudited)</p>"
        "<p>(in thousands, except share and per share data)</p>"
        + _table(
            ["", "March 31, 2011", "December 31, 2010"],
            ["Cash and cash equivalents", "$ 4,590", "$ 26,935"],
            ["Total current assets", "257,049", "261,160"],
            ["Total Assets", "$ 682,450", "$ 687,432"],
            ["Total current liabilities", "170,598", "191,918"],
            ["Total liabilities", "540,918", "561,046"],
            ["Retained earnings", "121,322", "114,990"],
            ["Total stockholders' equity", "141,532", "126,386"],
            ["Total Liabilities and Stockholders' Equity", "$ 682,450", "$ 687,432"],
        )
    )
    got = _figures(page, "10-Q", date(2011, 3, 31))
    assert got[("total_assets", date(2011, 3, 31), 0)] == 682_450_000


def test_a_table_after_the_statements_figures_is_no_part_of_its_unit():
    # Canterbury Park sets its notes of March 2011 in tables, so its cash flow statement runs on into them, one "(in
    # 000's)". The statement prints whole dollars
    page = (
        _table(
            ["CANTERBURY PARK HOLDING CORPORATION AND SUBSIDIARIES"],
            ["CONDENSED CONSOLIDATED STATEMENTS OF CASH FLOWS"],
            ["PERIODS ENDED MARCH 31, 2011 AND 2010 (Unaudited)"],
        )
        + _table(
            ["", "Three Months Ended March 31,", ""],
            ["", "2011", "2010"],
            ["Net income (loss)", "$ 210,555", "$ (639,641)"],
            ["Depreciation", "460,500", "491,700"],
            ["Net cash provided by operating activities", "1,655,368", "1,234,639"],
            ["Net cash used in investing activities", "(162,725)", "(794,931)"],
            ["Net cash provided by financing activities", "31,166", "9,999"],
            ["Cash at end of period", "$ 6,975,271", "$ 5,190,904"],
        )
        + _table(["6. OPERATING SEGMENTS"], ["During the first three months of 2011 and 2010 ..."])
        + _table(["The following tables provide information about the Company's operating segments (in 000's):"])
        + _table(
            ["", "Three Months Ended March 31, 2011", "", ""],
            ["", "Horse Racing", "Card Casino", "Total"],
            ["Net revenues from external customers", "$ 1,982", "$ 5,601", "$ 8,308"],
            ["Depreciation", "286", "135", "461"],
        )
    )
    got = _figures(page, "10-Q", date(2011, 3, 31))
    assert got[("operating_cash_flow", date(2011, 3, 31), 91)] == 1_655_368


def test_a_statement_set_over_two_pages_takes_its_unit_from_the_part_with_its_title():
    # Advocat's cash flow statement of 2006 goes on over a second page headed "(in thousands)": both print whole dollars
    heads = (["", "Year Ended December 31,", "", ""], ["", "2006", "2005", "2004"])
    first = "<p>ADVOCAT INC. AND SUBSIDIARIES</p><p>CONSOLIDATED STATEMENTS OF CASH FLOWS</p>" + _table(
        *heads,
        ["CASH FLOWS FROM OPERATING ACTIVITIES:", "", "", ""],
        ["Net income", "$ 21,944,000", "$ 25,302,000", "$ 2,781,000"],
        ["Depreciation", "3,650,000", "3,337,000", "3,180,000"],
        ["Net cash provided by operating activities", "15,318,000", "8,991,000", "7,544,000"],
    )
    rest = (
        "<p>The accompanying notes are an integral part of these consolidated financial statements.</p>"
        "<p>ADVOCAT INC. AND SUBSIDIARIES</p><p>CONSOLIDATED STATEMENTS OF CASH FLOWS</p><p>(in thousands)</p>"
        "<p>(Continued)</p>"
        + _table(
            *heads,
            ["CASH FLOWS FROM INVESTING ACTIVITIES:", "", "", ""],
            ["Net cash provided (used) in investing activities", "6,311,000", "(9,171,000)", "1,525,000"],
            ["Net cash provided by (used for) financing activities", "(16,355,000)", "1,421,000", "(8,057,000)"],
            ["CASH AND CASH EQUIVALENTS, end of period", "$ 12,344,000", "$ 7,070,000", "$ 5,829,000"],
        )
    )
    got = _figures(first + rest, "10-K", date(2006, 12, 31))
    year = (date(2006, 12, 31), 365)
    assert got[("operating_cash_flow", *year)] == 15_318_000
    assert got[("financing_cash_flow", *year)] == -16_355_000


def test_a_title_in_a_table_of_contents_gives_a_statement_set_over_two_pages_no_unit():
    # Atrion's report of September 2009 lists its statements of income, then prints them on their own page in
    # thousands: the line in its table of contents holds none of the statement's lines, so it says nothing of its unit
    contents = "<p>ATRION CORPORATION AND</p><p>SUBSIDIARIES</p><p>TABLE OF</p><p>CONTENTS</p>" + _table(
        ["PART I. Financial Information", "2"],
        ["Item 1. Financial Statements", ""],
        [
            "Consolidated Statements of Income (Unaudited) For the Three and Nine months Ended September 30, 2009 and 2008",
            "3",
        ],
        ["Consolidated Balance Sheets (Unaudited) September 30, 2009 and December 31, 2008", "4"],
    )
    statement = (
        "<p>Item</p><p>1.Financial Statements</p><p>ATRION</p><p>CORPORATION AND SUBSIDIARIES</p><p>CONSOLIDATED</p>"
        "<p>STATEMENTS OF INCOME</p><p>(Unaudited)</p>"
        + _table(
            ["", "T h ree Months Ended September 30,", "", "Nine Months Ended September 30,", ""],
            ["", "2009", "2008", "2009", "2008"],
            ["", "(in thousands, except per share amounts)", "", "", ""],
            ["Revenues", "$ 25,192", "$ 23,461", "$ 76,240", "$ 72,305"],
            ["Operating income", "6,566", "5,780", "19,711", "17,364"],
            ["Income before provision for income taxes", "6,728", "5,858", "20,103", "17,529"],
            ["Net income", "$ 4,460", "$ 3,992", "$ 13,251", "$ 11,783"],
            ["Income per basic share", "$ 2.25", "$ 2.03", "$ 6.70", "$ 6.02"],
        )
    )
    got = _figures(contents + statement, "10-Q", date(2009, 9, 30))
    assert got[("net_income", date(2009, 9, 30), 274)] == 13_251_000
    assert got[("revenue", date(2009, 9, 30), 274)] == 76_240_000


def test_dollars_headed_with_an_m_are_millions():
    # Shire heads its balance sheet's columns "March 31, 2008 $'M"
    sheet = "<p>SHIRE PLC</p><p>UNAUDITED CONSOLIDATED BALANCE SHEETS</p>" + _table(
        ["", "Notes", "March 31, 2008 $'M", "December 31, 2007 $'M"],
        ["ASSETS", "", "", ""],
        ["Cash and cash equivalents", "", "790.6", "762.5"],
        ["Accounts receivable, net", "4", "492.6", "441.5"],
        ["Total current assets", "", "1,739.1", "1,696.8"],
        ["Total assets", "", "4,322.1", "4,330.1"],
        ["Total current liabilities", "", "1,159.1", "1,262.2"],
        ["Total liabilities", "", "3,008.5", "3,103.1"],
    )
    got = _figures(sheet, "10-Q", date(2008, 3, 31))
    assert got[("total_assets", date(2008, 3, 31), 0)] == 4_322_100_000
    assert got[("cash", date(2008, 3, 31), 0)] == 790_600_000


def test_a_heading_cell_that_starts_with_the_unit_names_it():
    # Cummins heads its balance sheet of July 2006 "Millions (except par value)", in a cell of its own over the figures
    sheet = (
        "<p>CUMMINS INC. AND CONSOLIDATED SUBSIDIARIES</p><p>CONDENSED CONSOLIDATED BALANCE SHEETS</p><p>(Unaudited)</p>"
        + _table(
            ["", "July 2,", "December 31,"],
            ["", "2006", "2005"],
            ["", "Millions (except par value)", ""],
            ["ASSETS", "", ""],
            ["Cash and cash equivalents", "$ 878", "$ 779"],
            ["Receivables, net", "1,573", "1,314"],
            ["Total assets", "$ 7,337", "$ 6,885"],
            ["Total current liabilities", "2,612", "2,218"],
            ["Total liabilities", "4,598", "4,796"],
        )
    )
    got = _figures(sheet, "10-Q", date(2006, 7, 2))
    assert got[("total_assets", date(2006, 7, 2), 0)] == 7_337_000_000
    assert got[("cash", date(2006, 7, 2), 0)] == 878_000_000


STREAMLINE = (
    "<p>Results of Operations</p><p>Statement of Operations for the fiscal years ended</p>"
    "<p>January 31, 2011 and 2010, amounts in thousands:</p>"
    + _table(
        ["", "2010", "2009", "Change", "% Change"],
        ["Total revenues", "17,606", "18,208", "(602)", "(3)%"],
        ["Total operating expenses", "19,457", "16,855", "2,602", "15%"],
        ["Net earnings(loss)", "$ (2,951)", "$ 1,288", "$ (4,239)", "(329)%"],
    )
    + "<p>CONSOLIDATED</p><p>BALANCE SHEETS</p>"
    + _table(
        ["", "January 31,", ""],
        ["", "2011", "2010"],
        ["ASSETS", "", ""],
        ["Cash and cash equivalents", "$ 1,403,949", "$ 1,025,173"],
        ["Total current assets", "5,938,415", "5,866,373"],
        ["", "$ 16,015,422", "$ 17,524,547"],
        ["LIABILITIES AND STOCKHOLDERS' EQUITY", "", ""],
        ["Total current liabilities", "8,159,949", "7,129,279"],
        ["Total liabilities", "9,420,983", "8,793,184"],
        ["Accumulated (deficit)", "(30,479,368)", "(27,528,751)"],
        ["Total stockholders' equity", "6,594,439", "8,731,363"],
        ["", "$ 16,015,422", "$ 17,524,547"],
    )
    + "<p>See accompanying notes.</p><p>CONSOLIDATED</p><p>STATEMENTS OF CASH FLOWS</p>"
    + _table(
        ["", "Fiscal Year", ""],
        ["", "2010", "2009"],
        ["Net earnings (loss)", "$ (2,950,617)", "$ 1,288,108"],
        ["Net cash provided by operating activities", "3,393,784", "2,133,782"],
        ["Net cash used in investing activities", "(3,228,812)", "(4,403,310)"],
        ["Net cash provided by financing activities", "213,804", "165,900"],
        ["Cash and cash equivalents at beginning of year", "1,025,173", "3,128,801"],
        ["Cash and cash equivalents at end of year", "$ 1,403,949", "$ 1,025,173"],
    )
)


def test_a_balance_sheet_that_names_no_unit_prints_its_cash_in_the_cash_flow_statements_unit():
    # Streamline Health's report of January 2011 gives its results first in a table of its discussion, in thousands,
    # then its statements in whole dollars, naming no unit: the balance sheet's cash, 1,403,949, is the cash the cash
    # flow statement ends the year with
    got = _figures(STREAMLINE, "10-K", date(2011, 1, 31))
    year = (date(2011, 1, 31), 365)
    assert got[("revenue", *year)] == 17_606_000
    assert got[("operating_cash_flow", *year)] == 3_393_784
    assert got[("total_assets", date(2011, 1, 31), 0)] == 16_015_422
    assert got[("cash", date(2011, 1, 31), 0)] == 1_403_949


def test_a_balance_sheet_whose_cash_is_printed_otherwise_than_on_the_cash_flow_statement_keeps_its_unit():
    # EnerJex printed its cash of June 2010 "92.799" on its balance sheet and 92,799 on its cash flow statement, both
    # in whole dollars: a thousand times the first is the second, but no unit of the balance sheet's follows from that
    page = (
        "<p>Condensed</p><p>Consolidated Balance Sheets</p>"
        + _table(
            ["", "June 30, 2010", "March 31, 2010"],
            ["Cash", "$ 92.799", "$ 169,163"],
            ["Total current assets", "506,750", "665,683"],
            ["Total assets", "$ 6,261,965", "$ 6,809,017"],
            ["Total current liabilities", "10,988,018", "11,686,510"],
            ["Total liabilities", "13,302,580", "14,977,607"],
            ["Total stockholders' equity (deficit)", "(7,040,615)", "(8,168,590)"],
            ["Total liabilities and stockholders' equity", "$ 6,261,965", "$ 6,809,017"],
        )
        + "<p>Condensed</p><p>Consolidated Statements of Cash Flows</p>"
        + _table(
            ["", "For the Three Months Ended June 30", ""],
            ["", "2010", "2009"],
            ["Net income", "$ 1,048,492", "$ 436,194"],
            ["Net cash (used in) / provided from operating activities", "(145,175)", "789,859"],
            ["Net cash (used in) / provided from investing activities", "88,178", "(127,479)"],
            ["Net cash used in financing activities", "(19,367)", "(739,982)"],
            ["Cash - beginning", "169,163", "127,585"],
            ["Cash - ending", "$ 92,799", "$ 49,983"],
        )
    )
    got = _figures(page, "10-Q", date(2010, 6, 30))
    assert got[("total_assets", date(2010, 6, 30), 0)] == 6_261_965
    assert got[("operating_cash_flow", date(2010, 6, 30), 91)] == -145_175


def _filed(page, form, report_date, filed):
    found = old_pages.read([page], form, report_date, filed)
    return {(f.figure, f.end, f.days): f.val for f in found}


UIL_INCOME = _statement(
    "CONSOLIDATED STATEMENT OF INCOME",
    "(Thousands except per share amounts)",
    ["", "For the Years Ended December 31,", "", ""],
    ["", "2005", "2004", "2003"],
    ["Total Operating Revenues", "1,213,096", "1,101,332", "1,047,500"],
    ["Income Before Income Taxes", "63,258", "70,100", "60,000"],
    ["Net Income", "31,254", "87,000", "23,000"],
)
UIL_BALANCE = _statement(
    "CONSOLIDATED BALANCE SHEET",
    "(Thousands of Dollars)",
    ["", "December 31, 2005", "December 31, 2004"],
    ["Cash", "28,860", "40,000"],
    ["Total Assets", "1,799,055", "1,700,000"],
    ["Total Liabilities", "1,254,477", "1,150,000"],
    ["Net Common Stock Equity", "544,578", "550,000"],
    ["Total Liabilities and Capitalization", "1,799,055", "1,700,000"],
)
# UIL's management discussion compared the years in a column of its own, before its statements
UIL_CHANGES = _statement(
    "CONSOLIDATED STATEMENT OF INCOME",
    "(In Millions) for the years ended December 31",
    ["", "December 31, 2005", "December 31, 2004", "2005 more (less)"],
    ["", "", "", "than 2004"],
    ["Total Operating Revenues", "$ 1,213.1", "$ 1,101.3", "$ 111.8"],
    ["Net Income", "$ 31.3", "$ 87.0", "$ (55.7)"],
)


def test_a_column_of_changes_is_never_read():
    # UIL Holdings: the SEC's list dated its 10-K for 2005 at 2006-02-17. No column ends then, and the column of
    # changes, headed by 2005, is no period: nothing is read from the table
    assert _figures(UIL_CHANGES, "10-K", date(2006, 2, 17)) == {}
    # beside an amount, a percentage that names no period of its own leaves the amount to be read
    sales = _statement(
        "CONSOLIDATED STATEMENTS OF EARNINGS",
        "(Dollars in Millions)",
        ["", "Fiscal Quarters Ended", "", "", ""],
        ["", "Sept. 28, 2008", "Percent to Sales", "Sept. 30, 2007", "Percent to Sales"],
        ["Net sales", "$ 15,921", "100.0", "$ 15,037", "100.0"],
        ["Net earnings", "$ 3,310", "20.8", "$ 2,624", "17.5"],
    )
    end = date(2008, 9, 28)
    assert _figures(sales, "10-Q", end)[("revenue", end, 91)] == 15_921_000_000
    # UIL's own title for its table of changes: a statement by subsidiary is a breakdown, not the statement
    assert old_pages._title_of("UIL Holdings' Consolidated Statement of Income by subsidiary, including") == "other"


def test_a_report_date_at_the_filing_date_takes_the_period_from_the_pages_headings():
    # UIL Holdings filed on 2006-02-21, four days after the date the list gives: the balance sheet's latest date,
    # which the income statement's year ends on too, is the period
    page = UIL_CHANGES + UIL_INCOME + UIL_BALANCE
    got = _filed(page, "10-K", date(2006, 2, 17), date(2006, 2, 21))
    year_end = date(2005, 12, 31)
    assert got[("revenue", year_end, 365)] == 1_213_096_000  # the statement's, not the discussion's rounder one
    assert got[("total_liabilities", year_end, 0)] == 1_254_477_000
    assert not [k for k in got if k[1] != year_end]
    # headings that disagree settle nothing: nothing is read
    other = UIL_BALANCE.replace("December 31, 2005", "June 30, 2006")
    assert _filed(UIL_INCOME + other, "10-K", date(2006, 2, 17), date(2006, 2, 21)) == {}
    # a report date well before the filing date is the period, as before
    assert _filed(page, "10-K", date(2005, 12, 31), date(2006, 2, 21))[("revenue", year_end, 365)] == 1_213_096_000


def test_a_table_with_a_percentage_beside_each_year_gives_way_to_the_statement():
    # Texas Roadhouse's discussion printed its results with a percentage beside each year's amount, under a line
    # naming the income statement. The year heads both, so the year is no single column: the statement after it is
    # read, with its earnings per share
    analysis = (
        "<table><tr><td>Results of Operations</td><td colspan=2>2010</td><td colspan=2>2009</td></tr>"
        + "<tr><td></td><td>$</td><td>%</td><td>$</td><td>%</td></tr>"
        + "<tr><td>Consolidated Statements of Income:</td><td></td><td></td><td></td><td></td></tr>"
        + "".join(
            f"<tr><td>{a}</td><td>{b}</td><td>{c}</td><td>{d}</td><td>{e}</td></tr>"
            for a, b, c, d, e in (
                ("Total revenue", "1,004,993", "100.0", "942,217", "100.0"),
                ("Income before taxes", "88,372", "8.8", "73,850", "7.8"),
                ("Net income", "58,289", "5.8", "47,000", "5.0"),
            )
        )
        + "</table>"
    )
    statement = _statement(
        "CONSOLIDATED STATEMENTS OF INCOME",
        "(in thousands, except per share data)",
        ["", "Fiscal Year Ended December 28, 2010", "Fiscal Year Ended December 29, 2009"],
        ["Total revenue", "1,004,993", "942,217"],
        ["Income before taxes", "88,372", "73,850"],
        ["Net income", "58,289", "47,000"],
        ["Net income per common share:", "", ""],
        ["Basic", "$ 0.82", "$ 0.67"],
        ["Diluted", "$ 0.80", "$ 0.66"],
    )
    end = date(2010, 12, 28)
    got = _figures(analysis + statement, "10-K", end)
    assert got[("revenue", end, 365)] == 1_004_993_000
    assert got[("eps_basic", end, 365)] == 0.82
    assert got[("eps_diluted", end, 365)] == 0.80


def test_minority_interest_among_the_liabilities_comes_off_the_bottom_line():
    # OM Group printed its minority interest between two liabilities and no total: 1,326,135 less equity of 611,355
    # and the minority's 37,630, as the clean layer works it out
    rows = [
        ["", "June 30, 2006", "December 31, 2005"],
        ["Cash and cash equivalents", "168,477", "113,429"],
        ["Total assets", "1,326,135", "1,220,273"],
        ["Total current liabilities", "209,337", "168,039"],
        ["Long-term debt", "403,256", "416,096"],
        ["Minority interest", "37,630", "36,994"],
        ["Other non-current liabilities", "44,261", "41,150"],
        ["Stockholders' equity:", "", ""],
        ["Common stock, $.01 par value:", "", ""],
        ["Authorized 60,000,000 shares; issued 29,386,852", "293", "293"],
        ["Retained earnings", "611,062", "536,240"],
        ["Total stockholders' equity", "611,355", "536,533"],
        ["Total liabilities and stockholders' equity", "1,326,135", "1,220,273"],
    ]
    page = _statement("CONDENSED CONSOLIDATED BALANCE SHEETS", "(In thousands)", *rows)
    end = date(2006, 6, 30)
    assert _figures(page, "10-Q", end)[("total_liabilities", end, 0)] == 677_150_000
    # a total over the liabilities and the minority's own line takes nothing more off
    subtotal = [*rows[:7], ["Total liabilities and minority interest", "694,484", "662,279"], *rows[7:]]
    page_with_total = _statement("CONDENSED CONSOLIDATED BALANCE SHEETS", "(In thousands)", *subtotal)
    assert _figures(page_with_total, "10-Q", end)[("total_liabilities", end, 0)] == 677_150_000
    # a line that adds the minority's share to other liabilities cannot be taken apart: no total
    mixed = page.replace("<td>Minority interest</td>", "<td>Deferred credits and minority interest</td>")
    assert ("total_liabilities", end, 0) not in _figures(mixed, "10-Q", end)


INCOME_LINES_10Q = _statement(
    "CONSOLIDATED STATEMENTS OF OPERATIONS",
    "(In thousands, except per share data)",
    *QUARTER_HEADS,
    ["Net sales", "$ 15,061", "$ 13,762", "$ 44,421", "$ 37,946"],
    ["Cost of sales", "(2,848)", "(2,675)", "(8,228)", "(7,543)"],
    ["Gross profit", "12,213", "11,087", "36,193", "30,403"],
    ["Operating expenses:", "", "", "", ""],
    ["Research and development", "2,283", "1,982", "6,689", "5,850"],
    ["Selling, general and administrative", "3,931", "3,530", "12,000", "10,310"],
    ["Total operating expenses", "6,214", "5,512", "18,689", "16,160"],
    ["Operating income", "5,999", "5,575", "17,504", "14,243"],
    ["Interest expense", "(104)", "—", "(368)", "—"],
    ["Income before income taxes", "5,895", "5,575", "17,136", "14,243"],
    ["Provision for income taxes", "1,522", "1,286", "4,270", "3,708"],
    ["Net income", "$ 4,373", "$ 4,289", "$ 12,866", "$ 10,535"],
)


def test_the_income_statements_other_lines_are_read_as_the_clean_layer_names_them():
    got = _figures(INCOME_LINES_10Q, "10-Q", date(2008, 9, 30))
    assert got[("cost_of_revenue", *Q3)] == 2_848_000  # a cost printed in brackets is a cost all the same
    assert got[("gross_profit", *Q3)] == 12_213_000
    assert got[("research_and_development", *YTD)] == 6_689_000
    assert got[("selling_general_admin", *Q3)] == 3_931_000
    assert got[("operating_expenses", *Q3)] == 6_214_000  # below gross profit: without the cost of sales
    assert got[("operating_income", *YTD)] == 17_504_000
    assert got[("interest_expense", *Q3)] == 104_000
    assert got[("income_tax", *Q3)] == 1_522_000  # 5,895 less 1,522 is the net income below it: an expense
    assert got[("revenue", *Q3)] == 15_061_000 and got[("net_income", *Q3)] == 4_373_000  # the core figures as before


def _income(*rows):
    return _statement("STATEMENTS OF OPERATIONS", "(In thousands)", ["", "2009", "2008"], *rows)


def test_income_tax_takes_its_sign_from_pretax_income_and_the_line_after_it():
    benefit = _income(
        ["Revenues", "9,000", "8,000"],
        ["Loss before income taxes", "(1,000)", "500"],
        ["Income tax benefit (expense)", "400", "(200)"],
        ["Net loss", "(600)", "300"],
    )
    assert _figures(benefit, "10-K", date(2009, 12, 31))[("income_tax", date(2009, 12, 31), 365)] == -400_000
    printed_off = _income(  # a tax in brackets taken off: an expense
        ["Revenues", "9,000", "8,000"],
        ["Income before income taxes", "1,000", "500"],
        ["Income taxes", "(400)", "(200)"],
        ["Net income", "600", "300"],
    )
    assert _figures(printed_off, "10-K", date(2009, 12, 31))[("income_tax", date(2009, 12, 31), 365)] == 400_000
    between = _income(  # an equity income line after the tax: its sign cannot be told
        ["Revenues", "9,000", "8,000"],
        ["Income before income taxes", "1,000", "500"],
        ["Provision for income taxes", "400", "200"],
        ["Equity in earnings of affiliates", "50", "40"],
        ["Net income", "650", "340"],
    )
    assert ("income_tax", date(2009, 12, 31), 365) not in _figures(between, "10-K", date(2009, 12, 31))


def test_lines_that_are_not_one_number_give_none():
    page = _income(
        ["Revenues", "9,000", "8,000"],
        ["Cost of product revenue", "3,000", "2,800"],
        ["Cost of license revenue", "1,000", "900"],  # two costs and no total, not goods and services
        ["Selling", "1,000", "950"],
        ["Marketing", "500", "450"],
        ["General and administrative", "700", "650"],  # two lines of selling costs beside the administrative
        ["Interest expense", "100", "90"],
        ["Interest expense - related party", "20", "20"],  # a part of the same number beside it
        ["Total costs and expenses", "6,320", "5,860"],  # with the costs of revenue: not operating expenses
        ["Income from operations", "2,680", "2,140"],
        ["Income before income taxes", "2,680", "2,140"],
        ["Net income", "1,680", "1,340"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    year = (date(2009, 12, 31), 365)
    for line in ("cost_of_revenue", "selling_general_admin", "interest_expense", "operating_expenses", "income_tax"):
        assert (line, *year) not in got
    assert got[("operating_income", *year)] == 2_680_000


def test_two_lines_with_no_total_are_added_as_the_clean_layer_adds_them():
    # Microsoft prints sales and marketing apart from general and administrative, as a data file's
    # SellingAndMarketingExpense and GeneralAndAdministrativeExpense, which the clean layer adds
    page = _income(
        ["Revenues", "9,000", "8,000"],
        ["Cost of products", "3,000", "2,800"],
        ["Cost of services", "(1,000)", "(900)"],  # a cost in brackets is a cost all the same
        ["Gross profit", "5,000", "4,300"],
        ["Research and development", "800", "700"],
        ["Sales and marketing", "1,500", "1,400"],
        ["General and administrative", "700", "650"],
        ["Total operating expenses", "3,000", "2,750"],
        ["Operating income", "2,000", "1,550"],
        ["Income before income taxes", "2,000", "1,550"],
        ["Provision for income taxes", "700", "540"],
        ["Net income", "1,300", "1,010"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    year = (date(2009, 12, 31), 365)
    assert got[("cost_of_revenue", *year)] == 4_000_000
    assert got[("selling_general_admin", *year)] == 2_200_000
    assert got[("gross_profit", *year)] == 5_000_000  # revenue less the two costs: it agrees, so both stand
    assert got[("operating_expenses", *year)] == 3_000_000
    selling = _income(
        ["Revenues", "9,000", "8,000"],
        ["Selling", "1,000", "950"],
        ["General and administrative", "700", "650"],
        ["Income before income taxes", "2,000", "1,550"],
        ["Net income", "1,300", "1,010"],
    )
    assert _figures(selling, "10-K", date(2009, 12, 31))[("selling_general_admin", *year)] == 1_700_000


def test_gross_profit_that_disagrees_with_revenue_less_cost_gives_neither():
    page = _income(
        ["Total revenues", "10,000", "9,000"],  # sales of 9,000 and other income of 1,000
        ["Cost of sales", "6,000", "5,500"],
        ["Gross profit", "3,000", "2,500"],
        ["Total operating expenses", "2,000", "1,800"],
        ["Operating income", "1,000", "700"],
        ["Income before income taxes", "1,000", "700"],
        ["Net income", "600", "420"],
    )
    got = _figures(page, "10-K", date(2009, 12, 31))
    year = (date(2009, 12, 31), 365)
    for line in ("cost_of_revenue", "gross_profit", "operating_expenses"):
        assert (line, *year) not in got
    assert got[("operating_income", *year)] == 1_000_000


def test_costs_that_leave_depreciation_out_are_no_cost_of_revenue():
    # OGE Energy's page of 2009: the note sits in the heading above the total, not in the line itself
    under_heading = _income(
        ["Revenues", "9,000", "8,000"],
        ["COST OF GOODS SOLD (exclusive of depreciation and amortization shown below)", "", ""],
        ["Electric Utility cost of goods sold", "2,000", "1,900"],
        ["Natural Gas Pipeline cost of goods sold", "1,500", "1,400"],
        ["Total cost of goods sold", "3,500", "3,300"],
        ["Depreciation and amortization", "600", "550"],
        ["Operating income", "4,900", "4,150"],
        ["Income before income taxes", "4,900", "4,150"],
        ["Net income", "3,000", "2,500"],
    )
    in_line = _income(
        ["Revenues", "9,000", "8,000"],
        ["Cost of products sold, excluding depreciation", "2,000", "1,900"],
        ["Cost of services, excluding depreciation", "1,500", "1,400"],
        ["Total cost of sales", "3,500", "3,300"],
        ["Income before income taxes", "4,900", "4,150"],
        ["Net income", "3,000", "2,500"],
    )
    year = (date(2009, 12, 31), 365)
    for page in (under_heading, in_line):
        got = _figures(page, "10-K", date(2009, 12, 31))
        assert ("cost_of_revenue", *year) not in got
        assert got[("revenue", *year)] == 9_000_000  # the core figures as before
    assert _figures(under_heading, "10-K", date(2009, 12, 31))[("operating_income", *year)] == 4_900_000


BALANCE_LINES_10Q = _statement(
    "CONSOLIDATED BALANCE SHEETS",
    "(In millions)",
    ["", "December 31, 2007", "June 30, 2007"],
    ["Current assets:", "", ""],
    ["Cash and equivalents", "$ 7,460", "$ 6,111"],
    ["Short-term investments (including securities pledged as collateral of $1,984 and $2,356)", "13,616", "17,300"],
    ["Total cash, cash equivalents, and short-term investments", "21,076", "23,411"],
    ["Accounts receivable, net of allowance for doubtful accounts of $149 and $117", "11,621", "11,338"],
    ["Inventories, net", "755", "1,127"],
    ["Other", "4,323", "4,292"],
    ["Total current assets", "37,775", "40,168"],
    ["Property and equipment, net", "4,965", "4,350"],
    ["Marketable securities", "9,413", "10,117"],  # after the current assets: not short-term investments
    ["Goodwill", "10,309", "4,760"],
    ["Intangible assets, net", "1,717", "878"],
    ["Other long-term assets", "3,160", "2,898"],
    ["Total assets", "$ 67,339", "$ 63,171"],
    ["Current liabilities:", "", ""],
    ["Accounts payable", "$ 3,612", "$ 3,247"],
    ["Short-term borrowings", "500", "400"],
    ["Current portion of long-term debt", "250", "250"],
    ["Other", "17,696", "19,857"],
    ["Total current liabilities", "22,058", "23,754"],
    ["Long-term debt, net of current portion", "1,000", "1,250"],
    ["Other long-term liabilities", "9,850", "7,070"],
    ["Stockholders' equity:", "", ""],
    ["Common stock and paid-in capital", "62,528", "60,557"],
    ["Retained deficit", "(28,097", ")", "(29,460", ")"],
    ["Total stockholders' equity", "34,431", "31,097"],
    ["Total liabilities and stockholders' equity", "$ 67,339", "$ 63,171"],
)


def test_the_balance_sheets_other_lines_are_read_each_in_its_part():
    end = date(2007, 12, 31)
    got = _figures(BALANCE_LINES_10Q, "10-Q", end)
    assert got[("short_term_investments", end, 0)] == 13_616_000_000
    assert got[("receivables", end, 0)] == 11_621_000_000
    assert got[("inventory", end, 0)] == 755_000_000
    assert got[("current_assets", end, 0)] == 37_775_000_000
    assert got[("property_plant_equipment", end, 0)] == 4_965_000_000
    assert got[("goodwill", end, 0)] == 10_309_000_000
    assert got[("intangibles", end, 0)] == 1_717_000_000
    assert got[("accounts_payable", end, 0)] == 3_612_000_000
    # beside short-term borrowings the clean layer reads the long-term debt due within the year first
    assert got[("current_debt", end, 0)] == 250_000_000
    assert got[("current_liabilities", end, 0)] == 22_058_000_000
    assert got[("long_term_debt", end, 0)] == 1_000_000_000
    assert got[("total_assets", end, 0)] == 67_339_000_000 and got[("cash", end, 0)] == 7_460_000_000  # as before


def test_a_balance_sheet_line_that_is_one_part_of_its_number_gives_none():
    end = date(2007, 12, 31)
    page = BALANCE_LINES_10Q.replace("<td>Other long-term assets</td>", "<td>Customer contracts, net</td>").replace(
        "<td>Accounts payable</td>", "<td>Accounts payable - trade</td><td>1</td></tr><tr><td>Trade payables</td>"
    )
    got = _figures(page, "10-Q", end)
    assert ("intangibles", end, 0) not in got  # customer contracts are intangible assets too: no total
    assert ("accounts_payable", end, 0) not in got  # two lines could be it
    combined = BALANCE_LINES_10Q.replace(
        "<td>Short-term borrowings</td>", "<td>Short-term debt and current portion of long-term debt</td>"
    )
    assert _figures(combined, "10-Q", end)[("current_debt", end, 0)] == 500_000_000  # all of it, on one line


def test_a_balance_sheet_line_beyond_its_total_or_below_zero_gives_none():
    end = date(2007, 12, 31)
    page = BALANCE_LINES_10Q.replace(
        "<td>Inventories, net</td><td>755</td>", "<td>Inventories, net</td><td>75,500</td>"
    )
    assert ("inventory", end, 0) not in _figures(page, "10-Q", end)  # more than all the current assets
    page = BALANCE_LINES_10Q.replace("<td>Goodwill</td><td>10,309</td>", "<td>Goodwill</td><td>(10,309)</td>")
    assert ("goodwill", end, 0) not in _figures(page, "10-Q", end)


CASH_LINES_10Q = _statement(
    "CONSOLIDATED STATEMENTS OF CASH FLOWS",
    "(In thousands)",
    ["", "Six Months Ended June 30,", ""],
    ["", "2010", "2009"],
    ["Net income", "$ 4,000", "$ 3,500"],
    ["Adjustments to reconcile net income to net cash provided by operating activities:", "", ""],
    ["Depreciation and amortization", "1,200", "1,100"],
    ["Stock-based compensation", "300", "250"],
    ["Excess tax benefits from stock-based compensation", "(40)", "(30)"],
    ["Net cash provided by operating activities", "5,460", "4,820"],
    ["Cash flows from investing activities:", "", ""],
    ["Purchases of property and equipment", "(900)", "(800)"],
    ["Proceeds from sale of equipment", "50", "20"],
    ["Net cash used in investing activities exclusive of vehicle programs", "(850)", "(780)"],
    ["Vehicle purchases", "(2,000)", "(1,000)"],
    ["Net cash used in investing activities", "(2,850)", "(1,780)"],
    ["Cash flows from financing activities:", "", ""],
    ["Cash dividends paid", "(500)", "(450)"],
    ["Dividends paid on preferred stock", "(20)", "(20)"],
    ["Repurchase of common stock", "(1,000)", "—"],
    ["Net cash used in financing activities", "(1,520)", "(470)"],
)


def test_the_cash_flow_statements_other_lines_are_read_each_in_its_part():
    end = date(2010, 6, 30)
    got = _figures(CASH_LINES_10Q, "10-Q", end)
    six = (end, 183)
    assert got[("depreciation_amortization", *six)] == 1_200_000
    assert got[("stock_compensation", *six)] == 300_000  # not the tax benefit from it
    assert got[("capex", *six)] == 900_000  # a payment is what was paid
    assert got[("investing_cash_flow", *six)] == -2_850_000  # the total, not a part of it
    assert got[("financing_cash_flow", *six)] == -1_520_000
    assert got[("dividends_paid", *six)] == 500_000  # the common shareholders', beside the preferred
    assert got[("buybacks", *six)] == 1_000_000
    assert got[("operating_cash_flow", *six)] == 5_460_000  # as before


# ---- The cover's count of shares outstanding (#317), in the words of covers read by hand on 27 December 2026

QUESTION = (
    "Indicate the number of shares outstanding of each of the issuer's classes of common stock, as of the latest "
    "practicable date."
)


def _cover(*parts, filed=None, period=None):
    """The count a cover gives, with its day and how it was found, or None. Each part a paragraph, or a table's rows."""
    body = "".join(_table(*part) if isinstance(part, list) else f"<p>{part}</p>" for part in parts)
    page = f"<p>ACME CORP</p><p>(Exact name of registrant as specified in its charter)</p>{body}<p>PART I</p>"
    found = old_pages.cover_shares(page, filed, period)
    assert len(found) <= 1
    return (found[0].val, found[0].end, found[0].how) if found else None


def test_the_cover_gives_its_count_of_shares_outstanding_at_its_own_day():
    airgas = "Shares of common stock outstanding at August 7, 2006: 77,801,186 shares"
    assert _cover(QUESTION, airgas) == (77_801_186, date(2006, 8, 7), "")
    [figure] = old_pages.cover_shares(f"<p>(Exact name of registrant)</p><p>{airgas}</p>")
    assert (figure.figure, figure.days, figure.unit, figure.statement) == (old_pages.COVER_SHARES, 0, 1.0, "cover")
    table = [["Class", "Outstanding at October 31, 2007"], ["Common Stock, $.01 par value", "14,254,652"]]
    assert _cover(QUESTION, table) == (14_254_652, date(2007, 10, 31), "")  # a table, the day in its heading
    before = [["26,324,409"], ["Outstanding shares of common stock as of April 21, 2010"]]
    assert _cover(before) == (26_324_409, date(2010, 4, 21), "")  # the count alone in the cell before its words
    market = (
        "The aggregate market value of the voting stock held by non-affiliates of the registrant, based on "
        "69,535,491 shares outstanding, was $502.3 million."
    )
    acco = "As of February 1, 2008, the registrant had outstanding 54,172,180 shares of Common Stock."
    assert _cover(market, acco) == (54_172_180, date(2008, 2, 1), "")  # not the market value's count


def test_a_date_set_apart_from_the_count_is_its_day_but_not_the_reports_own_period():
    kids = [
        ["Common Stock, $.01 Par Value", "13,157,823"],
        ["(Title of Class)", "(No. of Shares Outstanding at March 14, 2008)"],
    ]
    assert _cover(QUESTION, kids) == (13_157_823, date(2008, 3, 14), "")
    intricon = [
        ["COMMON SHARES, $1.00 PAR VALUE", "5,161,314 (net of 515,754", "CLASS"],
        ["treasury shares)", "OUTSTANDING AT October 23, 2006"],
    ]
    assert _cover(QUESTION, intricon) == (5_161_314, date(2006, 10, 23), "")  # in the third cell after the count
    ormat = "As of the date of this filing, the number of outstanding shares of common stock is 45,430,886."
    assert _cover(ormat, "FOR THE QUARTER ENDED MARCH 31, 2010") is None  # the report's own period: no day
    trust = (
        "The number of shares of beneficial interest outstanding as of the close of the period covered by this report:"
    )
    assert _cover(trust, "Trustees' Certificates of Beneficial Interest – 1,500,000", period=date(2008, 12, 31)) == (
        1_500_000,
        date(2008, 12, 31),
        "",
    )
    later = "As of May 20, 2010, there were 5,000,000 shares of common stock outstanding."
    assert _cover(later, filed=date(2010, 5, 17)) is None  # a day after the report was filed: none
    assert _cover(later, filed=date(2010, 5, 21)) == (5_000_000, date(2010, 5, 20), "")


def test_the_cover_sums_its_classes_only_where_it_counts_every_class_it_names():
    tronox = (
        "As of July 31, 2008, 18,791,874 shares of the company's Class A common stock and 22,889,431 shares of the "
        "company's Class B common stock were outstanding."
    )
    assert _cover(tronox) == (41_681_305, date(2008, 7, 31), "2 classes summed")
    polymer = (
        "As of August 1, 2007, there were 19,000,000 shares of Class A common stock, 200,000 shares of Class B common "
        "stock and 100,000 shares of Class C common stock outstanding. No shares of Class D or Class E common stock "
        "were outstanding."
    )
    assert _cover(polymer) == (19_300_000, date(2007, 8, 1), "3 classes summed")  # none of D or E
    beasley = [
        ["Class A Common Stock, $.001 par value, 7,275,707 Shares Outstanding as of May 4, 2007"],
        ["Class B Common Stock, $.001 par value, 16,712,743 Shares Outstanding as of May 4, 2007"],
    ]
    assert _cover(QUESTION, beasley) == (23_988_450, date(2007, 5, 4), "2 classes summed")  # a row each
    movado = (
        "The number of shares outstanding of the registrant's common stock and class A common stock as of August 25, "
        "2010 were 18,080,232 and 6,634,319, respectively."
    )
    assert _cover(movado) == (24_714_551, date(2010, 8, 25), "2 classes summed")  # each class counted: summed
    one = "As of May 7, 2010, 55,000,641 shares of Class A common stock were outstanding."
    assert _cover(one) == (55_000_641, date(2010, 5, 7), "")
    assert _cover("Class B common stock, par value $0.01 per share", one) is None  # Class B named, not counted


def test_the_cover_gives_no_count_of_units_issued_shares_or_shares_not_whole():
    assert _cover("As of November 4, 2010, there were 40,162,479 common units outstanding.") is None
    assert _cover("As of October 29, 2007, there were 72.8 million shares of common stock outstanding.") is None
    issued = "As of May 1, 2008, 12,000,000 shares were issued and 11,500,000 shares were outstanding."
    assert _cover(issued) == (11_500_000, date(2008, 5, 1), "")  # the one outstanding


def test_a_count_the_cover_leaves_out_is_no_count_of_its_own():
    treasury = (
        "As of May 5, 2008, there were 32,384,316 shares of the registrant's common stock outstanding (excluding "
        "81,393 shares held in treasury)."
    )
    assert _cover(treasury) == (32_384_316, date(2008, 5, 5), "")
    blast = (
        "As of May 13, 2011, 71,425,905 shares of common stock were outstanding, including 1,150,000 approved but "
        "unissued shares."
    )
    assert _cover(blast) == (71_425_905, date(2011, 5, 13), "")
    coeur = "Common stock, par value $1.00, of which 551,917,299 shares were issued and outstanding at August 5, 2008"
    assert _cover(QUESTION, coeur) == (551_917_299, date(2008, 8, 5), "")  # "of which" names its class: no count before


def test_a_count_of_shares_authorized_is_no_count_outstanding():
    tianyin = (
        "As of February 12, 2008, we are authorized to issue up to 50,000,000 shares of Common Stock, par value "
        "US$.001 per share, of which 14,587,200 are currently issued and outstanding."
    )
    assert _cover(tianyin) == (14_587_200, date(2008, 2, 12), "")
    coeur = (
        "The Company had 150,000,000 shares of common stock, par value of $0.01, of which 75,401,603 shares were "
        "issued and outstanding as of August 4, 2009."
    )
    assert _cover(coeur) == (75_401_603, date(2009, 8, 4), "")  # the count before "of which" counts more
    bob_evans = "As of November 23, 2007, the registrant had issued 42,638,118 common shares, of which 33,099,289 were outstanding."
    assert _cover(bob_evans) == (33_099_289, date(2007, 11, 23), "")  # those issued count more
    held = (
        "As of May 1, 2009, there were 40,000,000 shares of common stock outstanding, of which 2,000,000 are held by "
        "a subsidiary."
    )
    assert _cover(held) == (40_000_000, date(2009, 5, 1), "")  # a part of the count before
    respectively = (
        "As of November 13, 2009, we are authorized to issue up to 50,000,000 shares of Common Stock and 10,000,000 "
        "shares of Series A Preferred Stock, of which 25,385,377 and 2,358,250 respectively are currently issued and "
        "outstanding."
    )
    assert _cover(respectively) is None  # each of a class named apart: not paired


def test_a_count_run_into_its_word_is_read():
    tss = "Common Stock, par value $0.0001 per share, outstanding as of March 19, 2010 was 13,361,763shares."
    assert _cover(tss) == (13_361_763, date(2010, 3, 19), "")
    assert _cover("As of May 3, 2010, there were outstanding12,345,678 shares of common stock.") == (
        12_345_678,
        date(2010, 5, 3),
        "",
    )


def test_a_count_split_by_a_stray_space_is_one_count():
    split = "The registrant had 16, 652,016 shares of Common Stock issued and outstanding as of August 13, 2009."
    assert _cover(split) == (16_652_016, date(2009, 8, 13), "")
    assert _cover("As of March 7, 2008, there were outstanding 3,703 ,520 shares of common stock.") == (
        3_703_520,
        date(2008, 3, 7),
        "",
    )


def test_shares_held_in_treasury_are_not_outstanding():
    wolverine = (
        "There were 60,906,690 shares of Common Stock, $1 par value, outstanding as of April 27, 2007, of which "
        "6,445,827 shares are held as Treasury Stock."
    )
    assert _cover(QUESTION, wolverine) == (54_460_863, date(2007, 4, 27), "")  # those in treasury come off
    keynote = (
        "The number of shares of the Registrant's common stock outstanding as of December 08, 2006 was 19,132,786 "
        "including 2,000,000 treasury shares."
    )
    assert _cover(keynote) == (17_132_786, date(2006, 12, 8), "")
    comfort = (
        "As of February 26, 2010, 37,915,511 shares of the registrant's common stock were outstanding (excluding "
        "treasury shares of 3,207,854)."
    )
    assert _cover(comfort) == (37_915_511, date(2010, 2, 26), "")  # not the count in treasury
    asbury = (
        "The number of shares of common stock outstanding as of May 5, 2006, was 33,053,611 (net of 1,586,587 "
        "treasury shares)."
    )
    assert _cover(QUESTION, asbury) == (33_053_611, date(2006, 5, 5), "")  # net of them already
    sanfilippo = (
        "As of December 15, 2006, 8,112,099 shares of the Registrant's Common Stock, $0.01 par value per share, "
        "excluding 117,900 treasury shares, and 2,597,426 shares of the Registrant's Class A Common Stock, $0.01 par "
        "value per share, were outstanding."
    )
    assert _cover(sanfilippo) == (10_709_525, date(2006, 12, 15), "2 classes summed")  # not Class A's alone
    idt = (
        "As of December 8, 2011, the registrant had the following shares outstanding: Class A common stock, $.01 par "
        "value: 1,574,326 shares outstanding (excluding 1,698,000 treasury shares) Class B common stock, $.01 par "
        "value: 21,168,970 shares outstanding (excluding 2,477,808 treasury shares)"
    )
    assert _cover(idt) == (22_743_296, date(2011, 12, 8), "2 classes summed")


def test_a_day_written_in_numbers_or_with_its_th_is_read():
    thor = [["Class", "Outstanding at 01/31/2010"], ["Common stock, par value $ .10 per share", "51,460,924 shares"]]
    assert _cover(QUESTION, thor) == (51_460_924, date(2010, 1, 31), "")
    northern = (
        "As of August 4 th , 2008, there were 34,014,431 shares of our common stock, par value $0.001, outstanding."
    )
    assert _cover(northern, "For the quarter ended June 30, 2008") == (34_014_431, date(2008, 8, 4), "")
    nsp = [["Class", "Outstanding at Aug. 3, 2009"], ["Common Stock, $0.01 par value", "1,000,000 shares"]]
    assert _cover(QUESTION, nsp) == (1_000_000, date(2009, 8, 3), "")  # no sentence ends at "Aug."


def test_a_count_with_no_date_at_all_is_at_the_reports_filing():
    detroit = "All of the registrant's 138,632,324 outstanding shares of common stock are owned by DTE Energy Company."
    assert _cover(detroit, filed=date(2009, 5, 5)) == (138_632_324, date(2009, 5, 5), "")
    assert _cover(detroit) is None  # no filing day given: none


def test_a_count_in_a_parenthesis_that_leaves_it_out_is_no_count():
    restricted = (
        "As of February 26, 2010, there were 29,075,998 shares of the registrant's common stock outstanding (excluding "
        "247,030 shares held in treasury and 341,703 shares of restricted stock), par value $0.001"
    )
    assert _cover(restricted) == (29_075_998, date(2010, 2, 26), "")
    amounts = (
        "At April 30, 2007, there were 136,901,654 common shares outstanding, excluding amounts held in Treasury of "
        "43,866,613."
    )
    assert _cover(amounts) == (136_901_654, date(2007, 4, 30), "")


def test_the_word_after_a_count_says_what_it_counts():
    sungame = "As of 9 May 2011 - 177,550,014 issued, 250,014 outstanding"
    assert _cover(sungame, filed=date(2011, 5, 13)) == (250_014, date(2011, 5, 13), "")


def test_a_count_split_within_a_group_is_one_count_but_not_a_day_and_a_year_cut_short():
    split = "Number of shares outstanding of the issuer's common stock, as of January 27 , 200 9, was 74,05 5,733 ."
    assert _cover(split, filed=date(2009, 2, 5)) == (74_055_733, date(2009, 2, 5), "")
    macys = [
        ["Class<br>Common Stock, $0.01 par value per share", "Outstanding at August 29, 200<br>420,548,193 shares"]
    ]
    assert _cover(QUESTION, macys, filed=date(2008, 9, 8)) == (420_548_193, date(2008, 9, 8), "")  # not 29,200


def test_two_classes_counted_in_cells_after_their_names_are_not_paired():
    phi = [
        ["Class", "Outstanding at November 3, 2006"],
        ["Voting Common Stock", "Non-Voting Common Stock"],
        ["2,852,616 shares", "12,422,992 shares"],
    ]
    assert _cover(QUESTION, phi) is None  # not the first class's count alone
