# Test of total liabilities printed on old report pages, against the page

The question: where a quarter's own old report page, read by the clean layer, prints total liabilities and the
quarter's total liabilities is blank, does the printed total the fix fills equal the page's total liabilities line?
If every one drawn does, the clean layer may let each printed page total fill outside the test meant for worked-out
totals (#325). That is the ticket's bar: go live only if every total that changes, in a drawn sample of 50, equals its
printed line, and the trial moves no other cell. This file covers the first part. The trial covers the second.

Written on 2026-12-27 at 11:47, before any page was opened and before any figure was drawn.

## The rule

The reader is frozen at commit a431703: `src/engine/old_pages.py` with sha256 `665108d4daa8a8628479f3d6b12b61094c0b7f72b3ee8d59aa080131c3295cd9`. It does not change
during the test. Each figure is the value the reader keeps in `raw.sec_old_page_figures` for the figure
`total_liabilities` on a balance sheet date (`days` 0), where its `how` is not "worked out": the page printed it.

The fix lets such a figure fill as it fills now, for a company whose worked-out totals disagreed with its filed ones
too. A total the reader worked out from the page's bottom line less equity stays judged by the test.

## The quarters

- Every row #325's problem finds (`src/engine/defects.py`) on production's copy of 27 December 2026, 11:37, as #289's deploy left it, read only: a version of a
  quarter with no total liabilities, whose own old report page, read by the clean layer for its other figures and
  public by that version, prints the total. Each such page is one total that changes.
- The pages are listed once, sorted by company number and accession number, one row each.
- 50 are drawn with Python's `random.Random(325).sample`. None is replaced.

## What the page prints, found before the figure is seen

For each page drawn, from the page as fetched, under `data/old_pages/<company number>/<accession number>/`:
- the balance sheet the report covers, and its column for the report's own date;
- the line that gives total liabilities, its label, and the number printed in that column;
- the unit the statement names;
- written down as the number in whole dollars.

That list is written to `docs/page_liabilities_test/printed.tsv` and its sha256 noted in
`docs/page_liabilities_test/printed_sha256.txt` before any figure drawn is looked at.

## How it is scored

- Equal: the figure is the number printed on the page's total liabilities line, within half a printed unit.
- A miss: any other case, or a page that prints no such line for that date.
- Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its page and cause.
- The figures are kept in `docs/page_liabilities_test/drawn.tsv`.

## Result

Read on 2026-12-27 at 12:40. The page list's sha256 is in `docs/page_liabilities_test/printed_sha256.txt`, noted before
any figure drawn was looked at.

Fail: 49 of 50 equal. Each of the 49 is the number on the page's total liabilities line, to the dollar.

The miss: the 10-Q 0001168542-10-000050, of the company numbered 1137083, which the SEC's filing list dates
2010-09-08, the day it was signed. Its balance sheet is for 31 July 2010, and prints total liabilities of 34,981,767:
the figure drawn, to the dollar. But the page prints no column for the date the clean layer files it under, so it is
a miss. The rule, as written, fills a page's total on the date its filing is listed under, and for such a page that is
a quarter that does not exist (#335).

So the rule changes: a total a page printed stands outside the test only where its balance sheet is dated within 7
days of the report's own date (`OWN_REPORT_DAYS`). A second test, written before it runs, follows in
`docs/page_liabilities_test_2.md`.
