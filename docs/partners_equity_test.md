# Test of equity and total liabilities filled from partners' capital and members' equity, against the balance sheet

The ticket's bar: go live only if each equity and total liabilities filled, checked on a sample of 50 against its
printed balance sheet, matches at 99% (#322). In a sample of 50, that is every one.

Written on 2026-12-27 at 14:40, before this draw was made and before any filing of it was opened.

## The rule

The clean layer at commit 6071d3d, `src/engine/clean.py` with sha256
`df2a2fd024339bca9cd70e7612e0feee93de20314d66e2a2b380117215092cdc`. It reads partners' capital, members' equity and
the older name for either as stand-ins for equity, then each one's twin with minority holders, and works out total
liabilities from the balance sheet's bottom line less them. It does not change during the test.

## The figures

- Two builds of the clean layer on the same copy: one with main's code at commit 064d112, one with the rule's. The
  copy is production's copy of 27 December 2026, 11:37, read only, cut to the companies #322's problem finds there.
  Each company keeps every raw row the copy holds for it and its place in the pool, as `src/engine/seed.py` makes the
  dev copy.
- The build of main's code is checked against production's own rows for these companies. A company whose equity or
  total liabilities differ there is left out of the draw, and counted in the result.
- A figure: an equity or total liabilities of a quarter, blank in the build of main's code and filled in the rule's,
  in any version. Each company, quarter, column and value is one figure, however many versions hold it.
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
