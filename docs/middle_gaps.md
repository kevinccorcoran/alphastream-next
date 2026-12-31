# Middle gaps: why a company's history has years missing between good ones

Counted on production's copy of 31 December 2026, 09:17. Every year is in `middle_gaps/years.tsv`, with its cause, its
report, and what keeps it open.

## What is counted

- The source is `report.fundamentals_trailing_years`, by company number.
- A usable year is complete and has a net income in 2012 dollars.
- A middle gap is a year that is not usable, between a company's first and last usable years. A year with no row counts.
- 744 of 7,060 companies have one: 1,399 years, in 806 gaps. 527 of the gaps last one year.

## How a year gets its cause

- Each missing quarter gets the first cause its own report shows. Where a report gives the year and not the months
  before it, the quarter takes the cause of the quarter before.
- The year takes the cause most of its missing quarters have. A tie goes to the one hardest to fill.
- Reports can fill a year only where they can fill each of its quarters.

## The causes

"Filled" counts the years that become usable once a quarter only later reports give has its row (#77). "Left" is the
rest.

| Cause | Ticket | Years | Companies | Filled | Left |
|---|---|---|---|---|---|
| Old page: the profit line is not read | #314 | 341 | 242 | 6 | 335 |
| No report filed for it, and no later report gives it | none | 289 | 80 | 0 | 289 |
| Report dated by its filing day | #335 | 174 | 116 | 20 | 154 |
| Only a later report gives it | #77 | 124 | 94 | 96 | 28 |
| Transition report | #329 | 109 | 108 | 91 | 18 |
| A sale or bankruptcy splits the quarter in two | none | 103 | 88 | 0 | 103 |
| The year end moved | none | 93 | 91 | 0 | 93 |
| The report's profit is not in the SEC's tables | #108 | 73 | 56 | 12 | 61 |
| Profit under a name we do not read | #199 | 42 | 16 | 0 | 42 |
| Year and nine months start days apart | #326 | 16 | 13 | 0 | 16 |
| Files once a year, as a foreign company | none | 12 | 2 | 0 | 12 |
| A check emptied it | #75 | 10 | 8 | 0 | 10 |
| Accounts of a company being wound up give no profit | none | 5 | 1 | 0 | 5 |
| Joint report: its figures go to the other company | #131 | 3 | 1 | 0 | 3 |
| Plain text report | #91 | 3 | 2 | 0 | 3 |
| Quarters of 12 and 16 weeks | none | 2 | 2 | 0 | 2 |
| **All** | | **1,399** | **744** | **225** | **1,174** |

A company with gaps of two causes counts once in each row, so the companies add up to more than 744.

## Can reports fill them?

The open pull requests are #347, #352 and #377. Alone they fill 231 years, 91 of which the quarters of later reports
fill too.

| | Years | Filled by later reports | Filled by the open pull requests besides | Left |
|---|---|---|---|---|
| Yes | 866 | 225 | 140 | 501 |
| No: never filed | 323 | 0 | 0 | 323 |
| No: blank on purpose | 116 | 0 | 0 | 116 |
| No: the way years are counted | 94 | 0 | 0 | 94 |
| **All** | **1,399** | **225** | **140** | **1,034** |

- **Never filed.** The company filed no report for at least one of the year's quarters, and no later report gives it.
- **Blank on purpose.** A sale or a bankruptcy splits the quarter in two and no report gives the whole, a check emptied
  the figure, or the company is being wound up and its accounts give no profit.
- **The way years are counted.** A year is four quarters whose first and last days are 250 to 290 days apart. Where a
  company moves its year end, its old and new quarters overlap or leave a month between them, so no four of them make a
  year. The same goes for a company whose quarters last 12 and 16 weeks.
- **Yes, and still left.** 321 of the 501 wait for the old pages' profit line (#314), 55 for reports whose profit the
  SEC's tables leave out (#108), 44 for dates (#335), 42 for names (#199), 39 for five smaller causes.

## The 28 years a later report's quarter does not fill

- 20 need one more quarter that nobody filed.
- In 5 the reports give the quarter two ways that disagree, so it stays blank: Avid, Bluegreen Vacations, MiMedx, R1 RCM
  and Zhong Ya.
- In 2 the quarter is not whole quarters away from the row beside it: Regenerex moved its year end while it filed
  nothing, and Star Buffet's first quarter lasts 16 weeks.
- In 1 the row beside it has the wrong date: Tech Data, 31 May 2012.

## Two filings for each cause

Each was opened and read. Net income is in thousands unless it says otherwise.

| Cause | First | Second |
|---|---|---|
| Old page | Hanger, quarter to 2010-03-31: the page prints 4,002 | Atlas Air, to 2009-03-31: the page prints 23,385 |
| No report filed | U.S. Xpress: Form 15 of 2007-10-24 ended its reports, back in 2018 | Metro One: Form 15 of 2009-03-05, back in 2022 |
| Filing day | Alliance Fiber, 10-Q for 2010-06-30, indexed 2010-08-12: prints 1,606 | Walmart, 10-K for 2009-01-31, indexed 2009-04-01 |
| Only a later report | Super Micro, quarter to 2017-09-30: its 10-K of 2019-12-19 prints 6,079 | Power Solutions, to 2016-12-31: its 10-K of 2019-05-16 prints (6,640) |
| Transition report | Delta Apparel, 10-QT to 2013-09-28: prints 568 | Tidewater, 10-KT for April to December 2017 |
| Split by a sale or bankruptcy | Tidewater, to 2017-09-30: (15,693) from 1 August and (1,122,475) before it | Cumulus Media, to 2018-06-30: 4,980 from 4 June and 701,157 before it |
| The year end moved | Best Buy, 10-KT from 2012-03-04 to 2013-02-02 | Mosaic, 10-KT from 2013-06-01 to 2013-12-31 |
| Not in the SEC's tables | Peabody, to 2017-09-30: prints 230.0 million | Burlington Northern Santa Fe, to 2010-06-30: prints 603 million |
| Another name | Cedar Fair, to 2011-06-26: 4,666, filed as the limited partners' share | Lexaria, to 2013-04-30: (47,538) dollars, filed as comprehensive income |
| Days apart | Cerner, year to 2009-01-03: 188,658 | URS, year to 2009-01-02: 219.8 million |
| Files once a year | SPI Energy, 20-F for 2015 | Akari Therapeutics, 20-F for 2012 |
| A check emptied it | BWX Technologies, to 2011-12-31: 64,272 as first filed, (63,009) a year later | GCT Semiconductor, to 2023-12-31: the year is restated from (1,996) to (22,469) |
| Wound up | Trinity Place, to 2012-08-25: accounts on the liquidation basis | Trinity Place, 10-K for 2015-02-28: the same |
| Joint report | Noble Finance, to 2009-03-31: prints 414,295 | Noble Finance, to 2010-06-30: prints 217,925 |
| Plain text | Sturm Ruger, to 2008-09-27: prints 372 | Anika, to 2009-06-30: prints 955,774 dollars |
| 12 and 16 weeks | Luby's, 10-K for 2015-08-26: a first quarter of 16 weeks | Del Frisco's, 10-Q for 2017-09-05: 12 weeks |
