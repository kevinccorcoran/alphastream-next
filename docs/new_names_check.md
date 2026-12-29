# Old printed pages from before a new name, checked (#320)

The question: the pages the clean layer reads once a company's later reports repeat the figures from before its new
name, are they the company's own, and read right? The clean layer reads them only if they are.

Written on 2026-12-29 at 15:30, before any page of the sample is drawn or read.

## Why

The clean layer read no page from before a company's new name, up to its first report with figures in the SEC's tables
(`clean.page_facts`). That guards against a reverse merger, whose later reports give another company's history. But it
also barred the pages of companies that only took a new name: Apple Computer became Apple on 2007-01-04, and its five
reports from December 2005 to December 2006 were not read.

Such a page is now read when the company's reports for periods after the new name repeat the figures printed before it
(`clean.NEW_NAME_REPEATS`): two figures or more, and four fifths of those both sides give, within half a percent. The
later figures come from the SEC's tables, or from a later page's year so far less its own quarter. A page the later
reports give two or more figures for and repeat none of stays barred, with every page before it. The end of a shell
(8-K item 5.06) bars its pages whatever they give.

## The pages

- The frame: every page `clean.page_facts` reads with the new rule and not with main's, on production's copy of 29
  December 2026: 1,770 pages at 199 companies.
- The sample: 30 pages, each of another company. The order: the md5 of `new-names-check-2026-12-29:` followed by the
  accession number, lowest first. A page whose company is in the sample already is passed over.

## What is checked on each page of the sample, by hand

From the page itself, before the reader's figures for it are seen:
- the company the cover names, and whether it is the company of the CIK: the name before the new one, and the same
  business as after it;
- the balance sheet's total assets and total equity at the report's own date, and the income statement's revenue and
  net income for the period the report covers, by the unit the statement prints.

Then each is set beside the figure the page was loaded with (`raw.sec_old_page_figures`).

## How it is scored

- Right: the loaded figure equals the hand's within half a printed unit.
- Wrong: any other case, with its cause.
- A figure the page prints and the reader does not give is counted apart, as not read. A figure the page does not
  print is not counted.
- Win: every page the company's own, and every figure read right.

## Over every page of the frame

A quarter whose total assets are more than four times the next quarter's, or less than a quarter of them, is looked at
by hand: a purchase, a sale or a tiny company explains it, or its page is misread or another company's.

## Readout

- Once, when the 30 pages are checked: pass or fail, each wrong figure with its page and cause.
- No figure is mended by hand. A wrong figure's cause is fixed in the reader or in the rule, and the check runs again
  on a fresh sample.
