# Test of old report pages dated by the period they give (#335)

The question: where the SEC's index gives an old report's page the day it was filed, the clean layer now dates the
page's figures by the period the page gives. Does each figure that moves keep its value and land on the quarter its
printed page names? That is #335's go-live test for these pages: go live only if 99% of the moved figures do, in 30
pages drawn at random.

Written on 2026-12-27 at 11:05, before the rule runs on any copy.

## The rule

Frozen at commit 0111f47: `src/engine/clean.py` with sha256
`5e3e3c4196454cd2c3b9d7a27e3172b0fa1a036a76d4adf768f13b4ff59d5307`. It does not change during the test.
- `page_facts` dates each figure of a page by the day the page's figures end, the period its headings give
  (`raw.sec_old_page_figures.period_end`), where the SEC's index date is within 10 days of the day the report was filed
  (`NEAR_DAYS`). Any other page is dated by its index date, as before.
- `report_dates` dates such a page the same, so the page's quarter is the period it gives.

Added at 11:31, before any rebuilt copy is read: main was merged in after #289 went live, at commit b235dfb
(`src/engine/clean.py` with sha256 `4800105ae7de6241220ab068eafda9fe0d69d4652683c142362324a6eaab5977`). The rule is
the same. The only change is #289's: a page read again in another unit is read as it is read now, so the day a page's
figures end comes from `raw.sec_old_page_figures` alone. The test runs on this commit.

## The pages

- On a copy of production's warehouse of 27 December 2026, 06:16, read only.
- Every page the clean layer reads there (its accession number is in `clean.reported`, and `raw.sec_facts` holds none
  of its figures), of a 10-K or 10-Q, whose index date is within 10 days of the day it was filed and is not the day its
  figures end: 638 pages at 218 companies.
- 30 are drawn at random: Python's `random.Random(335).sample(sorted(accession_numbers), 30)`.
- Pool Corp's 10-Q 0000945841-07-000084 is checked beside them, as #335's Done when names it: its quarter to
  2007-09-30 should read revenue of 527,434,000.

## What the page prints, found before the moved figures are seen

For each page drawn, from its main document as filed (`data/old_pages/<cik>/<accession number>/`):
- the period it covers, as its cover names it ("For the quarterly period ended September 30, 2007", "For the fiscal
  year ended December 31, 2007"), or, where the cover names none, the column its first statement heads for the
  report's own period;
- written down as a date, with the words it was read from.

That list is written to `docs/page_dates_test/printed.tsv` and its sha256 noted before the rebuilt copy is read.

## How it is scored

- Before: production's copy. After: a copy of it rebuilt with the rule (`clean.build`).
- Each figure the page gives, as the clean layer reads it: the rows of `clean.reported` with the page's accession
  number, matched before and after by figure and length (`nq`: a balance, one quarter, or a year so far).
- A figure moves when its period end after is not its period end before.
- It keeps its value when its value after is its value before.
- It lands on the named quarter when its period end after is the date the printed page names.
- Pass: at least 99% of the moved figures of the 30 pages keep their value and land on the named quarter.
- Reported apart, not part of the pass: figures read only after, or only before, such as a 10-Q's cash flow lines,
  read once their year so far counts from the right year end; and for each page, whether `clean.fundamentals` has a
  row on the named quarter at the page's version, and none on its index date.

## Readout

- Once, when the 30 pages are scored: pass or fail, the count as n of N, and every miss with its page, both dates, both
  values and its cause.
- No change to the rule after the figures are seen. If it fails, the rule is narrowed so that it takes no miss, the
  narrowing is written here, and 30 more pages are drawn and scored the same way.

## Result

Read out once, on 2026-12-27 at 14:57.

- Before: a copy of production's warehouse of 27 December, 11:37, after #289 went live. The same 638 pages are read
  there, and all 30 pages drawn. After: that copy with its clean and features layers rebuilt at commit a257b09, whose
  `src/engine/clean.py` is the one frozen above (sha256 `4800105a…`).
- **Pass: 703 of 703 moved figures (100%) keep their value and land on the quarter their printed page names.** No
  miss.
- Every figure the 30 pages gave before moved. None stayed on its index date.
- Read only after: 119 lines of a 10-Q's cash flow statement on 22 pages (operating, investing and financing cash flow,
  depreciation, capex, stock compensation, dividends and buybacks), read now that their year so far counts from the
  right year end. Read only before: none.
- `clean.fundamentals`: each of the 30 pages has a row on the quarter its page names, at the page's own version. None
  has a row on its index date after; 29 had one before.
- Pool Corp: its quarter to 2007-09-30 reads revenue of 527,434,000, fiscal 2007 Q3, and nothing sits on 2007-10-30.

Files in `docs/page_dates_test/`: `moved.tsv`, each moved figure before and after; `one_side.tsv`, the figures read on
one side only; `readout.txt`, the scoring script's output.
