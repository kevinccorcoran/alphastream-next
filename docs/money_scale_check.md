# Check of the money figures put right by a thousand or a million

Which money figures does the scale check (`src/engine/scale.py`, #307) change, and what shows each one was off?

Built on 2026-12-29 from production's data of that morning, for 992 companies: every one with a figure two filings
give a thousand times apart, and others picked at random. Built once with main's code and once with this one.

| | Before | After |
|---|---|---|
| Versions with a money figure a step off another version's and the company's size | 1,329 at 282 companies | 462 at 184 |
| Of them, newest versions | 423 at 187 companies | 66 at 50 |

- 5,350 figures of 336 filings at 226 companies are put right.
- About half equal an earlier filing's figure for the same period. The rest stand in a filing with others off by the
  same step, or are off their own EPS times the share count.
- No quarter is lost or gained.

## Against the printed pages held

The warehouse holds the net income lines of some printed pages (`raw.sec_page_lines`). Five filings put right have one,
and they hold 29 of the net income figures. The numbers printed there are these figures' own, and four show the size too:

- BK Technologies, March 2024: filed 681, put right to 681,000. The page says "approximately $0.7 million".
- Plug Power, its quarters of 2011 and 2012: put right, they add up to 27.5 and 31.9 million. The page gives both.
- Inventergy, June 2014: filed 3,932,313,000, put right to 3,932,313. The page prints 3,932,313.
- The filing 0001144204-18-015310, its quarters of 2017: put right, they add up to the year's 19.6 million it prints.

The first version of the rule failed this check three times: it took true figures of 20,440, 1,237 and 305 dollars for
thousands, on a loose fit with EPS. The fit is now close and needs one sign, and all three stay as filed.

## Sample to check against the printed reports

Up to five companies for each kind and source, picked by a hash. **These reports were not opened.** #307 asks for that
before it goes live.

### A million times too big, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| China Advanced Construction Materials Group, Inc | depreciation amortization | 2017-09-30 | 300,000,000,000 | 300,000 | [filing](https://www.sec.gov/Archives/edgar/data/1392363/000121390018017573/0001213900-18-017573-index.htm) | 301,756, [filing](https://www.sec.gov/Archives/edgar/data/1392363/000106299317005010/0001062993-17-005010-index.htm) |
| Uni-Pixel | depreciation amortization | 2013-03-31 | 219,000,000,000 | 219,000 | [filing](https://www.sec.gov/Archives/edgar/data/1171012/000118518514001180/0001185185-14-001180-index.htm) | 218,871, [filing](https://www.sec.gov/Archives/edgar/data/1171012/000118518513000960/0001185185-13-000960-index.htm) |
| L & L ENERGY, INC. | depreciation amortization | 2010-04-30, 4 quarters | 1,398,727,000,000 | 1,398,727 | [filing](https://www.sec.gov/Archives/edgar/data/1137083/000113708312000042/0001137083-12-000042-index.htm) | 1,398,727, [filing](https://www.sec.gov/Archives/edgar/data/1137083/000116854210000036/0001168542-10-000036-index.htm) |
| Edesa Biotech, Inc. | depreciation amortization | 2020-06-30 | 1,992,000,000 | 1,992 | [filing](https://www.sec.gov/Archives/edgar/data/1540159/000165495421008915/0001654954-21-008915-index.htm) | 1,992, [filing](https://www.sec.gov/Archives/edgar/data/1540159/000165495420008905/0001654954-20-008905-index.htm) |
| SHARING ECONOMY INTERNATIONAL INC. | intangibles | 2019-12-31 | 1,108,407,000,000 | 1,108,407 | [filing](https://www.sec.gov/Archives/edgar/data/819926/000121390021021884/0001213900-21-021884-index.htm) | 1,108,407, [filing](https://www.sec.gov/Archives/edgar/data/819926/000121390020024480/0001213900-20-024480-index.htm) |

### A thousand times too big, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| Point.360 | operating cash flow | 2012-06-30, 4 quarters | 6,147,000,000 | 6,147,000 | [filing](https://www.sec.gov/Archives/edgar/data/1398797/000114420414055607/0001144204-14-055607-index.htm) | 6,147,000, [filing](https://www.sec.gov/Archives/edgar/data/1398797/000114420412050869/0001144204-12-050869-index.htm) |
| TYME TECHNOLOGIES, INC. | stock compensation | 2017-06-30 | 1,296,000,000 | 1,296,000 | [filing](https://www.sec.gov/Archives/edgar/data/1537917/000156459018018106/0001564590-18-018106-index.htm) | 1,297,000, [filing](https://www.sec.gov/Archives/edgar/data/1537917/000119312517254249/0001193125-17-254249-index.htm) |
| Mastech Digital, Inc. | stock compensation | 2020-09-30 | 462,000,000 | 462,000 | [filing](https://www.sec.gov/Archives/edgar/data/1437226/000119312521322279/0001193125-21-322279-index.htm) | 462,000, [filing](https://www.sec.gov/Archives/edgar/data/1437226/000119312520288470/0001193125-20-288470-index.htm) |
| INTERPARFUMS INC | cash | 2021-12-31 | 159,613,000,000 | 159,613,000 | [filing](https://www.sec.gov/Archives/edgar/data/822663/000175392624000405/0001753926-24-000405-index.htm) | 159,613,000, [filing](https://www.sec.gov/Archives/edgar/data/822663/000175392622000681/0001753926-22-000681-index.htm) |
| Oruka Therapeutics, Inc. | depreciation amortization | 2011-06-30, 2 quarters | 195,000,000 | 195,000 | [filing](https://www.sec.gov/Archives/edgar/data/907654/000119312512352660/0001193125-12-352660-index.htm) | 195,000, [filing](https://www.sec.gov/Archives/edgar/data/907654/000119312511223373/0001193125-11-223373-index.htm) |

### A thousand times too big, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| ATLANTIC POWER CORP | net income | 2010-12-31 | 1,304,000,000 | 1,304,000 | [filing](https://www.sec.gov/Archives/edgar/data/1419242/000104746912001873/0001047469-12-001873-index.htm) |  |
| Inventergy Global, Inc. | current liabilities | 2013-12-31 | 3,709,499,000 | 3,709,499 | [filing](https://www.sec.gov/Archives/edgar/data/1084752/000114420414050321/0001144204-14-050321-index.htm) |  |
| CIVITAS RESOURCES, INC. | net income | 2012-12-31 | 13,049,434,000 | 13,049,434 | [filing](https://www.sec.gov/Archives/edgar/data/1509589/000104746913002777/0001047469-13-002777-index.htm) |  |
| CHEMBIO DIAGNOSTICS, INC. | property plant equipment | 2011-06-30 | 778,123,000 | 778,123 | [filing](https://www.sec.gov/Archives/edgar/data/1092662/000109266211000044/0001092662-11-000044-index.htm) |  |
| Circle Entertainment, Inc. | retained earnings | 2014-06-30 | -114,886,398,000 | -114,886,398 | [filing](https://www.sec.gov/Archives/edgar/data/1410402/000135448814003934/0001354488-14-003934-index.htm) |  |

### A million times too small, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| Allergan Finance LLC | current debt | 2012-12-31 | 176 | 176,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/884629/000119312513419835/0001193125-13-419835-index.htm) | 176,200,000, [filing](https://www.sec.gov/Archives/edgar/data/884629/000119312513082059/0001193125-13-082059-index.htm) |
| SharpSpring, Inc. | depreciation amortization | 2019-06-30 | 0 | 150,000 | [filing](https://www.sec.gov/Archives/edgar/data/1506439/000165495420009187/0001654954-20-009187-index.htm) | 149,015, [filing](https://www.sec.gov/Archives/edgar/data/1506439/000165495419009412/0001654954-19-009412-index.htm) |
| SPRINT LLC | net income | 2018-06-30 | 176 | 176,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/101830/000010183019000073/0000101830-19-000073-index.htm) | 176,000,000, [filing](https://www.sec.gov/Archives/edgar/data/101830/000010183018000037/0000101830-18-000037-index.htm) |
| QUANTUM FUEL SYSTEMS TECHNOLOGIES WORLDWIDE, INC. | cash | 2014-03-14 | 2 | 1,500,000 | [filing](https://www.sec.gov/Archives/edgar/data/1166380/000116638015000026/0001166380-15-000026-index.htm) | 1,500,000, [filing](https://www.sec.gov/Archives/edgar/data/1166380/000116638014000081/0001166380-14-000081-index.htm) |
| Hill-Rom Holdings, Inc. | net income | 2017-12-31 | 88 | 88,300,000 | [filing](https://www.sec.gov/Archives/edgar/data/47518/000004751819000097/0000047518-19-000097-index.htm) | 88,300,000, [filing](https://www.sec.gov/Archives/edgar/data/47518/000004751818000005/0000047518-18-000005-index.htm) |

### A million times too small, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| KLX Inc. | revenue | 2016-01-31 | 358 | 358,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/1617898/000155837016004366/0001558370-16-004366-index.htm) |  |
| KIMBERLY CLARK CORP | current liabilities | 2010-03-31 | 5,256 | 5,256,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/55785/000005578510000019/0000055785-10-000019-index.htm) |  |
| SOUTHWEST AIRLINES CO | property plant equipment | 2011-06-30 | 11,721 | 11,721,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/92380/000009238011000070/0000092380-11-000070-index.htm) |  |
| Spirit AeroSystems Holdings, Inc. | intangibles | 2012-03-29 | 13 | 13,200,000 | [filing](https://www.sec.gov/Archives/edgar/data/1364885/000110465912033123/0001104659-12-033123-index.htm) |  |
| MEDTRONIC INC | revenue | 2010-10-29, 2 quarters | 7,677 | 7,677,000,000 | [filing](https://www.sec.gov/Archives/edgar/data/64670/000089710110002408/0000897101-10-002408-index.htm) |  |

### A thousand times too small, an earlier filing gives it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| Kymera Therapeutics, Inc. | depreciation amortization | 2021-09-30 | 700 | 700,000 | [filing](https://www.sec.gov/Archives/edgar/data/1815442/000095017022021543/0000950170-22-021543-index.htm) | 700,000, [filing](https://www.sec.gov/Archives/edgar/data/1815442/000095017021003911/0000950170-21-003911-index.htm) |
| MEDICINOVA INC | net income | 2016-09-30 | -2,836 | -2,836,000 | [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459018001957/0001564590-18-001957-index.htm) | -2,835,812, [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459016026103/0001564590-16-026103-index.htm) |
| SMTC CORP | stock compensation | 2012-12-30, 4 quarters | 379 | 379,000 | [filing](https://www.sec.gov/Archives/edgar/data/1108320/000143774915006330/0001437749-15-006330-index.htm) | 379,000, [filing](https://www.sec.gov/Archives/edgar/data/1108320/000143774913003552/0001437749-13-003552-index.htm) |
| Zura Bio Ltd | investing cash flow | 2025-06-30, 2 quarters | -64 | -64,000 | [filing](https://www.sec.gov/Archives/edgar/data/1855644/000185564426000006/0001855644-26-000006-index.htm) | -64,000, [filing](https://www.sec.gov/Archives/edgar/data/1855644/000141057825001783/0001410578-25-001783-index.htm) |
| BioCardia, Inc. | equity | 2022-06-30 | 6,734 | 6,734,000 | [filing](https://www.sec.gov/Archives/edgar/data/925741/000143774923022780/0001437749-23-022780-index.htm) | 6,734,000, [filing](https://www.sec.gov/Archives/edgar/data/925741/000143774922019788/0001437749-22-019788-index.htm) |

### A thousand times too small, the filing's other figures or its EPS show it

| Company | Figure | Period to | As filed | Put right | The filing | An earlier filing gave |
|---|---|---|---|---|---|---|
| WRAP TECHNOLOGIES, INC. | capex | 2020-03-31 | 20 | 20,000 | [filing](https://www.sec.gov/Archives/edgar/data/1702924/000165495421004801/0001654954-21-004801-index.htm) |  |
| MEDICINOVA INC | net income | 2017-12-31 | -1,602 | -1,602,000 | [filing](https://www.sec.gov/Archives/edgar/data/1226616/000156459018001957/0001564590-18-001957-index.htm) |  |
| Zura Bio Ltd | investing cash flow | 2026-06-30, 2 quarters | -37 | -37,000 | [filing](https://www.sec.gov/Archives/edgar/data/1855644/000185564426000006/0001855644-26-000006-index.htm) |  |
| LIBERATOR MEDICAL HOLDINGS, INC. | property plant equipment | 2013-12-31 | 944 | 944,000 | [filing](https://www.sec.gov/Archives/edgar/data/17485/000107878214000182/0001078782-14-000182-index.htm) |  |
| SMITH MIDLAND CORP | cost of revenue | 2025-06-30 | 18,400 | 18,400,000 | [filing](https://www.sec.gov/Archives/edgar/data/924719/000165495425009560/0001654954-25-009560-index.htm) |  |
