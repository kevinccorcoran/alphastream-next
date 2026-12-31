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

## First readout

Read out once, on 2026-12-27 at 18:14.

- Before: the copy above. After: that copy with its clean and features layers rebuilt at commit d4148ab, whose rule
  is the one frozen above.
- **Fail: 49 of 60 figures (81.7%) match.** Each of the 30 reports has a row on its date at its own version. All 30
  total assets match, and all 14 net incomes the hand found as figures. All 16 net incomes the hand found blank are
  blank at the report's version, but 11 of them have no record "transition period" at that version:
  - 10 because the faulty step keeps a blank's cause only on the quarter's newest version, and a later report made a
    newer one. At 4 the newest version is still blank, with the record "transition period": Accelerate Diagnostics,
    Quantum Fuel Systems, Oramed Pharmaceuticals and Franchise Group. At 6 a later report gives the quarter's net
    income, so no record is kept: Global Payments (24,101,000, the three months its next 10-K gives), Marcus
    (7,657,000), Casella Waste Systems (-8,406,000), Allied Corp (-445,312), PolarityTE (-26,588,000) and Greenpro
    Capital (-133,900). The scoring asked for a record the faulty step does not keep. That is a fault of the test,
    not of a figure.
  - 1 is a miss of the rule. Mama's Creations' blank is put down to "missing between" at its newest version. The
    SEC's tables give its 10-KT's figures under the form 10-K, and the rule found a transition report's months by the
    form its figures carry. 7 transition reports' figures carry the form 10-K or 10-Q there: 6 10-KTs and 1 10-QT.
- Each report's row after, at the report's version: `docs/transition_reports_test/scored.tsv`.

## The narrowing

Written on 2026-12-27 at 18:23, before the second draw.

- The rule: a transition report's months are found by the form the SEC's index gives the report (`report_dates`),
  not the form its figures carry. A sum or average over months that are no quarter, ending on a transition report's
  own date, is its transition period. Commit 3341aec: `src/engine/faulty.py` with sha256
  `ea628ce9fc5214c74994730b4f47de68510481a7506eed83433fdab0aa30f401`. `clean.py` and `targets.py` are unchanged.
- The scoring, for the second draw: a figure matches as before. A blank matches when the row is blank at the
  report's version, and at the quarter's newest version either the blank stands with the record "transition
  period", or a later report gives the quarter's figure, where no record is kept.
- 30 more reports, drawn from the 138 not drawn first: `random.Random(3290).sample(sorted(accession_numbers), 30)`.
  Their hand values, found the same way and written before the rebuild, in `docs/transition_reports_test/hand2.tsv`,
  with sha256 in `hand2_sha256.txt`, and their own figures in `listing2.txt`.
- Pass, as before: at least 99% of the second draw's 60 figures match. The first draw is scored again the same way,
  reported apart.

## The second draw's hand values

Written on 2026-12-27 at 18:27, before the rebuild with the narrowed rule.

- 30 reports, 25 10-KTs and 5 10-QTs. Net income: 18 figures and 11 blank, by the rule above. 2 reports give a figure
  under none of the names the clean layer reads: OBH's 10-KT gives no total assets, and Kraft Heinz Foods' 10-KT neither
  total assets nor net income. The first scoring did not foresee that. The hand writes such a figure "not given",
  and it matches a blank at the report's version, whatever its record: its cause has nothing to do with a transition
  period. Added after the draw, before the hand values. To see whether such a report gets a row at all, those 2 rows
  were looked at in the first rebuild before the hand values were written; their values follow the reports' own
  figures alone.
- `docs/transition_reports_test/hand2.tsv`, sha256 `9a1b38b8f83b6ab366a80b9e903b4aa307d43971866dc763f4c6f8e7c675678d`.

## Two changes found by the first rebuild's checks, before the second

Written on 2026-12-27 at 18:55, before the rebuild with the narrowed rule. Neither changes a figure scored: names are
not scored, and no report of the frame has a 10-K or 10-Q of its company dated within 10 days of its own.

- Names. 3 new quarters were named by a transition report's own period, where a 10-K or 10-Q names Q1 to Q4:
  Enveric's 10-KT to 2015-12-31 named it T3, Barfresh's 10-KT to 2015-12-31 CY, and Genie Energy's 10-QT to
  2011-12-31 T1. Such a quarter is now left unnamed by its report and named from the company's year ends, as a quarter
  is whose first report gives no name. No quarter in production's copy has such a name.
- One quarter twice. Pilgrim's Pride filed a 10-Q to 2009-12-26 and a 10-QT to 2009-12-27 on the same day, with the
  same figures, and got two rows. A transition report dated 10 days or fewer from a 10-K or 10-Q of the same company
  now adds no quarter of its own. Of the first rebuild's 209 new quarters, it is the only one that close to another.
- `src/engine/clean.py` changes in the commit of this note and the one before it.

## Result

Read on 2026-12-27 at 21:56, from production's copy of 17:48 rebuilt at commit a97aa45: the narrowed rule and the two
changes above. `hand.tsv` and `hand2.tsv` hash as written before the builds.

- The second draw: 60 of 60 figures match. **Pass.** All 30 reports have a row at their own version. Of the 11 net
  incomes the hand found blank, 6 stay blank at the quarter's newest version with the record "transition period", and
  a later report fills 5. `docs/transition_reports_test/scored2.tsv`.
- The first draw, scored again the same way, apart: 60 of 60, Mama's Creations' net income among them.
  `docs/transition_reports_test/scored1_again.tsv`.
- #329's rows: 168 before, 0 after.
- New quarters: 206 at 201 companies, 205 on a transition report's own date. The other, MidCap Financial's to
  2019-03-31, holds only the share count its 10-KT gives for that date. No quarter is gone.
- The balance sheet balances within 1% in 179 of 195 new quarters where all three are given: 91.8%, against 90.2% of
  every quarter.
- Flows across a year, as written above: 335 of 455 years with four quarters add up within 1%, against 92.3% of the
  same companies' other years. Most misses mix moments: a year a later report gives again, recast or restated, against
  quarters as first reported. Checked each year as first reported, against the four quarters that tile it as known
  at that moment: 321 of 403 add up, against 95.8%. Of the 82 misses, 77 are years first given by a later report
  beside its own year. Zurn's 2020 revenue was first given by its 2021 annual report, recast without the business it
  sold, while its quarter to 2020-03-31 stands as first reported; its net income and cash flows for 2020 add up. The
  other 5 are twelve months a 10-KT or a 10-Q gives that disagree with the company's own quarters, as Biotricity's.
  Traced by hand: Zurn, RiskOn International and Biotricity among the 82, and Rentech and Smithfield among the plain
  check's misses. In each, the new quarter's figure is its report's own.
- Names: 178 new quarters are Q4, the last of the year the report closes. 112 share their name with another quarter of
  the company, as the report names it: Mosaic's 10-KT names its quarter to 2013-12-31 fiscal 2013 Q4, as its 10-K
  named the one to 2013-05-31. Production's copy has 3,725 quarters that share a name. 61 quarters at 34 companies
  that file a 10-KT are named anew: quarters their first report left unnamed, now counted from the 10-KT's year end.
- 325 quarters from 10-Ks and 10-Qs, at 132 companies, change at their newest version, 288 of them at a company that
  files a 10-KT: mostly earlier quarters a 10-KT gives again.
- Times: the narrowing and the second draw's hand values were first written as 18:25 and 18:45, guesses. Their
  commits, 11f8d2d and 34ecc14, went in at 18:23 and 18:27, and the sections now say so.
