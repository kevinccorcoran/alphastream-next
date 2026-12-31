# Test of equity and total liabilities filled from partners' capital and members' equity, against the balance sheet

The ticket's bar: go live only if each equity and total liabilities filled, checked on a sample of 50 against its
printed balance sheet, matches at 99% (#322). In a sample of 50, that is every one.

Written on 2026-12-27 at 14:40, before this draw was made and before any filing of it was opened. Changed at 16:15,
still before the draw, for a new rule: the builds for the draw showed the old one working out Targa Resources
Partners' total liabilities from its partners' capital alone, so its minority holders counted as owed.

## The rule

The clean layer at commit 9434ecb, `src/engine/clean.py` with sha256
`84b7874132de87d70ae2c9596eb3b17e5157d0bee6844e10f1cdc8ff2c2e41c6`. It reads partners' capital, members' equity and
the older name for either as stand-ins for equity, then each one's twin with minority holders. It works out total
liabilities from the balance sheet's bottom line less them, but only where the lines less which it is worked out hold
the minority holders' share: the twin, or minority interests apart. It does not change during the test.

## The figures

- Two builds of the clean layer on the same copy: one with main's code at commit 064d112, one with the rule's. The
  copy is production's copy of 27 December 2026, 11:37, read only, cut to the companies #322's problem finds there.
  Each company keeps every raw row the copy holds for it and its place in the pool, as `src/engine/seed.py` makes the
  dev copy.
- The build of main's code is checked against production's own rows for these companies. A company whose equity or
  total liabilities differ there is left out of the draw, and counted in the result.
- A figure: an equity or total liabilities of a quarter, blank in the build of main's code and filled in the rule's,
  in any version. Each company, quarter, column and value is one figure, however many versions hold it. The two
  builds can number a quarter's versions apart, so each figure is taken as known at each moment either build made a
  version: the newest version public by then. This was added at 16:24, before the draw.
- Its filing: the first 10-K or 10-Q, by acceptance, public by the first version that holds the figure, whose facts
  for the quarter's date give that number. For equity, that is the line read. For total liabilities, it is the bottom
  line less the lines read with it.
- The figures are listed once, sorted by column, company number, quarter end and value. 50 are drawn with Python's
  `random.Random(3220).sample`. None is replaced.

## What the balance sheet prints, found before the figure is seen

- From each drawn filing, as fetched from the SEC, take the balance sheet's column for the quarter's date. On it, write
  down these lines, each with its label, as the number in whole dollars by the unit the statement names:
  - partners' capital or members' equity: the owners' share, and the total with minority holders;
  - total liabilities, if printed;
  - total liabilities and equity;
  - each line printed under equity;
  - any line printed between liabilities and equity, such as redeemable units.
- The reader of the filings sees each filing's document, its company and the quarter's date, and nothing else.
- The list goes to `docs/partners_equity_test/printed.tsv`, and its sha256 to
  `docs/partners_equity_test/printed_sha256.txt`, before any figure drawn is looked at.

## How it is scored

- Equity is equal when the figure is the number printed on the line its name stands for, within half a printed unit.
  For partners' capital, members' equity and the older name, that line is the owners' share. For a twin, it is the
  total with minority holders.
- Total liabilities is equal when the figure is the number printed on the total liabilities line, within half a
  printed unit. Where the balance sheet prints no such line, the figure is compared with total liabilities and equity
  less each line printed under equity and between liabilities and equity, within half a printed unit for each line.
- A miss: any other case, or a filing whose balance sheet prints no such line for that date.
- Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its filing and cause.
- The figures are kept in `docs/partners_equity_test/drawn.tsv`.

## Result

Read on 2026-12-27 at 16:34. The list of printed lines' sha256 is in `docs/partners_equity_test/printed_sha256.txt`,
noted before any figure drawn was looked at. The 50 were drawn from 6,138 figures filled. 10 companies were left
out: their build of main's code differs from production's rows.

Fail: 41 of 50 equal. The misses:
- Five figures are for a date the filing's balance sheet does not show, such as a year's earlier quarter end. The filing
  gives it in its statement of changes in partners' capital, which the test did not read (n 5, 16, 22, 46 and 50).
- Three companies give their partners' capital with the minority holders' share in it, under the name for the owners'
  share alone:
  - EnLink Midstream Partners at June 2015: 6,074.6 million, with 7.2 million of minority holders' (n 1).
  - Westmoreland Resource Partners at March 2013: 5,307 thousand, where its owners' share is 1,293 thousand (n 17).
  - Natural Resource Partners at March 2014: so its total liabilities, worked out less partners' capital and minority
    interests apart, counts its minority holders' (650) thousand twice (n 33).
- NGL Energy Partners at March 2018 prints two lines between liabilities and equity, preferred units and redeemable
  minority interests. The total less the first counts the second's 9.9 million as owed (n 27).
