# Second test of equity and total liabilities filled from partners' capital and members' equity

The ticket's bar: go live only if each equity and total liabilities filled, checked on a sample of 50 against its
printed statements, matches at 99% (#322). In a sample of 50, that is every one.

Written on 2026-12-28 at 10:29, before this draw was made and before any filing of it was opened. The first test
(`docs/partners_equity_test.md`) failed, 41 of 50. This one tests the rule changed for its misses, on figures it did
not draw.

## The rule

The clean layer at commit 57096ec, `src/engine/clean.py` with sha256 `2cc3e18b74046f5b4c8d9c628e9ff7d4a5d88d005eae9181fed3b9ea509d2803`. It does not change during the
test.
- It reads partners' capital, members' equity and the older name for either as stand-ins for equity, but only where the
  filing shows the number leaves minority holders out. For the number's date, the filing gives either no minority
  holders' share, or a twin equal to the number and the minority holders' share added up.
- Otherwise it reads the twin with minority holders.
- It works out total liabilities from the balance sheet's bottom line less the twin. It also takes away temporary
  equity and redeemable minority interests where the filing gives them between liabilities and equity.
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
- None of the first test's 50 figures is drawn again.
- Its filing: the first 10-K or 10-Q, by acceptance, public by the first version that holds the figure, whose facts
  for the quarter's date give that number.
  - For equity, the names read: every name that filing gives the number under.
  - For total liabilities, the bottom line less the lines read with it.
- The figures are listed once, sorted by column, company number, quarter end and value. 50 are drawn with Python's
  `random.Random(3221).sample`. None is replaced.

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
- The list goes to `docs/partners_equity_test_2/printed.tsv`, and its sha256 to
  `docs/partners_equity_test_2/printed_sha256.txt`, before any figure drawn is looked at.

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
- The figures are kept in `docs/partners_equity_test_2/drawn.tsv`.

## Result

Read on 2026-12-28 at 10:39. The list of printed lines and its sha256 were committed before any figure drawn was
looked at (`docs/partners_equity_test_2/printed_sha256.txt`). The 50 were drawn from the 6,000 figures filled, less the
48 of them the first test drew. 20 companies were left out: their build of main's code differs from production's rows.

Fail: 48 of 50 equal. The misses:
- Penn Virginia Resource Partners at December 2009 (n 20). Its 10-Q to June 2011 gives partners' capital of 485.6
  million for that date, which its statement of changes prints as the total with its minority holders' 235.9 million.
  The filing gives no balance sheet for that date, so no line in it showed the minority holders.
- Enterprise Products Partners at June 2022 (n 45). Its total liabilities, worked out less the twin, count the 49
  million of preferred units its balance sheet prints between liabilities and equity. The filing gives them as
  redeemable minority interests' preferred, a line the rule did not take away.
