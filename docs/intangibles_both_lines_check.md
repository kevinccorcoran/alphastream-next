# Intangibles as both lines together: 30 changed quarters against their printed balance sheets (#294)

A report can give its intangible assets on two lines and no total: the definite-lived ones, which are written off over
time, and the indefinite-lived ones, such as licenses and trade names. The clean layer read only the first. The fix
adds the two, ahead of the definite-lived line alone.

The ticket's bar: go live only if 30 changed figures, drawn at random, each equal the intangible lines of the printed
balance sheet together.

## Result

Read out on 31 December 2026 at 05:00 CET. **Fail: the fix is not ready to go live.**

| Reading | Figures of 30 |
|---|---|
| Equal: the figure is the balance sheet's intangible lines together | 16 |
| Note: the balance sheet prints fewer lines, or none, and the figure is the lines the report's note prints | 9 |
| Wrong: the figure is neither | 5 |

The five wrong figures:
- **One the fix made wrong.** Zynga's June 2017 balance sheet prints one line, 43,896 thousand, and its note says that
  line includes 6.1 million of indefinite-lived assets. The fix adds them again. The figure before was right.
- **Three still short.** A third line is left out: Coffee Holding's other intangible assets (331,124 of 1,518,874),
  Coca-Cola's other intangible assets not written off (113 million of 15,244 million) and Apyx Medical's license
  rights (26 thousand of 2,288 thousand). Each is nearer its page than before, and none equals it.
- **One from another date.** R F Industries' January 2012 reads the lines of October 2012, which a later report's data
  dates January 2012. Its own report prints 2,202,369. That data problem was there before the fix.

The nine read from a note are each the report's own lines, as its note prints them. Its balance sheet prints fewer
intangible lines, or none: it carries the rest inside other assets, in a mixed line, or in one line with goodwill.
The ticket's bar names the balance sheet's lines, so by its words these nine do not pass either. Whether a figure
equal to the note's lines should pass is Kevin's call.

## The sample

30 of the 3,789 newest quarters, at 268 companies, that change in a build of every company giving both lines, from
production's copy of 2026-12-28. They were drawn by a hash of the company and quarter, not picked, before any page was
opened. The build was not run again after main was merged in on 2026-12-31. What main changed in the clean layer since
is the old printed pages from before a new name, the prices and the twelve month table, not these lines.

## How each page was read

- Each report's main document was fetched from the SEC's archive on 31 December 2026, one at a time, with the
  engine's own request (`sec.download`). Its arrival time and checksum are in
  `intangibles_both_lines_check/printed.tsv`.
- Read by hand on each: the balance sheet's column for the quarter, every line that is an intangible asset other
  than goodwill, in the unit the page prints. Where the figure is not those lines together, the report's note on
  intangible assets was read too.
- Two reports listed print no balance sheet for the quarter: Community Health Systems' amendment of August 2011 holds
  only data files, and R F Industries' report for January 2013 has no column for January 2012. For each, the report
  for the date was fetched and read as well (rows 26b and 29b of the tsv).
- Equal means the figure is the balance sheet's lines together, to the printed unit. No figure was mended by hand.

## Each figure

Before and After are in dollars. What the page prints is in the page's unit.

| n | Company | Quarter | Before | After | The page prints | Reading | Report |
|---|---|---|---|---|---|---|---|
| 1 | Apyx Medical Corp (719135) | 2011-12-31 | 752,000 | 2,262,000 | Brand name and trademark 1,510; Purchased technology, net 752; License rights, net 26: 2,288 (thousands) | **Wrong**: 26 short: License rights, net, a third line the SEC's tables hold under no standard name | [0001140361-12-017979](https://www.sec.gov/Archives/edgar/data/719135/000114036112017979/0001140361-12-017979-index.htm) |
| 2 | CHARTER COMMUNICATIONS, INC. /MO/ (1091667) | 2012-09-30 | 1,563,000,000 | 6,850,000,000 | Franchises 5,287; Customer relationships, net 1,492: 6,779 (millions). Note: Finite-lived intangible assets 1,563: customer relationships 1,492 and other intangible assets 71 | Note: 71 more than the balance sheet's lines: the note's other intangible assets | [0001091667-12-000151](https://www.sec.gov/Archives/edgar/data/1091667/000109166712000151/0001091667-12-000151-index.htm) |
| 3 | Burlington Stores, Inc. (1579298) | 2015-01-31 | 266,397,000 | 504,397,000 | Tradenames 238,000; Favorable leases, net 266,397: 504,397 (thousands) | Equal | [0001564590-16-014854](https://www.sec.gov/Archives/edgar/data/1579298/000156459016014854/0001564590-16-014854-index.htm) |
| 4 | R F INDUSTRIES LTD (740664) | 2022-01-31 | 2,644,000 | 3,818,000 | Amortizable intangible assets, net 2,644; Non-amortizable intangible assets 1,174: 3,818 (thousands) | Equal | [0001437749-22-006504](https://www.sec.gov/Archives/edgar/data/740664/000143774922006504/0001437749-22-006504-index.htm) |
| 5 | NTELOS HOLDINGS CORP. (1328571) | 2013-03-31 | 9,243,000 | 141,276,000 | Radio spectrum licenses 132,033; Customer relationships and trademarks, net 9,243: 141,276 (thousands) | Equal | [0001193125-13-205255](https://www.sec.gov/Archives/edgar/data/1328571/000119312513205255/0001193125-13-205255-index.htm) |
| 6 | Intrepid Potash, Inc. (1421461) | 2024-09-30 | 4,900,000 | 24,084,000 | Water rights 19,184 (thousands). Note: Other intangible assets of $4.9 million, "included in Other assets, net" | Note: 4,900 more than the balance sheet's line: the note's other intangible assets | [0001421461-24-000032](https://www.sec.gov/Archives/edgar/data/1421461/000142146124000032/0001421461-24-000032-index.htm) |
| 7 | MILLERKNOLL, INC. (66382) | 2026-08-29 | 205,200,000 | 639,800,000 | Indefinite-lived intangibles 434.6; Other amortizable intangibles, net 205.2: 639.8 (millions) | Equal | [0000066382-26-000156](https://www.sec.gov/Archives/edgar/data/66382/000006638226000156/0000066382-26-000156-index.htm) |
| 8 | EBIX INC (814549) | 2012-03-31 | 37,763,000 | 68,753,000 | Intangibles, net 37,763; Indefinite-lived intangibles 30,990: 68,753 (thousands) | Equal | [0000814549-12-000014](https://www.sec.gov/Archives/edgar/data/814549/000081454912000014/0000814549-12-000014-index.htm) |
| 9 | EBIX INC (814549) | 2016-06-30 | 40,009,000 | 70,896,000 | Intangibles, net 40,009; Indefinite-lived intangibles 30,887: 70,896 (thousands) | Equal | [0000814549-16-000061](https://www.sec.gov/Archives/edgar/data/814549/000081454916000061/0000814549-16-000061-index.htm) |
| 10 | COFFEE HOLDING CO INC (1007019) | 2017-10-31 | 367,750 | 1,187,750 | Customer list and relationships, net 367,750; Trademarks 820,000; Other intangible assets 331,124: 1,518,874 (dollars) | **Wrong**: 331,124 short: Other intangible assets, a third line, which the SEC's tables hold as OtherIntangibleAssetsNet | [0001493152-18-013262](https://www.sec.gov/Archives/edgar/data/1007019/000149315218013262/0001493152-18-013262-index.htm) |
| 11 | ENTRAVISION COMMUNICATIONS CORP (1109116) | 2023-09-30 | 55,706,000 | 263,159,000 | Intangible assets subject to amortization, net 55,706; Intangible assets not subject to amortization 207,453: 263,159 (thousands) | Equal | [0000950170-23-058238](https://www.sec.gov/Archives/edgar/data/1109116/000095017023058238/0000950170-23-058238-index.htm) |
| 12 | WideOpenWest, Inc. (1701051) | 2018-06-30 | 4,300,000 | 813,500,000 | Franchise operating rights 809.2; Intangible assets subject to amortization, net 4.3: 813.5 (millions) | Equal | [0001558370-18-006898](https://www.sec.gov/Archives/edgar/data/1701051/000155837018006898/0001558370-18-006898-index.htm) |
| 13 | WARNER MEDIA, LLC (1105705) | 2017-03-31 | 738,000,000 | 7,743,000,000 | Intangible assets subject to amortization, net 738; Intangible assets not subject to amortization 7,005: 7,743 (millions) | Equal | [0001193125-17-155599](https://www.sec.gov/Archives/edgar/data/1105705/000119312517155599/0001193125-17-155599-index.htm) |
| 14 | CHARTER COMMUNICATIONS, INC. /MO/ (1091667) | 2013-06-30 | 1,379,000,000 | 6,666,000,000 | Franchises 5,287; Customer relationships, net 1,294: 6,581 (millions). Note: Finite-lived intangible assets 1,379: customer relationships 1,294 and other intangible assets 85 | Note: 85 more than the balance sheet's lines: the note's other intangible assets | [0001091667-13-000140](https://www.sec.gov/Archives/edgar/data/1091667/000109166713000140/0001091667-13-000140-index.htm) |
| 15 | CHIQUITA BRANDS INTERNATIONAL INC (101063) | 2010-12-31 | 114,983,000 | 564,068,000 | Trademarks 449,085; Other intangible assets, net 114,983: 564,068 (thousands) | Equal | [0001193125-11-212217](https://www.sec.gov/Archives/edgar/data/101063/000119312511212217/0001193125-11-212217-index.htm) |
| 16 | TELEPHONE & DATA SYSTEMS INC /DE/ (1051512) | 2017-06-30 | 28,000,000 | 2,507,000,000 | Licenses 2,235; Franchise rights 244; Other intangible assets, net 28: 2,507 (millions) | Equal | [0001051512-17-000057](https://www.sec.gov/Archives/edgar/data/1051512/000105151217000057/0001051512-17-000057-index.htm) |
| 17 | Apyx Medical Corp (719135) | 2013-12-31 | 575,000 | 2,085,000 | Brand name and trademark 1,510; Purchased technology, net 575: 2,085 (thousands) | Equal | [0001477932-14-001436](https://www.sec.gov/Archives/edgar/data/719135/000147793214001436/0001477932-14-001436-index.htm) |
| 18 | COMMUNITY HEALTH SYSTEMS INC (1108109) | 2012-06-30 | 29,600,000 | 76,900,000 | No intangible line: Other assets, net 1,454,625 holds them (thousands). Note: Other intangible assets subject to amortization, net $29.6 million; not subject to amortization $47.3 million; "included in other assets, net" | Note: the balance sheet prints no intangible line: the figure is the note's two | [0001193125-12-319624](https://www.sec.gov/Archives/edgar/data/1108109/000119312512319624/0001193125-12-319624-index.htm) |
| 19 | ENNIS, INC. (33002) | 2012-11-30 | 21,568,000 | 84,946,000 | Trademarks and trade names, net 63,378; Customer lists, net 20,897: 84,275 (thousands). Note: Amortized intangible assets 21,568: customer lists 20,897 and a patent 671. Trademarks 63,378 | Note: 671 more than the balance sheet's lines: the note's patent | [0001193125-13-003346](https://www.sec.gov/Archives/edgar/data/33002/000119312513003346/0001193125-13-003346-index.htm) |
| 20 | COCA COLA CO (21344) | 2010-12-31 | 1,264,000,000 | 15,131,000,000 | Trademarks with indefinite lives 6,356; Bottlers' franchise rights with indefinite lives 7,511; Other intangible assets 1,377: 15,244 (millions). Note: Definite-lived intangible assets, net 1,264; other intangible assets not subject to amortization 113 | **Wrong**: 113 short: the other intangible assets not written off, inside the third line, which the SEC's tables hold under no standard name | [0001047469-11-001506](https://www.sec.gov/Archives/edgar/data/21344/000104746911001506/0001047469-11-001506-index.htm) |
| 21 | SAGA COMMUNICATIONS INC (886136) | 2014-12-31 | 406,000 | 87,168,000 | Broadcast licenses, net 86,762; then a mixed line, Other intangibles, deferred costs and investments, net 6,182 (thousands). Note: Total amortizable intangible assets 406 | Note: the balance sheet prints the definite-lived ones inside a mixed line: the figure is the licenses and the note's 406 | [0001144204-15-015932](https://www.sec.gov/Archives/edgar/data/886136/000114420415015932/0001144204-15-015932-index.htm) |
| 22 | ZIFF DAVIS, INC. (1084048) | 2013-06-30 | 165,855,000 | 198,666,000 | Trade names, net 85,606; Patent and patent licenses, net 18,056; Customer relationships, net 84,490; Other purchased intangibles, net 10,514: 198,666 (thousands) | Equal | [0001084048-13-000010](https://www.sec.gov/Archives/edgar/data/1084048/000108404813000010/0001084048-13-000010-index.htm) |
| 23 | TUPPERWARE BRANDS CORP (1008654) | 2011-07-02 | 9,200,000 | 186,200,000 | Trademarks and tradenames 177.0; Other intangible assets, net 9.2: 186.2 (millions) | Equal | [0001008654-11-000015](https://www.sec.gov/Archives/edgar/data/1008654/000100865411000015/0001008654-11-000015-index.htm) |
| 24 | HNI CORP (48287) | 2021-04-03 | 135,237,000 | 161,802,000 | One line with goodwill: Goodwill and Other Intangible Assets 455,486 (thousands). Note: Goodwill 293,684; definite-lived intangible assets 135,237; indefinite-lived intangible assets 26,565 | Note: the balance sheet prints one line with goodwill: the figure is the note's two | [0000048287-21-000074](https://www.sec.gov/Archives/edgar/data/48287/000004828721000074/0000048287-21-000074-index.htm) |
| 25 | Repay Holdings Corp (1720592) | 2019-09-30 | 302,844,248 | 323,644,248 | Customer relationships, net 231,461,182; Software, net 65,523,119; Other intangible assets, net 26,659,947: 323,644,248 (dollars) | Equal | [0001564590-19-043526](https://www.sec.gov/Archives/edgar/data/1720592/000156459019043526/0001564590-19-043526-index.htm) |
| 26 | COMMUNITY HEALTH SYSTEMS INC (1108109) | 2011-06-30 | 34,100,000 | 78,200,000 | The report listed is an amendment that holds only data files. The report it amends, 0000950123-11-070493, prints no intangible line: Other assets, net 1,356,531 holds them (thousands). Note: Other intangible assets subject to amortization, net $34.1 million; not subject to amortization $44.1 million; "included in other assets, net" | Note: the balance sheet prints no intangible line: the figure is the note's two | [0000950123-11-071737](https://www.sec.gov/Archives/edgar/data/1108109/000095012311071737/0000950123-11-071737-index.htm) |
| 27 | DARDEN RESTAURANTS INC (940944) | 2020-05-31 | 17,400,000 | 823,300,000 | Trademarks 805.9 (millions). Note: Definite-lived intangible assets, net of accumulated amortization 17.4 | Note: 17.4 more than the balance sheet's line: the note's definite-lived ones | [0000940944-20-000046](https://www.sec.gov/Archives/edgar/data/940944/000094094420000046/0000940944-20-000046-index.htm) |
| 28 | ZYNGA INC (1439404) | 2017-06-30 | 43,896,000 | 49,996,000 | One line: Other intangible assets, net 43,896 (thousands). Note: Total 43,896. "These assets include $6.1 million of indefinite-lived intangible assets." | **Wrong**: 6,100 too many: the one line already holds the indefinite-lived ones, and the fix adds them again. The figure before was right | [0001564590-17-015658](https://www.sec.gov/Archives/edgar/data/1439404/000156459017015658/0001564590-17-015658-index.htm) |
| 29 | R F INDUSTRIES LTD (740664) | 2012-01-31 | 1,627,213 | 2,037,213 | The report listed, for January 2013, prints 2013-01-31 and 2012-10-31 and no 2012-01-31: 1,627,213 and 410,000 are its 2012-10-31 lines. The report for the date, 0001144204-12-015130, prints Amortizable intangible assets, net 1,792,369; Non-amortizable intangible assets 410,000: 2,202,369 (dollars) | **Wrong**: 165,156 short: another date's lines, which the later report's data dates 2012-01-31 | [0001144204-13-014330](https://www.sec.gov/Archives/edgar/data/740664/000114420413014330/0001144204-13-014330-index.htm) |
| 30 | Optimum Communications, Inc. (1702780) | 2021-06-30 | 2,516,702,000 | 15,733,057,000 | Amortizable intangibles, net 2,516,702; Indefinite-lived cable television franchises 13,216,355: 15,733,057 (thousands) | Equal | [0001628280-21-014758](https://www.sec.gov/Archives/edgar/data/1702780/000162828021014758/0001628280-21-014758-index.htm) |

## How often each cause may come up

Counted on production's copy of 2026-12-30, over every date a 10-K or 10-Q gives the definite-lived line beside an
indefinite-lived one above zero and no total: 8,603 dates at 317 companies. These are the reports' tagged lines, not
the changed quarters, so they size each cause and do not count its wrong figures.

- **A third line, as at Coffee Holding.** `OtherIntangibleAssetsNet` is given beside both lines on 732 dates at 60
  companies. It is the two lines together, within 1%, on 187, and the definite-lived line again on 119. On 426 dates
  at 34 companies it is another figure, which may be a third line.
- **Another indefinite-lived line.** `OtherIndefiniteLivedIntangibleAssets` is given beside the names for each kind on
  304 dates at 15 companies. The sum does not hold it.
- **One line that holds both, as at Zynga.** One sign of it is in the tables: the amortization a report gives for the
  coming years adds up to the definite-lived line less the indefinite-lived one, and not to the definite-lived line.
  Of 1,945 dates that give four or more of those years, they add up, within 1%, to the definite-lived line on 812 and
  to that line less the indefinite-lived one on 15, at 5 companies: Zynga on 6 dates from June 2016 to September 2017,
  HNI on 4, Lumos Networks on 3, Adobe and American States Water on 1 each. At HNI it is chance: its April 2021 figure
  in the sample is the note's lines. A report that gives no such years shows nothing either way.
- **A line the tables hold under no standard name**, as at Apyx Medical and Coca-Cola, cannot be counted from the
  tables.

## What the filings say, as graded before

- Where a filing gives its own total beside both lines, the two together come within 1% of it on 92% of 17,105 dates
  with the name for all indefinite-lived assets, and on 83% of 4,386 with the names for each kind. The definite-lived
  line alone does on 8% and 11%.
- Where a filing with no such total gives its intangibles with goodwill, goodwill and both lines come within 1% of it
  on 543 of 833 dates, and goodwill and the definite-lived line alone on 28.
