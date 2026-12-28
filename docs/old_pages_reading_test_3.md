# Third reading test for old printed pages: the income statement's other lines

The question: on fresh printed pages, does the reader in `src/engine/old_pages.py` give the income statement's other
lines as the page prints them, at 99%? The lines are cost of revenue, gross profit, research and development, selling,
general and administrative costs, operating expenses, operating income, interest expense and income tax
(`old_pages.INCOME_LINES`). If it passes, the clean layer may fill them from the pages, as it fills the core figures.

Written on 2026-12-25, before any of its pages is drawn.

## Why a third test

The second test (`docs/old_pages_reading_test_2.md`) checked the fourteen core figures: 356 of 356 equal the page. The
reader now reads eight more lines, from the same income statements, for the same periods. Those lines are new, so they
get a test of their own. The core figures are read exactly as before. That is checked apart, by reading every page
loaded in production again and comparing each core figure's row, not by this test.

## The reader

Frozen at commit 2750ded, `src/engine/old_pages.py` with sha256
`e8e3d56ee3acc28460a5f019a96bd483d946104b7e62ae1eac0a772f5f67e41e`. It does not change during the test. It is given
the form, the report date and the filing date from the SEC's filing list, as the build gives them.

## The pages

- The frame: the pages the clean layer reads (`clean.page_facts` on production's copy of 25 December, 13:19), the
  10-Ks and 10-Qs filed 2006 to 2011 that give at least one figure it takes.
- Left out: the 30 pages of each earlier test, the 17 replacements the first names and the pages looked at while
  fixing the reader for them (`docs/old_pages_reading_test_2.md`), and the 199 pages looked at while writing the new
  lines, listed in `docs/old_pages_reading_test_3/looked_at.txt`.
- 5 pages a filing year, 2006 to 2011: 30 pages. The order within each year: the md5 of
  `oldpages-reading-test-3-2026-12-25:` followed by the accession number, lowest first. The first five not left out.
- The draw and the list it drew from are kept in `docs/old_pages_reading_test_3/`.

## What the page prints, found by hand

- As in the earlier tests: each page's income statement is read as plain text, made by a converter that shares no
  code with the reader, for all 30 pages before the reader runs on any.
- The report's own periods: the three months and the year to date in a quarterly report, the year in an annual
  report, as the cover and the column headings name them. Last year's columns are not part of the test.
- Each figure is written down as the clean layer means it, with the unit the page means for it. Costs are written
  above zero, however the page prints them; a loss below zero; an income tax benefit below zero. Each line is the one
  the clean layer reads under that name from a data file (`clean.CONCEPTS`):
  - cost_of_revenue: the total cost of revenue, of sales, of goods sold or of services (CostOfRevenue,
    CostOfGoodsAndServicesSold, CostOfGoodsSold, CostOfServices). Where no single line is the whole, as two costs with
    no total, it is not printed. A cost printed with depreciation left out of it ("exclusive of depreciation") is not
    it either.
  - gross_profit: gross profit, gross margin or gross loss in dollars (GrossProfit).
  - research_and_development: research and development expense (ResearchAndDevelopmentExpense), not acquired
    in-process research and development.
  - selling_general_admin: selling, general and administrative costs as one line (SellingGeneralAndAdministrativeExpense).
    Selling costs and general and administrative costs on lines of their own are not it.
  - operating_expenses: the total of operating expenses without the cost of revenue (OperatingExpenses). A total of
    costs and expenses that holds the cost of revenue is not it.
  - operating_income: operating income or loss, or income or loss from operations (OperatingIncomeLoss). Not income
    from continuing operations.
  - interest_expense: interest expense (InterestExpense), or a bank's total interest expense. Interest expense net of
    interest income is not it.
  - income_tax: the income tax expense or benefit on continuing operations (IncomeTaxExpenseBenefit).
- A figure the page alone cannot settle is written down as open, with each value it could be: two lines could be it,
  or the page leaves the line's sign unclear.
- One file per page: the figure, the period end, the months, the number or nothing, the unit, the line it is on, a
  note, and for an open figure its values. The files and their sha256 are committed before the reader runs.

## How it is scored

- The reader runs once on all 30 pages, after the hand files are committed. A script compares its new lines with them.
  The core figures it gives are not scored here.
- A figure the reader gives meets the hand file's figure of the same name and length in months whose period ends
  within 10 days of its own.
- Equal means the same number in whole dollars: the printed number times its unit, within half a unit.
- Each figure the reader gives is equal, a miss, or left out:
  - equal: the page prints it and the two are equal;
  - a miss: they differ; or the page does not print it; or the page prints no such period; or it is open and equals
    none of its values;
  - left out: it is open and equals one of its values. Listed in the readout, counted on neither side.
- Win: at least 99% of the figures counted, equal or miss, are equal.
- Coverage is reported apart and is not part of the win: the printed figures the reader gives equal, of all printed
  figures written down.
- A page that gives none of the lines and prints none counts for nothing.

## Readout

- Once, when all 30 pages are checked: pass or fail at 99%, the rate as n of N, the coverage, the open figures left
  out, and every miss with its page, the figure on each side and its cause.
- No change to the reader after the draw. If it fails, the misses are fixed and a fresh 30 is drawn with a new seed,
  from the frame less every page seen so far.
