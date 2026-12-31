# Check of the money figures put right by a thousand or a million

Which money figures does the scale check (`src/engine/scale.py`, #307) change, and what shows each one was off?

Built on 2026-12-31 from production's copy of 30 December 2026, for 2,200 companies: the 1,896 with a money figure two
filings or old report pages give a thousand times apart, 4 more with a figure the old check found at the wrong scale, and
300 picked by a hash. Built once with main's code and once with this one. Bars, prices and ratios were not built.

| | Before | After |
|---|---|---|
| Versions with a money figure a step off another version's and the company's size | 1,340 at 290 companies | 473 at 192 |
| Of them, newest versions | 431 at 194 companies | 75 at 58 |

- 5,411 figures of 350 filings at 239 companies are put right: 5,003 were too small and 408 too big.
- 830 of them take the earlier filing's exact figure, which they only round.
- No quarter is lost or gained: 102,904 before and after. 506 versions go, as a later filing no longer changes anything,
  and 7 are new.
- The first build of this check, on 29 December with 992 companies, gave 5,350 figures of 336 filings. Main's changes
  since then move none: the same figures are found with and without them.

## Cell by cell

The newest version of each quarter, main's build beside this one: 2,647 cells differ, at 177 companies, in 536 quarters.

| How the cell moved | Cells | Companies |
|---|---|---|
| A thousand times up | 1,582 | 116 |
| A million times up | 104 | 8 |
| A thousand times down | 186 | 40 |
| A million times down | 3 | 3 |
| Another amount: mostly a quarter worked out from a year so far that was off | 516 | 66 |
| Empty before, or empty after | 20 | 6 |
| To or from zero | 16 | 5 |
| Within 1% | 11 | 3 |
| Free cash flow, worked out from the above | 118 | 37 |
| Share counts and EPS | 91 | 22 |

- Share counts and EPS move because the build tests them against net income. Southwest's average count for June 2010
  goes from 745 to 745,000,000, and Atlantic Power's shares for December 2011 from 113,526,182,000 to 113,526,182.
- Held against each company's usual size of the figure, 1,929 cells that were over a hundred times off are now near it.
- The trial's own comparison (`engine.trial`) of the two builds puts every change in the ticket's columns or what is
  built from them, once the five share and EPS columns are named with the 35. With the 35 alone, 309 changes are outside,
  all in those five columns.

## What gets worse

Four cells that were right are now wrong, at two shell companies: Circle Entertainment's capex for June 2013 and its
capex and investing cash flow for September 2014, and Azzurra Holding's financing cash flow for June 2015. Each is a
quarter worked out from two year so far figures, one at the right scale now and one not. Before, both were off the same
way, so their difference was right by luck: Circle's capex for September 2014 was 35,746,000 less 35,746,000, and is
now 35,746,000 less 35,746.

The filing that stays as filed gives only its own period's figures, so no earlier filing shows the step:
- Circle's report for September 2014. Its EPS shows its net income a thousand times too big, in two figures, and the
  rule asks for three before it puts the rest of a filing right.
- Azzurra's report for June 2015. It gives no EPS and no total assets. The report before it was put right throughout.

A filing that follows one put right, with every figure off the same way, is left of #307.

## Against the company's other filings

Each figure put right, beside what the company's other filings give for the same period, at any time:

| | Figures |
|---|---|
| Others give it as put right | 2,470 |
| Others give it both ways | 243 |
| No other filing gives it | 2,338 |
| Others give neither | 201 |
| Others give it only as filed | 159 |

The 159 that others give only as filed stand in 27 filings of 12 companies: tables printed in thousands that each
year's report repeats the same way, as Palatin's quarters, Endocyte's, New Concept Energy's, BGSF's and MediciNova's.

## Against the printed pages held

The warehouse holds the net income lines of some printed pages (`raw.sec_page_lines`). Five filings put right have one,
and they hold 29 of the net income figures. The numbers printed there are these figures' own, and four show the size too:

- BK Technologies, March 2024: filed 681, put right to 681,000. The page says "approximately $0.7 million".
- Plug Power, its quarters of 2011 and 2012: put right, they add up to 27.5 and 31.9 million. The page gives both.
- Inventergy, June 2014: filed 3,932,313,000, put right to 3,932,313. The page prints 3,932,313.
- The filing 0001144204-18-015310, its quarters of 2017: put right, they add up to the year's 19.6 million it prints.

The first version of the rule failed this check three times: it took true figures of 20,440, 1,237 and 305 dollars for
thousands, on a loose fit with EPS. The fit is now close and needs one sign, and all three stay as filed.

## Sample checked against the printed reports

Up to five companies for each kind and source, picked by a hash on the first build. **Each of the 35 filings was opened
on sec.gov on 2026-12-31**, its main document, one at a time, with the engine's own request (`sec._open`). The last
column says what the page prints. **35 of 35 figures put right equal their printed page.** None was right as filed.

What the pages showed:
- Four print a wrong heading over the right numbers: Interparfums' note and Atlantic Power's table say millions over
  thousands, Inventergy's balance sheet and Civitas' table say thousands over whole dollars.
- L&L Energy's amendment prints no statements. The 10-K it amends was opened for it.
- SharpSpring's page shows no number where its data gives 0.15: the sentence reads "$ million".
- Quantum's figure is a floor its bank set, tagged as cash on a day no quarter ends. It is at the right scale, and no
  quarter reads it.
- Four figures only round the earlier filing's exact one: China Advanced's and Uni-Pixel's, a note's rounding of the
  cash flow statement's line, SharpSpring's and MediciNova's for September 2016. Each now takes the exact figure, which
  the "Put right" column reads. Tyme's keeps its own, a whole thousand from the earlier one.
- The earlier filings were not opened, but L&L Energy's of 2010: it prints 1,398,727.

The rounding changed the rule. A figure put right that only rounds the earlier filing's exact one, up or down to
the unit it is printed to, now gives way to it, too big or too small. Before, Hologic's revenue for June 2017 would
have gone from 806,100,000 to the 800,000,000 a later table gave. 830 figures give way so.

### Three more, where the figure put right is not the earlier report's

Opened the same way, picked from the cells that moved by a few percent:

| Company | Figure | Period to | As filed | Put right | The filing | Its printed page |
|---|---|---|---|---|---|---|
| Ameresco, Inc. | net income | 2010-09-30 | 11,300 | 11,300,000 | [filing](https://www.sec.gov/Archives/edgar/data/1488139/000148813913000009/0001488139-13-000009-index.htm) | Its table of quarters, in thousands: "Net income $12,041 $(741) $11,300", as first given, the change and as restated. The 10-Q had given 12,040,917 |
| Lisata Therapeutics (then NeoStem) | net income | 2014-03-31 | -13,682 | -13,682,000 | [filing](https://www.sec.gov/Archives/edgar/data/320017/000032001715000013/0000320017-15-000013-index.htm) | Its table of quarters, in thousands: "Net loss attributable to NeoStem, Inc. common stockholders $(13,682)", under a loss from continuing operations of $(13,830) |
| Spirit Aviation Holdings | net income | 2022-12-31, 4 quarters | -544,150 | -544,150,000 | [filing](https://www.sec.gov/Archives/edgar/data/1498710/000119312526197767/0001193125-26-197767-index.htm) | Its pay table, in thousands: "2022 ... $(544,150)". Its 10-K for 2022 gave 554,150,000, so the pay table's figure, a slip or not, now counts as a later version, and the fourth quarter worked out from it moves by 10 million |

### A million times too big, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| China Advanced Construction Materials Group, Inc | depreciation amortization | 2017-09-30 | 300,000,000,000 | 301,756 | [filing](https://www.sec.gov/Archives/edgar/data/1392363/000121390018017573/0001213900-18-017573-index.htm) | 301,756, [filing](https://www.sec.gov/Archives/edgar/data/1392363/000106299317005010/0001062993-17-005010-index.htm) | Its note: depreciation of "approximately $0.3 million" for the quarter. Its cash flow statement: 301,756 |
| Uni-Pixel | depreciation amortization | 2013-03-31 | 219,000,000,000 | 218,871 | [filing](https://www.sec.gov/Archives/edgar/data/1171012/000118518514001180/0001185185-14-001180-index.htm) | 218,871, [filing](https://www.sec.gov/Archives/edgar/data/1171012/000118518513000960/0001185185-13-000960-index.htm) | Its note: "approximately $1,503,000 and $219,000". Its cash flow statement: 218,871 |
| L & L ENERGY, INC. | depreciation amortization | 2010-04-30, 4 quarters | 1,398,727,000,000 | 1,398,727 | [filing](https://www.sec.gov/Archives/edgar/data/1137083/000113708312000042/0001137083-12-000042-index.htm) | 1,398,727, [filing](https://www.sec.gov/Archives/edgar/data/1137083/000116854210000036/0001168542-10-000036-index.htm) | It prints no statements: it only turns on the data of the [10-K](https://www.sec.gov/Archives/edgar/data/1137083/000113708312000034/0001137083-12-000034-index.htm) of three days before. That one's cash flow statement, in dollars: 1,398,727 |
| Edesa Biotech, Inc. | depreciation amortization | 2020-06-30 | 1,992,000,000 | 1,992 | [filing](https://www.sec.gov/Archives/edgar/data/1540159/000165495421008915/0001654954-21-008915-index.htm) | 1,992, [filing](https://www.sec.gov/Archives/edgar/data/1540159/000165495420008905/0001654954-20-008905-index.htm) | Its note: "Depreciation expense amounted to $2,481 and $1,992 for the three months ended June 30, 2021 and 2020" |
| SHARING ECONOMY INTERNATIONAL INC. | intangibles | 2019-12-31 | 1,108,407,000,000 | 1,108,407 | [filing](https://www.sec.gov/Archives/edgar/data/819926/000121390021021884/0001213900-21-021884-index.htm) | 1,108,407, [filing](https://www.sec.gov/Archives/edgar/data/819926/000121390020024480/0001213900-20-024480-index.htm) | Its balance sheet, in dollars: "Intangible assets, net 156,767 1,108,407" |

### A thousand times too big, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| Point.360 | operating cash flow | 2012-06-30, 4 quarters | 6,147,000,000 | 6,147,000 | [filing](https://www.sec.gov/Archives/edgar/data/1398797/000114420414055607/0001144204-14-055607-index.htm) | 6,147,000, [filing](https://www.sec.gov/Archives/edgar/data/1398797/000114420412050869/0001144204-12-050869-index.htm) | Its cash flow statement, in thousands: 6,147. Its text: "Cash flows from operations were $6,147,000" |
| TYME TECHNOLOGIES, INC. | stock compensation | 2017-06-30 | 1,296,000,000 | 1,296,000 | [filing](https://www.sec.gov/Archives/edgar/data/1537917/000156459018018106/0001564590-18-018106-index.htm) | 1,297,000, [filing](https://www.sec.gov/Archives/edgar/data/1537917/000119312517254249/0001193125-17-254249-index.htm) | Its note's table, headed "in thousands": $1,296,000. Its cash flow statement: 1,296,723 |
| Mastech Digital, Inc. | stock compensation | 2020-09-30 | 462,000,000 | 462,000 | [filing](https://www.sec.gov/Archives/edgar/data/1437226/000119312521322279/0001193125-21-322279-index.htm) | 462,000, [filing](https://www.sec.gov/Archives/edgar/data/1437226/000119312520288470/0001193125-20-288470-index.htm) | Its statement of equity, in thousands: 462. Its note: "$693,000 and $462,000" |
| INTERPARFUMS INC | cash | 2021-12-31 | 159,613,000,000 | 159,613,000 | [filing](https://www.sec.gov/Archives/edgar/data/822663/000175392624000405/0001753926-24-000405-index.htm) | 159,613,000, [filing](https://www.sec.gov/Archives/edgar/data/822663/000175392622000681/0001753926-22-000681-index.htm) | Its note, headed "in millions": $159,613. Its balance sheet is in thousands, with total assets of 1,369,329 |
| Oruka Therapeutics, Inc. | depreciation amortization | 2011-06-30, 2 quarters | 195,000,000 | 195,000 | [filing](https://www.sec.gov/Archives/edgar/data/907654/000119312512352660/0001193125-12-352660-index.htm) | 195,000, [filing](https://www.sec.gov/Archives/edgar/data/907654/000119312511223373/0001193125-11-223373-index.htm) | Its cash flow statement, in thousands: 195. Its note: "$195,000" |

### A thousand times too big, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| ATLANTIC POWER CORP | net income | 2010-12-31 | 1,304,000,000 | 1,304,000 | [filing](https://www.sec.gov/Archives/edgar/data/1419242/000104746912001873/0001047469-12-001873-index.htm) |  | Its table of quarters, headed "In millions": 1,304, beside 65,388 shares and $0.02 a share, so thousands |
| Inventergy Global, Inc. | current liabilities | 2013-12-31 | 3,709,499,000 | 3,709,499 | [filing](https://www.sec.gov/Archives/edgar/data/1084752/000114420414050321/0001144204-14-050321-index.htm) |  | Its balance sheet, headed "Amounts in thousands", in whole dollars: "Total current liabilities 7,433,626 3,709,499" |
| CIVITAS RESOURCES, INC. | net income | 2012-12-31 | 13,049,434,000 | 13,049,434 | [filing](https://www.sec.gov/Archives/edgar/data/1509589/000104746913002777/0001047469-13-002777-index.htm) |  | Its table of quarters, headed "in thousands", in whole dollars: "Net income 8,546,153 21,506,103 3,420,887 13,049,434" |
| CHEMBIO DIAGNOSTICS, INC. | property plant equipment | 2011-06-30 | 778,123,000 | 778,123 | [filing](https://www.sec.gov/Archives/edgar/data/1092662/000109266211000044/0001092662-11-000044-index.htm) |  | Its balance sheet, in dollars: "FIXED ASSETS, net of accumulated depreciation 778,123" |
| Circle Entertainment, Inc. | retained earnings | 2014-06-30 | -114,886,398,000 | -114,886,398 | [filing](https://www.sec.gov/Archives/edgar/data/1410402/000135448814003934/0001354488-14-003934-index.htm) |  | Its balance sheet, in dollars: "Accumulated deficit (114,886,398)", beside total assets of $541,834 |

### A million times too small, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| Allergan Finance LLC | current debt | 2012-12-31 | 176 | 176,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/884629/000119312513419835/0001193125-13-419835-index.htm) | 176,200,000, [filing](https://www.sec.gov/Archives/edgar/data/884629/000119312513082059/0001193125-13-082059-index.htm) | Its balance sheet, in millions: "Current portion of long-term debt and capital leases 627.1 176.2" |
| SharpSpring, Inc. | depreciation amortization | 2019-06-30 | 0 | 149,015 | [filing](https://www.sec.gov/Archives/edgar/data/1506439/000165495420009187/0001654954-20-009187-index.htm) | 149,015, [filing](https://www.sec.gov/Archives/edgar/data/1506439/000165495419009412/0001654954-19-009412-index.htm) | Its note: "Depreciation expense related to property and equipment was $ million and $ million for the three months ended June 30, 2020, and 2019". The page shows no numbers there: its data gives 0.23 and 0.15 |
| SPRINT LLC | net income | 2018-06-30 | 176 | 176,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/101830/000010183019000073/0000101830-19-000073-index.htm) | 176,000,000, [filing](https://www.sec.gov/Archives/edgar/data/101830/000010183018000037/0000101830-18-000037-index.htm) | Its table of quarters, in millions: "Net income (loss) attributable to Sprint Corporation $176" |
| QUANTUM FUEL SYSTEMS TECHNOLOGIES WORLDWIDE, INC. | cash | 2014-03-14 | 2 | 1,500,000 | [filing](https://www.sec.gov/Archives/edgar/data/1166380/000116638015000026/0001166380-15-000026-index.htm) | 1,500,000, [filing](https://www.sec.gov/Archives/edgar/data/1166380/000116638014000081/0001166380-14-000081-index.htm) | Its text: "we must maintain at least $1.5 million of cash". A floor its bank set that day, not a balance, and no quarter reads it |
| Hill-Rom Holdings, Inc. | net income | 2017-12-31 | 88 | 88,300,000 | [filing](https://www.sec.gov/Archives/edgar/data/47518/000004751819000097/0000047518-19-000097-index.htm) | 88,300,000, [filing](https://www.sec.gov/Archives/edgar/data/47518/000004751818000005/0000047518-18-000005-index.htm) | Its table of quarters, in millions: "Net Income Attributable to Common Shareholders 88.3", under net revenue of $669.7 |

### A million times too small, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| KLX Inc. | revenue | 2016-01-31 | 358 | 358,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/1617898/000155837016004366/0001558370-16-004366-index.htm) |  | Its table of quarters: "Revenues $431.5 $412.7 $365.0 $358.2". Its statements are in millions |
| KIMBERLY CLARK CORP | current liabilities | 2010-03-31 | 5,256 | 5,256,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/55785/000005578510000019/0000055785-10-000019-index.htm) |  | Its balance sheet, in millions of dollars: "Total Current Liabilities 5,256" |
| SOUTHWEST AIRLINES CO | property plant equipment | 2011-06-30 | 11,721 | 11,721,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/92380/000009238011000070/0000092380-11-000070-index.htm) |  | Its balance sheet, in millions: property and equipment of 17,767 less depreciation of 6,046, 11,721 |
| Spirit AeroSystems Holdings, Inc. | intangibles | 2012-03-29 | 13 | 13,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/1364885/000110465912033123/0001104659-12-033123-index.htm) |  | Its balance sheet, in millions: "Intangible assets, net 13.2" |
| MEDTRONIC INC | revenue | 2010-10-29, 2 quarters | 7,677 | 7,677,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/64670/000089710110002408/0000897101-10-002408-index.htm) |  | Its income statement, in millions: net sales of $7,677 for the six months |

### A thousand times too small, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| Kymera Therapeutics, Inc. | depreciation amortization | 2021-09-30 | 700 | 700,000 | [filing](https://www.sec.gov/Archives/edgar/data/1815442/000095017022021543/0000950170-22-021543-index.htm) | 700,000, [filing](https://www.sec.gov/Archives/edgar/data/1815442/000095017021003911/0000950170-21-003911-index.htm) | Its note: "Depreciation expense for the three months ended September 30, 2022 and 2021 was $0.8 million and $0.7 million" |
| MEDICINOVA INC | net income | 2016-09-30 | -2,836 | -2,835,812 | [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459018001957/0001564590-18-001957-index.htm) | -2,835,812, [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459016026103/0001564590-16-026103-index.htm) | Its table of quarters, in thousands: "Net loss (3,382) (3,199) (2,836) (1,449)" |
| SMTC CORP | stock compensation | 2012-12-30, 4 quarters | 379 | 379,000 | [filing](https://www.sec.gov/Archives/edgar/data/1108320/000143774915006330/0001437749-15-006330-index.htm) | 379,000, [filing](https://www.sec.gov/Archives/edgar/data/1108320/000143774913003552/0001437749-13-003552-index.htm) | Its cash flow statement, in thousands of U.S. dollars: "Stock-based compensation 264 248 379" |
| Zura Bio Ltd | investing cash flow | 2025-06-30, 2 quarters | -64 | -64,000 | [filing](https://www.sec.gov/Archives/edgar/data/1855644/000185564426000006/0001855644-26-000006-index.htm) | -64,000, [filing](https://www.sec.gov/Archives/edgar/data/1855644/000141057825001783/0001410578-25-001783-index.htm) | Its cash flow statement, in thousands: "Net cash used in investing activities (37) (64)" |
| BioCardia, Inc. | equity | 2022-06-30 | 6,734 | 6,734,000 | [filing](https://www.sec.gov/Archives/edgar/data/925741/000143774923022780/0001437749-23-022780-index.htm) | 6,734,000, [filing](https://www.sec.gov/Archives/edgar/data/925741/000143774922019788/0001437749-22-019788-index.htm) | Its statement of equity, in thousands: "Balance at June 30, 2022", $6,734 |

### A thousand times too small, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave | The filing's printed page |
|---|---|---|---|---|---|---|---|
| WRAP TECHNOLOGIES, INC. | capex | 2020-03-31 | 20 | 20,000 | [filing](https://www.sec.gov/Archives/edgar/data/1702924/000165495421004801/0001654954-21-004801-index.htm) |  | Its cash flow statement, in thousands: "Capital expenditures for property and equipment (160) (20)" |
| MEDICINOVA INC | net income | 2017-12-31 | -1,602 | -1,602,000 | [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459018001957/0001564590-18-001957-index.htm) |  | Its table of quarters, in thousands: "Net loss (3,017) (2,789) (3,755) (1,602)" |
| Zura Bio Ltd | investing cash flow | 2026-06-30, 2 quarters | -37 | -37,000 | [filing](https://www.sec.gov/Archives/edgar/data/1855644/000185564426000006/0001855644-26-000006-index.htm) |  | Its cash flow statement, in thousands: "Net cash used in investing activities (37) (64)" |
| LIBERATOR MEDICAL HOLDINGS, INC. | property plant equipment | 2013-12-31 | 944 | 944,000 | [filing](https://www.sec.gov/Archives/edgar/data/17485/000107878214000182/0001078782-14-000182-index.htm) |  | Its balance sheet, in thousands: "Property and equipment, net of accumulated depreciation", 944 |
| SMITH MIDLAND CORP | cost of revenue | 2025-06-30 | 18,400 | 18,400,000 | [filing](https://www.sec.gov/Archives/edgar/data/924719/000165495425009560/0001654954-25-009560-index.htm) |  | Its income statement, in thousands: "Cost of sales 18,400" |
