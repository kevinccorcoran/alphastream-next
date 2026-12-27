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
