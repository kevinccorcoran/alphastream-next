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

Read out on 27 December 2026 at 14:47 CET. In `old_pages_cover_check/scored.tsv`.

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
  within. The 15 off: the count at the period's end, or shares sold within it, above the period's average: Eco-Trade,
  Dune Energy, Hill International, Dogwood Therapeutics, I.D. Systems (a public offering on 15 March 2006), EnSync
  (shares sold through the year), Groove Botanicals twice (shares issued for its acquisitions). Shares issued after
  the period: Internap (its acquisition of VitalStream), Yield10 Bioscience (filed after its public offering), Agritek
  (filed two years late) and Azzurra Holding (100,000 shares, filed a year late, after its plan of reorganization).
  Two classes summed on the cover, one on the balance sheet: Arctic Cat. Not said on the page: Skilled Healthcare
  (Genesis Healthcare now, two classes, 1.366 times the year's average) and Novo Integrated Sciences (1.445 times).
- The SEC's tables: 5 companies of the sample have a cover count there within 120 days after the page's. All 5 are
  within 0.987 to 1.024 times it.

## What changed, and the second check

What changed in the reader, for the causes the first check found:
- A count alone in the cell before its words is read where no count follows them, as Valmont's "26,324,409 |
  Outstanding shares of common stock as of April 21, 2010". Not after a cell of "$" alone: that is a market value.
- A further class's row of its own may be longer than 80 letters where it counts the shares outstanding of a class
  named by its letter and not named before, with one count, at the same day or none: Beasley's "Class B Common Stock,
  $.001 par value, 16,712,743 Shares Outstanding as of May 4, 2007".
- A class the cover says it has no shares of is counted, as none: Polymer Group's Class D and Class E.
- None where another sentence of the cover counts the shares outstanding of a class named by its letter that the
  count read leaves out.

On 2,000 other pages of the frame, drawn by the md5 of `cover-regress-317:` followed by the accession number (in
`old_pages_cover_check/compared.txt`), the reader before and after give the same on 1,989. The 11 that differ, each
looked at:
- 5 gave one class alone, and now sum each class the cover counts, as "Shares of Class A common stock
  outstanding—129,766,060 shares at February 20, 2008 | Shares of Class B common stock outstanding—23,708,639 shares".
- 4 gave one class alone, and now give none: two classes' counts given "respectively"; the second class's words that
  name the first, "convertible on a one-for-one basis into Class A common stock" (two pages of one company); and the
  first class's words "excluding 43,637 shares held in treasury".
- 2 gave none, and now give the cover's count: a count alone in the cell before its words, and three classes, the
  third in a sentence of its own.

On the 540 pages looked at, they differ on 4: the first check's 3, now right, and a 10-K of 2022 whose cover counts
Class A and Class B "and no shares of the registrant's Class C common stock", now 508,774,603, the two summed.

The second check, written on 27 December 2026 at 14:58 CET, before its sample is drawn:
- The same frame, the same reading by hand, the same scoring and the same win. The reader scored is
  `src/engine/old_pages.py` as committed with this.
- Passed over: the 540 pages looked at, the 2,000 compared, and each page of a company in the first sample.
- The sample: 100 pages, each of another company. The order: the md5 of `cover-check-317-second-2026-12-27:`
  followed by the accession number, lowest first.
- In `old_pages_cover_check/drawn_2.tsv`, `hand_2.tsv`, committed before the reader's figures are seen, and
  `scored_2.tsv`.
- Against other counts: each count the sample gives beside its page's average basic count and balance sheet count,
  and the SEC's next cover count within 120 days, as in the first check.

## Result of the second check: fail

Read out on 27 December 2026 at 15:01 CET. In `old_pages_cover_check/scored_2.tsv`.

- 100 pages: 97 right, none wrong, 3 not read. Right: 94 counts, and no count at the 3 covers that count units.
- Classes summed: 5 covers, each of the 5 that give a count for each of two classes or more.
- Not read, each a cover that prints one class's count, so the check fails:
  - Great Northern Iron Ore Properties' 10-K for 2008: "certificates (shares) of beneficial interest outstanding
    as of the close of the period covered by this report: | Trustees' Certificates of Beneficial Interest –
    1,500,000". It prints no date, and the reader reads a count only at a date.
  - Blast Energy Services' 10-Q for its quarter to 2011-03-31: "71,425,905 shares ... were outstanding, including
    1,150,000 approved but unissued shares". The reader took the part for a second count.
  - 4Kids Entertainment's 10-K for 2007: "Common Stock, $.01 Par Value | 13,157,823 | (Title of Class) | (No. of
    Shares Outstanding at March 14, 2008)". The date stands in a cell of 45 letters after the count, and the reader
    takes a date set apart only from a cell of 40 letters or fewer.
- Two covers print their day a year early: "May 3, 2006" on Hollywood Media's 10-Q for its quarter to 2007-03-31, and
  "May 6, 2008" on NxStage Medical's for 2009-03-31. The reader gives the count at the day printed.

Against other counts:
- The sample's 94 counts: 58 beside an average basic count, 54 within a fifth. 25 beside a balance sheet count, 23
  within. The 4 off: shares issued after the period at ANV Security (13.1 million from 30 June to 16 August 2010),
  Opnext (its acquisition of StrataLight on 9 January 2009) and Lisata Therapeutics (shares issued for an acquisition
  late in 2009, and a public offering in February 2010); and Ulta Beauty, 2.796 times the average of the year of its
  public offering.
- The SEC's tables: 8 companies of the sample have a cover count there within 120 days after the page's. 7 are within
  0.874 to 1.005 times it. The one off, Six Flags at 0.505: its next report gives the year before's average count
  twice as large as well, as after a split of two for one.

## What changed again, and the third check

What changed in the reader, for the causes the second check found:
- A count after "including" or "includes" is part of the count before it, and is left out: "71,425,905 shares ...
  were outstanding, including 1,150,000 approved but unissued shares".
- A date set apart may stand in a cell of up to 80 letters where that cell says what is outstanding: "(No. of Shares
  Outstanding at March 14, 2008)".
- A count "as of the close of the period covered by this report" is at the day the report's period ends.

On the 2,000 compared, the reader before and after differ on 1: 4Kids Entertainment's 10-K for 2008, laid out as its
10-K for 2007, now gives 13,227,019 at 2009-03-13. On the 640 pages looked at, 565 of them in the frame, they differ
on the second check's 3, now right.

The third check, written on 27 December 2026 at 15:05 CET, before its sample is drawn:
- The same frame, the same reading by hand, the same scoring and the same win. The reader scored is
  `src/engine/old_pages.py` as committed with this, given each page's filing date and report date.
- Passed over: the 640 pages looked at, the 2,000 compared, and each page of a company in the first or second
  sample.
- The sample: 100 pages, each of another company. The order: the md5 of `cover-check-317-third-2026-12-27:`
  followed by the accession number, lowest first.
- In `old_pages_cover_check/drawn_3.tsv`, `hand_3.tsv`, committed before the reader's figures are seen, and
  `scored_3.tsv`.
- Against other counts: as in the first check.

Three kinds the first two samples did not hold, settled before the reader's figures are seen: `held`, a count the
cover gives as held by a parent, "all 1,000 common shares ... were held by Utility Holding, LLC", which it does not
call outstanding, expected none, as the first check's `issued`; `rounded`, "72.8 million shares", and `fractional`,
"87,222,564.7 shares", not in whole shares, expected none, and none scored as not read.

## Result of the third check: fail

Read out on 27 December 2026 at 15:07 CET. In `old_pages_cover_check/scored_3.tsv`.

- 100 pages: 96 right, none wrong, 4 not read. Right: 94 counts, and no count at the cover that counts units and the
  one whose shares are all held by its parent.
- Classes summed: 3 covers, each of the 3 that give a count for each of two classes or more.
- Not read, two not in whole shares, as settled before: Plains Exploration & Production's 10-Q for its quarter to
  2007-09-30, "72.8 million shares", and West Corporation's 10-K for 2007, whose Class A and Class L shares are each
  counted in fractions of a share.
- Not read, each a cover that prints one class's count, so the check fails:
  - IntriCon's 10-Q for its quarter to 2006-09-30: "5,161,314 (net of 515,754 | CLASS | treasury shares) |
    OUTSTANDING AT October 23, 2006". The date stands in the third cell after the count, and the reader looks for a
    date set apart in the two after it.
  - Coeur d'Alene Mines' 10-Q for 2008-06-30: "Common stock, par value $1.00, of which 551,917,299 shares were issued
    and outstanding". The reader took the count after "of which" for a part of a count before it, and none comes
    before.

Against other counts:
- The sample's 94 counts: 65 beside an average basic count, all 65 within a fifth. 27 beside a balance sheet count, 26
  within. The one off, CACI International's 10-Q for its quarter to 2007-12-31, at 0.775 times: its balance sheet's
  "38,810 and 38,750 shares issued and outstanding, respectively", in thousands, holds the 8,753 thousand it lists
  apart as treasury stock. Less those, 30,057 thousand, of which the cover's 30,083,709 is 1.001 times.
- The SEC's tables: 10 companies of the sample have a cover count there within 120 days after the page's. All 10 are
  within 0.823 to 1.027 times it.

## What changed, and the fourth check, the last

What changed in the reader, for the causes the third check found:
- A count after "of which" is left out only where a count comes before it, as a part of that one: "40,000,000 shares
  outstanding, of which 2,000,000 are held by". Coeur d'Alene Mines' "Common stock, par value $1.00, of which
  551,917,299 shares were issued and outstanding" is read.
- A date set apart may stand in any of the three cells after the count, not only the two after it: IntriCon's.
- Not in a cell that says "ended": that is the report's own period, as "For the period ended September 30, 2007" under
  Ball Corporation's cover, not the count's day.

On the 2,000 compared, the reader before and after differ on 1: Coeur d'Alene Mines' 10-Q for 2008-09-30, worded as
its 10-Q for 2008-06-30, now gives 551,335,009 at 2008-10-28. On the 740 pages looked at, 663 of them in the frame,
they differ on the third check's 2, now right. Both readers are given each page's filing date and report date.

The fourth check, written on 27 December 2026 at 15:20 CET, before its sample is drawn, is the last. Its result is
reported as it stands, pass or fail, with the three before: drawing samples until one passes would make a pass likelier
by chance alone.
- The same frame, the same reading by hand, the same scoring and the same win. The reader scored is
  `src/engine/old_pages.py` as committed with this, given each page's filing date and report date.
- Passed over: the 740 pages looked at, the 2,000 compared, and each page of a company in the first three samples.
- The sample: 100 pages, each of another company. The order: the md5 of `cover-check-317-fourth-2026-12-27:` followed
  by the accession number, lowest first.
- In `old_pages_cover_check/drawn_4.tsv`, `hand_4.tsv`, committed before the reader's figures are seen, and
  `scored_4.tsv`.
- Against other counts: as in the first check.

Kinds the first three samples did not hold, settled before the reader's figures are seen: `none`, a cover that gives
no count, as a trust's that says only "no voting stock of the Registrants was held by non-affiliates", expected none,
as the scoring says. A cover that counts its Class A and Class B shares and, apart, "LP exchangeable units", units of
its partnership exchangeable for its shares: `classes`, expected the two classes summed, since the units are not the
company's shares. And a count in whole shares the cover calls approximate, "approximately 158,881,000 shares": `one`,
the cover's count.

## Result of the fourth check: fail

Read out on 27 December 2026 at 15:23 CET. In `old_pages_cover_check/scored_4.tsv`.

- 100 pages: 97 right, none wrong, 3 not read. Right: 96 counts, and no count at the trust's cover that gives none.
- Classes summed: 4 covers, of the 6 that give a count for each of two classes or more.
- Not read, a cover that prints one class's count, so the check fails: TSS's 10-K for 2009, "outstanding as of March
  19, 2010 was 13,361,763shares". The word is joined to the count, and the reader reads a count only where it stands
  apart from the words beside it.
- Not read, two covers of classes, which the win does not ask for:
  - Cumulus Media's 10-K for 2005: "59,925,324 shares of common stock consisting of (i) 47,649,694 shares of Class A
    Common Stock; (ii) 11,630,759 shares of Class B Common Stock; and (iii) 644,871 shares of Class C". The reader
    split the sentence at its semicolon, and the part with Class B and Class C, longer than a further row can be and
    without "outstanding", was not read with the rest. So it had the total and Class A, with Class B and C named but
    not counted.
  - Emergency Medical Services' 10-Q for its quarter to 2007-09-30, which counts its Class A and Class B shares and,
    apart, "LP exchangeable units". The reader gives none where the words it reads say units.

Against other counts:
- The sample's 96 counts: 62 beside an average basic count, 60 within a fifth. 26 beside a balance sheet count, all 26
  within. The 2 off: Hexcel's 10-K for 2005, 1.551 times its average basic count of 60.0 million, after its convertible
  preferred stock became common shares in August and December 2005, as the page says; its average diluted count, 93.7
  million, is 0.993 times the cover's. And Approach Resources' 10-K for 2007, 1.879 times, after its initial public
  offering of 8.8 million shares in November 2007; its balance sheet count is the cover's.
- The SEC's tables: 7 companies of the sample have a cover count there within 120 days after the page's. All 7 are
  within 0.985 to 1.000 times it.

## The four checks together

- None passed. The first gave a wrong count, and each left covers of one class not read: 1, 3, 2 and 1 of them.
- Wrong: one count, in the first check, Beasley's Class A alone, whose cause was fixed. None in the three since, on
  284 counts.
- A cover not read leaves its page with no cover count, not a wrong one. Its causes found in the fourth check stay:
  the word joined to the count, a total whose classes stand in a part of their own, and units counted beside classes.
- The counts read are within a fifth of the page's average basic count on 245 of the 252 pages that give both, and
  each of the 7 off has a reason. 29 of the 30 companies with an SEC cover count within 120 days after the page's are
  within 0.8 to 1.25 times it. The one off, Six Flags, is said in the second check.

## One change since, which no check depended on

The cover's pattern for a count was named `COUNT`, as the balance sheet's pattern for the counts of its common stock
line is, and took its place. So a page read in full with this branch's reader lost its statements, as the tests
showed: the checks read only the cover, and their counts to compare came from the pages as production loaded them.
The cover's pattern is now `COVER_COUNT`. The cover's counts read the same as before on each of the 740 pages looked
at that the frame holds.

## Wrong counts found after the last check, and what changed

A clean build of 400 companies, with the covers of all their pages read, gave 7,326 cover counts. Each was set beside
its quarter's average basic count, where the build holds one: 3,655 counts. 3,559 are within a fifth of it, and 53 are
off by more than half. Of those 53, 43 are the cover's own count: 21 beside a basic count off by ten times or more,
most given in thousands; 11 at Envision Healthcare, whose basic count holds its partnership's units exchangeable for
its shares; and 11 where the count moved between the quarter's end and the cover's day, by a split, a merger or an
offering. The other 10 are wrong, and so are 9 more at the same companies, within half:
- Tianyin Pharmaceutical, 13 covers: "we are authorized to issue up to 50,000,000 shares of Common Stock, par value
  US$.001 per share, of which 14,587,200 are currently issued and outstanding". The reader took the count authorized.
- Coeur d'Alene Mines, 3 covers since 2009: "The Company had 150,000,000 shares of common stock, par value of $0.01, of
  which 75,401,603 shares were issued and outstanding". The reader left the count after "of which" out as a part of
  the one before, and took that one, which counts more.
- China Sky One Medical's "16, 652,016 shares" and Versant's "3,703 ,520 shares": a count split by a stray space. The
  reader took its first part.
- PHI, whose cover's table names its Voting and Non-Voting Common Stock, then gives their counts in the cells after.
  The reader took the first count alone.

What changed in the reader:
- A count the words before it call authorized, as "authorized to issue up to", is no count outstanding.
- A count after "of which" is a part of the count before only where that one is said to be outstanding, or this one is
  not. Else the count before counts more, as those authorized or issued, and this one is read.
- Counts listed "respectively" after "of which", each of a class named before, are not paired with their classes: no
  count. Tianyin's "of which 25,385,377 and 2,358,250 respectively are currently issued and outstanding".
- A count split by a stray space after or before its comma is joined.
- Where a cover names more classes than it gives counts, with another count alone in the cell after: no count.

How the change is checked, written before it is run. On the 2,000 compared, the 740 looked at and every page of the
400 companies, the reader before and the reader after are each given the page's filing date and report date. Every
page whose count changes is read by hand. The change stands if none of the counts after is wrong. A page that gives no
count after the change is reported, and is not counted as wrong.

## Result of that check: none wrong

Read out on 27 December 2026 at 16:33 CET. Its first run stopped early: the code gave no count for any counts listed
"respectively", not only those after "of which", as written above. It left out Movado's "common stock and class A
common stock ... were 18,080,232 and 6,634,319, respectively", whose classes were summed before. The code was narrowed
to what is written, and the check run again from the start.

The reader before and after differ on 25 pages: 2 of the 2,000 compared, none of the 740 looked at, and 23 of the
7,735 pages of the 400 companies. Each was read by hand, as `old_pages_cover_check/fixed.tsv` lists:
- 13 were wrong before and are right now: Tianyin's 3 covers of one class; Coeur d'Alene's 4, among them "The Company
  had 686,320,041 shares of common stock, par value $1.00, of which 686,319,283 shares were issued and outstanding";
  Bob Evans Farms' "had issued 42,638,118 common shares, of which 33,099,289 were outstanding"; 4 counts split by a
  space, as BPZ Resources' 115,223,926 read as 223,926 before; and Assisted Living Concepts' Class B count,
  "11,778, 433", read as two counts and summed with Class A before, now 57,543,165 and 11,778,433 summed.
- 10 were wrong before and give no count now: Tianyin's 9 covers that list Common and Series A Preferred counts
  "respectively", and PHI's.
- 2 gave none before and are right now: Emerson Electric's "775 ,942,990 shares" and Quaker Chemical's
  "11,506, 450 shares".
- None is wrong now, and none that was right before gives no count now. The change stands.

## A count run into its word, and its check

The fourth check's own miss stays the cause the read check failed by, in the next pull request: TSS's 10-K for 2009,
"outstanding as of March 19, 2010 was 13,361,763shares", whose count runs into its word. What changed in the reader: a
count with thousands commas run into the word after it, or the one before it, as "outstanding12,345,678", has a space
put between.

How the change is checked, written before it is run: as the fixes' check above, on the same 2,000 compared, 740 looked
at and 7,735 pages of the 400 companies. Every page whose count changes is read by hand. The change stands if none of
the counts after is wrong.

## Result of that check: none wrong

Read out on 27 December 2026 at 16:47 CET. The reader before and after differ on 13 pages: 2 of the 2,000 compared,
none of the 740 looked at, and 12 of the 7,735 pages of the 400 companies, one of those among the 2,000 as well. Each
was read by hand, as `old_pages_cover_check/run_in.tsv` lists:
- 11 gave no count before and give the cover's count now, each run into its word, as TSS's 13,361,763 and Emeritus'
  "there were29,572,008 shares".
- 2 gave Class A's count alone before, wrong, and now sum Class A's and Class B's, whose count ran into its word:
  International Speedway's "20,558,017shares of Class B Common Stock" and Radius Recycling's "7,351,387shares".
- None is wrong now, and none that was right before changed. The change stands.
- One count is right at a wrong day: Northern Oil and Gas' "As of August 4 th , 2008" is not read as a date, so the
  count takes the date set apart below it, June 30, 2008, the report's own. The clean layer dates a cover's count at
  the report's date in any case.

## Shares in treasury, a day in numbers, and their check

Written on 27 December 2026 at 17:06 CET, before it runs. The next pull request's fresh read check failed by two
covers: Wolverine World Wide's 10-Q for its quarter to 2007-03-24, "There were 60,906,690 shares of Common Stock, $1
par value, outstanding as of April 27, 2007, of which 6,445,827 shares are held as Treasury Stock", gave 60,906,690,
its shares in treasury counted in; and Thor Industries' "Outstanding at 01/31/2010" gave none, its day written in
numbers. Looking for "treasury" in the 7,318 cover counts of the 400 companies' builds found two more wrong: Comfort
Systems' 10-Ks for 2009 and 2010, "37,915,511 shares ... were outstanding (excluding treasury shares of 3,207,854)",
gave 3,207,854; and Keynote Systems' two covers of late 2006, "19,132,786 including 2,000,000 treasury shares", gave
the shares in treasury counted in.

What changed in the reader:
- The shares in treasury a count holds, "of which" or "including" them, come off it: Wolverine's 54,460,863.
- A count after "excluding treasury shares of" is left out, as one after "excluding".
- A day written in numbers, its month first, as "01/31/2010", is read, and one with "th" after it, as "August 4 th ,
  2008".

How the change is checked, written before it is run: as the checks above, on the same 2,000 compared, 740 looked at
and 7,735 pages of the 400 companies, the reader as committed with the run-in fix beside this one. Every page whose
count or day changes is read by hand. The change stands if none of the counts after is wrong.

## Result of that check: none wrong

Read out on 27 December 2026 at 17:11 CET. The reader before and after differ on 16 pages: 5 of the 2,000 compared,
none of the 740 looked at, and 11 of the 7,735 pages of the 400 companies. Each was read by hand, as
`old_pages_cover_check/treasury.tsv` lists:
- 10 gave a wrong count before and give the right one now: Keynote Systems' 6 covers and Wolverine World Wide's 10-Q
  for 2006, each count less the shares in treasury it holds, as Keynote's 17,132,786 of 19,132,786 "including
  2,000,000 treasury shares", beside its quarter's basic count of 17,116,000; and Comfort Systems' 2 and U.S.
  Concrete's 1, which gave the count in treasury, as U.S. Concrete's 307,839 for its 39,224,577.
- 5 gave none before and give the cover's count now: 4 with "th" after the day, as PMC-Sierra's "April 30 th , 2008 -
  218,692,094", and Watsco's two classes, "24,301,944 shares of Common stock, excluding treasury shares of 6,217,050,
  and 3,673,424 shares of Class B common stock, excluding treasury shares of 48,263", summed.
- Northern Oil and Gas' count is now at its own day, August 4, 2008.
- None is wrong now, and none that was right before changed. No page of these writes its day in numbers: Thor
  Industries' 10-Q, outside them, now gives 51,460,924 at 2010-01-31, and Wolverine World Wide's 10-Q for its quarter
  to 2007-03-24 54,460,863. The change stands.

## A count with no date, "Aug.", the words "treasury shares", and their check

Written on 27 December 2026 at 17:19 CET, before it runs. The next pull request's second fresh read check failed by
two covers it left blank: Detroit Edison's "All of the registrant's 138,632,324 outstanding shares of common stock are
owned by DTE Energy Company", which prints no date, and Northern States Power's "Outstanding at Aug. 3, 2009", where
the reader ended a sentence at "Aug.". It gave one wrong count, of two classes: John B. Sanfilippo & Son's "8,112,099
shares of the Registrant's Common Stock ..., excluding 117,900 treasury shares, and 2,597,426 shares of the
Registrant's Class A Common Stock ... were outstanding" gave Class A's alone. The words "treasury shares" made the
reader take the first count for one not outstanding, and keep the other.

What changed in the reader:
- A count the cover gives with no date at all, and no date set apart beside it, is at the report's filing.
- A sentence does not end at a month's short name: "Aug.", "Sept.".
- A count whose words leave out its shares in treasury, "excluding 117,900 treasury shares", is not taken for one not
  outstanding.

How the change is checked, written before it is run: as the checks above, on the same 2,000 compared, 740 looked at
and 7,735 pages of the 400 companies, the reader as committed with the treasury fix beside this one. Every page whose
count or day changes is read by hand. The change stands if none of the counts after is wrong.

## That check's first run: four wrong counts after, and what changed

Read by hand on 27 December 2026 by 17:30 CET. 57 covers read differently: 13 of the 2,000 compared, none of the 740
looked at, 44 of the 400 companies' pages. 52 now read right where the reader left them blank before, 3 of them two
classes summed. But 4 counts after were wrong, so by the rule above the change did not stand:
- A count in a parenthesis that leaves it out: "29,075,998 shares of the registrant's common stock outstanding
  (excluding 247,030 shares held in treasury and 341,703 shares of restricted stock)" gave 29,417,701, the first and
  the last summed as two classes. Before, it gave 341,703, also wrong.
- A count's word after it: SunGame's "As of 9 May 2011 - 177,550,014 issued, 250,014 outstanding" gave the count
  issued. It prints no date the reader knows, so it was blank before.
- A count split within a group of its digits: "as of January 27 , 200 9, was 74,05 5,733" gave 5,733.
- A day and a year cut short: Macy's "Outstanding at August 29, 200", with "420,548,193 shares" below it, gave 29,200.
  The day and the year were joined as one count split by a stray space.

And one count wrong before is now blank: "136,901,654 common shares outstanding, excluding amounts held in Treasury of
43,866,613" gave 43,866,613 before.

What changed in the reader, besides the change above:
- Each count within a parenthesis that leaves out what it holds, "(excluding ... and ...)", is left out.
- A count after "excluding amounts held in Treasury of", up to three words before "Treasury", is left out.
- A count's words are read after it where the word issued or outstanding follows it, as they are where shares do.
- A count split within a group of its digits, "74,05 5,733", is joined where the two parts make the group's three.
- A month's day is not joined to the number after it as one count: "August 29, 200".

How it is checked, written before it is run: again on the same 2,000 compared, 740 looked at and 7,735 pages of the
400 companies, the reader as committed with the treasury fix beside this one. Every page whose count or day changes
is read by hand. The change stands if none of the counts after is wrong.

## Result of that check: none wrong

Read out on 27 December 2026 at 17:37 CET. The reader before and after differ on 61 covers: 14 of the 2,000 compared,
none of the 740 looked at, and 47 of the 7,735 pages of the 400 companies. One page is in two of the lists, so 60
pages. Each was read by hand, as `old_pages_cover_check/no_date.tsv` lists:
- 4 gave a wrong count before and give the right one now: 29,075,998, where "(excluding 247,030 shares held in
  treasury and 341,703 shares of restricted stock)" gave the restricted stock; 136,901,654, where "excluding amounts
  held in Treasury of 43,866,613" gave the count in treasury; and two covers of "50,355,337 issued and 50,341,132
  outstanding", which gave the count issued.
- 57 gave none before and give the cover's count now. 16 print no date at all, and 8 say "as of the date of this
  filing" or "report": each is at the report's filing. 19 print a date the reader cannot read, as "January 27 , 200 9",
  "August l, 2008", "February 29, 2007" or a date split over cells: each is at the report's filing too, a few days
  after the cover's own. 13 write the month short, as "Nov. 2, 2009". And one gives its two classes, Class A's count
  "excluding 43,637 shares held in treasury", summed. 3 of the 57 are two classes summed.
- None is wrong now, and none that was right before changed. The first run's four wrong counts are right: 29,075,998,
  SunGame's 250,014, 74,055,733 and Macy's 420,548,193. The change stands.
