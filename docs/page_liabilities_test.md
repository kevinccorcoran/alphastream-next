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
