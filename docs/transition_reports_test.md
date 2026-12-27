# Test of transition reports read into the clean layer (#329)

The question: a company that moves its year end files a transition report, a 10-KT or a 10-QT, for the months from
its old year end to its new one. The clean layer now reads them as it reads 10-Ks and 10-Qs. Does the quarter each
one ends on get a row with the report's own total assets and net income, worked out by the rules the clean layer
uses for every quarter? And do the new quarters agree with the company's figures before and after them? That is
#329's go-live test: go live only if 99% of the figures checked by hand match, on 30 reports drawn at random.

Written on 2026-12-27 at 15:53, before the rule runs on any copy.

## The rule

Frozen at commit 5ad6d5b: `src/engine/clean.py` with sha256
`e7528934ff60ca19785a092691f2caa0d2367049bf9c8b3c84eeda79affe20e1`, `src/engine/faulty.py` with sha256
`ae4816ff3bd6e66d7329b31a32b171c2e11eebe6c0a227930a836b457acc9285` and `src/engine/targets.py` with sha256
`0df020378e271362b1f26323ef2f6fb13145cc84c13e5af954bdd50df0c5b8cf`. They do not change during the test.
- The clean layer lists the quarter a 10-KT or 10-QT ends on and reads its figures and its amendments'
  (`targets.TRANSITION_FORMS`), as it does a 10-K's or a 10-Q's. A balance stands on the report's date. A flow
  stands for the quarter only where it is given for three months, or where the clean layer's own rules work the
  quarter out: a period of whole quarters less the period one quarter shorter with the same start.
- A 10-KT's date is a fiscal year end, from which unnamed quarters are named (#277's rule).
- A sum or average a transition report gives only over months that are no quarter stays blank, and its record in
  `clean.faulty_records` gives the cause "transition period", under #329.

## The reports

- On a copy of production's warehouse of 27 December 2026, 15:04, read only.
- Every 10-KT and 10-QT filed since 2006 by a company in the pool, whose figures the SEC's tables hold, with no row
  in `clean.fundamentals` within 10 days of its date, the date the clean layer gives it (`clean.report_dates`): 168
  reports at 164 companies, 136 10-KTs and 32 10-QTs (`docs/transition_reports_test/drawn_from.tsv`). Each one's
  date is the date the SEC's index gives it.
- Not in the test: the 50 such reports with no figures in the SEC's tables, 46 of them filed before 2012. With no
  figures there is no row to make.
- 30 are drawn at random: Python's `random.Random(329).sample(sorted(accession_numbers), 30)`.

## What each report gives, found by hand before the build runs

For each report drawn, from its own figures in the SEC's tables (`docs/transition_reports_test/listing.txt`): its
total assets on its date, and its net income for the quarter ending then, by the clean layer's rules. That is the
three months it gives, or its period of whole quarters less the company's figure one quarter shorter with the same
start, filed before it. Where neither exists the quarter's net income is blank. Written to
`docs/transition_reports_test/hand.tsv`, with sha256 noted in `hand_sha256.txt`: 30 total assets and 30 net
incomes, 14 of them figures and 16 blank.

## How it is scored

- After: the copy above with its clean and features layers rebuilt by the rule.
- For each report: the quarter's row in `clean.fundamentals` after, at the version the report itself made (the
  version public when the report went public).
- A figure matches when the row's figure equals the hand's, within a dollar; a blank matches a blank whose record
  in `clean.faulty_records` gives the cause "transition period".
- Pass: at least 99% of the 60 figures match. One miss in 60 fails.
- Reported apart, for every new quarter, not part of the pass:
  - the balance sheet balances: total assets equal total liabilities plus equity within 1%, where both are given;
  - flows add up across a year: where a figure for twelve months is held that ends on the new quarter's date or a
    later quarter's, the four quarters it covers add up to it within 1%;
  - fiscal names: each new quarter's name, and whether its next quarter is the next one in the year;
  - quarters from a 10-K or a 10-Q whose figures change, and why.

## Readout

- Once, when the 30 reports are scored: pass or fail, the count as n of N, and every miss with its report, both
  values and its cause.
- No change to the rule after the figures are seen. If it fails, the rule is narrowed so that it takes no miss, the
  narrowing is written here, and 30 more reports are drawn and scored the same way.
