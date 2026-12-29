# Intangibles as both lines together: 30 changed quarters (#294)

A report can give its intangible assets on two lines and no total: the definite-lived ones, which are written off over
time, and the indefinite-lived ones, such as licenses and trade names. The clean layer read only the first. It now adds
the two, ahead of the definite-lived line alone.

This holds 30 of the 3,789 newest quarters, at 268 companies, that change in a build of every company giving both
lines, from production's copy of 2026-12-28. They were drawn by a hash of the company and quarter, not picked.

- **No printed page was opened.** Each figure is the sum of the report's own tagged lines. The ticket asks for each of
  the 30 to equal the intangible lines of the printed balance sheet together before the fix goes live. That check is
  still to do. The last column links each report.
- The build is graded on the filings instead. Where a filing gives its own total beside both lines, the two together
  come within 1% of it on 92% of 17,105 dates with the name for all indefinite-lived assets, and on 83% of 4,386 with
  the names for each kind. The definite-lived line alone does on 8% and 11%.
- Where a filing with no such total gives its intangibles with goodwill, goodwill and both lines come within 1% of it
  on 543 of 833 dates, and goodwill and the definite-lived line alone on 28.

| Company | Quarter | Before | Indefinite-lived lines in the report | After | Report |
|---|---|---|---|---|---|
| Apyx Medical Corp (719135) | 2011-12-31 | 752,000 | IndefiniteLivedTrademarks 1,510,000 | 2,262,000 | [0001140361-12-017979](https://www.sec.gov/Archives/edgar/data/719135/000114036112017979/0001140361-12-017979-index.htm) |
| CHARTER COMMUNICATIONS, INC. /MO/ (1091667) | 2012-09-30 | 1,563,000,000 | IndefiniteLivedFranchiseRights 5,287,000,000 | 6,850,000,000 | [0001091667-12-000151](https://www.sec.gov/Archives/edgar/data/1091667/000109166712000151/0001091667-12-000151-index.htm) |
| Burlington Stores, Inc. (1579298) | 2015-01-31 | 266,397,000 | IndefiniteLivedTradeNames 238,000,000 | 504,397,000 | [0001564590-16-014854](https://www.sec.gov/Archives/edgar/data/1579298/000156459016014854/0001564590-16-014854-index.htm) |
| R F INDUSTRIES LTD (740664) | 2022-01-31 | 2,644,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 1,174,000 | 3,818,000 | [0001437749-22-006504](https://www.sec.gov/Archives/edgar/data/740664/000143774922006504/0001437749-22-006504-index.htm) |
| NTELOS HOLDINGS CORP. (1328571) | 2013-03-31 | 9,243,000 | IndefiniteLivedLicenseAgreements 132,033,000 | 141,276,000 | [0001193125-13-205255](https://www.sec.gov/Archives/edgar/data/1328571/000119312513205255/0001193125-13-205255-index.htm) |
| Intrepid Potash, Inc. (1421461) | 2024-09-30 | 4,900,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 19,184,000 | 24,084,000 | [0001421461-24-000032](https://www.sec.gov/Archives/edgar/data/1421461/000142146124000032/0001421461-24-000032-index.htm) |
| MILLERKNOLL, INC. (66382) | 2026-08-29 | 205,200,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 434,600,000 | 639,800,000 | [0000066382-26-000156](https://www.sec.gov/Archives/edgar/data/66382/000006638226000156/0000066382-26-000156-index.htm) |
| EBIX INC (814549) | 2012-03-31 | 37,763,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 30,990,000 | 68,753,000 | [0000814549-12-000014](https://www.sec.gov/Archives/edgar/data/814549/000081454912000014/0000814549-12-000014-index.htm) |
| EBIX INC (814549) | 2016-06-30 | 40,009,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 30,887,000 | 70,896,000 | [0000814549-16-000061](https://www.sec.gov/Archives/edgar/data/814549/000081454916000061/0000814549-16-000061-index.htm) |
| COFFEE HOLDING CO INC (1007019) | 2017-10-31 | 367,750 | IndefiniteLivedTrademarks 820,000 | 1,187,750 | [0001493152-18-013262](https://www.sec.gov/Archives/edgar/data/1007019/000149315218013262/0001493152-18-013262-index.htm) |
| ENTRAVISION COMMUNICATIONS CORP (1109116) | 2023-09-30 | 55,706,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 207,453,000 | 263,159,000 | [0000950170-23-058238](https://www.sec.gov/Archives/edgar/data/1109116/000095017023058238/0000950170-23-058238-index.htm) |
| WideOpenWest, Inc. (1701051) | 2018-06-30 | 4,300,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 809,200,000; IndefiniteLivedFranchiseRights 809,200,000 | 813,500,000 | [0001558370-18-006898](https://www.sec.gov/Archives/edgar/data/1701051/000155837018006898/0001558370-18-006898-index.htm) |
| WARNER MEDIA, LLC (1105705) | 2017-03-31 | 738,000,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 7,005,000,000 | 7,743,000,000 | [0001193125-17-155599](https://www.sec.gov/Archives/edgar/data/1105705/000119312517155599/0001193125-17-155599-index.htm) |
| CHARTER COMMUNICATIONS, INC. /MO/ (1091667) | 2013-06-30 | 1,379,000,000 | IndefiniteLivedFranchiseRights 5,287,000,000 | 6,666,000,000 | [0001091667-13-000140](https://www.sec.gov/Archives/edgar/data/1091667/000109166713000140/0001091667-13-000140-index.htm) |
| CHIQUITA BRANDS INTERNATIONAL INC (101063) | 2010-12-31 | 114,983,000 | IndefiniteLivedTrademarks 449,085,000 | 564,068,000 | [0001193125-11-212217](https://www.sec.gov/Archives/edgar/data/101063/000119312511212217/0001193125-11-212217-index.htm) |
| TELEPHONE & DATA SYSTEMS INC /DE/ (1051512) | 2017-06-30 | 28,000,000 | IndefiniteLivedLicenseAgreements 2,235,000,000; IndefiniteLivedFranchiseRights 244,000,000 | 2,507,000,000 | [0001051512-17-000057](https://www.sec.gov/Archives/edgar/data/1051512/000105151217000057/0001051512-17-000057-index.htm) |
| Apyx Medical Corp (719135) | 2013-12-31 | 575,000 | IndefiniteLivedTrademarks 1,510,000 | 2,085,000 | [0001477932-14-001436](https://www.sec.gov/Archives/edgar/data/719135/000147793214001436/0001477932-14-001436-index.htm) |
| COMMUNITY HEALTH SYSTEMS INC (1108109) | 2012-06-30 | 29,600,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 47,300,000 | 76,900,000 | [0001193125-12-319624](https://www.sec.gov/Archives/edgar/data/1108109/000119312512319624/0001193125-12-319624-index.htm) |
| ENNIS, INC. (33002) | 2012-11-30 | 21,568,000 | IndefiniteLivedTrademarks 63,378,000 | 84,946,000 | [0001193125-13-003346](https://www.sec.gov/Archives/edgar/data/33002/000119312513003346/0001193125-13-003346-index.htm) |
| COCA COLA CO (21344) | 2010-12-31 | 1,264,000,000 | IndefiniteLivedFranchiseRights 7,511,000,000; IndefiniteLivedTrademarks 6,356,000,000 | 15,131,000,000 | [0001047469-11-001506](https://www.sec.gov/Archives/edgar/data/21344/000104746911001506/0001047469-11-001506-index.htm) |
| SAGA COMMUNICATIONS INC (886136) | 2014-12-31 | 406,000 | IndefiniteLivedLicenseAgreements 86,762,000 | 87,168,000 | [0001144204-15-015932](https://www.sec.gov/Archives/edgar/data/886136/000114420415015932/0001144204-15-015932-index.htm) |
| ZIFF DAVIS, INC. (1084048) | 2013-06-30 | 165,855,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 32,811,000 | 198,666,000 | [0001084048-13-000010](https://www.sec.gov/Archives/edgar/data/1084048/000108404813000010/0001084048-13-000010-index.htm) |
| TUPPERWARE BRANDS CORP (1008654) | 2011-07-02 | 9,200,000 | IndefiniteLivedTradeNames 177,000,000 | 186,200,000 | [0001008654-11-000015](https://www.sec.gov/Archives/edgar/data/1008654/000100865411000015/0001008654-11-000015-index.htm) |
| HNI CORP (48287) | 2021-04-03 | 135,237,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 26,565,000 | 161,802,000 | [0000048287-21-000074](https://www.sec.gov/Archives/edgar/data/48287/000004828721000074/0000048287-21-000074-index.htm) |
| Repay Holdings Corp (1720592) | 2019-09-30 | 302,844,248 | IndefiniteLivedTradeNames 20,800,000 | 323,644,248 | [0001564590-19-043526](https://www.sec.gov/Archives/edgar/data/1720592/000156459019043526/0001564590-19-043526-index.htm) |
| COMMUNITY HEALTH SYSTEMS INC (1108109) | 2011-06-30 | 34,100,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 44,100,000 | 78,200,000 | [0000950123-11-071737](https://www.sec.gov/Archives/edgar/data/1108109/000095012311071737/0000950123-11-071737-index.htm) |
| DARDEN RESTAURANTS INC (940944) | 2020-05-31 | 17,400,000 | IndefiniteLivedTrademarks 805,900,000 | 823,300,000 | [0000940944-20-000046](https://www.sec.gov/Archives/edgar/data/940944/000094094420000046/0000940944-20-000046-index.htm) |
| ZYNGA INC (1439404) | 2017-06-30 | 43,896,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 6,100,000 | 49,996,000 | [0001564590-17-015658](https://www.sec.gov/Archives/edgar/data/1439404/000156459017015658/0001564590-17-015658-index.htm) |
| R F INDUSTRIES LTD (740664) | 2012-01-31 | 1,627,213 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 410,000 | 2,037,213 | [0001144204-13-014330](https://www.sec.gov/Archives/edgar/data/740664/000114420413014330/0001144204-13-014330-index.htm) |
| Optimum Communications, Inc. (1702780) | 2021-06-30 | 2,516,702,000 | IndefiniteLivedIntangibleAssetsExcludingGoodwill 13,216,355,000 | 15,733,057,000 | [0001628280-21-014758](https://www.sec.gov/Archives/edgar/data/1702780/000162828021014758/0001628280-21-014758-index.htm) |
