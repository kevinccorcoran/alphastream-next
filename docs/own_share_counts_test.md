# Test of average share counts under a company's own name, against the printed income statement

The question: where a report's data file gives its weighted average share count only under a name of the company's
own, does each count the rule takes equal the line on the report's printed income statement? If at least 99% do, the
clean layer may fill average share counts from them (#286).

Written on 2026-12-26 at 23:57, before any data file for it was fetched or read.

## The rule

The reader is frozen at commit 1f2beac: `src/engine/data_files.py` with sha256
`7dee4ad1b2bd6cbf7fc252f97be3504c448c9f4de17560d4aec045896d024e40` and `src/engine/sec.py` with sha256
`7ca00814499c872966c9d52a83aa53727311db3c1e9adfe0bf15a1b154ae32ea`. It does not change during the test. Each data file
is read as `sec.pull_files` reads a report that `sec.share_files_to_read` lists: `data_files.read` with
`own=data_files.AVERAGE_SHARES`, which keeps each line under a name of the company's own that begins with `WeightedAv`,
of that company, with no dimension, in a unit the SEC's tables hold.

From the lines kept, a count is taken for basic or for diluted where:
- it is in shares, over a period that ends on the report's own date and lasts 80 to 380 days: a quarter, or the year
  so far. The report's own date is the report date the SEC's filing list gives it;
- its name says its basis. A name with `Basic` in it is basic, and one with `Dilut` in it is diluted, in any case. A
  name with both, as `WeightedAverageNumberSharesOutstandingBasicAndDiluted`, is both. A name with `Antidilut` in it,
  in any case, is neither. A name with neither is not taken;
- the report's statements give no average count on that basis for that period under the names the clean layer reads
  (`sec.AVERAGE_COUNTS`). Its statements are its lines in the SEC's tables, or in its own data file where the tables
  hold none of its figures;
- they give an EPS on that basis for that period (`sec.PER_SHARE`), fine enough to check a count: half its last digit
  is at most 5% of it (`sec.PINS`). To the cent, that is an EPS of 0.10 or more either way;
- net income over the count gives that EPS within half its last digit. Net income is any of these the statements give
  for the same report and period: `NetIncomeLoss`, `NetIncomeLossAvailableToCommonStockholdersBasic`, and for diluted
  also `NetIncomeLossAvailableToCommonStockholdersDiluted`;
- and it is the only value taken for its basis and period: two lines that both pass, with different values, give
  neither.

A line for basic and diluted as one gives each side that passes. The clean layer would read each count taken as the
report's average count on that basis for that period, public when the report was. A count for the year so far gives a
quarter only by the rule the clean layer already has for counts under the standard names.

## The reports

- `sec.share_files_to_read` lists 7,730 reports at 1,675 companies on production's copy of 26 December 2026, read
  only. Each is a 10-K or 10-Q, or an amendment, whose statements give an EPS fine enough to check a count, and no
  average count on the same basis, for the report's longest period ending on its date.
- 120 of them are drawn: the first in order of `md5(accession_number || ':own-share-counts-test-2026-12-27')`. The
  300 reports of the sample in #286's investigation are left out.
- Each one's data file is fetched from the SEC's archive into a scratch folder, as `sec.pull_files` fetches it: the
  folder's list of files, then the data file.
- Every count the rule takes in them is checked.

## What the page prints, found before the count is seen

First the reports with a count taken are listed, with each count's name, basis and period, and not its value. For
each, from the report's main document as filed, or the document of the filing that prints its income statement:
- the income statement the report covers, and its column for the count's period;
- each line of it that gives a weighted average share count, its label, its basis (basic, diluted, or both as one) and
  the number printed in that column;
- where the income statement prints no such line, the table of the note on earnings per share instead, marked so;
- the unit the statement names for share counts;
- written down as the number in whole shares.

That list is written to a file and its sha256 noted before any count taken is looked at.

## How it is scored

- Equal: the count taken is the number printed on the line for its basis and period, within half a printed unit. A
  line printed for basic and diluted as one is the line for each.
- A miss: any other case, or a page that prints no line for its basis and period.
- Pass: at least 99% of the counts taken are equal. With fewer than 100 counts, that is every one.
- Coverage is reported apart and is not part of the pass: the reports with a count taken, of the reports read. So
  are the lines with a basis in their name, over the report's period, that the rule does not take, and why.

## Readout

- Once, when every count taken is checked: pass or fail, the count as n of N, the coverage, and every miss with its
  report, both numbers and its cause.
- No change to the reader after the counts are seen. If it fails, the rule is narrowed so that it takes no miss, and
  the narrowing is written here. The narrowed rule is then checked the same way on the next 120 reports in the same
  order, fetched in the SEC's next window, and only that second reading decides.

## Result

### First reading: fail, 40 of 41

Read on 27 December 2026.
- All 120 data files were fetched and read. The SEC answered one of them, Fonar's, with an error twice, and sent it on
  the third request. Their files kept 82 lines in 24 reports.
- The rule took 41 counts, in 15 reports at 13 companies. Coverage: 15 of the 120 reports.
- The page lines were written down at 00:06, and their sha256 noted, before any count taken was seen
  (`own_share_counts_test/printed.tsv`).
- 40 of the 41 counts are equal to their printed line, to the share or to the printed thousand.
- The miss is Marine Products' 10-Q for 30 June 2024 (0001558370-24-010165). The count taken for the quarter is
  34,708,000 diluted shares, under `mpx:WeightedAverageNumberOfSharesIncludingParticipatingSecuritiesOutstandingDiluted`.
  Its income statement prints no count. Its note on earnings per share prints that number on the line "Weighted
  average shares outstanding (including participating securities)", and then the line its EPS is worked on: "Shares
  used in calculating basic and diluted earnings per share", 33,822,000. Restricted shares that take part in
  dividends are left out of that one. Net income to common stockholders, 4,866 thousand dollars, over either count
  gives 0.14: an EPS to the cent pins a count of this size only within 3.6%, and the two counts are 2.6% apart.

### The narrowing

A name with `Participat` in it, in any case, is neither basic nor diluted, and is not taken: such a line counts
securities that EPS leaves out. Every other condition stays. The reader does not change: it keeps every line as
received, and the clean layer takes only the names the narrowing allows.

The narrowed rule is now checked on the next 120 reports in the same order. Their data files and the main documents
of those with a count taken by the first rule were fetched in the same window as the first 120, at 00:02 and 00:03,
and none of their counts has been seen.

### Second reading: pass, 43 of 43

Read on 27 December 2026, with the narrowed rule. This reading decides.
- All 120 data files were read. Their files kept 85 lines in 28 reports.
- The rule took 43 counts, in 17 reports at 17 companies. Coverage: 17 of the 120 reports. Dermata's basic count for
  its quarter is under two of its names with the same value: one count, on two lines.
- The page lines were written down at 00:11, and their sha256 noted, before any count taken was seen
  (`own_share_counts_test/printed2.tsv`).
- All 43 counts are equal to their printed line: to the share, to the printed thousand, or, for Enbridge Energy
  Management and Fortune Brands Home & Security, to the printed tenth of a million.
- Lines with a basis in their name, over the report's period, not taken: net income over the count is not the EPS, 5
  lines in 3 reports; the EPS is too coarse, 4 in 2; no net income, 3 in 2; the statements give a count, 3 in 2; no
  EPS, 2 in 1.

One count shows where the check stops. Calpine's `cpn:WeightedAverageNumberOfSharesOutstandingBasicAndDiluted` holds
its basic count alone, 486,088 thousand for the quarter. Its diluted count, 487,443 thousand, is in the SEC's tables,
so only the basic side was taken. Had that diluted count been missing, the diluted side would have been taken too,
0.3% low: 217 million dollars over either count gives 0.45. An EPS tells two counts apart only when they differ by
more than half its last digit.

### Verdict

The narrowed rule passes. The clean layer may fill weighted average share counts from a company's own names by it.

After the readings, `src/engine/sec.py` changed only in how it fetches: several reports at once, each request still
spaced (`sec.FETCHERS`). What it lists, and how each file is read, are as frozen at 1f2beac.
