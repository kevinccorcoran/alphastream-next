# Old printed pages read in another unit, checked by hand (#283)

The question: on every old printed page whose figures the reader now reads in another unit, does the page print them
in that unit? The clean layer reads those pages as read again only if every one does.

Written on 2026-12-26 at 21:40, before the reader runs over the pages.

## Why

Issue #283 found 31 pages the clean layer reads whose balance sheet gives total assets a thousand times too big or too
small beside the company's own figures before and after it, and 10 more beside one side only. Each was looked at on
its printed page. They fall in four groups:

- The reader missed the unit the statement prints, and borrowed another statement's or read whole dollars. It now
  reads the unit in these ways, each with a test from a real page in `tests/test_old_pages.py`:
  - "(add 000)" is thousands: Martin Marietta, 2005 and 2009.
  - A heading cell that starts with the unit, as "thousands" over the label column: CPI Corp. Cummins prints
    "Millions," there.
  - A statement's unit may sit in the lines just above any of its own tables: Avista sets its title in a table of its
    own and prints "Dollars in thousands" below it, and Knoll's title reads as none ("BALANCE SH EETS"), so its
    statement starts at the table above it. So with Fastenal, Comprehensive Care, Cutera, MAKO, Addus, CSS and
    NeuMedia.
  - A statement's own tables end at the last that holds one of its lines: Canterbury Park's and Reis's notes, set in
    tables after the cash flow statement, name thousands their statements do not print.
  - A statement set over two pages takes its unit from the part with its title: Advocat's second page says "(in
    thousands)" over whole dollars, and Chesapeake Utilities' merged a note's table in thousands.
  - A balance sheet that names no unit is read in the unit of the cash flow statement, where both print the cash the
    period ends with as the same number: Streamline Health, Medifast (2009 and 2010), lululemon (2009) and Highpower
    borrowed thousands from another table of the page.
- Right as printed: Arrow Resources, Comtech (two pages, its neighbours were misread), AMHN, Oiltanking, Trim Holding,
  Hartman and Global Eagle. A new company, a shell or a sale makes the jump.
- The page cannot tell: lululemon (2008) and Nevada Gold borrow from a table that is not their own statement, and
  their own cash flow statement is not read; American Reprographics prints no unit on its statements; Thor prints its
  unit once, above Item 1, for the whole report. These stay as read.
- Another table read as the statement: Gas Natural's and Arcadia's income statement is a table of their discussion;
  Laureate's balance sheet is a table of restatements; USMD's is another company's. These stay as read.

## The reader

Frozen for each run, and unchanged during it:

- First run: commit a49e211, `src/engine/old_pages.py` with sha256
  `78db815500489e9bdf89501d26950d562cc075add97201feedc38bc8327a7f71`.
- Second run, after the first failed: commit 5d9f0f1, sha256
  `665108d4daa8a8628479f3d6b12b61094c0b7f72b3ee8d59aa080131c3295cd9`.

## The pages

- Every page loaded on production's copy of 26 December 2026, in `raw.sec_old_page_figures`: 70,247 pages.
- Read again by the job itself, `sec-load-old-page-units` with the frozen reader, on a copy of that copy, two pages
  at once. It replaces each page on which it reads a figure in another unit than the page was loaded with.
- Checked: every page it replaces. Listed in `docs/old_pages_units_check/pages.tsv`, each with whether the clean layer
  reads it.
- Counted apart: any page whose rows change with no figure in another unit. The job leaves such a page as it is, so
  none should be found: the reader gave every row as kept on a seeded sample of 3,000 of the pages the clean layer
  reads, before this change.

## What the page prints, found by hand

For each page, and each of its statements whose figures move:

- the unit the statement prints, as printed and where: under its title, in a heading row, or above one of its tables;
  or that it prints none;
- where it prints none: the unit the page prints for its other statements, and whether the figures agree with theirs,
  such as the balance sheet's cash with the cash the cash flow statement ends with; and the figure's size beside the
  company's own figures in the SEC's tables before and after it;
- one figure of the statement as printed, written down in whole dollars: total assets, net income or cash from
  operations, else the first figure that moved.

## How it is scored

- Right: the reader's figure now equals the hand's, within half a printed unit.
- Wrong: any other case. The figure as loaded stands beside it, so a page that was right and is now wrong shows.
- Win: every statement of every page right.

## Readout

- Once, when every page is checked: pass or fail, the pages and statements checked, and every wrong one with its page,
  its figures and the cause.
- No page is mended by hand. If one is wrong, its cause is fixed in the reader, the job runs again on a fresh copy,
  and every page it replaces is checked again. The readout says so.

## Result

### First run: fail

Run on 26 December 2026 from 21:46 to 23:00 UTC, on a copy of production's copy taken at 16:25 UTC that day.

- Read again: 70,079 pages. The other 168, at 11 companies, were not read: their filing is no longer in
  `raw.sec_filings`. The clean layer reads none of them.
- Replaced: 75 pages at 29 companies, 63 of them pages the clean layer reads. No other page's rows changed.
- Checked by hand: 75 pages. 71 right, 4 wrong, each loaded right and now read wrong:
  - Atrion, 10-Q of September 2009: net income for nine months read 13,251, loaded 13,251,000. The statement prints
    "(in thousands, except per share amounts)" in its heading. Its title is also a line of the table of contents, and
    the reader took that line and the statement as one statement set over two pages, with the unit of the part with
    the title, which names none.
  - Innovo Group (now Centric Brands), 10-Ks of November 2005 and November 2006: total assets read 27,596 and 11,794,
    loaded 27,596,000 and 11,794,000. Each balance sheet prints "(in thousands)" under its title. The same cause: its
    title is also a line of the index to the statements.
  - Shire, 10-Q of March 2008: total assets read 4,322, loaded 4,322,100,000, and its other two statements the same.
    It heads its columns "March 31, 2008 $'M", which the reader did not know as millions. It had read millions in a
    later table set with the statement of operations, which the rule that a statement's tables end at the last that
    holds its lines now leaves out.
- Fixed in the reader, each with a test from its page: a statement set over two pages takes its unit from the part
  with its title only where that part holds the statement's lines, and "$'M" is millions. The job runs again on a
  fresh copy with the second reader, and every page it replaces is checked again.

### Second run

Not read yet.
