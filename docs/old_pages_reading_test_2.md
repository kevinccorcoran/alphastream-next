# Second reading test for old printed pages

The question: on fresh printed pages, does the reader in `src/engine/old_pages.py`, fixed after the first test, give
the figures the page prints, at 99%? If it passes, page figures fill from their filing date.

Written on 2026-12-24, before any of its pages is drawn.

## Why a second test

The first test (`docs/old_pages_reading_test.md`, results in `docs/old_pages_reading_test/`) failed: 368 of the 372
figures the reader gave equaled the page (98.92%). Its misses had two causes, fixed since:

- UIL Holdings' 10-K for 2005, which the SEC's list dates 2006-02-17, four days before its filing date. No statement
  column ends then, and the reader took the change column of a table comparing 2005 with 2004. Now a column headed
  as a change or a percentage is never read. Where the list's report date is within 10 days of the filing date, the
  page's own column headings settle the period, or nothing is read from the page.
- OM Group's minority interest, printed among its liabilities with no total: the reader kept it in total liabilities
  (714,780 thousand). The clean layer takes it off (677,150 thousand), and now the reader does too.

Left as it was: IBM's 10-K for 2008 gave the balance sheet of its finance arm, printed before the consolidated one. A
rule to read the consolidated one instead read a subsidiary's in reports that print two companies' statements, such
as Constellation Energy's with its utility's.

Before the freeze, the fixed reader and the first test's reader ran over 3,000 of the probe's pages, outside this
test's frame, to see what the fixes change.

The first test's 30 pages were seen while fixing, so they cannot test the fixed reader. Rescored as a check only
(`docs/old_pages_reading_test_2/first_test_rescored.txt`): 368 of the 369 figures the fixed reader gives equal the
page (99.73%). The one miss is OM Group's total liabilities, 677,150 thousand, which the first test's rules wrote down
as not printed, being open. UIL Holdings' page now gives no figures.

## The reader

Frozen at commit 119d826f6ba3a697f9076433aa3774b240d8fb25. It does not change during the test. It is given the form,
the report date and the filing date from the SEC's filing list, as the build gives them.

## The pages

- The frame is the first test's: the 48,078 HTML 10-K and 10-Q pages filed 2006 to 2011, before each company's first
  report with a data file, that the earlier probe never fetched.
- Only pages complete on disk when drawn: those whose `note.json` is written, after their documents.
- Left out: the first test's 30 pages and the 17 replacements its doc names, and the pages looked at while fixing the
  reader: UIL Holdings 0001082510-06-000012 and OM Group 0000950152-06-006510 (both first test pages), and IBM
  0001047469-09-001737 (not in the frame). The other pages looked at were the probe's, outside the frame.
- 5 pages a filing year, 2006 to 2011: 30 pages. The order within each year: the md5 of
  `oldpages-reading-test-2-2026-12-24:` followed by the accession number, lowest first. The first five not left out.
- The draw and the list of complete pages it drew from are kept in `docs/old_pages_reading_test_2/`.

## What the page prints, found by hand

- As in the first test: each page's statements are read as plain text, made by a converter that shares no code with
  the reader, for all 30 pages before the reader runs on any. Only the income statement, the balance sheet and the
  cash flow statement are read, with their parenthetical lines, and for shares the cover page.
- The report's own periods: the three months and the year to date in a quarterly report, the year in an annual
  report, and the balance sheet date, as the cover and the column headings name them. Last year's columns are not
  part of the test.
- Each figure is written down as printed, with the unit the page means for it. Where the printed numbers show the
  stated unit cannot apply, the hand check writes down the unit the numbers show and says why.
- Each figure is worked out by the clean layer's rules: the line its names stand for (`clean.CONCEPTS`), the first
  of them the page prints, and total liabilities as `clean.EQUITY_LINES` works it out.
  - revenue: total revenues or net sales (Revenues, SalesRevenueNet, revenue from contracts with customers, revenues
    net of interest expense). Where it prints gross and net revenue, the net. Where no single line is the whole, it
    is not printed.
  - net_income: the company's own net income or loss (NetIncomeLoss); where it prints only the total with
    noncontrolling interests, that (ProfitLoss); where it prints only the income available to common shareholders,
    that. Before preferred dividends otherwise.
  - pretax_income: income or loss from continuing operations before income taxes. Where more than one such line is
    printed, the one before minority interests and equity income, or else the first.
  - eps_basic, eps_diluted: net income or loss per common share, basic and diluted, for the whole net income. A line
    for basic and diluted together gives both. With more than one class of stock, the first class printed.
  - shares_basic_average, shares_diluted_average: the weighted average shares behind basic and diluted earnings per
    share. A line for both gives both. With more than one class, the first.
  - operating_cash_flow: net cash from operating activities, the total; with no total, the continuing operations line.
  - cash: cash and cash equivalents, or else cash. Not restricted cash. A line that adds investments is not it.
  - total_assets: total assets.
  - total_liabilities: total liabilities as printed. Where none is printed: the bottom line less total equity with
    noncontrolling interests, or less the company's equity and any minority interest wherever the balance sheet
    prints it, among the liabilities too; and less any redeemable stock or temporary equity printed between the
    liabilities and the equity. Only if above zero. Worked out so, it counts as printed.
  - equity: the company's own total equity, before noncontrolling interests (StockholdersEquity); where it prints
    only a total with them, that.
  - retained_earnings: retained earnings or accumulated deficit.
  - shares: common shares outstanding at the balance sheet date, as the balance sheet or its parenthetical prints
    them; "issued and outstanding" counts. Where it prints no such count, the cover page's count, which the clean
    layer files under the quarter the report covers (dei:EntityCommonStockSharesOutstanding). With more than one
    class, the first.
- A figure the page alone cannot settle is written down as open, with each value it could be. Decided now:
  - two lines could be it under these rules;
  - a line that adds minority interest to other liabilities, where total liabilities would be worked out;
  - a balance sheet that prints only shares issued, with no treasury line and no outstanding count: the issued count
    or the cover page's count;
  - lines the clean layer reads only under names the page cannot show: an investment company's total investment
    income as revenue, its net increase in net assets from operations as net income, and that per share as earnings
    per share; a development stage company's deficit accumulated during the development stage as retained earnings.
- One file per page: the figure, the period end, the months, the printed number or nothing, the unit, the line it is
  on, a note, and for an open figure its values. The files and their sha256 are committed before the reader runs.

## How it is scored

- The reader runs once on all 30 pages, after the hand files are committed. A script compares its figures with them.
- A figure the reader gives meets the hand file's figure of the same name and length in months whose period ends
  within 10 days of its own.
- Equal means the same number in whole dollars or shares: the printed number times its unit, within half a unit. Per
  share figures are equal to the printed cent.
- Each figure the reader gives is equal, a miss, or left out:
  - equal: the page prints it and the two are equal;
  - a miss: they differ; or the page does not print it; or the page prints no such period; or it is open and equals
    none of its values;
  - left out: it is open and equals one of its values. Listed in the readout, counted on neither side.
- Win: at least 99% of the figures counted, equal or miss, are equal.
- Coverage is reported apart and is not part of the win: the printed figures the reader gives equal, of all printed
  figures written down.
- A page that gives no figures and prints none counts for nothing.

## Readout

- Once, when all 30 pages are checked: pass or fail at 99%, the rate as n of N, the coverage, the open figures left
  out, and every miss with its page, the figure on each side and its cause.
- No change to the reader after the draw.
