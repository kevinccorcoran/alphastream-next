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

Read on 2026-12-29 at 16:46. The 30 reports drawn were all fetched, so none was replaced. The hand reading
(`hand.tsv`) was committed before the reader ran on any of them. Each figure is in `scored.tsv`.

- Of 175 figures the reader gives, 174 equal what the report prints: 99.4%. **Pass.**
- The miss: Fremont General's cash from operations for the nine months to September 2006. The reader takes the line
  before its loans held for sale, 175.0 million, and the statement's total is a loss of 24.3 million.
- Coverage: 175 of the 218 figures written down, 80%. The 43 left blank:
  - 9 are the year so far, printed as a statement of its own below the quarter's: the reader takes the first (ePlus,
    Cadiz, Anaren, Gasco).
  - 6 are all of American Biltrite's, whose statements print each part of the group beside the whole.
  - 5 are Benihana's, which names its periods of 12 and 40 weeks "three periods" and "ten periods".
  - 5 are Synovis Life's income statement and balance sheet, not looked into.
  - 7 are totals printed with no name, or under a bare "Total" (PAR Technology, Atrion, Gasco).
  - 4 are on balance sheets set in two parts (Keystone, C&D Technologies, Dynasil), 3 on one with three dates (Tootsie
    Roll), and 4 are single lines at three other companies.

## The second check read out

All 2,556 reports were loaded into a copy of 677 companies, and the 1,101 pages that gave no figure were read again.

- 3,237 sums of a quarter and the year so far before it: 3,094 add up to the next year so far, 143 do not.
- Each of the 143 was looked up. Both reports print the figures as read. In 142 the company changed its earlier
  quarters later, or printed a heading wrong: RadNet's report of September 2008 heads two columns with each other's year.
- One is misread: Princeton Capital's pretax gain of $29,500 for the quarter to June 2010, on a line named "Net loss",
  is read as a loss.

## Changed after the readout

Looking up figures a thousand times off showed three faults. The reader was changed on 2026-12-29, after the test:

- A unit printed as "(000's, except share amounts)" is thousands. Landauer's balance sheets were read in whole dollars.
- A sentence that starts like a title is no title: "Condensed unaudited balance sheets for the years ended September
  30, 2006 and 2005, converted into U.S. dollars ...". Landauer's total assets were read from its Japanese venture's.
- A table with sales at 100 in every column is percentages, also when its line is named "Net sales" or "Revenue", not
  "Total revenues". PetMed Express's sales for the year to March 2006 were read as 100.

Read again, 13 of the 3,657 pages give other figures, each looked at. The scores of the 30 reports drawn are the same:
174 of 175, and 175 of 218. No new reports were drawn, so the 99.4% is the reader's before these three changes.
