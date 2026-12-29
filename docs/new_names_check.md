# Old printed pages from before a new name, checked (#320)

The question: the pages the clean layer reads once a company's later reports repeat the figures from before its new
name, are they the company's own, and read right? The clean layer reads them only if they are.

Written on 2026-12-29 at 14:57, before any page of the sample is drawn or read.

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

## Result

Read out on 29 December 2026 at 15:03 CET, on production's copy of that day. **Fail**, by two figures of one page
rounded to the thousand, 0.01% off. Every page freed is the company's own.

The 30 pages, by hand (`new_names_check/hand.tsv`, committed before the reader's figures were seen; scored in
`scored.tsv`):
- Every cover names the company of its CIK, under the name before the new one, or by then the new one already.
- 120 figures: 100 right, 2 wrong, 18 not read.
- Wrong: Hong Kong Highpower's 10-K for 2009, revenue and net income. The reader took them from the discussion's table
  of results, in thousands (70,331 and 4,443), not from the income statement, in dollars (70,331,277 and 4,443,546).
- Not read: 18 lines the page prints and the reader misses (#314). A total with no label (Piedmont's and MGM's
  revenue, Petro Resources' revenue, HCA's equity), or a label it does not take for one, as "Collaborations"
  (CombinatoRx), "Total" (Breeze-Eastern) and "Total partners' capital" (Quicksilver Gas Services).

Over every page of the frame, 26 quarters' total assets are more than four times the next quarter's or less than a
quarter of them. Each of those totals was looked up on its page, and the next quarter's on its own: one is misread.
HKN's annual report for 2005 prints its balance sheet in whole dollars, and the reader takes them for thousands: 153
billion for 153 million. The rest are what the pages print.

The clean layer built for the 199 companies alone, with the rule and without it: 1,449 quarters more and none lost. As
known on each day a row went public before, no figure is emptied and four change: two quarters' depreciation is no
longer below zero, as EPIRUS' -8,754,000 for the quarter to 2010-09-30, now 615,000, and two figures move by 502
dollars or less. Apple's quarters from December 2005 to December 2006 are there, and its years are whole from
September 2006.

## What changed after the check

- HKN's pages stay barred (`clean.STILL_BARRED`, with why), as Apogee's do, until the reader reads them right. That
  leaves 1,764 pages at 198 companies, and 1,443 quarters more.
- Highpower's two figures are left as the reader gives them: 0.01% off, and mending them needs the reader to run again
  over the pages. No second sample was drawn: the win asked for every figure right, so the check stands as failed.
