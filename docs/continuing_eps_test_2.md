# Second test of EPS filled from continuing operations and other names per unit, against the income statement

The ticket's bar: go live only if each EPS filled, checked on a sample of 50 against its printed income statement,
matches at 99% (#323). In a sample of 50, that is every one.

The first test failed, 44 of 50 (`docs/continuing_eps_test.md`). This one tests the rule as changed since.

Written on 2026-12-27 at 22:40, before this draw was made and before any filing of it was opened.

## The rule

The clean layer at commit c5dd617, `src/engine/clean.py` with sha256
`29b3a9ef9298f2b4d33d91412b5b706b37cdcdfa36ad5fd21e82e3e6a2274028`. As in the first test, it reads EPS from continuing operations as basic and diluted EPS, for a period its filing
shows no business sold in, and a partnership's other names per unit. Now each of those is read only:
- for a period its filing prints: one ending on its report date, or a year or two before;
- where its filing gives, for the same period, net income over an average count with the EPS's sign, within half to
  twice its size.

The rule does not change during the test.

## The figures

As in the first test, with these changes:
- The build of main's code is the first test's (commit 064d112), on the same copy, with the same 12 companies left out.
- The rule's build is made again, with the rule's commit.
- None of the first test's 50 figures is drawn again.
- Its filing: as in the first test, but only where the rule reads the name there: for a period the filing prints, with
  net income over count agreeing.
- 50 are drawn with Python's `random.Random(3231).sample`. None is replaced.

## What the income statement prints, found before the figure is seen

As in the first test, with one change. When the drawn filing is an amendment that prints no income statement, the
reader reads the report it amends: the first 10-K or 10-Q for the same company and report date, accepted before the
amendment. The first test missed three figures for this alone (n 14, 28 and 36).

The list goes to `docs/continuing_eps_test_2/printed.tsv`, and its sha256 to
`docs/continuing_eps_test_2/printed_sha256.txt`, before any figure drawn is looked at.

## How it is scored

As in the first test. Pass: all 50 are equal.

## Readout

- Once, when the 50 are checked: pass or fail, the count as n of 50, and every miss with its filing and cause.
- The figures are kept in `docs/continuing_eps_test_2/drawn.tsv`.

## Result

Read on 2026-12-27 at 23:23. The list of printed lines and its sha256 were kept in commit b447f30, before any figure
drawn was looked at. The 50 were drawn from 2,610 figures filled, less 28 the first test drew. The same 12 companies
were left out.

Pass: 50 of 50 equal. None was read from an amendment.
- One statement prints a loss per share without parentheses, under a label that says loss: Brainstorm's quarter to
  September 2011, $0.01, taken as below zero (n 7).

The pull request's code is commit c5dd617 with main merged in, its new lines laid out as ruff lays them, and one rule
line said in fewer words. The rule is the same.
