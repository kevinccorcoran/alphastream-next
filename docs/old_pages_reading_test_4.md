# Fourth reading test for old printed pages: the balance sheet's and the cash flow statement's other lines

The question: on fresh printed pages, does the reader in `src/engine/old_pages.py` give the balance sheet's and the
cash flow statement's other lines as the page prints them, at 99%? The lines are short-term investments, receivables,
inventory, total current assets, property and equipment, goodwill, intangible assets, accounts payable, current debt,
total current liabilities and long-term debt (`old_pages.BALANCE_LINES`), and depreciation and amortization, stock
compensation, capital spending, the investing and financing totals, dividends paid and buybacks
(`old_pages.CASH_LINES`). If it passes, the clean layer may fill them from the pages, as it fills the core figures.

Written on 2026-12-25, before any of its pages is drawn.

## Why a fourth test

The second test (`docs/old_pages_reading_test_2.md`) checked the fourteen core figures, and the third
(`docs/old_pages_reading_test_3.md`) the income statement's other lines. The reader now reads eighteen more lines, from
the same balance sheets and cash flow statements, for the same periods. Those lines are new, so they get a test of
their own. The core figures and the income lines are read exactly as before. That is checked apart, by reading every
page loaded in production again and comparing each of their rows, not by this test.

## The reader

Frozen at commit 6dc029f, `src/engine/old_pages.py` with sha256
`6fb09f9b85f41a01bf0819a3b836a95a7cab1af62078b3f036357e6367141a1d`. It does not change during the test. It is given
the form, the report date and the filing date from the SEC's filing list, as the build gives them.

## The pages

- The frame: the third test's, the pages the clean layer reads (`clean.page_facts` on production's copy of
  25 December, 13:19), the 10-Ks and 10-Qs filed 2006 to 2011 that give at least one figure it takes.
- Left out: the 30 pages of each earlier test, the 17 replacements the first names, the pages looked at while fixing
  the reader for them (`docs/old_pages_reading_test_2.md`), the pages the third test lists as looked at, and the
  1,332 pages looked at while writing these lines, listed in `docs/old_pages_reading_test_4/looked_at.txt`.
- 5 pages a filing year, 2006 to 2011: 30 pages. The order within each year: the md5 of
  `oldpages-reading-test-4-2026-12-25:` followed by the accession number, lowest first. The first five not left out.
- The draw and the list it drew from are kept in `docs/old_pages_reading_test_4/`.

## What the page prints, found by hand

- As in the earlier tests: each page's balance sheet and cash flow statement are read as plain text, made by a
  converter that shares no code with the reader, for all 30 pages before the reader runs on any.
- The report's own periods: the balance sheet date, and the cash flow statement's year to date in a quarterly report,
  with its three months where it prints them, or the year in an annual report, as the cover and the column headings
  name them. Last year's columns are not part of the test.
- Each figure is written down as the clean layer means it, with the unit the page means for it. A payment (capital
  spending, dividends, buybacks) is written above zero, however the page prints it; the investing and financing
  totals below zero for cash used. A dash printed for the period is zero. Each line is the one the clean layer reads
  under that name from a data file (`clean.CONCEPTS`), the first of its names the page prints:
  - short_term_investments: short-term investments or marketable securities among the current assets
    (ShortTermInvestments, MarketableSecuritiesCurrent). A line that adds cash is not it.
  - receivables: accounts or trade receivable, net, among the current assets (AccountsReceivableNetCurrent); where
    the page prints none, receivables, net (ReceivablesNetCurrent). A line that adds notes or other receivables is not
    it.
  - inventory: inventories among the current assets (InventoryNet); where its parts are printed, their total.
  - current_assets: total current assets (AssetsCurrent).
  - property_plant_equipment: property, plant and equipment net of accumulated depreciation
    (PropertyPlantAndEquipmentNet). Rental equipment, utility plant and oil and gas properties are not it.
  - goodwill: goodwill (Goodwill). A line of goodwill and other intangibles together is not it.
  - intangibles: intangible assets other than goodwill, net (IntangibleAssetsNetExcludingGoodwill). Where the page
    prints them on two lines or more with no total, as customer contracts beside other intangible assets, it is not
    printed.
  - accounts_payable: accounts payable among the current liabilities (AccountsPayableCurrent). A line that adds
    accrued liabilities is not it.
  - current_debt: among the current liabilities, all the debt due within the year on one line (DebtCurrent); else the
    long-term debt due within the year (LongTermDebtCurrent); else short-term borrowings (ShortTermBorrowings). Leases
    are not debt here, and lines of other debt are not added.
  - current_liabilities: total current liabilities (LiabilitiesCurrent).
  - long_term_debt: long-term debt less its current portion, or long-term debt and capital lease obligations, outside
    the current liabilities (LongTermDebtNoncurrent, LongTermDebtAndCapitalLeaseObligations). Other debt lines beside
    it, such as convertible notes, are not added.
  - depreciation_amortization: depreciation, depletion and amortization, or depreciation and amortization, on one line
    among the operating lines; where the page prints neither, depreciation alone (DepreciationDepletionAndAmortization,
    DepreciationAndAmortization, DepreciationAmortizationAndAccretionNet, Depreciation). Amortization of financing
    costs is not it.
  - stock_compensation: stock-based or share-based compensation among the operating lines (ShareBasedCompensation).
    The tax benefit from it is not it.
  - capex: payments for property, plant and equipment among the investing lines
    (PaymentsToAcquirePropertyPlantAndEquipment). Capitalized software and businesses bought are not it.
  - investing_cash_flow: net cash from investing activities, the total; with no total, the continuing operations line
    (NetCashProvidedByUsedInInvestingActivities). A total of some of the lines, as one exclusive of vehicle programs,
    is not it.
  - financing_cash_flow: net cash from financing activities, the total, as investing
    (NetCashProvidedByUsedInFinancingActivities).
  - dividends_paid: dividends paid among the financing lines (PaymentsOfDividends, PaymentsOfDividendsCommonStock);
    with common and preferred dividends apart, the common. Distributions to partners or minority holders are not it.
  - buybacks: payments to buy back the company's common stock among the financing lines
    (PaymentsForRepurchaseOfCommonStock). Shares withheld for taxes are not it.
- A figure the page alone cannot settle is written down as open, with each value it could be: two lines could be it.
- One file per page: the figure, the period end, the months, the number or nothing, the unit, the line it is on, a
  note, and for an open figure its values. The files and their sha256 are committed before the reader runs.

## How it is scored

- The reader runs once on all 30 pages, after the hand files are committed. A script compares its new lines with them.
  The core figures and the income lines it gives are not scored here.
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
