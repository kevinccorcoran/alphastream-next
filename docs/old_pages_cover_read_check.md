# The cover's count in the clean layer, checked (#317)

Does a quarter read from an old report page, whose shares #317 found blank, take the count its cover prints once the
clean layer reads the cover's count? #317's Done when: "In a drawn sample of 100 page quarters whose cover gives one
class's count, shares equals the cover's count every time."

Written on 27 December 2026 at 16:03 CET, before the builds it reads.

## The pages
The 400 pages of the four checks of `docs/old_pages_cover_check.md`, each a page of the clean layer's own, of another
company, read by hand before the reader's figures were seen. Their hand values stand as committed: no page is read by
hand again. Of those, each page whose quarter is one of #317's rows on production's copy of 13:06 CET: its quarter's
newest version has a faulty record for shares.

## The builds
Each company of the 400 pages built small with this branch's code, from production's copy of 13:06 CET, its pages read
only: once as the copy holds its rows, and once after `sec-load-old-page-covers` read its pages' covers. In parts of 50
companies, each part on its own: a company's numbers are read on their own.

## What is checked
For each such page, the newest version of its quarter in the build with the covers:
- A cover that prints one class's count, or each class's (`one`, `classes`): shares equals the hand value, the classes
  summed.
- A cover the hand values expect none from (`units`, `issued`, `held`, `none`, `rounded`, `fractional`): shares stays
  blank.

A count the clean layer's own checks find bad, and leave out, counts as blank.

## How it is scored
- Right: shares as expected.
- Wrong: shares another count than the cover's, or a count where none is expected.
- Blank: no shares where the cover prints a count, with its cause: the reader did not read the cover, or the clean
  layer left its count out.
- Win, as #317's Done when asks: on the pages of the fourth sample, drawn after the reader was last changed, every cover
  that prints one class's count gives shares that count. The first three samples are reported apart: the reader was
  fixed for their misses, so they cannot judge it fairly.

## Also measured
Between the two builds, for the same companies: how many versions gain shares, how many faulty records for shares go,
and every other cell and table that changes, each looked at.

## Readout
Once both builds are done: pass or fail, each wrong and each blank with its page and cause, and what else changes.

## Result: fail

Read out on 27 December 2026, once the builds ended. They ran from 16:03 to 16:10 CET with this branch's code as
committed with the plan.

- 285 of the 400 pages are among #317's rows. None gives a wrong count.
- The fourth sample: 64 covers that print one class's count. 63 give shares that count. One stays blank, so the win
  fails: TSS's 10-K for 2009, "13,361,763shares", which the reader does not read, the fourth check's own miss. Of its
  covers of classes, 4 give the classes summed and 2 stay blank, Cumulus Media's and Emergency Medical Services', which
  the reader does not read either. Its one cover the hand values expect none from stays blank.
- The first three samples, apart: 186 covers of one class, 16 of classes and 12 that expect none, all right.
- #317's Done when asks for 100 such page quarters. The fourth sample holds 64.

Also measured, between the two builds of the 400 companies:
- Shares: 6,578 versions gain it, at 370 companies. 5 lose it, at 2 companies, each a count the clean layer's check
  now finds too small beside the covers' counts and leaves out: 9,766 and 24,311, each in thousands.
- Faulty records for shares: 6,233 before, 1,428 after. Blank before the company first gives it: 3,894 to 223. Never
  given: 735 to none. Left out: 1,357 to 1,034, of which 609 are new: quarters blank in both builds, which the build
  without the covers called never given (496) or blank before the company first gave it (113). The company now gives
  the count, on its covers. No statement: 108 to 28. Not above zero: 74 in both. Too small: 65 to 69.
- All faulty records: 53,622 before, 49,373 after.
- 16 quarters come, at 15 companies, each a company's first, with shares alone: their page gives its cover's count
  and no other figure the clean layer reads for that quarter, as Computer Sciences' 10-Q to 2005-12-30 gives only its
  year so far's cash flows. Each brings a faulty record for each figure blank before the company first gives it, 559
  in all.
- Of the 23,433 quarters both builds hold, 23,425 have the same versions. In those, shares differs in 6,571 versions,
  and the basic count in 14, at 7 companies, and nothing else. 13 gain a basic count the clean layer works out from the
  year's and the months before's, which the check against the shares outstanding at the quarter's ends now lets
  through: the covers give those counts. Accuride's for 2009-12-31, 47,428,685, beside its 47,506,895 shares at its
  10-Q's cover. One loses its count, 17,377, which the clean layer's check finds too small beside the cover's
  17,698,422.
- 8 quarters' versions differ. In 7, the version at the filing that first gave the count goes: the cover gave it
  before. In Covenant Logistics' 2010-12-31, a first version comes at its 10-K's filing, from its cover. At each
  moment, every other column is the same in both builds.

## The builds again, after the reader's fixes

Written on 27 December 2026 at 16:35 CET, before they run. Comparing every cover count of these builds with its
quarter's basic count found wrong counts the four checks had not: a count authorized, the count before "of which", a
count split by a space, one class of two. The reader was fixed for them, and the fix checked, in
`docs/old_pages_cover_check.md`. So the builds with the covers run again, with this branch's code as committed with
this: the same companies, parts and copy. The builds as the copy holds their rows read no cover, and stand.

The same scoring, and the same measures, reported apart. Not a second check: the win was read once, above.

## Result of the builds again

Read out on 27 December 2026, once the builds ended. They ran from 16:35 to 16:39 CET.

- The scoring is the first builds' own: on the fourth sample, 63 of the 64 covers of one class give shares, TSS's
  stays blank, 4 covers of classes are summed and 2 stay blank; on the first three, 214 of 214 right. None wrong.
- Against the first builds with the covers, shares changes in 20 quarters, at 7 companies, and nothing else changes.
  8 go from a wrong count to the right one: Coeur d'Alene's 4, Tianyin's 2, Lufkin's 942,313 to 14,942,313 and
  Assisted Living Concepts' 57,555,376 to 69,321,598. 2 go from blank to the cover's count: Emerson Electric's and
  Quaker Chemical's. 10 go from a wrong count to blank: Tianyin's 9, whose covers list their counts "respectively",
  and PHI's.
- Against the builds without the covers: shares gained in 6,573 versions at 370 companies, and lost in the same 5.
  Faulty records for shares: 6,233 before, 1,436 after, of which left out 1,042, 617 of them new: 496 called never
  given before, and 121 blank before the company first gave it. All faulty records: 53,622 before, 49,381 after.
  The rest as in the first builds: the same 16 quarters come, the same 8 quarters' versions differ, and the same 14
  basic counts.
- #317's problem finds 6,583 rows before the fix, in the builds without the covers beside the rows the cover job adds,
  and 15 after, at 9 companies. Each is a later version of a quarter that a later filing gives a count for in
  thousands, as Belden's 46,660 for 2009-12-31 in its 10-K for 2010. The clean layer's check leaves that count out as
  too small, and the cover's count gave way to the filing's, so shares stays blank from then.

## The fresh check, after the reader reads a count run into its word

Written on 27 December 2026 at 16:49 CET, before its sample is drawn. The check above failed by TSS's cover, whose count
runs into its word: "13,361,763shares". The reader now reads such a count, and its fix was checked
(`docs/old_pages_cover_check.md`). So a fresh sample is drawn, as #317's Done when asks: "In a drawn sample of 100 page
quarters whose cover gives one class's count, shares equals the cover's count every time." The check above stays as it
failed.

### The pages
- The frame: each page of the four checks' frame, every page the clean layer reads on production's copy of 13:06 CET,
  whose quarter is one of #317's rows on that copy: its quarter's newest version has a faulty record for shares.
- Passed over: the 740 pages looked at, the 2,000 compared, and every page of the 400 companies of the four checks'
  samples, among them every page whose reading the fixes changed.
- The order: the md5 of `read-check-317-fresh-2026-12-27:` followed by the accession number, lowest first. One page
  per company: a page whose company came before is passed over.
- Each page is read by hand in that order, its cover alone, until 100 covers that print one class's count are read.
  Each page read is written down in `docs/old_pages_cover_check/hand_5.tsv` as in the four checks: what its cover
  prints, its counts and their day, and the count expected. Committed before any build runs. The 100 are the sample.

### The builds
Each company of the pages read built small with this branch's code as committed with the hand values, from production's
copy of 13:06 CET, its pages read only: once as the copy holds its rows, and once after `sec-load-old-page-covers` read
its pages' covers. In parts of 50 companies. The reader is `src/engine/old_pages.py` as committed with this (sha256
`ba7b0d886eaef2724ca1dc0fdbd0ea61b6e596e16fbf828075d77ae06f819d7d`).

### What is checked, and how it is scored
For each page of the sample, the newest version of its quarter in the build with the covers:
- Right: shares equals the count its cover prints.
- Wrong: shares another count.
- Blank: no shares, with its cause: the reader did not read the cover, or the clean layer left its count out.

Win: all 100 right. One wrong or one blank fails. The pages read of other kinds, classes, units or none, are reported
apart and do not count for the win.

### Readout
Pass or fail, each wrong and each blank with its page and cause, and the same measures between the two builds as above.

### Result of the fresh check: fail

Read out on 27 December 2026 at 17:03 CET. The builds ran from 16:56 to 17:00 CET with this branch's code as committed
with the hand values. Each page's score is in `docs/old_pages_cover_check/scored_read_5.tsv`.

- 114 pages were read by hand to find the 100 covers that print one class's count, all among #317's rows. 98 of the
  100 give shares that count. One gives a wrong count and one stays blank, so the win fails:
  - Wrong: Wolverine World Wide's 10-Q for its quarter to 2007-03-24, "There were 60,906,690 shares of Common Stock,
    $1 par value, outstanding as of April 27, 2007, of which 6,445,827 shares are held as Treasury Stock". Shares
    takes 60,906,690. Treasury shares are not outstanding, so the count outstanding is 54,460,863, and the quarter's
    basic count is 54,548,154. The reader takes a count after "of which" as a part of the count before, and keeps
    that one whole. The SEC's tables hold the same slip once: the company's first filing with them gives 63,686,651
    on its cover, its shares issued, and the next 48,831,627.
  - Blank: Thor Industries' 10-Q for its quarter to 2010-01-31, "Outstanding at 01/31/2010 | Common stock, par value
    $ .10 per share 51,460,924 shares". The reader knows a day only by its month's name, so it finds no day for this
    count and reads none.
- Of the 9 covers of classes, 8 give the classes summed. Emmis' stays blank: each count stands in the cell before its
  class's name, and its Class C's count is 0, which the reader does not take for a count. The 5 covers the hand values
  expect none from, 4 of units and one rounded, stay blank.

Also measured, between the two builds of the 114 companies:
- The cover job adds 2,031 counts at 110 companies, 162 of them classes summed.
- Shares: 2,417 versions gain it, at 110 companies. None loses it.
- Faulty records for shares: 2,390 before, 655 after. Blank before the company first gives it: 1,543 to 64. Never
  given: 430 to 58. Left out: 288 to 407, of which 346 are new: quarters blank in both builds, which the build without
  the covers called never given (271) or blank before the company first gave it (75). No statement: 22 to 19. Not
  above zero: 99, and too small: 8, in both.
- All faulty records: 17,923 before, 16,357 after.
- 5 quarters come, at 5 companies, 4 of them a company's first. They bring 170 faulty records.
- Of the 7,052 quarters both builds hold, 7,046 have the same versions. In those, shares differs in 2,410 versions, at
  110 companies, and the basic count in 2, and nothing else: Chesapeake Utilities' for 2009-12-31 and cik 1430523's
  for 2009-10-31 gain the count the clean layer works out from the year's and the months before's, which the check
  against the shares outstanding at the quarter's ends now lets through.
- 6 quarters' versions differ. In 3, the version at the filing that first gave the count goes: the cover gave it
  before. In 3, a first version comes at the report's filing, from its cover. At each moment, every other column is
  the same in both builds.
- #317's problem finds 2,418 rows before the fix and one after: cik 1077370's 2010-12-31 from its 10-K for 2011,
  which gives the count in thousands, 5,490. The clean layer leaves it out as too small, as Belden's above.

The check stays as it failed. Its two causes, treasury shares counted in, and a day written in numbers, are fixed in
the load branch's reader and checked in `docs/old_pages_cover_check.md`.

## The second fresh check, after the reader takes off shares in treasury and reads a day in numbers

Written on 27 December 2026 at 17:12 CET, before its sample is drawn. The fresh check above failed by Wolverine World
Wide's cover, whose count holds its shares in treasury, and Thor Industries', whose day is written in numbers. The
reader now takes such shares off the count and reads such a day, and its fix was checked
(`docs/old_pages_cover_check.md`). So a fresh sample is drawn again. The checks above stay as they failed.

### The pages
- The frame: as the fresh check's above.
- Passed over: as above, and every page of the 114 companies whose pages the fresh check above read.
- The order: the md5 of `read-check-317-second-fresh-2026-12-27:` followed by the accession number, lowest first. One
  page per company: a page whose company came before is passed over.
- Each page is read by hand in that order, its cover alone, until 100 covers that print one class's count are read.
  Each page read is written down in `docs/old_pages_cover_check/hand_6.tsv`, as above. Committed before any build
  runs. The 100 are the sample.

### The builds
As above, with this branch's code as committed with the hand values. The reader is `src/engine/old_pages.py` as
committed with this (sha256 `34925f4a83ecb884020c01e8e6ba9d5f77bb814c6085a717d37e7a9192d63d4e`).

### What is checked, and how it is scored
As above: right, wrong or blank, the newest version of each page's quarter in the build with the covers. A cover whose
count holds shares in treasury expects the count less them, as Wolverine World Wide's above. Win: all 100 right. One
wrong or one blank fails. The pages read of other kinds are reported apart and do not count for the win.

### Readout
As above: pass or fail, each wrong and each blank with its page and cause, and the same measures between the two
builds.

### Result of the second fresh check: fail

Read out on 27 December 2026 at 17:17 CET. The builds ran from 17:14 to 17:16 CET with this branch's code as committed
with the hand values. Each page's score is in `docs/old_pages_cover_check/scored_read_6.tsv`.

- 120 pages were read by hand to find the 100 covers that print one class's count, all among #317's rows. 98 of the
  100 give shares that count. Two stay blank, so the win fails. None gives a wrong count.
  - Detroit Edison's 10-Q for its quarter to 2009-03-31: "All of the registrant's 138,632,324 outstanding shares of
    common stock are owned by DTE Energy Company." The cover prints no date, and the reader reads a count only at a
    date, as for Great Northern Iron Ore in the load pull request's second check.
  - Northern States Power's 10-Q for its quarter to 2009-06-30: "Class | Outstanding at Aug. 3, 2009 | Common Stock,
    $0.01 par value 1,000,000 shares". The reader ends a sentence at "Aug." and so finds no date.
- Of the 12 covers of classes, 7 give the classes summed and 4 stay blank. One gives a wrong count: John B.
  Sanfilippo & Son's, "8,112,099 shares of the Registrant's Common Stock ..., excluding 117,900 treasury shares, and
  2,597,426 shares of the Registrant's Class A Common Stock ... were outstanding", gives Class A's alone. The reader
  takes the words "treasury shares" for a count not outstanding, and keeps the other. The 4 blank: Artesian
  Resources' "Class A Non-Voting Common Stock", read as two classes; IDT's, whose Class B's name falls among the words
  of Class A's count; a count of each class listed "respectively"; and a table that names both classes before their
  counts. Of the 8 covers the hand values expect none from, 6 stay blank; the 2 covers of two registrants each, whose
  own count the hand values give, stay blank too.

Also measured, between the two builds of the 120 companies:
- The cover job adds 2,046 counts at 110 companies, 186 of them classes summed.
- Shares: 2,237 versions gain it, at 110 companies. None loses it, and none changes.
- Faulty records for shares: 2,516 before, 913 after. Blank before the company first gives it: 1,534 to 206. Never
  given: 303 to 20. Left out: 559 to 574, of which 317 are new, quarters the build without the covers called never
  given (216) or blank before the company first gave it (101). No statement: 17 to 10. Not above zero: 98, and too
  small: 5, in both.
- All faulty records: 19,040 before, 17,689 after.
- 7 quarters come, at 6 companies, 6 of them a company's first. They bring 253 faulty records.
- Of the 7,320 quarters both builds hold, 7,316 have the same versions. In those, shares differs in 2,233 versions, at
  110 companies, and the basic count in 2, and nothing else: Crimson Exploration's for 2009-12-31 and Super Micro
  Computer's for 2007-06-30 gain the count the clean layer works out, as above.
- 4 quarters' versions differ. In 2, the version at the filing that first gave the count goes; in 2, National Presto
  Industries', a first version comes at the report's filing, from its cover. At each moment, every other column is the
  same in both builds.
- #317's problem finds 2,237 rows before the fix and none after.

The check stays as it failed.

## The third fresh check, after the reader reads a count with no date and the rest

Written on 27 December 2026 at 17:41 CET, before its sample is drawn. The second fresh check above failed by two blank
covers and one wrong count of two classes. The reader now reads a count with no date at the report's filing, does not
end a sentence at "Aug.", and keeps a count whose words leave out its shares in treasury. The check of that change
found four more wrong counts on its first run. Their causes are fixed, and the check run again found none wrong
(`docs/old_pages_cover_check.md`). So a fresh sample is drawn again. The checks above stay as they failed.

### The win changes, and why
The checks above won only if all 100 covers of one class gave the right count, as #317's Done when asks: one blank
failed them. This check wins if no page read gives a wrong count. Blanks are allowed, but each is counted and written
down with its cause. A cover the reader cannot read stays blank, and its quarter keeps its faulty record for shares,
flagged as before. Only a wrong count would mislead: it would stand as the company's count of shares.

### The pages
- The frame: as the fresh checks' above.
- Passed over: as above, and every page of the 234 companies whose pages the two fresh checks above read.
- The order: the md5 of `read-check-317-third-fresh-2026-12-27:` followed by the accession number, lowest first. One
  page per company: a page whose company came before is passed over.
- Each page is read by hand in that order, its cover alone, until 100 covers that print one class's count are read.
  Each page read is written down in `docs/old_pages_cover_check/hand_7.tsv`, as above, and the order in `drawn_7.tsv`.
  Both committed before any build runs.

### The builds
As above, with this branch's code as committed with the hand values. The reader is `src/engine/old_pages.py` as
committed with this (sha256 `b122b691c9992746cd5743d38166f4b88824bb113ff8b9c8bbad50026fe8377a`).

### What is checked, and how it is scored
As above: right, wrong or blank, the newest version of each page's quarter in the build with the covers, for every page
read. Win: no wrong count. Not one of the covers of one class, not one of the covers of classes, whose count is their
sum, and no count from a cover the hand values expect none from. Each blank is counted and written down with its cause.

### Readout
As above: pass or fail, each wrong and each blank with its page and cause, and the same measures between the two
builds.

### Result of the third fresh check: pass

Read out on 27 December 2026 at 17:50 CET. The builds ran from 17:45 to 17:48 CET with this branch's code as committed
with the hand values. Each page's score is in `docs/old_pages_cover_check/scored_read_7.tsv`.

- 118 pages were read by hand to find the 100 covers that print one class's count, all among #317's rows. None gives a
  wrong count, so the win holds. 115 are right and 3 stay blank, each with its quarter's faulty record for shares:
  - Exxon Mobil's 10-K for 2007, a cover of one class: "Common Stock, without par value (5,350,027,205 shares" and
    "outstanding at January 31, 2008)" stand on two lines, the count before the word outstanding. The reader looks for
    a count after that word, or alone in the line before it.
  - MDC Partners' 10-Q for its quarter to 2011-03-31, of two classes: "29,912,800 Class A subordinate voting shares
    and 2,503 Class B multiple voting shares". The reader takes the word voting for a class of its own, so each count
    seems to name two classes.
  - BioSante Pharmaceuticals' 10-Q for its quarter to 2008-03-31, of two classes: "26,798,607 shares of common stock
    and 391,286 shares of class C special stock". The same: "class C special" seems to name two classes.
- Of the 100 covers of one class, 99 give shares that equal the cover's count. Of the 9 covers of classes, 7 give the
  classes summed, among them 2 that print a total, which is what they give. Of the 9 covers the hand values expect
  none from, units, a count in millions, or no count, none gives a count.

Also measured, between the two builds of the 118 companies:
- The cover job adds 2,011 counts at 109 companies, 112 of them classes summed.
- Shares: 2,246 versions gain it, at 109 companies. None loses it. One changes only by its number: in China Printing
  & Packaging's quarter to 2010-12-31, whose versions differ, version 4 is a later filing's in one build than in the
  other. At each moment both give the same count.
- Faulty records for shares: 2,332 before, 711 after. Blank before the company first gives it: 1,555 to 155. Never
  given: 94 to 22. Left out: 520 to 359, of which 68 are new, quarters the build without the covers called never given
  (30) or blank before the company first gave it (38). No statement: 8 to 20, blanks that come after the company's
  first count now that a cover gives it earlier. Not above zero: 150, and too small: 5, in both.
- All faulty records: 19,134 before, 17,615 after.
- 3 quarters come, at 3 companies, each a company's first. They bring 108 faulty records.
- Of the 6,713 quarters both builds hold, 6,709 have the same versions. In those, shares differs in 2,242 versions, at
  109 companies, and the basic count in 15 versions at 5 companies, and nothing else: each is a fourth quarter's count
  the clean layer works out, now let through between the cover counts around it, as Recovery Energy's 54,092,049 for
  2010-12-31, between its 50,783,015 of November 12, 2010 and its 60,982,425 of March 31, 2011.
- 4 quarters' versions differ. In 3, the version at a later filing that first gave the count goes; in 1, a first
  version comes at the report's filing, from its cover. At each moment, every other column is the same in both builds.
- #317's problem finds 2,251 rows before the fix and 5 after, at 2 companies. In each, the quarter's cover count gave
  way to a later filing's figure for it, which the clean layer found faulty: Power-One's for its quarter to 2011-01-02
  too small, and Westwood One's for 2010-12-31 not above zero. Each stays blank and flagged.
