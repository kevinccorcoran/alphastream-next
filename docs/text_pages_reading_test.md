# Reading test for old reports set as plain text

The question: on plain text reports it has never seen, does the reader (`src/engine/text_pages.py` and
`src/engine/old_pages.py`) give the figures the report prints?

Written on 2026-12-29, before any of the reports below is fetched.

## Why

2,556 10-Ks and 10-Qs of 469 pool companies, filed from 2006 to 2011, are plain text files. The earlier fetch took only
web pages, so these quarters have no row. Their statements are laid out in spaces, which the reader could not read.

## The reader

Frozen at commit dda947d. It was written on 159 web pages already on disk that set their statements as printed
text (`<pre>`) and gave no figure before. None of them is among the reports below. It does not change during the test.

## The reports

- The 2,556 reports in the order of the md5 of `text-pages-reading-test-2026-12-29:` followed by the accession number,
  lowest first. The first 30 are the test (`drawn.tsv`).
- One that fails to fetch is replaced by the next in that order (`spare.tsv`). The readout lists each replacement.

## What the report prints, found by hand

- Six figures of each report, for its own period: revenue, net income and cash from operations, over the three months
  and the year so far in a 10-Q or the year in a 10-K, and total assets, equity and cash at the balance sheet date.
- The rules for each are those of `docs/old_pages_reading_test.md`.
- They are written to `hand.tsv` from the report's own text, before the reader's figures for that report are seen.
- A figure these rules leave open is written down as not printed, with a note.

## How it is scored

- Win: at least 99% of the figures the reader gives equal what the report prints. Equal means the same number in whole
  dollars: the printed number times its unit.
- A figure given that the report does not print, or for a period it does not print, is a miss.
- A figure left blank is not counted in the 99%. It is reported as coverage: figures given, of figures written down.
- It fails below 99%. The reader may then be changed, and a new test draws the next 30 reports.

## A second check, on every report read

- Within a company, a quarter and the year so far before it add up to the next year so far. The share that does is
  reported, and each that does not is looked up on its page.

## Readout

Not read yet.
