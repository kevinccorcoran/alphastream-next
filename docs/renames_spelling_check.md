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

Read out on 27 December 2026 at 13:45 CET, on production's copy of 13:06. **Fail**: one page of the 30 has two figures
wrong, by one cause in the reader, not in the rule. Every page freed is the company's own.

The 30 pages, by hand (`renames_spelling_check/hand.tsv`, committed before the reader's figures were seen; scored in
`scored.tsv`):
- Every cover names the company of its CIK, under the name before the rename. Snap-on's cover prints its name as a
  picture; its statements name Snap-on Incorporated.
- 120 figures: 108 right, 2 wrong, 10 not read.
- Wrong: Apogee's 10-Q for the quarter to 2005-11-26, revenue and net income, both read as 0. Its income statement is
  titled "Consolidated Results of Operations", which the reader does not take for one. It read instead a note's
  "Condensed Statement of Operations from Discontinued Businesses", all dashes that quarter. The page prints net sales
  of 177,420 and net earnings of 8,973 thousand. Each of Apogee's 22 pages the rule frees is read the same way, and
  the clean layer takes their figures for 14 quarters, November 2005 to February 2010: revenue from -0.05 to 5.0
  million a quarter where Apogee sold 150 to 250 million, and a fourth quarter to February 2010 of 696.7 million, its
  whole year less three quarters read as 0.
- Not read: 10 lines the page prints and the reader misses (#314). Revenue with no name (Resource America,
  Pinnacle Entertainment), as "Net service revenues" (Kforce) or "Total net sales and contract revenues" (American
  Science and Engineering), and Madison Square Garden's. Radio One's net income, printed only as "applicable to
  common stockholders". Kinetic Concepts' equity, and Seneca Foods' equity, revenue and net income.

Against the SEC's tables (`sec_companies.tsv`, and each figure more than 1% off in `sec_off.tsv`):
- 67 of the 108 companies have figures the tables give for the same day: 454 figures, 388 within 1%, 392 within 1%
  of some version the tables hold.
- The 66 more than 1% off: 32 at 19 companies a later report gives otherwise, restated or reclassified; 14 at 11
  companies where the later report's equity holds the minority interest; 12 at Apogee, read from the note as above;
  8 at TaoWeave (then Glowpoint), where the tables' figure is a thousand times too small.
- 7 companies have fewer than half within 1%, each looked at by hand. None is another company's pages. Apogee's are
  its own, misread as above. Snap-on, Radio One, Time Warner and iHeartMedia: one equity each, where the later
  report's holds the minority interest. TransAtlantic Petroleum: one equity, restated later. Alpha Natural Resources:
  six figures of 2008, restated in its 10-Q of June 2009.

By the readout above, the reader's cause is fixed first and the check runs again on a fresh sample. That fix needs
the reader to run again over the pages, as #340's does.

## What changed after the first check

Written on 2026-12-27 at 14:00, before the second sample is drawn.

- Apogee's pages stay barred, as on main (`clean.STILL_BARRED`, with why), until the reader reads them right (#314).
- A page the SEC's list dates within 10 days of its filing stays barred (`clean.DATED_AT_FILING`): its date is the
  filing's, not its period's end, and the clean layer dates a page's figures at its report's date. So such a page
  would make a quarter on the wrong day, as TheStreet's 10-Q for its quarter to 2010-09-30, dated 2010-11-03.
- That takes 27 pages out of the frame: Apogee's 22, and 5 dated at their filing, at TheStreet, Glowpoint and Alpha
  Natural Resources. Three of the first sample's pages go with them: Apogee's, TheStreet's and Alpha Natural
  Resources'.

## The second check

- The frame: every page `clean.page_facts` reads with the new rule and not with main's, on the same copy: 1,021 pages
  at 107 companies.
- The sample: 30 pages, each of another company, none of them one the first sample checked. The order: the md5 of
  `renames-spelling-check-2-2026-12-27:` followed by the accession number, lowest first. A page whose company is in
  either sample already is passed over.
- Checked as the first: the company the cover names, and the four figures written down by hand and committed before
  the reader's figures are seen (`renames_spelling_check/hand_2.tsv`). Scored as the first, with the same win.
- Against the SEC's tables: the first comparison, counted again on this frame.
- Readout once, when the 30 pages are checked.

## The second check's result

Read out on 27 December 2026 at 14:10 CET, on production's copy of 13:06. **Pass**: every page is the company's own,
and no figure is read wrong.

The 30 pages, by hand (`renames_spelling_check/hand_2.tsv`, committed before the reader's figures were seen; scored in
`scored_2.tsv`):
- Every cover names the company of its CIK, under the name before the rename.
- 118 figures the pages print: 106 right, none wrong, 12 not read.
- Not read: 12 lines the page prints and the reader misses (#314). Equity with no label (Antares Pharma, SunOpta),
  named for partners or members (Sunoco Logistics, Dorchester Minerals, Eagle Rock Energy Partners), or printed as
  "Stockholders' equity" with no "Total" (Omnicell). Total assets with no label (SunOpta) or as "TOTAL" (Eagle Rock).
  Milestone Scientific's net income, printed only as "applicable to common stockholders". Xfone's equity, revenue and
  net income: the reader gives only its total assets.
- Not counted: 2 revenues printed in parts with no total. PURE Bioscience's year prints product sales of 478,263 and
  license revenue of 250,000; Avanir's quarter prints five revenue lines, each beside its cost, 5,851,979 in all. The
  reader gives the first line, product sales, as the revenue: 478,263 and 3,829,111. So the clean layer's revenue
  leaves out the rest for such a page (#314).

Against the SEC's tables (`sec_companies_2.tsv`, and each figure more than 1% off in `sec_off_2.tsv`):
- 65 of the 107 companies have figures the tables give for the same day: 429 figures, 381 within 1%, 385 within 1%
  of some version the tables hold.
- The 48 more than 1% off are the first check's 66, less Apogee's 12 and Alpha Natural Resources' 6. None is new:
  24 at 17 companies a later report gives otherwise, restated or reclassified; 14 at 11 companies where the later
  report's equity holds the minority interest; 8 at TaoWeave (then Glowpoint), where the tables' figure is a thousand
  times too small; and 2 at PURE Bioscience, a page that prints no total revenue, read as above. The first check put
  those 2 down as restated.
- 6 companies have fewer than half within 1%, each looked at by hand. None is another company's pages. Snap-on, Radio
  One, Time Warner and iHeartMedia: one equity each, the minority interest, as in the first check. TransAtlantic
  Petroleum: one equity, restated. TaoWeave: 6 of 14 within 1%, now that its page dated at its filing stays barred;
  its 8 off are the tables' figure a thousand times too small.
