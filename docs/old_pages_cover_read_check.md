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
