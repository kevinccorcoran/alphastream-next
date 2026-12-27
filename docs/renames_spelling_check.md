# Old printed pages freed by a rename that only changes spelling, checked (#320)

The question: the pages the clean layer reads once a rename that only changes spelling, spacing or legal form stops
barring them, are they the company's own, and read right? The clean layer reads them only if they are.

Written on 2026-12-27 at 13:15, before any page of the sample is drawn or read.

## Why

The clean layer reads no page from before a company changed its name, up to its first report with figures in the
SEC's tables (`clean.page_facts`). That guards against a reverse merger, whose later reports give another company's
history. But it also bars pages at renames that change no name: "KFORCE  INC" to KFORCE INC, THESTREET COM to
THESTREET, INC., Shire Ltd. to Shire plc (#320). Such a rename now bars no page. A rename to a new name still does,
as Brush Engineered Materials to Materion.

A rename only changes spelling, spacing or legal form when the two names give the same letters and digits once case,
spaces, punctuation, a legal form at the end (Inc., Corp., Ltd., plc, L.P. and the like), a state tag such as /DE/
and a "The" before it are set aside (`clean.name_letters`), or when they are one letter apart in a name of ten or more,
as STREEAMLINE to STREAMLINE.

## The pages

- The frame: every page `clean.page_facts` reads with the new rule and not with main's, on production's copy of 27
  December 2026, taken at 13:06 CET: 1,048 pages at 108 companies.
- The sample: 30 pages, each of another company. The order: the md5 of `renames-spelling-check-2026-12-27:` followed
  by the accession number, lowest first. A page whose company is in the sample already is passed over.

## What is checked on each page of the sample, by hand

From the page itself, before the reader's figures for it are seen:
- the company the cover names, and whether it is the company of the CIK: the name before the rename, or the same
  company by its address and business;
- the balance sheet's total assets and total equity at the report's own date, and the income statement's revenue and
  net income for the period the report covers, written down in whole dollars by the unit the statement prints.

Then each is set beside the figure the page was loaded with (`raw.sec_old_page_figures`).

## How it is scored

- Right: the loaded figure equals the hand's within half a printed unit.
- Wrong: any other case, with its cause.
- A figure the page prints and the reader does not give is counted apart, as not read. A figure the page does not
  print is not counted.
- Win: every page the company's own, and every figure read right.

## Against the SEC's tables, for every company

Each freed page's total assets, equity, revenue and net income beside the same company's figure in the SEC's tables
for the same day, and for a flow the same length within 10 days, as its later reports give it on the other side of the
rename. Counted: the figures compared, and those within 1%. A company with figures compared, fewer than half of them
within 1%, is looked at by hand. If its pages are another company's, its rename is a new name after all, and its pages
stay barred. A restatement explains a difference, and is said so.

## Readout

- Once, when the 30 pages are checked: pass or fail, each wrong figure with its page and cause, and the counts against
  the SEC's tables with each company looked at by hand.
- No figure is mended by hand. A wrong figure's cause is fixed in the reader or in the rule, and the check runs again
  on a fresh sample.

## Result
