# Test of EPS filled from continuing operations and other names per unit, against the income statement

The ticket's bar: go live only if each EPS filled, checked on a sample of 50 against its printed income statement,
matches at 99% (#323). In a sample of 50, that is every one.

Written on 2026-12-27 at 14:40, before this draw was made and before any filing of it was opened.

## The rule

The clean layer at commit cc53b1e, `src/engine/clean.py` with sha256
`37d654508b2a1ff0b73f848f3143240d1b5c466b1ecc86ba4664ee796ae1a0e5`. It reads EPS from continuing operations as basic
and diluted EPS, but only for a period its filing shows no business sold in. It also reads a partnership's other names
per unit. Each is a stand-in that only fills a date. The rule does not change during the test.

## The figures

- Two builds of the clean layer on the same copy: one with main's code at commit 064d112, one with the rule's. The
  copy is production's copy of 27 December 2026, 11:37, read only, cut to the companies #323's problem finds there.
  Each company keeps every raw row the copy holds for it and its place in the pool, as `src/engine/seed.py` makes the
  dev copy.
- The build of main's code is checked against production's own rows for these companies. A company whose EPS differs
  there is left out of the draw, and counted in the result.
- A figure: a basic or diluted EPS of a quarter, blank in the build of main's code and filled in the rule's, in any
  version. Each company, quarter, column and value is one figure, however many versions hold it. The two
  builds can number a quarter's versions apart, so each figure is taken as known at each moment either build made a
  version: the newest version public by then. This was added at 16:24, before the draw.
- Its filing: the first 10-K or 10-Q, by acceptance, public by the first version that holds the figure, that gives that
  value for the quarter under a name the rule reads.
- The figures are listed once, sorted by column, company number, quarter end and value. 50 are drawn with Python's
  `random.Random(3230).sample`. None is replaced.

## What the income statement prints, found before the figure is seen

- From each drawn filing, as fetched from the SEC, take the column for the three months that end on the quarter's date.
  It is in the income statement, or, for a quarter a 10-K gives only in its table of quarters, in that table. On it,
  write down every line per share or per unit, each with its label and its number as printed:
  - basic, diluted, or both at once;
  - from continuing operations, from discontinued operations, and net.
- The reader of the filings sees each filing's document, its company and the quarter's dates, and nothing else.
- The list goes to `docs/continuing_eps_test/printed.tsv`, and its sha256 to `docs/continuing_eps_test/printed_sha256.txt`,
  before any figure drawn is looked at.

## How it is scored

- Equal: the figure is the number printed for the quarter on the line of its kind, exactly as printed. Its kind is
  basic or diluted, and a line for both at once counts for both.
  - For a figure read from continuing operations, the line is the net line if one is printed, and the continuing
    operations line if not.
  - For a figure read per unit, the line is the net income per unit line.
- A miss is any other case. These are misses too:
  - a filing that prints no such line for the quarter;
  - for a figure read from continuing operations, a filing that prints discontinued operations per share other than
    zero for the quarter.
- Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its filing and cause.
- The figures are kept in `docs/continuing_eps_test/drawn.tsv`.

## Result

Read on 2026-12-27 at 16:33. The list of printed lines' sha256 is in `docs/continuing_eps_test/printed_sha256.txt`,
noted before any figure drawn was looked at. The 50 were drawn from 4,424 figures filled. 12 companies were left
out: their build of main's code differs from production's rows.

Fail: 44 of 50 equal. The misses:
- Three filings print no statement: amendments filed only to add their data, or their list of exhibits. Each quarter
  is printed in the report the amendment adds to, which the test did not read (n 14, 28 and 36).
- Three figures are wrong:
  - Orexigen's 10-Q to March 2012 gives -0.24 for the quarter to December 2011, which it does not print. Its 10-K for
    2012 prints (0.09) for that quarter (n 6; n 9 is that figure, and equal).
  - Brainstorm Cell Therapeutics gives its loss per share for the quarter to March 2015 as 0.12 above zero (n 24).
  - SecureWorks' 10-K gives -20 for its quarter to July 2020, which its table of quarters prints as (0.02) (n 49).
