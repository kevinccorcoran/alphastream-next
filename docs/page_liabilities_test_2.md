# Second test of total liabilities printed on old report pages, against the page

The first test (`docs/page_liabilities_test.md`) failed, 49 of 50: its miss was a page the SEC's filing list dates the
day it was signed, a month after its balance sheet, so the rule would have filled a quarter that does not exist. The
rule changed: a total a page printed stands outside the test meant for worked-out totals only where its balance sheet
is dated within 7 days of its report's own date (`OWN_REPORT_DAYS`). This test asks the first one's question again, of
the rule as it is now, with a fresh draw. The bar is the ticket's, unchanged: every total that changes, in a drawn
sample of 50, equals its printed line (#325).

Written on 2026-12-27 at 12:20, before any page of this draw was opened and before it was drawn.

## The rule

The clean layer at commit dc42d99: `src/engine/clean.py` with sha256
`aac4c46e681ac2089c03f24ca0c4e549a3c26e0f6ea05d1cd1a539b506a7e5de`, and the reader, `src/engine/old_pages.py`, with
sha256 `665108d4daa8a8628479f3d6b12b61094c0b7f72b3ee8d59aa080131c3295cd9`. Neither changes during the test. Each
figure is the value the reader keeps in `raw.sec_old_page_figures` for the figure `total_liabilities` on a balance sheet
date (`days` 0), where its `how` is not "worked out", and its balance sheet date is within 7 days of the report date
the SEC's filing list gives.

## The quarters

- Every row #325's problem finds, as `src/engine/defects.py` has it at that commit, on production's copy of 27 December
  2026, 11:37, read only. Each such page is one total that changes.
- The pages are listed once, sorted by company number and accession number, one row each, leaving out the 50 the first
  test drew.
- 50 are drawn with Python's `random.Random(3252).sample`. None is replaced.

## What the page prints, found before the figure is seen

As in the first test: from each page drawn, as fetched, the balance sheet the report covers, its column for the
report's own date, the line that gives total liabilities, its label and the number printed in that column, and the
unit the statement names, written down as the number in whole dollars. The reader of the pages sees only each page's
path and report date. The list goes to `docs/page_liabilities_test_2/printed.tsv`, and its sha256 to
`docs/page_liabilities_test_2/printed_sha256.txt`, before any figure drawn is looked at.

## How it is scored

- Equal: the figure is the number printed on the page's total liabilities line, within half a printed unit.
- A miss: any other case, or a page that prints no such line for that date.
- Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its page and cause.
- The figures are kept in `docs/page_liabilities_test_2/drawn.tsv`.
