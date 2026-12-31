# Later figures left out as another period's, against the printed reports

#299 lets its fix go live only if, in 40 figures left out drawn at random, each is shown wrong by its printed report,
and no figure that agrees with the reports of its time changes. This is that check, done on 2026-12-31.

**The printed reports: 66 of 66 flows left out are shown wrong. 2 of 14 balances were not, so the fix no longer
judges balances.**
**The figures of the time: 5 of the 2,066 changes do not pass, at 3 companies. They are listed below, for Kevin.**

## How the pages were read

For each figure, the page of the later report, which gave the figure left out, and the page of the first report that
gave the period a figure were fetched from the SEC's archive, one at a time, with the engine's own code
(`sec.download`, which carries `SEC_USER_AGENT`): 215 pages, all received. Each was read for the table row that prints
the figure and the period its column is headed with. A figure is shown wrong when the later page prints it under
another period than the one its data file dates it to, and the first report prints the first figure for that period.

`figures_dated_wrong_check/printed.tsv` holds one row per figure: both reports, the row each page prints with its
table's dated headings, and a note. A row is empty there where the page gives the figure in a sentence or a note and
not in a table, and the note then says what was read. A link below opens the page that was read.

## The rule changed twice, on what the pages showed

1. The first 40 were drawn with `random.Random(299).sample` when the fix was first written, from the 2,013 figures it
   then left out on production's copy of 28 December. 39 are shown wrong. Number 34 is not: Global Power's 10-K for 2015
   restated its goodwill to 87,913 thousand at the start of 2014 and at its end, and both are right.
   So goodwill and the other intangibles were no longer judged, and a balance only when a report before had given the
   other date that figure.
2. A second 40 were drawn with `random.Random(2992).sample` on the copy of 2026-12-31, from the 1,913 figures the
   narrowed rule left out that were not in the first 40, ordered by company, line, report and period. 39 are shown
   wrong. Number 40 is not: Aphoenity is dormant, its cash stays 12,055 from date to date, and the first figure filed
   for the date, 0, was the wrong one.
   Both misses are balances that do not move from one date to the next. There the same figure at two dates is no sign
   of a wrong date. So no balance is judged now: the rule leaves out flows only.

The flows the rule leaves out were the same at each step: 1,621 at 582 companies on the copy of 2026-12-31. Both
draws were random over every figure left out, so the 66 flows in them are a random draw of those flows. No third draw
was made.

| Read | Shown wrong | Not wrong | Left out by the rule as it stands |
|---|---|---|---|
| 66 flows | 66 | 0 | all 66 |
| 14 balances | 12 | 2 | none |

## The first 40

| # | Company | Line | Period | Left out | Whose figure it is | First figure | Shown wrong | Still left out | Note |
|---|---|---|---|---|---|---|---|---|---|
| 1 | SUNEDISON, INC. | capex | 2011-01-01 to 2011-06-30 | [390,400,000](https://www.sec.gov/Archives/edgar/data/945436/000094543612000174/memc-9302012x10xq.htm) | 2011-01-01 to 2011-09-30 | [308,100,000](https://www.sec.gov/Archives/edgar/data/945436/000119312511216740/d10q.htm) | yes | yes | 390.4 million is the nine months to September 2011. The six months were 308.1 |
| 2 | root9B Holdings, Inc. | net_income | 2015-04-01 to 2015-06-30 | [-4,025,862](https://www.sec.gov/Archives/edgar/data/1272550/000165495416004220/rtnb_10q.htm) | 2015-07-01 to 2015-09-30 | [-1,142,335](https://www.sec.gov/Archives/edgar/data/1272550/000127255015000035/rtnb063015q.htm) | yes | yes |  |
| 3 | HUBSPOT INC | stock_compensation | 2022-01-01 to 2022-03-31 | [81,165,000](https://www.sec.gov/Archives/edgar/data/1404655/000095017023037236/hubs-20230630.htm) | 2022-04-01 to 2022-06-30 | [45,704,000](https://www.sec.gov/Archives/edgar/data/1404655/000095017022007919/hubs-20220331.htm) | yes | yes |  |
| 4 | CASH AMERICA INTERNATIONAL INC | operating_income | 2013-01-01 to 2013-03-31 | [126,834,000](https://www.sec.gov/Archives/edgar/data/807884/000144530514002951/a2014q210q.htm) | 2013-01-01 to 2013-06-30 | [77,586,000](https://www.sec.gov/Archives/edgar/data/807884/000119312513177674/d526723d10q.htm) | yes | yes |  |
| 5 | H&R BLOCK INC | income_tax | 2020-05-01 to 2021-04-30 | [164,359,000](https://www.sec.gov/Archives/edgar/data/12659/000001265926000026/hrb-20260630.htm) | 2023-07-01 to 2024-06-30 | [78,524,000](https://www.sec.gov/Archives/edgar/data/12659/000183886221000028/hrb-20210430.htm) | yes | yes | 164,359 thousand is the year to June 2024 |
| 6 | COLUMBIA SPORTSWEAR CO | stock_compensation | 2021-01-01 to 2021-03-31 | [5,503,000](https://www.sec.gov/Archives/edgar/data/1050797/000105079723000098/colm-20230331.htm) | 2022-01-01 to 2022-03-31 | [4,874,000](https://www.sec.gov/Archives/edgar/data/1050797/000105079721000032/colm-20210331.htm) | yes | yes |  |
| 7 | Diplomat Pharmacy, Inc. | cash | at 2013-12-31 | [17,957,000](https://www.sec.gov/Archives/edgar/data/1610092/000110465918014114/a18-1109_110k.htm) | at 2014-12-31 | [9,109,000](https://www.sec.gov/Archives/edgar/data/1610092/000110465914083317/a14-23024_110qa.htm) | yes | no | 17,957 thousand is the cash at the beginning of 2015. The first report held is a 10-Q/A with no tables: the 10-K for 2014 (0001047469-15-001589) prints 9,109 at December 31, 2013 |
| 8 | OIL STATES INTERNATIONAL, INC | revenue | 2017-01-01 to 2017-09-30 | [253,576,000](https://www.sec.gov/Archives/edgar/data/1121484/000112148419000046/ois2019033110q.htm) | 2018-01-01 to 2018-03-31 | [486,917,000](https://www.sec.gov/Archives/edgar/data/1121484/000112148417000015/ois_20170930x10q.htm) | yes | yes |  |
| 9 | TUBEMOGUL INC | operating_income | 2015-01-01 to 2015-03-31 | [-1,481,000](https://www.sec.gov/Archives/edgar/data/1449278/000156459016023746/tube-10q_20160630.htm) | 2015-04-01 to 2015-06-30 | [-5,695,000](https://www.sec.gov/Archives/edgar/data/1449278/000156459015004434/tube-10q_20150331.htm) | yes | yes |  |
| 10 | BIQI INTERNATIONAL HOLDINGS CORP | cost_of_revenue | 2012-04-01 to 2012-06-30 | [5,953,024](https://www.sec.gov/Archives/edgar/data/1486299/000119380513002081/e611507_10q-tianli.htm) | 2012-07-01 to 2012-09-30 | [5,589,803](https://www.sec.gov/Archives/edgar/data/1486299/000119380512001337/e609888_10q-tianli.htm) | yes | yes |  |
| 11 | FITLIFE BRANDS, INC. | net_income | 2025-01-01 to 2025-12-31 | [2,018,000](https://www.sec.gov/Archives/edgar/data/1374328/000143774926016875/ftlf20260331_10q.htm) | 2025-01-01 to 2025-03-31 | [6,326,000](https://www.sec.gov/Archives/edgar/data/1374328/000143774926010680/ftlf20251231_10k.htm) | yes | yes |  |
| 12 | Mama's Creations, Inc. | stock_compensation | 2017-02-01 to 2018-01-31 | [42,218](https://www.sec.gov/Archives/edgar/data/1520358/000149315219009199/form10-q.htm) | 2018-02-01 to 2018-04-30 | [428,240](https://www.sec.gov/Archives/edgar/data/1520358/000149315218007220/form10-k.htm) | yes | yes |  |
| 13 | root9B Holdings, Inc. | operating_expenses | 2015-04-01 to 2015-06-30 | [10,187,655](https://www.sec.gov/Archives/edgar/data/1272550/000165495416004220/rtnb_10q.htm) | 2015-07-01 to 2015-09-30 | [11,025,136](https://www.sec.gov/Archives/edgar/data/1272550/000127255015000035/rtnb063015q.htm) | yes | yes |  |
| 14 | TANDY LEATHER FACTORY INC | revenue | 2018-01-01 to 2018-12-31 | [20,288,918](https://www.sec.gov/Archives/edgar/data/909724/000090972419000008/form10-q.htm) | 2018-01-01 to 2018-03-31 | [83,098,187](https://www.sec.gov/Archives/edgar/data/909724/000090972419000004/form10-k.htm) | yes | yes |  |
| 15 | Whole Earth Brands, Inc. | net_income | 2022-01-01 to 2022-03-31 | [-19,797,000](https://www.sec.gov/Archives/edgar/data/1753706/000175370624000017/free-20240630.htm) | 2023-01-01 to 2023-03-31 | [2,726,000](https://www.sec.gov/Archives/edgar/data/1753706/000175370622000009/free-20220331.htm) | yes | yes | -19,797 thousand follows the line Balance at December 31, 2022: it is the first quarter of 2023 |
| 16 | GEO GROUP INC | revenue | 2024-01-01 to 2024-12-31 | [605,672,000](https://www.sec.gov/Archives/edgar/data/923796/000095017025065689/geo-20250331.htm) | 2024-01-01 to 2024-03-31 | [2,423,702,000](https://www.sec.gov/Archives/edgar/data/923796/000095017025029972/geo-20241231.htm) | yes | yes |  |
| 17 | FIRST SOLAR, INC. | cash | at 2008-12-27 | [664,499,000](https://www.sec.gov/Archives/edgar/data/1274494/000127449413000006/fslrdec1210k.htm) | at 2009-12-26 | [716,218,000](https://www.sec.gov/Archives/edgar/data/1274494/000127449409000019/form10-q.htm) | yes | no | The later page itself prints 664,499 at December 26, 2009 and 716,218 at December 27, 2008 |
| 18 | SELLAS Life Sciences Group, Inc. | cash | at 2011-12-31 | [32,807,000](https://www.sec.gov/Archives/edgar/data/1390478/000139047816000088/gale-20151231x10xk.htm) | at 2012-12-31 | [11,433,000](https://www.sec.gov/Archives/edgar/data/1390478/000119312512137599/d275067d10k.htm) | yes | no |  |
| 19 | Brookdale Senior Living Inc. | operating_income | 2018-01-01 to 2018-12-31 | [18,872,000](https://www.sec.gov/Archives/edgar/data/1332349/000133234920000105/bkdq2202010q.htm) | 2019-01-01 to 2019-06-30 | [-594,249,000](https://www.sec.gov/Archives/edgar/data/1332349/000133234919000040/bkd10k12312018.htm) | yes | yes |  |
| 20 | Great Lakes Dredge & Dock CORP | operating_cash_flow | 2011-01-01 to 2011-09-30 | [-18,244,000](https://www.sec.gov/Archives/edgar/data/1372020/000119312513207415/d533437d10q.htm) | 2012-01-01 to 2012-03-31 | [13,626,000](https://www.sec.gov/Archives/edgar/data/1372020/000119312511297413/d244247d10q.htm) | yes | yes |  |
| 21 | KAMAN Corp | cash | at 2012-12-31 | [10,384,000](https://www.sec.gov/Archives/edgar/data/54381/000005438117000007/kamn-12312016x10xk.htm) | at 2013-12-31 | [16,593,000](https://www.sec.gov/Archives/edgar/data/54381/000005438113000015/kamn-12312012x10xk.htm) | yes | no |  |
| 22 | TAPESTRY, INC. | income_tax | 2014-06-29 to 2015-06-27 | [166,100,000](https://www.sec.gov/Archives/edgar/data/1116132/000111613218000021/tpr6302018-10k.htm) | 2015-06-28 to 2016-07-02 | [209,200,000](https://www.sec.gov/Archives/edgar/data/1116132/000111613215000010/coh6272015-10k.htm) | yes | yes |  |
| 23 | Woodward, Inc. | depreciation_amortization | 2021-10-01 to 2021-12-31 | [21,023,000](https://www.sec.gov/Archives/edgar/data/108312/000095017023018366/wwd-20230331.htm) | 2022-01-01 to 2022-03-31 | [30,721,000](https://www.sec.gov/Archives/edgar/data/108312/000156459022003920/wwd-10q_20211231.htm) | yes | yes | 21,023 thousand is Depreciation expense for the three months to March 31, 2022. The first figure, 30,721, is depreciation and amortization for the quarter to December 2021 |
| 24 | DATASEA INC. | pretax_income | 2021-10-01 to 2021-12-31 | [-1,245,692](https://www.sec.gov/Archives/edgar/data/1631282/000121390023039416/f10q0323_dataseainc.htm) | 2022-01-01 to 2022-03-31 | [-1,823,474](https://www.sec.gov/Archives/edgar/data/1631282/000121390022006734/f10q1221_dataseainc.htm) | yes | yes | The later page's statement is headed three months ended December 31, 2022 and 2021, a slip: its discussion and the 10-Q for March 2022 print -1,245,692 for the three months to March 31, 2022. The 10-Q for December 2021 prints -1,823,474 |
| 25 | THERAPEUTIC SOLUTIONS INTERNATIONAL, INC. | net_income | 2018-04-01 to 2018-06-30 | [-228,020](https://www.sec.gov/Archives/edgar/data/1419051/000107878220000669/f10qa063020_10qz.htm) | 2019-04-01 to 2019-06-30 | [-613,058](https://www.sec.gov/Archives/edgar/data/1419051/000107878218000894/f10q063018_10q.htm) | yes | yes | The later report is a 10-Q/A that only adds the data file. The 10-Q it amends (0001078782-20-000664) prints -228,020 for the three months to June 30, 2019 |
| 26 | Acer Therapeutics Inc. | depreciation_amortization | 2015-04-01 to 2015-06-30 | [89,018](https://www.sec.gov/Archives/edgar/data/1069308/000165495416003838/opxa_10q.htm) | 2015-07-01 to 2015-09-30 | [94,002](https://www.sec.gov/Archives/edgar/data/1069308/000135448815003743/opxa_10q.htm) | yes | yes |  |
| 27 | Agassi Sports Entertainment Corp. | investing_cash_flow | 2014-01-01 to 2014-12-31 | [-8,739](https://www.sec.gov/Archives/edgar/data/930245/000126327916000026/aaspform10-q3312016.htm) | 2015-01-01 to 2015-03-31 | [-50,487](https://www.sec.gov/Archives/edgar/data/930245/000126327915000008/aasp12-31201410k.htm) | yes | yes |  |
| 28 | LEAF GROUP LTD. | income_tax | 2011-01-01 to 2011-06-30 | [2,739,000](https://www.sec.gov/Archives/edgar/data/1365038/000136503812000063/dmd930201210-q.htm) | 2011-01-01 to 2011-09-30 | [2,345,000](https://www.sec.gov/Archives/edgar/data/1365038/000136503811000002/dmd0630201110-q.htm) | yes | yes |  |
| 29 | Rennova Health, Inc. | capex | 2017-01-01 to 2017-03-31 | [1,394,087](https://www.sec.gov/Archives/edgar/data/931059/000149315218011538/form10-q.htm) | 2017-01-01 to 2017-06-30 | [1,090,922](https://www.sec.gov/Archives/edgar/data/931059/000168316817001383/rennova_10qa1-033117.htm) | yes | yes | The first report held is a 10-Q/A with no tables. The 10-Q it amends (0001683168-17-001375) prints 1,090,922 for the first quarter of 2017 |
| 30 | Greenwave Technology Solutions, Inc. | investing_cash_flow | 2014-01-01 to 2014-06-30 | [-9,184](https://www.sec.gov/Archives/edgar/data/1589149/000072174815000839/msrt10q111615.htm) | 2014-01-01 to 2014-09-30 | [-6,512](https://www.sec.gov/Archives/edgar/data/1589149/000072174815000549/msrt10q081515.htm) | yes | yes |  |
| 31 | CARRIAGE SERVICES INC | revenue | 2011-04-01 to 2011-06-30 | [56,504,000](https://www.sec.gov/Archives/edgar/data/1016281/000101628116000161/csv-20151231x10k.htm) | 2014-04-01 to 2014-06-30 | [47,908,000](https://www.sec.gov/Archives/edgar/data/1016281/000095012311073741/h83037e10vq.htm) | yes | yes | 56,504 thousand is the second quarter of 2014 |
| 32 | Nabriva Therapeutics plc | stock_compensation | 2019-01-01 to 2019-12-31 | [5,219,000](https://www.sec.gov/Archives/edgar/data/1641640/000155837023006062/nbrv-20221231x10k.htm) | 2020-01-01 to 2020-12-31 | [9,748,000](https://www.sec.gov/Archives/edgar/data/1641640/000155837020002547/nbrv-20191231x10k.htm) | yes | yes | 5,219 thousand is 2020's |
| 33 | Eloxx Pharmaceuticals, Inc. | net_income | 2016-07-01 to 2017-06-30 | [-933,577](https://www.sec.gov/Archives/edgar/data/1035354/000114420417059104/tv479288_10q.htm) | 2016-07-01 to 2016-09-30 | [-5,796,363](https://www.sec.gov/Archives/edgar/data/1035354/000114420417052475/v475709_10k.htm) | yes | yes |  |
| 34 | NOS4-1, Inc. | goodwill | at 2013-12-31 | [87,913,000](https://www.sec.gov/Archives/edgar/data/1136294/000104746917001628/a2230612z10-k.htm) | at 2014-12-31 | [109,930,000](https://www.sec.gov/Archives/edgar/data/1136294/000104746914002524/a2217841z10-k.htm) | **no** | no | NOT WRONG. The 10-K for 2015 restated goodwill: its note prints Balance as of January 1, 2014, 87,913, and no change in 2014. The figure left out is the restated balance at the end of 2013, so it is right |
| 35 | LEAF GROUP LTD. | capex | 2011-01-01 to 2011-06-30 | [14,024,000](https://www.sec.gov/Archives/edgar/data/1365038/000136503812000063/dmd930201210-q.htm) | 2011-01-01 to 2011-09-30 | [10,830,000](https://www.sec.gov/Archives/edgar/data/1365038/000136503811000002/dmd0630201110-q.htm) | yes | yes |  |
| 36 | MANGOCEUTICALS, INC. | stock_compensation | 2023-01-01 to 2023-12-31 | [64,271](https://www.sec.gov/Archives/edgar/data/1938046/000149315224019960/form10-q.htm) | 2023-01-01 to 2023-03-31 | [624,463](https://www.sec.gov/Archives/edgar/data/1938046/000149315224012508/form10-k.htm) | yes | yes |  |
| 37 | DSP GROUP INC /DE/ | stock_compensation | 2020-04-01 to 2020-06-30 | [2,433,000](https://www.sec.gov/Archives/edgar/data/915778/000143774921025916/dspg20210930_10q.htm) | 2020-07-01 to 2020-09-30 | [2,281,000](https://www.sec.gov/Archives/edgar/data/915778/000143774920017361/dspg20200630_10q.htm) | yes | yes |  |
| 38 | GoPro, Inc. | income_tax | 2016-01-01 to 2016-12-31 | [-14,283,000](https://www.sec.gov/Archives/edgar/data/1500435/000150043517000028/gpro2017-03x3110xq.htm) | 2016-01-01 to 2016-03-31 | [43,829,000](https://www.sec.gov/Archives/edgar/data/1500435/000150043517000013/gpro2016-12x3110xk.htm) | yes | yes |  |
| 39 | Yext, Inc. | stock_compensation | 2015-02-01 to 2016-01-31 | [9,851,000](https://www.sec.gov/Archives/edgar/data/1614178/000161417819000075/form10-kfy19.htm) | 2016-02-01 to 2017-01-31 | [4,507,000](https://www.sec.gov/Archives/edgar/data/1614178/000161417818000095/form10-kfy18.htm) | yes | yes | The later page prints 9,851 thousand for the year to January 2017 and 4,507 for the year to January 2016 |
| 40 | Guidance Software, Inc. | goodwill | at 2011-12-31 | [14,632,000](https://www.sec.gov/Archives/edgar/data/1375557/000110465915013463/a14-25798_110k.htm) | at 2012-12-31 | [3,711,000](https://www.sec.gov/Archives/edgar/data/1375557/000110465912010611/a12-1387_110k.htm) | yes | no | The later pages print goodwill of 14,632 thousand at the end of 2012, 2013 and 2014. At the end of 2011 it was 3,711 |

## The second 40

| # | Company | Line | Period | Left out | Whose figure it is | First figure | Shown wrong | Still left out | Note |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Mead Johnson Nutrition Co | pretax_income | 2012-01-01 to 2012-12-31 | [680,500,000](https://www.sec.gov/Archives/edgar/data/1452575/000145257513000015/form10-qx3q20139302013.htm) | 2013-01-01 to 2013-09-30 | [805,000,000](https://www.sec.gov/Archives/edgar/data/1452575/000145257513000004/mjndraft2012.htm) | yes | yes |  |
| 2 | ARTS WAY MANUFACTURING CO INC | cost_of_revenue | 2021-12-01 to 2022-11-30 | [4,420,922](https://www.sec.gov/Archives/edgar/data/7623/000143774923010158/artw20230228_10q.htm) | 2021-12-01 to 2022-02-28 | [21,092,905](https://www.sec.gov/Archives/edgar/data/7623/000143774923003620/artw20221130_10k.htm) | yes | yes |  |
| 3 | Charlie's Holdings, Inc. | net_income | 2021-01-01 to 2021-12-31 | [-20,137,000](https://www.sec.gov/Archives/edgar/data/1134765/000185173422000268/chuc20220331_10q.htm) | 2021-01-01 to 2021-03-31 | [4,808,000](https://www.sec.gov/Archives/edgar/data/1134765/000185173422000194/chuc20211231_10k.htm) | yes | yes |  |
| 4 | ARTS WAY MANUFACTURING CO INC | pretax_income | 2021-12-01 to 2022-11-30 | [-515,132](https://www.sec.gov/Archives/edgar/data/7623/000143774923010158/artw20230228_10q.htm) | 2021-12-01 to 2022-02-28 | [117,000](https://www.sec.gov/Archives/edgar/data/7623/000143774923003620/artw20221130_10k.htm) | yes | yes |  |
| 5 | OMNIQ Corp. | depreciation_amortization | 2016-04-01 to 2016-06-30 | [442,428](https://www.sec.gov/Archives/edgar/data/278165/000149315217013478/form10-q.htm) | 2016-07-01 to 2016-09-30 | [526,055](https://www.sec.gov/Archives/edgar/data/278165/000149315216012842/form10-qa.htm) | yes | yes | The first report held is an amendment. The 10-Q it amends (0001493152-16-012773) prints 526,055 for the three months to June 30, 2016 |
| 6 | SIGMATRON INTERNATIONAL INC | net_income | 2013-05-01 to 2014-04-30 | [163,239](https://www.sec.gov/Archives/edgar/data/915358/000091535815000021/sgma-20151031x10q.htm) | 2014-05-01 to 2014-10-31 | [2,918,691](https://www.sec.gov/Archives/edgar/data/915358/000091535814000012/sgma-20140430x10k.htm) | yes | yes |  |
| 7 | Rocket One Inc. | stock_compensation | 2022-01-01 to 2022-12-31 | [577,438](https://www.sec.gov/Archives/edgar/data/1711786/000121390023039789/f10q0323_hoththerap.htm) | 2022-01-01 to 2022-03-31 | [620,798](https://www.sec.gov/Archives/edgar/data/1711786/000121390023025455/f10k2022_hoththera.htm) | yes | yes |  |
| 8 | CREATIVE MEDICAL TECHNOLOGY HOLDINGS, INC. | stock_compensation | 2022-01-01 to 2022-06-30 | [59,584](https://www.sec.gov/Archives/edgar/data/1187953/000147793223008458/celz_10q.htm) | 2022-01-01 to 2022-09-30 | [50,422](https://www.sec.gov/Archives/edgar/data/1187953/000147793222005931/celz_10q.htm) | yes | yes |  |
| 9 | CITRIX SYSTEMS INC | cash | at 2008-12-31 | [261,443,000](https://www.sec.gov/Archives/edgar/data/877890/000087789013000016/ctxs12-31x201210xk.htm) | at 2009-12-31 | [326,121,000](https://www.sec.gov/Archives/edgar/data/877890/000119312509041053/d10k.htm) | yes | no |  |
| 10 | SOBR Safe, Inc. | equity | at 2015-12-31 | [-3,011,880](https://www.sec.gov/Archives/edgar/data/1425627/000147793219001835/imle_10q.htm) | at 2016-12-31 | [-2,154,525](https://www.sec.gov/Archives/edgar/data/1425627/000147793216009693/imle_10k.htm) | yes | no | The later page labels -3,011,880 Balances at January 1, 2016, a slip: its rows lead to March 31, 2017, and the 10-Ks print -2,154,525 at December 31, 2015 and -3,011,880 at December 31, 2016 |
| 11 | ATRION CORP | depreciation_amortization | 2015-01-01 to 2015-12-31 | [4,503,000](https://www.sec.gov/Archives/edgar/data/701288/000165495416001318/atri_10q.htm) | 2015-01-01 to 2015-06-30 | [8,823,000](https://www.sec.gov/Archives/edgar/data/701288/000135448816006512/atri_10k.htm) | yes | yes |  |
| 12 | CHINA PHARMA HOLDINGS, INC. | depreciation_amortization | 2022-01-01 to 2022-03-31 | [673,931](https://www.sec.gov/Archives/edgar/data/1106644/000121390023066936/f10q0623_chinapharma.htm) | 2022-04-01 to 2022-06-30 | [713,557](https://www.sec.gov/Archives/edgar/data/1106644/000121390022025938/f10q0322_chinapharma.htm) | yes | yes | In a note's text, not a table: depreciation of 673,931 for the three months ended June 30, 2022 |
| 13 | ARTS WAY MANUFACTURING CO INC | income_tax | 2021-12-01 to 2022-11-30 | [-108,643](https://www.sec.gov/Archives/edgar/data/7623/000143774923010158/artw20230228_10q.htm) | 2021-12-01 to 2022-02-28 | [19,203](https://www.sec.gov/Archives/edgar/data/7623/000143774923003620/artw20221130_10k.htm) | yes | yes |  |
| 14 | NII HOLDINGS INC | net_income | 2010-01-01 to 2010-12-31 | [225,196,000](https://www.sec.gov/Archives/edgar/data/1037016/000103701614000005/nihd-12312013x10k.htm) | 2011-01-01 to 2011-12-31 | [341,052,000](https://www.sec.gov/Archives/edgar/data/1037016/000095012311017926/w81614e10vk.htm) | yes | yes |  |
| 15 | GULF RESOURCES, INC. | equity | at 2022-12-31 | [205,248,296](https://www.sec.gov/Archives/edgar/data/885462/000119380526001105/e665350_10k-gulf.htm) | at 2023-12-31 | [271,618,205](https://www.sec.gov/Archives/edgar/data/885462/000119380523000424/e618383_10k-gulf.htm) | yes | no | The later page prints BALANCE AT JANUARY 1, 2024 (Restated) 205,248,296 |
| 16 | Smart Powerr Corp. | operating_income | 2015-04-01 to 2015-06-30 | [4,623,417](https://www.sec.gov/Archives/edgar/data/721693/000121390019005897/f10q0916a1_chinarecycling.htm) | 2015-07-01 to 2015-09-30 | [8,888,109](https://www.sec.gov/Archives/edgar/data/721693/000114420415049237/v417891_10q.htm) | yes | yes |  |
| 17 | CSI Compressco LP | interest_expense | 2015-07-01 to 2015-09-30 | [8,802,000](https://www.sec.gov/Archives/edgar/data/1449488/000144948817000007/a2017033110qcclp.htm) | 2016-01-01 to 2016-03-31 | [8,201,000](https://www.sec.gov/Archives/edgar/data/1449488/000144948815000076/a2015093010qcclp.htm) | yes | yes |  |
| 18 | RealPage, Inc. | stock_compensation | 2012-01-01 to 2012-12-31 | [29,697,000](https://www.sec.gov/Archives/edgar/data/1286225/000128622516000061/rp-20151231x10k.htm) | 2013-01-01 to 2013-12-31 | [18,178,000](https://www.sec.gov/Archives/edgar/data/1286225/000119312513080071/d453457d10k.htm) | yes | yes |  |
| 19 | Intrepid Potash, Inc. | selling_general_admin | 2015-01-01 to 2015-03-31 | [8,424,000](https://www.sec.gov/Archives/edgar/data/1421461/000142146116000040/ipi-6302016x10q.htm) | 2015-04-01 to 2015-06-30 | [7,468,000](https://www.sec.gov/Archives/edgar/data/1421461/000142146115000015/ipi-3312015x10q.htm) | yes | yes |  |
| 20 | CARRIAGE SERVICES INC | revenue | 2011-04-01 to 2011-06-30 | [53,811,000](https://www.sec.gov/Archives/edgar/data/1016281/000101628115000008/csv-20141231x10k.htm) | 2013-04-01 to 2013-06-30 | [47,908,000](https://www.sec.gov/Archives/edgar/data/1016281/000095012311073741/h83037e10vq.htm) | yes | yes | 53,811 thousand is the second quarter of 2013 |
| 21 | Dermata Therapeutics, Inc. | stock_compensation | 2021-01-01 to 2021-03-31 | [1,339,993](https://www.sec.gov/Archives/edgar/data/1853816/000165495422011375/drma_10q.htm) | 2020-01-01 to 2020-03-31 | [1,160,049](https://www.sec.gov/Archives/edgar/data/1853816/000165495422006966/drma_10q.htm) | yes | yes | 1,339,993 is a note's figure, the change in fair value of options whose terms changed, not the quarter's stock compensation. The later report's own equity statement prints 1,160,049 for the first quarter of 2021 |
| 22 | SRX Global Inc. | depreciation_amortization | 2012-09-01 to 2013-08-31 | [1,048](https://www.sec.gov/Archives/edgar/data/1471727/000118518514000087/sportendurance10q113013.htm) | 2010-09-01 to 2010-11-30 | [4,192](https://www.sec.gov/Archives/edgar/data/1471727/000118518513002588/sportendurance10k083113.htm) | yes | yes | 1,048 is three months. The year is 4,192 |
| 23 | BioNexus Gene Lab Corp | depreciation_amortization | 2024-01-01 to 2024-12-31 | [20,138](https://www.sec.gov/Archives/edgar/data/1737523/000147793225003821/bglc_10q.htm) | 2024-01-01 to 2024-03-31 | [104,160](https://www.sec.gov/Archives/edgar/data/1737523/000147793225002725/bglc_10k.htm) | yes | yes |  |
| 24 | MEDICINES CO /DE | equity | at 2008-12-31 | [240,389,000](https://www.sec.gov/Archives/edgar/data/1113481/000111348113000009/mdco-12312012x10k.htm) | at 2009-12-31 | [298,025,000](https://www.sec.gov/Archives/edgar/data/1113481/000095012309003848/y74894e10vk.htm) | yes | no |  |
| 25 | ESCALON MEDICAL CORP | cash | at 2010-06-30 | [1,516,761](https://www.sec.gov/Archives/edgar/data/862668/000086266816000052/esmc_20160930-10q2017.htm) | at 2015-06-30 | [3,342,422](https://www.sec.gov/Archives/edgar/data/862668/000095012310092815/w79968ae10vk.htm) | yes | no |  |
| 26 | Accel Entertainment, Inc. | net_income | 2019-01-01 to 2019-12-31 | [3,995,000](https://www.sec.gov/Archives/edgar/data/1698991/000169899120000012/accel-20200331x10q.htm) | 2019-01-01 to 2019-03-31 | [-5,864,000](https://www.sec.gov/Archives/edgar/data/1698991/000169899120000006/accel-20191231x10k.htm) | yes | yes |  |
| 27 | QKL Stores Inc. | pretax_income | 2011-01-01 to 2011-12-31 | [3,613,182](https://www.sec.gov/Archives/edgar/data/808047/000114420413025971/v342513_10qa.htm) | 2011-01-01 to 2011-03-31 | [-15,129,978](https://www.sec.gov/Archives/edgar/data/808047/000114420412020830/v308826_10k.htm) | yes | yes |  |
| 28 | Intermec, Inc. | stock_compensation | 2011-07-04 to 2011-10-02 | [2,641,000](https://www.sec.gov/Archives/edgar/data/1044590/000104459013000020/in-20130331x10q.htm) | 2012-01-01 to 2012-04-01 | [2,810,000](https://www.sec.gov/Archives/edgar/data/1044590/000119312511310046/d234258d10q.htm) | yes | yes |  |
| 29 | root9B Holdings, Inc. | depreciation_amortization | 2015-04-01 to 2015-06-30 | [417,491](https://www.sec.gov/Archives/edgar/data/1272550/000165495416004220/rtnb_10q.htm) | 2015-07-01 to 2015-09-30 | [390,147](https://www.sec.gov/Archives/edgar/data/1272550/000127255015000035/rtnb063015q.htm) | yes | yes |  |
| 30 | HORMEL FOODS CORP /DE/ | total_assets | at 2016-10-30 | [6,975,908,000](https://www.sec.gov/Archives/edgar/data/48465/000004846519000057/hormel201910k.htm) | at 2017-10-29 | [6,370,067,000](https://www.sec.gov/Archives/edgar/data/48465/000110465916163147/a16-22026_110k.htm) | yes | no | The later page prints 6,975,908 thousand for 2017 and 6,370,067 for 2016 |
| 31 | Vitro Biopharma, Inc. | operating_cash_flow | 2012-11-01 to 2013-10-31 | [-48,657](https://www.sec.gov/Archives/edgar/data/793171/000129460614000052/f10q0114v3.htm) | 2012-11-01 to 2013-01-31 | [-107,535](https://www.sec.gov/Archives/edgar/data/793171/000129460614000020/f10k1013v8clean.htm) | yes | yes |  |
| 32 | Rezolute, Inc. | cash | at 2018-06-30 | [11,573,000](https://www.sec.gov/Archives/edgar/data/1509261/000110465921115980/tm2126910d1_10k.htm) | at 2019-06-30 | [1,645,872](https://www.sec.gov/Archives/edgar/data/1509261/000114420418053849/tv503852_10k.htm) | yes | no |  |
| 33 | Spectrum Brands Legacy, Inc. | selling_general_admin | 2010-10-01 to 2011-01-02 | [188,870,000](https://www.sec.gov/Archives/edgar/data/1487730/000119312512221113/d345719d10q.htm) | 2011-01-03 to 2011-04-03 | [200,977,000](https://www.sec.gov/Archives/edgar/data/1487730/000119312511032136/d10q.htm) | yes | yes | The page prints selling of 130,362 and general and administrative of 58,508, together 188,870 thousand, for the three months ended April 3, 2011. The first figure is 140,220 and 60,757, together 200,977, for the quarter to January 2, 2011 |
| 34 | Pelthos Therapeutics Inc. | interest_expense | 2023-01-01 to 2023-12-31 | [135,630](https://www.sec.gov/Archives/edgar/data/1919246/000175392624000976/g084223_10q.htm) | 2022-01-01 to 2022-12-31 | [14,370](https://www.sec.gov/Archives/edgar/data/1919246/000175392624000740/g084167_10k.htm) | yes | yes | The 10-K's note prints 14,370 for 2023 and 135,630 for 2022. Both are a note's amortization, not the statement's interest expense line (518,509 and 140,430), which is another problem |
| 35 | Perfumania Holdings, Inc. | net_income | 2015-02-01 to 2015-05-02 | [-16,797,000](https://www.sec.gov/Archives/edgar/data/880460/000088046016000057/a10-q2ndqtr07302016.htm) | 2015-05-03 to 2015-08-01 | [-165,000](https://www.sec.gov/Archives/edgar/data/880460/000088046015000013/a10-q1stqtr05022015.htm) | yes | yes |  |
| 36 | BIOTRICITY INC. | revenue | 2018-07-01 to 2018-09-30 | [117,640](https://www.sec.gov/Archives/edgar/data/1630113/000149315220002435/form10-q.htm) | 2018-10-01 to 2018-12-31 | [84,760](https://www.sec.gov/Archives/edgar/data/1630113/000151116418000658/biotricity10_q.htm) | yes | yes |  |
| 37 | CSI Compressco LP | net_income | 2015-01-01 to 2015-09-30 | [-105,349,000](https://www.sec.gov/Archives/edgar/data/1449488/000144948817000007/a2017033110qcclp.htm) | 2016-01-01 to 2016-03-31 | [4,590,000](https://www.sec.gov/Archives/edgar/data/1449488/000144948815000076/a2015093010qcclp.htm) | yes | yes |  |
| 38 | WEB.COM GROUP, INC. | cost_of_revenue | 2016-01-01 to 2016-03-31 | [58,758,000](https://www.sec.gov/Archives/edgar/data/1095291/000109529117000038/web-20170630x10q.htm) | 2016-04-01 to 2016-06-30 | [51,083,000](https://www.sec.gov/Archives/edgar/data/1095291/000109529116000130/web-20160331x10q.htm) | yes | yes |  |
| 39 | BBX CAPITAL CORP | revenue | 2013-01-01 to 2013-12-31 | [6,835,000](https://www.sec.gov/Archives/edgar/data/921768/000092176814000025/bbx-20140331x10q.htm) | 2013-01-01 to 2013-03-31 | [48,658,000](https://www.sec.gov/Archives/edgar/data/921768/000092176814000007/bbx-20131231x10k.htm) | yes | yes |  |
| 40 | Aphoenity International Holdings Inc. | cash | at 2022-12-31 | [12,055](https://www.sec.gov/Archives/edgar/data/1737193/000168316826002789/aphoenity_i10ka1-123124.htm) | at 2024-12-31 | [0](https://www.sec.gov/Archives/edgar/data/1737193/000168316823003483/luduson_i10q-033123.htm) | **no** | no | NOT WRONG. The 10-K/A prints Cash and cash equivalents, beginning of year, 12,055 for 2023: the cash at the end of 2022. The company is dormant and its cash stays 12,055 from date to date. The first figure filed, 0, was the wrong one |

## No figure that agrees with the reports of its time changes

The 746 companies the rule touched before its last narrowing, which hold all 582 it touches now, were built twice in a
scratch warehouse from production's copy of 2026-12-31: with the rule off, and with the rule as it stands. Every figure of `clean.fundamentals` was compared at
every moment a version of its quarter went public. The figure of its time is the first one the quarter held, where
the fix leaves that first reading as it was.

| What changes | Changes | Figures | Companies |
|---|---|---|---|
| Differed from the figure of its time, now agrees with it | 1,710 | 1,229 | 412 |
| Differed, now nearer | 217 | 164 | 79 |
| Differed, now further | 58 | 47 | 35 |
| No figure of its time before the change | 56 | 39 | 8 |
| Agreed within 0.5%, and still does | 16 | 11 | 10 |
| Agreed, now differs | 4 | 4 | 4 |
| Differed, now blank | 4 | 2 | 1 |
| Was blank, now differs | 1 | 1 | 1 |
| All | 2,066 | 1,453 | 435 |

976 of the changes are to a quarter's newest version, at 300 companies. Every change is in a flow, or in a figure
worked out from one. No balance changes.

Five changes do not pass, at three companies:

- **Art's Way, revenue of the quarter to November 2022, from 2023-10-13 to 2024-02-28:** 7,370,964 becomes 9,369,111.
  Its 10-Q of October 2023 restated the nine months to August 2022, and its 10-K had not yet restated the year. The
  build works the quarter out from the two, as it does at every company. Before the fix the wrong twelve months
  stood in the way: with it the quarter worked out below zero, so the earlier figure was kept.
- **McEwen, revenue of the quarter to December 2018, from 2019-10-30 to 2020-03-16:** 26,462,000 becomes 27,079,000,
  the same way.
- **Endovia, cost of revenue of the quarters to December 2025 and March 2026:** 4,366 and 2,376 become blank, in three
  changes. They were worked out as revenue less gross profit, which the build does only at a company whose own cost
  agrees with that. A 10-Q of 2017 dated the third quarter of 2016's figures to its second quarter. The fix leaves
  out its revenue and gross profit. Its cost, within 5% of the first figure, stays, so that quarter no longer adds
  up and the company is no longer trusted for the working out.

The other two that agreed and now differ are right to change: Amyris's quarter to December 2018 takes its restated
revenue four months sooner, and PMGC's first figure was itself a thousand times too large.

Four more were traced:

- **Aircastle:** its 10-Q of May 2020 gave 34,810 thousand as its net income for the nine months to September 2018
  and for that quarter. The fix left out the nine months, and the check that finds a quarter filed as the year so far
  then no longer saw the pair, so the quarter went from 36,332 to 34,810 thousand. That check now also reads a year
  so far the fix left out (`checks.py`), and the quarter stays 36,332. This was the fix's own fault, and is corrected.
- **Spirit AeroSystems and CSI Compressco:** five figures another check left out before are now left out by this
  rule. The figures read are the same.
- **Hudson Global (now Star Equity) and Therapeutic Solutions:** cost of revenue is worked out again in 24 quarters,
  because their own cost agrees once the wrong figure is out. Hudson's is 216.6 million of 344.7 million revenue in
  the quarter to March 2006.
- **Commercial Metals and PBF Energy**, of the 47 figures now further from the figure of their time: each goes back
  to the figure it held the day before the wrong report, which another later report had already changed. The other
  43 were not traced one by one.

## What the fix does not do

- A balance dated wrong stays: 12 of the 14 read were wrong, as Diplomat's cash of the end of 2014 dated at the end of
  2013. On the copy of 2026-12-31 the rule as first written found 379 such balances.
- A figure near the first one filed, or with fewer than four digits, stays even when the same report's other figures
  for the period are left out, as Endovia's cost of revenue.
