# Third test of equity and total liabilities filled from partners' capital and members' equity

The ticket's bar: go live only if each equity and total liabilities filled, checked on a sample of 50 against its
printed statements, matches at 99% (#322). In a sample of 50, that is every one.

Written on 2026-12-28 at 10:47, before this draw was made and before any filing of it was opened. The second test
(`docs/partners_equity_test_2.md`) failed, 48 of 50. This one tests the rule changed for its misses, on figures
neither earlier test drew.

## The rule

The clean layer at commit eff8d85, `src/engine/clean.py` with sha256
`b704aad78baea9f60d8a6dd728770cf2286ae7646a1ea8f3530054cb03d5ee55`. It does not change during the test.
- It reads partners' capital, members' equity and the older name for either as stand-ins for equity, then each one's
  twin with minority holders. It reads each only for a date its filing gives a balance sheet for.
- It reads the owners' share only where the filing shows the number leaves minority holders out. For the number's
  date, the filing gives either no minority holders' share, or a twin equal to the number and the minority holders'
  share added up. Otherwise it reads the twin.
- It works out total liabilities from the balance sheet's bottom line less the twin. It also takes away temporary
  equity, redeemable minority interests and their preferred units where the filing gives them between liabilities
  and equity.
- It works out none where the filing gives both temporary equity with minority holders in it and redeemable minority
  interests, as the first may hold the second.

## The figures

- Two builds of the clean layer on the same copy: one with main's code at commit c65ed38, one with the rule's. The
  copy is production's copy of 27 December 2026, 11:37, read only. It is cut to the 644 companies #322's and #323's
  problems find there. Each company keeps every raw row the copy holds for it and its place in the pool, as
  `src/engine/seed.py` makes the dev copy.
- The build of main's code is checked against production's own rows for these companies, from production's copy of
  28 December 2026, 10:02, which main's code built. A company whose equity or total liabilities differ there in any
  version is left out of the draw, and counted in the result.
- A figure: an equity or total liabilities of a quarter, blank in the build of main's code and filled in the rule's.
  Each company, quarter, column and value is one figure, however many versions hold it. Each figure is taken as known
  at each moment either build made a version: the newest version public by then.
- None of the first two tests' figures is drawn again.
- Its filing: the first 10-K or 10-Q, by acceptance, public by the first version that holds the figure, whose facts
  for the quarter's date give that number.
  - For equity, the names read: every name that filing gives the number under.
  - For total liabilities, the bottom line less the lines read with it.
- The figures are listed once, sorted by column, company number, quarter end and value. 50 are drawn with Python's
  `random.Random(3222).sample`. None is replaced.

## What the statements print, found before the figure is seen

- From each drawn filing, as fetched from the SEC, take the balance sheet's column for the quarter's date.
- Where the balance sheet has no column for that date, take the balance at that date in the statement of changes in
  partners' capital, members' equity or equity. The first test missed five figures this way.
- On it, write down these lines, each with its label, as the number in whole dollars by the unit the statement names:
  - partners' capital or members' equity: the owners' share, the minority holders' share, and the total with both;
  - from a balance sheet, also:
    - total liabilities, if printed;
    - total liabilities and equity;
    - each line printed under equity;
    - any line printed between liabilities and equity, such as redeemable units.
- The reader of the filings sees each filing's document, its company and the quarter's date, and nothing else.
- The list goes to `docs/partners_equity_test_3/printed.tsv`, and its sha256 to
  `docs/partners_equity_test_3/printed_sha256.txt`, before any figure drawn is looked at.

## How it is scored

- Equity is equal when the figure is the number printed on the line one of its names stands for, within half a
  printed unit.
  - For partners' capital, members' equity and the older name, that line is the owners' share.
  - For a twin, it is the total with minority holders.
  - Where the statement prints one total and no minority holders' share, that total is the line for every name.
- Total liabilities is equal when the figure is the number printed on the total liabilities line, within half a
  printed unit.
  - Where the balance sheet prints no such line, the figure is compared with total liabilities and equity less each
    line printed under equity and between liabilities and equity.
  - The difference may then be half a printed unit for each line.
- A miss: any other case, or a filing whose statements print no such line for that date.
- Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its filing and cause.
- The figures are kept in `docs/partners_equity_test_3/drawn.tsv`.


## Result

Read on 2026-12-28 at 10:55. The list of printed lines and its sha256 were committed before any figure drawn was
looked at (`docs/partners_equity_test_3/printed_sha256.txt`). The 50 were drawn from the 4,845 figures filled, less the
80 of them the first two tests drew. 20 companies were left out: their build of main's code differs from production's
rows.

Pass: 50 of 50 equal.
