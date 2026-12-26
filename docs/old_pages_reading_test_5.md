# Fifth reading test for old printed pages: retained earnings by the names learned later

The question: where the reader gives a page's retained earnings by a name it learned later
(`old_pages.RETAINED_LATER`), is it the company's retained earnings, at 99%? If it passes, the clean layer may fill
retained earnings from those figures, as it fills the rest of the pages' figures.

Written on 2026-12-26 at 13:14, after the pages were read again and before any figure is compared.

## Why a fifth test

The second test (`docs/old_pages_reading_test_2.md`) checked the fourteen core figures, retained earnings among them,
read by the names `old_pages.RETAINED` knows. The reader now knows more names, such as "Accumulated (deficit)",
"Deficit accumulated during the exploration stage" and "Earnings reinvested in the business", read only on a page that
prints no line by a name it knew. Those names are new, so they get a test of their own. Every other figure is read
exactly as before: the job that reads the pages again adds only the figures read by the new names.

## The reader

Frozen at commit f7e3c7a, `src/engine/old_pages.py` with sha256
`45475c4dec2c3c5117bae619baebd57ab88fe1e469d46fffdaa0eda3fad17937`. It does not change during the test. It is given
the form, the report date and the filing date from the SEC's filing list, as the build gives them.

## The figures

- Every figure the job `sec-load-old-page-names` gives on production's copy of 26 December 2026: each page read
  already whose balance sheet gave no retained earnings, read again with `sec.old_page_rows` for the names learned
  later alone, as the job reads it. The copy is read only.
- Compared: each such figure whose company and balance sheet date the SEC's tables also give retained earnings for:
  `RetainedEarningsAccumulatedDeficit` in us-gaap, a balance, from any report's data. Those come mostly from a later
  report's column for the year before.

Unlike the earlier tests, no page is checked by hand: the company's own figure for the same day, from its data, is
the answer. That checks every figure that has one, not 30 pages.

## How it is scored

- Equal: the page's figure is within half a percent of a figure the SEC's tables give for that company and day, or
  within one printed unit of it. A figure a later report restated is still the company's figure for that day.
- Each figure compared is equal or a miss.
- Win: at least 99% of the figures compared are equal.
- Coverage is reported apart and is not part of the win: the figures compared, of all the figures the job gives.

## Readout

- Once: pass or fail at 99%, the rate as n of N, the coverage, and every miss with its page, both figures and its
  cause where the page shows it.
- No change to the reader after the comparison. If it fails, the names that miss are left out by a fix, and a new
  test compares again.

## Result

Read once, on 26 December 2026 at 13:29. **Fail**: 92 of the 100 figures compared are equal, 92%, under 99%.
Coverage: 100 of the 1,591 figures the job gives, on 1,577 pages at 268 companies, have a figure for the same
company and day in the SEC's tables.

The 8 misses, each looked at on its page:

| Company | Page | Day | The page's figure | The SEC's | Cause |
|---|---|---|---|---|---|
| Ford Motor | 0001140361-09-005071 | 2008-12-31 | -16,145 million | -16,355 and -16,316 million | Read as printed. Ford's later reports restated it, and differ from each other |
| Arbitron | 0000950123-11-017475 | 2010-12-31 | 313,226 thousand | 74,184 thousand | **Misread.** "Retained earnings subsequent to spin-off" is one part. The page prints the other above it: "Net distributions to parent prior to March 30, 2001 spin-off", (239,042) |
| Natus Medical | 0001193125-10-056803 | 2009-12-31 | 5,737 thousand | 6,994 thousand | Read as printed. The SEC's figure comes only from its report of April 2013 |
| Streamline Health | 0000950123-11-035327 | 2011-01-31 | -30,479,368 thousand | -30,479,368 | The page's balance sheet printed whole dollars and named no unit. It took the income statement's thousands, as every balance sheet figure the page gave did |
| General Steel | 0001144204-11-015273 | 2010-12-31 | -24,086 thousand | -51,793 thousand | Read as printed. The SEC's figure comes only from its reports of 2013 |
| Multimedia Platforms | 0001044764-11-000060 | 2010-12-31 | -467,464 | -822,330 and -892,604 | Read as printed. The SEC's two figures for that day differ from each other |
| Radius Health | 0001104659-11-016437 | 2010-12-31 | -134,127 | -128,252 thousand | Read as printed, from the shell MPM Acquisition Corp before its merger of May 2011. The SEC's figure is the company that merged in. The clean layer reads no page from before such a change |
| XMax | 0001185185-11-000127 | 2010-12-31 | -32,462 | 207,271 | Read as printed, from the shell Stevens Resources before it became Nova Lifestyle in 2011. As above |

One name misreads: a line of retained earnings since a spin-off, beside what was paid the parent before it. The fix
reads no name that ends "subsequent to", and reads none beside a line about a spin-off or distributions to a parent
(`old_pages.RETAINED_PART`). One misread is the page's unit, not its name: it is the core figures' as well.

Six of the eight are read as the page prints them. The company's own later figures differ, so a test against them
cannot pass whatever the reader does. The next test checks the pages by hand, as the first four did
(`docs/old_pages_reading_test_6.md`).
