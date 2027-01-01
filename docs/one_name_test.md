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

## The first draw, and the rule corrected

The 40 quarters were drawn on 2027-01-01. No page was opened: the SEC answered the first request with 403 Forbidden,
because it carried no contact name and email. So nothing here is a result of the test.

The filed data of the draw showed a fault all the same, on the fourth condition. Of the 632 depreciation and amortization
quarters whose year moved to the name of its months, 385 moved to a smaller line, such as depreciation alone. Roper's
year 2024 went from 812.8 million to 37.1 million. The rule now moves a figure only to a name as good as the one it
was read under, or to a figure within 1% of it. Every other such quarter stays as it was.

## The second draw

The rule is frozen at commit 5270bc3: `src/engine/clean.py` with sha256
`d4bfc5597bbe7c2f151dbe532ecffa397fb5558ef2865de38a5eb798a15d6368`. The quarters come from the same companies, drawn in
order of `md5(cik || ':' || concept || ':' || q_end || ':one-name-test-2')`, with the 40 drawn first left out: 30, then 10
more as before. What is read and what passes stay as written above.
`docs/one_name_test/drawn.csv` lists them, each with its figures and links to its reports.

## Where the second draw stands

Not done: no printed page of it was opened either, for the same reason. The fix is not ready to go live until the 40 are
read on their pages. From the SEC's tables alone, which are not the printed pages:
- all 40 new figures are their year so far less the months before. In 39 both are under one of the SEC's names. In
  one, Molecular Templates, the report gave the same 177,000 under both names;
- two of them have the quarter alone under that name somewhere, Piedmont Lithium and AMCON, and both equal it.

The ones to read first are those where the better name gives a smaller year so far than the lesser one, so it may be only
a part: the capital spending of Hologic (both quarters), Sutor and Hercules, the depreciation and amortization of
Molecular Templates and American Superconductor, and the stock compensation of Tenneco, Concentrix, Biogen and
Fibrocell. Then Westell's capital spending, which falls from 950,000 to 54,000 and whose lesser name gives no year so far.
