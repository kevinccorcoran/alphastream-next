# Test of retained earnings under a company's own name, against the printed balance sheet

The question: where a report's data file gives its retained earnings only under a name of the company's own, does each
figure the rule takes equal the retained earnings line on the report's printed balance sheet? If every one does, the
clean layer may fill retained earnings from them (#282). That is the ticket's bar: go live only if each figure taken
equals the line on the report's printed balance sheet.

Written on 2026-12-26 at 21:05, while the data files were being fetched and before any of them was read.

## The rule

The reader is frozen at commit a4ed7a0: `src/engine/data_files.py` with sha256
`744e3170fc28cb74277ea394dee6ffdf56db0da83c495ffa8fec6e493d34dc98` and `src/engine/sec.py` with sha256
`ec3e7355964ab454a63b90c1fac9f450388edc646852e4c841a8580ec9484cf7`. It does not change during the test. Each data file
is read as `sec.pull_files` reads a report that `sec.retained_files_to_read` lists: `data_files.read` with
`own=data_files.RETAINED`, which keeps each line under a name of the company's own that begins with
`RetainedEarningsAccumulatedDeficit`, of that company, with no dimension, in a unit the SEC's tables hold.

From the lines kept, a figure is taken where:
- it is in dollars, and a balance on the report's own date: the report date the SEC's filing list gives the report;
- it is the only such line the file gives on that date;
- and the SEC's tables give no retained earnings by the standard name for that report and date.

The clean layer would read each figure taken as the report's retained earnings, public when the report was.

## The reports

- Every report `sec.retained_files_to_read` lists on production's copy of 26 December 2026, read only: 3,138 reports
  at 613 companies. Each is a 10-K or 10-Q, or an amendment, whose balance sheet in the SEC's tables gives equity and
  no retained earnings on its date, at a company whose balance sheets there give retained earnings by the standard
  name on a day before it and a day after it.
- Each one's data file is fetched from the SEC's archive into a scratch folder, as `sec.pull_files` fetches it.
- Every figure the rule takes is checked. None is drawn: a sample of 40 such reports, taken when the ticket was
  written, found no line of the company's own name, so few are expected.

## What the page prints, found before the figure is seen

First the reports with a figure taken are listed, with their line's name and not its value. For each, from the
report's main document as filed, or the document of the filing that prints its balance sheet:
- the balance sheet the report covers, and its column for the report's own date;
- each line of its equity part that is retained earnings or a part of it, its label, and the number printed in that
  column;
- the unit the statement names;
- written down as the number in whole dollars, with its sign: a deficit is below zero.

That list is written to a file and its sha256 noted before any figure taken is looked at.

## How it is scored

- Equal: the figure taken is the number printed on the balance sheet's retained earnings line, within half a printed
  unit, and the balance sheet prints no other line that is part of retained earnings. A line that holds more than
  retained earnings, as Microsoft's "Retained deficit, including accumulated other comprehensive income", is the line
  the page prints for it, and counts as that line.
- A miss: any other case, or a page that prints no such line.
- Pass: every figure taken is equal.
- Coverage is reported apart and is not part of the pass: the reports with a figure taken, of the reports read.

## Readout

- Once, when every figure taken is checked: pass or fail, the count as n of N, the coverage, and every miss with its
  report, both numbers and its cause.
- No change to the reader after the figures are seen. If it fails, the rule is narrowed so that it takes no miss, the
  narrowing is written here, and every figure the narrowed rule takes is checked the same way.

## Result

Read on 26 December 2026. **Fail** at the first reading: 10 of the 12 figures are equal. The narrowed rule then
**passes**: 10 of its 10 figures are equal.

- All 3,138 data files were fetched and read. They kept 24 lines, in 12 reports at 3 companies. 12 are balances on
  the report's own date, the other 12 on the year end before it, the balance sheet's other column, and are not taken.
- So 12 figures were taken: Microsoft's 7, Corcept Therapeutics' 3 and Gain Therapeutics' 2. Coverage: 12 of the
  3,138 reports.
- The page lines were written down, and their sha256 noted, at 21:35, before any figure taken was seen.
- The two misses are Gain Therapeutics' 10-Qs for 30 June 2023 (0001558370-23-014499) and 30 September 2023
  (0001558370-23-019014). The figure taken is -38,516,197 dollars, under
  `ganx:RetainedEarningsAccumulatedDeficitExcludingCurrentPeriodEarningsLoss`, the number printed on the line
  "Accumulated deficit". But the balance sheet prints a second part of retained earnings beside it, "Loss for the
  period": (12,825,288) and (17,543,551). Its retained earnings are the sum, -51,341,485 and -56,059,748 dollars. The
  line taken is a part.
- The narrowing: a figure is taken only where its name is the standard one, `RetainedEarningsAccumulatedDeficit`, or
  the standard one followed by `And` and another line, as Microsoft's
  `RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax`. Any other ending names a
  part, as Gain's does. The other conditions stay, and "the only such line" still counts every line kept on that
  date. The reader does not change: it keeps every line as received, and the clean layer takes only the names the
  narrowing allows.
- The narrowed rule takes Microsoft's 7 figures and Corcept's 3. Each equals its printed line to the unit. Coverage:
  10 of the 3,138 reports, at 2 companies.
- Microsoft's 10-Q/A for 31 December 2011 (0001193125-12-026864) was filed to add its data file alone. Its balance
  sheet is printed in the 10-Q it amends (0001193125-12-017029), and that page was read.
- The lines taken hold more than retained earnings, as the scoring allows: Microsoft's include accumulated other
  comprehensive income, $826 million at 31 December 2011, and Corcept's 10-Qs print "Accumulated deficit and
  comprehensive loss". Each is the line its page prints for retained earnings.
- The files, in `docs/retained_own_names_test/`: the page lines (`printed.tsv`, with its sha256), the figures taken
  at the first reading (`taken.tsv`) and every line kept (`kept.tsv`).
- Since the test, `src/engine/data_files.py` has not changed. `src/engine/sec.py` changed only in its docs and in how
  fast `sec.retained_files_to_read` runs: on the same copy it lists the same 3,138 reports.
