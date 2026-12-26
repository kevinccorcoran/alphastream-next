# Sixth reading test for old printed pages: retained earnings by the names learned later, by hand

The question: on fresh printed pages, does the reader in `src/engine/old_pages.py` give retained earnings by a name it
learned later (`old_pages.RETAINED_LATER`) as the page prints it, and the company's whole retained earnings, at 99%?
If it passes, the clean layer may fill retained earnings from those figures, as it fills the rest of the pages'
figures.

Written on 2026-12-26 at 13:32, before any of its pages is drawn.

## Why a sixth test

The fifth test (`docs/old_pages_reading_test_5.md`) compared these figures with the SEC's own for the same days, and
failed at 92%. Six of its eight misses were read as the page prints them: the companies' later reports restated those
figures, or the page was a shell's before another company merged in. One was a true misread, a line that is only part
of retained earnings, and the reader now leaves it out. A test against later figures cannot tell a misread from a
restatement, so this one checks each page by hand, as the first four did.

## The reader

Frozen at commit 3e71b2b, `src/engine/old_pages.py` with sha256
`68b39cc1793de3edf6226b512562bc0eb66161bbfed772f56bf803313673140d`. It does not change during the test. It is given
the form, the report date and the filing date from the SEC's filing list, as the build gives them.

## The pages

- The frame: the pages the clean layer reads (`clean.page_facts` on production's copy of 26 December), filed 2006 to
  2011, on which the frozen reader gives retained earnings by a name learned later: each page read already whose
  balance sheet gave no retained earnings, read again by `sec.old_page_rows` for those names alone, as the job
  `sec-load-old-page-names` reads it.
- Left out: the pages of the fifth test's 100 compared figures, the 400 pages whose line names were listed while
  writing the names, and Microsoft's and Arbitron's pages. Listed in `docs/old_pages_reading_test_6/looked_at.txt`.
- 5 pages a filing year, 2006 to 2011: 30 pages. The order within each year: the md5 of
  `oldpages-reading-test-6-2026-12-26:` followed by the accession number, lowest first. The first five not left out.
  A year with fewer than five gives what it has, and the test counts what it drew.

## What the page prints, found by hand

For each page, from the page itself, before the reader's figure for it is seen:
- the balance sheet the report covers, and its column for the report's own date;
- each line of its equity part that is retained earnings or a part of it, and the number printed in that column;
- the unit the statement names, or the page names for it;
- written down as the number in whole dollars, with its sign: a deficit is below zero.

## How it is scored

- The reader runs once on the 30 pages, after the hand reading of each is written down. Its figure for the report's
  own date is compared with the hand's.
- Equal: the same number in whole dollars, within half a printed unit, and the page prints no other line that is part
  of retained earnings.
- A miss: any other case.
- Win: at least 99% of the 30 figures are equal, so all 30.

## Readout

- Once, when all 30 pages are checked: pass or fail at 99%, the rate as n of N, and every miss with its page, the
  figure on each side and its cause.
- No change to the reader after the draw. If it fails, the misses are fixed and a fresh 30 is drawn with a new seed,
  from the frame less every page seen so far.

## Result

Read once, on 26 December 2026 at 13:35. **Pass**: 30 of the 30 figures are equal, 100%.

- The frame held 775 pages, 59 to 185 a filing year. Each year gave its five, and every page drawn gave a figure
  from the frozen reader.
- The hand reading took each page's balance sheet as the reader splits a page into statements and tables, with its
  cells as printed. The column for the report's own date, the unit, the sign and the line were judged by hand. Unlike
  the fourth test, that split is the reader's own, so a page on which it took the wrong statement would read the
  same. So each line and number written down was then found in the page's own text, made by a converter that shares
  no code with the reader: on all 30 pages the line's first place is the balance sheet, with the number written down.
- Two pages needed a judgment. Sunshine Biopharma headed both its balance sheet's columns with March 31, 2010: the
  first is that day, as its deficit grows from the second to the first. Point.360 printed its report's date in the
  second column, after June 30, 2009.
- The files, in `docs/old_pages_reading_test_6/`: the pages drawn (`pages.tsv`), the hand reading (`hand.tsv`, with
  its sha256), the reader's figures beside it (`reader.tsv`) and the pages left out (`looked_at.txt`).
