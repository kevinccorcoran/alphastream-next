# Old printed pages whose figures are rounded to a unit, checked by hand (#340)

The question: on every old printed page whose figures the reader now reads in another unit, because a statement
names the unit its figures are rounded to, does the page print them in that unit? The clean layer reads those pages
as read again only if every one does.

Written on 2026-12-27 at 11:00, before the reader runs over the pages.

## Why

Xenonics heads its statements from September 2007 to March 2011 "Rounded in thousands", over figures printed in whole
dollars: its balance sheet of June 2010 prints cash of "$ 502,000" and total assets of "4,681,000". The reader took
"in thousands" for the unit, so each figure is a thousand times too big: total assets of 4.7 billion, and 25.5 billion
shares (#340). Its statements up to June 2007 print "in thousands" over figures in thousands, as cash of "$ 890", and
are read right.

The reader now reads a unit the figures are said to be rounded to, as "Rounded in thousands" or "rounded to the
nearest thousand", as whole dollars, with a test from Xenonics' page in `tests/test_old_pages.py`.

## The reader

Frozen for the run, and unchanged during it: its commit and the sha256 of `src/engine/old_pages.py`, written here
when it runs.

## The pages

- Every page loaded on production's copy of 27 December 2026, refreshed at 06:16 CET, in `raw.sec_old_page_figures`,
  whose text says "rounded" up to 60 letters before "thousand", "million", "billion" or "000", as the reader sees it:
  decoded, tags stripped, entities read, case ignored. Only on such a page can the new rule read a unit otherwise.
  Found by a search of every page on disk.
- Read again by the job's own steps, the reading and the replacing of `sec-load-old-page-units`, with the frozen
  reader, on a copy of that copy. It replaces each page on which it reads a figure in another unit than the page was
  loaded with.
- Checked: every page it replaces. Listed in `docs/old_pages_rounded_check/pages.tsv`, each with whether the clean
  layer reads it.
- Counted apart: any page whose rows change with no figure in another unit. The job leaves such a page as it is.

## What the page prints, found by hand

For each page, and each of its statements whose figures move:

- the unit the statement prints, as printed and where, or that it prints none;
- one figure of the statement as printed, written down in whole dollars: total assets, net income or cash from
  operations, else the first figure that moved;
- whether its figures end in the zeros of the unit they are rounded to, and the figure's size beside the company's
  own figures in the SEC's tables.

## How it is scored

- Right: the reader's figure now equals the hand's, within half a printed unit.
- Wrong: any other case. The figure as loaded stands beside it, so a page that was right and is now wrong shows.
- Win: every statement of every page right.

## Readout

- Once, when every page is checked: pass or fail, the pages and statements checked, and every wrong one with its page,
  its figures and the cause.
- No page is mended by hand. If one is wrong, its cause is fixed in the reader, the pages are read again on a fresh
  copy, and every page replaced is checked again. The readout says so.

## Result
