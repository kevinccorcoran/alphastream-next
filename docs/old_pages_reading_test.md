# Reading test for old printed pages

The question: on printed pages it has never seen, does the reader in `src/engine/old_pages.py` give the figures the
page prints? If it passes, page figures fill from their filing date.

Written on 2026-12-24, before any of the pages below is fetched.

## The reader

Frozen at commit 3aa2ce3. It does not change during the test.

## The pages

- Drawn from the 48,078 HTML 10-K and 10-Q pages filed 2006 to 2011, before each company's first report with a data
  file, that the earlier probe never fetched.
- 5 pages a filing year, 2006 to 2011: 30 pages.
- The order within each year: the md5 of `oldpages-reading-test-2026-12-24:` followed by the accession number, lowest
  first.
- A page that fails to fetch is replaced by the next page in its year's order. The readout lists each replacement.
- One request per filing: its full submission, fetched through `sec.download`. Kept: the main document and any EX-13.
- The reader is given the form and report date from the SEC's filing list, as it would be in the build.

| Year | The 5 pages, in order | Replacements, in order |
|---|---|---|
| 2006 | 0001193125-06-167960, 0000950152-06-006510, 0000950134-06-021561, 0001082510-06-000012, 0001003297-06-000198 | 0001193125-06-070789, 0000950123-06-002954, 0001193125-06-032691 |
| 2007 | 0001193125-07-102585, 0000950123-07-001324, 0001144204-07-067585, 0000950133-07-004277, 0001047469-07-009476 | 0000930413-07-001865, 0001104659-07-036726, 0000936392-07-000206 |
| 2008 | 0000945234-08-000223, 0000791907-08-000011, 0000950133-08-002870, 0000351998-08-000028, 0000950134-08-014966 | 0001193125-08-248977, 0000950129-08-005505, 0000950152-08-005314 |
| 2009 | 0000950123-09-060222, 0000950123-09-008648, 0001193125-09-107056, 0000876343-09-000044, 0001104659-09-030377 | 0000950134-09-000360, 0001144204-09-043579, 0000950135-09-001826 |
| 2010 | 0000950123-10-045831, 0001104659-10-026226, 0001193125-10-190144, 0001078782-10-001146, 0000950123-10-007634 | 0000950123-10-046886, 0001324592-10-000017 |
| 2011 | 0001104659-11-069929, 0001193125-11-226657, 0001108017-11-000359, 0000950123-11-043901, 0001193125-11-161192 | 0001193125-11-260770, 0001144204-11-051772, 0001193125-11-068867 |

## What the page prints, found by hand

- Each page's statements are read as plain text, made by a converter that shares no code with the reader. This is
  done for all 30 pages before the reader runs on any of them.
- For each page, every figure the reader covers is written down for each of the report's own periods the page prints:
  the three months and the year to date in a quarterly report, the year in an annual report, and the balance sheet
  date. Last year's columns are not part of the test.
- Only the three statements are read: the income statement, the balance sheet and the cash flow statement, with their
  parenthetical lines. Not selected data, not the notes, not quarterly tables.
- Each figure is written down as printed, with the unit the page means for it, such as "in thousands". Where the
  printed numbers show the stated unit cannot apply, for example share counts printed whole under a heading in
  thousands, the hand check writes down the unit the numbers show and says why.
- One file per page: the figure, the period end, the months, the printed number, the unit and the line it is on.
- What each figure is:
  - revenue: the income statement's total revenue line, such as total revenues, net sales or revenues. Where it prints
    gross and net revenue, the net. Where no single line is the whole, it is not printed.
  - net_income: the company's own net income or loss: net income, or where noncontrolling interests are taken out,
    the line attributable to the company. Before preferred dividends, unless the page prints no other line.
  - pretax_income: income or loss before income taxes. Where more than one such line is printed, the one named total,
    or else the first.
  - eps_basic, eps_diluted: net income or loss per common share, basic and diluted, for the whole net income, not
    continuing operations alone. A line for basic and diluted together gives both. With more than one class of stock,
    the first class printed.
  - shares_basic_average, shares_diluted_average: the weighted average shares behind basic and diluted earnings per
    share, as the income statement prints them. A line for both gives both. With more than one class, the first.
  - operating_cash_flow: net cash from operating activities, the total. Where continuing and discontinued operations
    are printed with no total, the continuing operations line.
  - cash: the balance sheet's cash and cash equivalents. Not restricted cash. A line that adds investments to cash is
    not it.
  - total_assets: total assets.
  - total_liabilities: total liabilities. Where the balance sheet prints no total, it is worked out as the clean layer
    does: the bottom line less total equity with noncontrolling interests (on older balance sheets, the company's
    equity and any minority interest printed outside the liabilities), and less any redeemable stock or temporary
    equity printed between the liabilities and the equity. Only if above zero. A figure worked out this way counts as
    printed.
  - equity: the company's own total equity, before noncontrolling interests. Where the balance sheet prints only a total
    with them, that total.
  - retained_earnings: retained earnings or accumulated deficit, or for a company in its development stage, the
    deficit accumulated during it.
  - shares: common shares outstanding at the balance sheet date, as the balance sheet or its parenthetical prints them.
    "Issued and outstanding" counts. Issued shares less treasury shares, not printed as one count, is not printed.
    With more than one class, the first.
- Where these rules leave a figure open, because two lines could be it, the figure is written down as not printed,
  with a note.

## How it is scored

- The reader runs once on all 30 pages, after every page's file is written. A script compares its figures with the
  files.
- Win: at least 99% of the figures the reader gives equal what the page prints. Equal means the same number in whole
  dollars or shares: the printed number times its unit. Per share figures are equal to the printed cent.
- A figure the reader gives that the page does not print is a miss. So is a figure for a period the page does not
  print.
- A figure the reader leaves blank is not counted in the 99%. It is reported as coverage: figures given, of figures
  written down.
- A page that gives no figures and prints none counts for nothing on either side.

## Readout

- Once, when all 30 pages are checked: pass or fail at 99%, the rate as N of M, the coverage, and every miss with its
  page and the figure on each side.
- No change to the reader after the first page is read.
