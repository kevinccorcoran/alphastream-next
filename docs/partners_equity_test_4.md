# Fourth test: equity filled where a partnership gives its bottom line under an older name

The ticket's bar: go live only if each equity and total liabilities filled, checked on a sample of 50 against its
printed statements, matches at 99% (#322). In a sample of 50 or fewer, that is every one.

Written on 2026-12-28 at 11:01, before this draw was made and before any filing of it was opened. The third test
(`docs/partners_equity_test_3.md`) passed, 50 of 50, on the rule at commit eff8d85. That rule read a partnership's
names only for a date its filing gives the balance sheet's bottom line for, under its usual name. Enterprise Products
Partners gives it under an older name until 2011, so its quarters from June 2009 to March 2011 lost their equity. The
rule now counts that name too. This test checks the figures that change adds.

## The rule

The clean layer at commit a71fb6a, `src/engine/clean.py` with sha256
`d9e7089b5175193e1ec83278b89b4fa765229c32e8e18993b7be6012f22ab6ea`. It is the third test's rule, but a balance
sheet's bottom line counts under the older name too (`PARTNERS_BOTTOM`). It does not change during the test.

## The figures

- Two builds of the clean layer on the third test's copy: one with the third test's rule, at commit eff8d85, and one
  with this rule.
- A figure: an equity or total liabilities of a quarter, blank in the build of the third test's rule and filled in
  this one's. Each figure is taken as known at each moment either build made a version, as in the third test.
- The 20 companies the third test left out are left out again.
- None of the first three tests' figures is drawn again.
- Its filing is found as in the third test.
- Every figure is checked if there are 50 or fewer. Otherwise 50 are drawn with Python's `random.Random(3223).sample`,
  from the figures listed once, sorted by column, company number, quarter end and value.

## What the statements print, how it is scored, and the readout

As in the third test, with the list in `docs/partners_equity_test_4/printed.tsv`, its sha256 in
`docs/partners_equity_test_4/printed_sha256.txt` and the figures in `docs/partners_equity_test_4/drawn.tsv`.
Pass: every figure checked is equal.

## Result

Read on 2026-12-28 at 11:08. The list of printed lines and its sha256 were committed before any figure drawn was
looked at (`docs/partners_equity_test_4/printed_sha256.txt`). The change added 34 figures, at 9 companies. All were
checked.

Fail: 31 of 34 equal. The misses are all Sunoco Logistics Partners' 10-Qs, under Energy Transfer Operating's company
number, to September 2010, December 2010 and March 2011 (n 31, 32 and 10). Each gives the total with minority holders
as partners' capital, such as 1,041 million to March 2011, where the owners' share is 963 million. It prints its
minority holders' 78 million but gives no line for them, and gives its bottom line under the older name.

The change is taken back: the rule stays the third test's, at commit eff8d85.
