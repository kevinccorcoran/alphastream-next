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
