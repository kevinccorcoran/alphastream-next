# Test of quarters held to the name of their year so far, against the printed reports

The question: where the clean layer now reads a quarter another way (#292), is the new figure the one the company's
printed reports come to? The ticket lets the change go live only if 30 changed quarters drawn at random each match
their printed report, and each adds up with its year so far.

Written on 2027-01-01, before any quarter was drawn and before any page was opened.

## The rule

Frozen at commit f2c5e4d: `src/engine/clean.py` with sha256
`f22632e5d7e7ee7d72edb76b03059f0f8603b04bd140530662726ee3c027758f`. It was worked out on the companies whose number with
the SEC (CIK) ends in 1, 2 or 3.

## The quarters

- From the companies whose CIK ends in 5 or 7, which were never looked at while the rule was worked out. Their clean
  layer was built twice from production's copy of 31 December 2026, with main's code and with this rule.
- Every quarter whose newest figure in `clean.quarter_values` changed is in the draw, for every number.
- 30 are drawn: the first in order of `md5(cik || ':' || concept || ':' || q_end || ':one-name-test')`.
- Then 10 more, the first in the same order among the changed quarters not yet drawn that the first 30 hold few of:
  those of a number other than depreciation and amortization or stock compensation, and those worked out from two names.

## What is read on the pages

For each quarter, the main document of the report that gives the year so far, and of the one that gives the months
before, each opened on the SEC's site:
- the line that prints the figure, its label, its statement or note, and the number printed;
- the same for the quarter's old figure, on the report it came from, where it was filed.

## What passes

A quarter passes when all of these hold:
1. both pages print the two figures the new quarter is worked out from, within the unit they print;
2. both are on the same line of the same statement, whatever small change of label;
3. the year so far less the months before is the new figure;
4. the line is the number the column names, and no less whole than the line of the old figure;
5. where a page prints that line for the quarter alone, it is the new figure within the unit printed.

The rule is ready to go live when all 30 pass, and all of the 10. A quarter that fails means the rule is wrong there: it
is corrected and the test is run again on quarters not drawn here.
