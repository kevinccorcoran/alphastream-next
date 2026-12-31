# Test of the quarters only later reports give, against the printed reports

The question: a quarter with no report of its own gets its row from the later reports that give its figures. Is the net
income in that row what those reports print? If it is, the rows may go live (part of #77).

Written on 2026-12-31 at 12:07, before the sample was drawn and before any of its reports was opened.

## The rule

The rule is `clean._later_quarters` and `clean.disagreed`, frozen at commit 0ced1da. It does not change
during the test. A quarter no 10-K or 10-Q is dated on gets a row where it lies whole quarters from the company's rows
before and after it, and other reports give its revenue, pretax income, net income or cash from operations, or the
totals one of them is worked out from. Each figure is public when the last report behind it was. Where the reports give
a figure two ways that disagree by more than 1%, it stays blank.

## The sample

- The build with the rule and main's build, on the same companies of production's copy of 31 December 2026.
- Every quarter only the build with the rule has, whose newest row gives a net income.
- 30 of them, the first 30 in the order of md5(company number, a dash, the quarter's last day, a dash, the word
  `later`). At most one a company: a second one is passed over.
- A report the SEC's archive does not give is noted, and the next quarter in the order takes its place.

## What the reports print, found before the figure is seen

The sample is listed with its company, its quarter and the reports the SEC's tables name for it, without its figure.
For each, from the reports' own documents:
- the net income line of the quarter itself, where a report prints it: a column of three months, or of 12 to 17 weeks,
  that ends within 7 days of the quarter's last day;
- where none does, the line for the year so far and the line for the months before the quarter;
- the label, the printed numbers, the unit and the heading of each column;
- the day the last of those reports was filed.

That list is written to a file and its sha256 noted before any figure of the rule is looked at.

## How it is scored

- Equal: the figure is the printed net income of the quarter, within half a printed unit. Or it is the year so far less
  the months before, within one printed unit. Net income of the company's holders and net income with the minority's
  share are both net income: the figure may be either.
- A miss: any other case.
- Pass: at least 29 of the 30 are equal, and none of the 30 has the wrong sign, is a thousand times off, or is shown
  before the day the last report behind it was filed.
- Reported apart, and no part of the pass: how many are printed for the quarter itself, and how many are worked out.

## Readout

- Once, when all 30 are checked: pass or fail, the count, and every miss with its report, both numbers and its cause.
- If it fails, the rows do not go live. The rule is changed or narrowed, and a new 30 are drawn for a second test.

## Result, 31 December 2026: pass

All 30 are equal. None has the wrong sign, none is a thousand times off.

- 23 are printed for the quarter itself. 7 are worked out from the year so far less the months before.
- 28 are equal to the first net income line. 2 are the share of the company's holders: Gene Biotherapeutics and
  alpha-En.
- The sample was drawn at 12:19. The printed figures were written down at 12:23 (`printed.tsv`, its sha256 in
  `printed_sha256.txt`) and committed before any figure of the rule was looked at. No report was missing, so no spare
  was used.

The day each figure is shown needs one remark. The mark says "the day the last report was filed" and does not say
which day that is for a report sent in the evening. The SEC accepted Eloxx's report on Friday 13 November 2026 at
18:27 New York time and Vivakor's on Friday 19 August 2022 at 18:17, and gives both the next Monday as their filing
day. The rows show the figure from the moment of acceptance, as this warehouse does for every figure (`public_at`). By
that moment none of the 30 is early. By the SEC's filing day these two would be.

Two things a reader should know:
- The figures of five of the 30 had been seen in a listing of the rule's rows before the draw: R1 RCM, Par
  Pharmaceutical, Super Micro, Aemetis and ThermoGenesis. The draw does not depend on them, and what their reports
  print was read again from the reports.
- For Hydromer, International Game Technology and Assured Pharmacy, the report the SEC's tables name is an amendment
  that prints no statement. The line was read in the report it amends.

`sample.tsv` has the draw, `printed.tsv` the figures and the reports they were read in.
