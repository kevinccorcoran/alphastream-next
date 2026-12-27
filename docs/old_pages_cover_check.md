# The cover's count of shares outstanding on old report pages, checked (#317)

The question: does the reader give each old report page's count of shares outstanding as its cover prints it, and
none where the cover gives no count of common shares that can stand for the company's?

Written on 27 December 2026 at 14:40 CET, before the sample is drawn.

## Why

The clean layer takes a report's count of shares outstanding from its cover in the SEC's tables
(`dei:EntityCommonStockSharesOutstanding`), filed under the quarter the report covers. A quarter read from an old
report's printed page has no such count: the reader reads only the three statements. 40,012 of 57,776 page quarters
have no shares figure (#317). Airgas's 10-Q for its quarter to 2006-06-30 prints on its cover "Shares of common stock
outstanding at August 7, 2006: 77,801,186 shares".

## What the reader reads (`old_pages.cover_shares`)

- The cover: the page's words from the company's name up to the heading of the report's first part, its first item
  or its index.
- The first sentence there that says what is outstanding and gives a count, or its question and the table cells that
  answer it, as "Class | Outstanding at April 28, 2007 | Common Stock, $.008 Par Value | 39,736,525".
- Not the words on the market value of the shares held by others than the company's insiders, nor a count the
  sentence leaves out, as "excluding 20,548,963 shares held by" its subsidiaries.
- Where the cover gives counts at two dates, the latest: a 10-K's at the latest practicable date, not at its market
  value's. None dated after the report was filed.
- Classes summed where the cover gives a count for each class it names. None where it counts units, as a
  partnership's, or gives two counts that are not each a class's, or names a class it gives no count for.
- The count is kept as a figure of its own, `cover_shares`, dated the day the cover gives. The clean layer does not
  read it until a second pull request.

## The pages

- The frame: every page `clean.page_facts` reads, on production's copy of 27 December 2026, taken at 13:06 CET:
  57,936 pages at 3,755 companies.
- Not the 440 pages looked at while the reader was written: 40 drawn by the md5 of `cover-explore-317:` followed by
  the accession number, and 400 by `cover-explore-317-b:`.
- The sample: 100 pages, each of another company. The order: the md5 of `cover-check-317-2026-12-27:` followed by the
  accession number, lowest first. A page whose company is in the sample already, or that was looked at, is passed
  over.

## What is checked on each page, by hand

From the cover itself, before the reader's figure for it is seen:
- what it prints: one count of one class, a count for each of two classes or more, units, or no count;
- each count, and the day it is given at.

Written down in `old_pages_cover_check/hand.tsv`, and committed before the reader's figures are seen.

The pages drawn are in `old_pages_cover_check/drawn.tsv`. In `hand.tsv`, `prints` is what the cover prints, `counts`
its counts in the order printed, `day` the day they are given at, and `expected` the count the reader should give,
blank where it should give none. Two kinds the list above did not foresee, settled before the reader's figures are
seen:
- `registrants`: one cover for several companies, each with its count (Allegheny Energy, Inc., Monongahela Power
  Company and Allegheny Generating Company). Expected: the page's company's own count. It counts as a cover that
  prints one class's count, so no count there fails the check.
- `issued`: a count of shares issued that the cover does not call outstanding. Expected: none.

The reader scored is `src/engine/old_pages.py` as committed with the hand values: last changed at 14:38, before the
draw at 14:40 (sha256 `d89877ee91ac0c0e8c96372b7060219a93e5c9465d48d9e74d301361807cabc5`).

## How it is scored

- Right: the reader's count equals the cover's, or the sum of its classes where it gives a count for each class it
  names; or no count where the cover gives units or none.
- Wrong: a count other than the cover's, a count where the cover gives units or none, or classes summed where one is
  missing. With its cause.
- Not read: no count where the cover prints one, counted apart, with its cause.
- Win: none wrong, and every cover that prints one class's count in whole shares read, as #317's Done when asks.

## Against other counts

For each page of the sample and each of the 440 looked at: the count beside the page's own average basic count for
its period, and its balance sheet's count where read. Counted: those within a fifth, 0.8 to 1.25 times. Each further
off is looked at by hand, and its reason said where the page gives one: shares issued after the period, a class the
average count leaves out. And for each company of the sample whose next report has a cover count in the SEC's tables,
within 120 days of the page's, the two side by side.

## Readout

Once, when the 100 pages are checked: pass or fail, each wrong count with its page and cause, each not read with its
cause, how many covers summed classes, and the counts against the other counts.

No count is mended by hand. A wrong count's cause is fixed in the reader, and the check runs again on a fresh sample.

## Result of the first check: fail

Read out on 27 December 2026 at 15:10 CET. In `old_pages_cover_check/scored.tsv`.

- 100 pages: 97 right, 1 wrong, 2 not read. Right: 93 counts, and no count at the 3 covers that count units and the
  one that counts shares issued.
- Wrong: Beasley Broadcast Group's 10-Q for its quarter to 2007-03-31 gives 7,275,707, its Class A shares alone. Its
  cover gives Class A and Class B each in a row of its own, 23,988,450 together. The cause: the Class B row, of 87
  letters, was longer than a further class's row could be (80), and with one count read whose words name no class,
  the reader did not check the classes the cover names.
- Not read: Valmont Industries' 10-Q for its quarter to 2010-03-27, whose count stands in the cell before its words,
  "26,324,409 | Outstanding shares of common stock as of April 21, 2010". And Polymer Group's 10-Q for 2007-06-30,
  which counts its Class A, B and C shares and says "No shares of Class D or Class E common stock were outstanding":
  the reader took Class D and E for classes named with no count.
- Classes summed: 6 covers, of the 8 that give a count for each of two classes or more. The other 2 are Beasley's and
  Polymer Group's.
- The cover for three companies, Allegheny Energy's, read right: 165,710,517, its own count, which comes first.
  `clean.page_facts` reads no page filed under two companies or more, and the SEC's list holds this one under
  Allegheny Energy alone.

Against other counts:
- The sample's 94 counts: 67 beside an average basic count, 66 within a fifth. The one off is Beasley's wrong count
  (0.311 times). 26 beside a balance sheet count, 25 within. The one off is ZAP's (1.601 times): its balance sheet
  count was read from its label's second count, the year's start, "103,308,587 shares and 64,630,608 shares issued and
  outstanding". The cover's 103,448,400 is 1.001 times the first.
- The 440 looked at: 426 counts. 247 beside an average basic count, 233 within. 107 beside a balance sheet count, 103
  within. The 16 off: the count at the period's end, or shares sold within it, above the period's average: Eco-Trade,
  Dune Energy, Hill International, Dogwood Therapeutics, I.D. Systems (a public offering on 15 March 2006), EnSync
  (shares sold through the year), Groove Botanicals twice (shares issued for its acquisitions). Shares issued after
  the period: Internap (its acquisition of VitalStream), Yield10 Bioscience (filed after its public offering), Agritek
  (filed two years late) and Azzurra Holding (100,000 shares, filed a year late, after its plan of reorganization).
  Two classes summed on the cover, one on the balance sheet: Arctic Cat. Not said on the page: Skilled Healthcare
  (Genesis Healthcare now, two classes, 1.366 times the year's average) and Novo Integrated Sciences (1.445 times).
- The SEC's tables: 5 companies of the sample have a cover count there within 120 days after the page's. All 5 are
  within 0.987 to 1.024 times it.
