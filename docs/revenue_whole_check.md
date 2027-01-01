# A small line beside the whole: each changed revenue beside its printed report

#308 asks that the fix go live only if each changed revenue, on a sample of 20 read beside its printed report, equals
the statement's total. This is that check. It was written and committed before any page was opened.

## What is drawn

The fix takes, for a report's period, a larger revenue figure the same report gives, in place of a small line under a
fifth of it. `revenue_whole_check/drawn.csv` holds more than the 20 asked for:

- one such figure from each company whose newest numbers change, behind a quarter that changes
- one from each company where the report's lines add up to neither figure, and only its profit shows that the small
  line cannot be the revenue (`shown_by` is `profit`). These are the least sure

Each company's figure is the one whose company, report and period hash lowest, so nobody chose it. All were found by
building the clean layer with and without the fix, on production's copy of 31 December 2026, for the 1,471 companies
whose reports give two revenue figures that far apart. No other company's numbers can change.

## How it is graded

Each report's main document is opened on sec.gov, one at a time, and its income statement read for the period. The
reader is not told which of the two figures the fix takes.

- A figure passes when the page prints it as the period's total revenue or net sales, in the unit it prints.
- It fails when the page prints another total for that period. A failure means the rule is wrong there: the rule is
  changed, or the fix does not go live.
- A figure whose page does not open, or does not print the period, is counted apart and never as a pass.

## What the first reading showed, and the rule it changed

Three of the 61 figures did not hold, and the rule was corrected for both reasons:

- World Surveillance and Oryon print their total revenue after the cost of their goods: Oryon's product sales of 46,576
  less a cost of 38,882 are its "Total revenues" of 7,694. The fix read the sales. A small figure that is the report's own
  gross profit now stays.
- General Electric's annual report of 2016 gives each quarter a small line, its sales and its gross profit, and no total.
  The fix read the sales. The same report gives the year's sales as 110.4 billion under a total of 123.7 billion, so
  sales are a part there. A larger figure that only profit speaks for is now read only where the report shows its name
  to be a part in none of its periods.

The corrected rule changes nothing else: every other figure in the first draw is read as before.

## The second draw

A rule changed after its test needs figures it has not seen. `revenue_whole_check/drawn_second.csv` holds 20 more, drawn
by hash from the newest quarters the corrected rule changes, leaving out every figure of the first draw. They are graded
the same way. This too was committed before any of their pages was opened.

## Results

Read on sec.gov on 1 January 2027. `read.csv` and `read_second.csv` in the same folder give what each page prints beside
the figure the fix takes.

| | First draw, first rule | Second draw, corrected rule |
|---|---|---|
| Figures drawn | 61 | 20 |
| Equal to the printed total | 57 | 20 |
| Not equal | 2 | 0 |
| Not read | 2 | 0 |

- The two not equal are World Surveillance and Oryon. The corrected rule no longer takes either.
- General Electric's quarter was not read: its quarterly table is not in the document that opens. The figures of its
  report alone show it was wrong, and the corrected rule no longer takes it.
- Alaska Communications' last quarter of 2015 was not read: the page is cut off before its quarterly table. The 56,631
  thousand the fix takes is the year's 232,817, which its page prints, less the 176,186 its nine months' report filed.
- Eight of the first draw were read in the report's selected data or results table, not in its income statement, which
  lay past what the page gave. ImageWare and AAR print their total with no label of its own.
- Phoenix Motor's last quarter of 2023 comes out at minus 105 thousand. That is what its pages give: 3,122 thousand for
  the year, 3,227 for the nine months before.

So each figure the corrected rule takes, where its page was read, equals the total its report prints: 77 of 77.
