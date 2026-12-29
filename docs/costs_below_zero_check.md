# Costs worked out below zero: 40 quarters given a new figure (#293)

A cost or a payment works out below zero when its year so far is smaller than the months before. Where a report gives a
larger figure under another name, the clean layer works the quarter out again from the largest figure of each, when both
come from one year's reports. Else it leaves the quarter blank, with a faulty record.

This holds 40 of the 75 newest quarters given a new figure in a build of a tenth of the companies, from production's
copy of 2026-12-28. They were drawn by a hash of the company, figure and quarter, not picked.

- For 37 of the 40, one SEC name gives both the year so far and the months before, and the one less the other is the new
  figure. Of all 75, that holds for 66.
- For the others, no one name gives both. Some come from other lines, such as revenue less gross profit.
- **No printed page was opened.** These are the filings' own tagged figures. The ticket asks for each of the 40 to match
  its printed page, or the figure a later report gives, before the fix goes live. No filing gives any of the 75 quarters
  a figure of its own to hold it against.

| Company | Quarter | Figure | Before | After | Name that gives both | Year so far | Months before | Report of the first | Report of the second |
|---|---|---|---|---|---|---|---|---|---|
| ALPHA MODUS HOLDINGS, INC. (1862463) | 2024-12-31 | interest_expense | -113,442 | 40,994 | InterestExpenseNonoperating | 168,886 | 127,892 | 0001493152-26-014230 | 0001493152-25-023547 |
| Alteryx, Inc. (1689923) | 2020-12-31 | depreciation_amortization | -325,000 | 3,676,000 | DepreciationAndAmortization | 12,101,000 | 8,425,000 | 0001689923-21-000024 | 0001689923-20-000099 |
| Alteryx, Inc. (1689923) | 2022-12-31 | depreciation_amortization | -3,000,000 | 10,000,000 | DepreciationAndAmortization | 37,000,000 | 27,000,000 | 0001689923-24-000006 | 0001689923-23-000077 |
| Alteryx, Inc. (1689923) | 2017-12-31 | depreciation_amortization | -370,000 | 1,287,000 | DepreciationAndAmortization | 3,957,000 | 2,670,000 | 0001193125-18-073878 | 0001193125-17-338984 |
| Alteryx, Inc. (1689923) | 2023-12-31 | depreciation_amortization | -4,000,000 | 9,000,000 | DepreciationAndAmortization | 36,000,000 | 27,000,000 | 0001689923-24-000006 | 0001689923-23-000077 |
| CEL SCI CORP (725363) | 2023-09-30 | depreciation_amortization | -845,681 | 998,653 | DepreciationAndAmortization | 3,958,334 | 2,959,681 | 0001654954-23-015877 | 0001654954-23-010485 |
| CEL SCI CORP (725363) | 2021-09-30 | depreciation_amortization | -1,202,699 | 581,409 | DepreciationAndAmortization | 2,231,108 | 1,649,699 | 0001654954-21-013417 | 0001654954-21-008919 |
| CEL SCI CORP (725363) | 2022-09-30 | depreciation_amortization | -868,978 | 982,939 | DepreciationAndAmortization | 3,828,917 | 2,845,978 | 0001654954-22-016959 | 0001654954-22-011196 |
| CEL SCI CORP (725363) | 2025-09-30 | depreciation_amortization | -868,303 | 960,850 | DepreciationAndAmortization | 3,885,153 | 2,924,303 | 0001654954-25-014303 | 0001654954-25-009568 |
| Emerald Oil, Inc. (1283843) | 2015-09-30 | capex | -378,138 | 38,770,243 | PaymentsToAcquireOilAndGasPropertyAndEquipment | 175,371,888 | 136,601,645 | 0001144204-15-063410 | 0001144204-15-046282 |
| Glucotrack, Inc. (1506983) | 2020-12-31 | depreciation_amortization | -3,000 | 12,000 | Depreciation | 47,000 | 35,000 | 0001493152-21-008654 | 0001493152-21-028480 |
| HAUPPAUGE DIGITAL INC (930803) | 2012-09-30 | cost_of_revenue | -23,208,202 | 6,441,000 | CostOfGoodsAndServicesSold | 31,144,077 | 24,703,077 | 0001144204-12-069946 | 0001144204-12-045520 |
| HAUPPAUGE DIGITAL INC (930803) | 2013-09-30 | cost_of_revenue | -15,902,683 | 4,133,119 | CostOfGoodsAndServicesSold | 21,664,056 | 17,530,937 | 0001144204-13-069429 | 0001144204-13-045724 |
| HECLA MINING CO/DE/ (719413) | 2024-12-31 | interest_expense | -85,884,000 | 13,784,000 | InterestExpenseNonoperating | 49,834,000 | 36,050,000 | 0000950170-25-019955 | 0000950170-24-123004 |
| INTERPARFUMS INC (822663) | 2012-12-31 | depreciation_amortization | -2,808,000 | 4,146,000 | DepreciationAndAmortization | 15,554,000 | 11,408,000 | 0001144204-13-014616 | 0001144204-12-060095 |
| INTERPARFUMS INC (822663) | 2013-12-31 | depreciation_amortization | -3,551,000 | 2,659,000 | DepreciationAndAmortization | 11,110,000 | 8,451,000 | 0001144204-14-014887 | 0001144204-13-059237 |
| JOHNSON & JOHNSON (200406) | 2023-12-31 | research_and_development | -10,122,000,000 | 4,480,000,000 | ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost | 15,085,000,000 | 10,605,000,000 | 0000200406-24-000013 | 0000200406-23-000102 |
| JOHNSON & JOHNSON (200406) | 2025-12-28 | research_and_development | -10,304,000,000 | 4,252,000,000 | ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost | 14,665,000,000 | 10,413,000,000 | 0000200406-26-000016 | 0000200406-25-000209 |
| MAIA Biotechnology, Inc. (1878313) | 2025-12-31 | research_and_development | -12,211,943 | 1,881,644 | ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost | 14,547,332 | 12,665,688 | 0001493152-26-012088 | 0001493152-25-021272 |
| MARINUS PHARMACEUTICALS, INC. (1267813) | 2022-12-31 | depreciation_amortization | -36,000 | 82,000 | Depreciation | 418,000 | 336,000 | 0001558370-23-003305 | 0001558370-22-016604 |
| MCKESSON CORP (927653) | 2026-03-31 | depreciation_amortization | -246,000,000 | 196,000,000 | DepreciationAndAmortization | 729,000,000 | 533,000,000 | 0000927653-26-000069 | 0000927653-26-000017 |
| MEDIWARE INFORMATION SYSTEMS INC (874733) | 2012-06-30 | depreciation_amortization | -4,239,000 | 1,714,000 | DepreciationAmortizationAndAccretionNet | 6,544,000 | 4,830,000 | 0001437749-12-009322 | 0001437749-12-004613 |
| Neutron Holdings, Inc. (1699963) | 2026-09-30 | capex | -3,291,000 | 19,533,000 | PaymentsToAcquireMachineryAndEquipment | 142,095,000 | 122,562,000 | 0001628280-26-073057 | 0001628280-26-055698 |
| Nielsen Holdings plc (1492633) | 2019-12-31 | depreciation_amortization | -392,000,000 | 206,000,000 | DepreciationAndAmortization | 756,000,000 | 550,000,000 | 0001564590-20-007004 | 0001564590-19-041345 |
| Nielsen Holdings plc (1492633) | 2021-12-31 | depreciation_amortization | -325,000,000 | 130,000,000 | DepreciationAndAmortization | 548,000,000 | 418,000,000 | 0001564590-22-007612 | 0001564590-21-052641 |
| Nielsen Holdings plc (1492633) | 2017-12-31 | depreciation_amortization | -306,000,000 | 163,000,000 | DepreciationAndAmortization | 640,000,000 | 477,000,000 | 0001564590-18-001617 | 0001564590-17-019953 |
| Nielsen Holdings plc (1492633) | 2018-12-31 | depreciation_amortization | -335,000,000 | 171,000,000 | DepreciationAndAmortization | 675,000,000 | 504,000,000 | 0001564590-19-005165 | 0001564590-18-025003 |
| Ranpak Holdings Corp. (1712463) | 2025-12-31 | capex | -200,000 | 5,400,000 | PaymentsToAcquireMachineryAndEquipment | 27,000,000 | 21,600,000 | 0001628280-26-015027 | 0001628280-25-047394 |
| Ranpak Holdings Corp. (1712463) | 2024-09-30 | capex | -400,000 | 6,000,000 | PaymentsToAcquireMachineryAndEquipment | 21,300,000 | 15,300,000 | 0001628280-24-044469 | 0001628280-24-033913 |
| SKYWEST INC (793733) | 2023-12-31 | capex | -720,000 | 81,717,000 | PaymentsToAcquireProductiveAssets | 263,909,000 | 182,192,000 | 0001104659-26-016358 | 0001558370-23-016945 |
| Science Applications International Corp (1571123) | 2019-02-01 | depreciation_amortization | -10,000,000 | 16,000,000 | DepreciationAndAmortization | 49,000,000 | 33,000,000 | 0001571123-19-000004 | 0001571123-18-000079 |
| Science Applications International Corp (1571123) | 2022-01-28 | depreciation_amortization | -86,000,000 | 42,000,000 | DepreciationAndAmortization | 165,000,000 | 123,000,000 | 0001571123-22-000007 | 0001571123-21-000043 |
| Science Applications International Corp (1571123) | 2016-01-29 | depreciation_amortization | -16,000,000 | 20,000,000 | DepreciationAndAmortization | 62,000,000 | 42,000,000 | 0001564590-16-015504 | 0001564590-15-011216 |
| Science Applications International Corp (1571123) | 2026-01-30 | depreciation_amortization | -79,000,000 | 40,000,000 | DepreciationAndAmortization | 149,000,000 | 109,000,000 | 0001571123-26-000029 | 0001571123-25-000189 |
| Silo Pharma, Inc. (1514183) | 2020-12-31 | interest_expense | -268,916 | 47 | InterestExpenseDebt | 269,043 | 268,996 | 0001213900-21-018270 | 0001213900-20-035267 |
| Solstice Advanced Materials Inc. (2064953) | 2025-12-31 | depreciation_amortization | -127,000,000 | 40,000,000 | Depreciation | 191,000,000 | 151,000,000 | 0002064953-26-000008 | 0002064953-25-000018 |
| Zedge, Inc. (1667313) | 2024-07-31 | depreciation_amortization | -1,046,000 | 334,000 | DepreciationAndAmortization | 2,454,000 | 2,120,000 | 0001213900-24-091735 | 0001213900-24-051744 |
| BLYTH INC (921503) | 2014-12-31 | selling_general_admin | -123,393,000 | 94,649,000 | none |  |  |  |  |
| Drive Shack Inc. (1175483) | 2019-12-31 | operating_expenses | -18,105,000 | 87,177,000 | none |  |  |  |  |
| Weatherford International Corp (1603923) | 2018-09-30 | cost_of_revenue | -273,000,000 | 1,105,000,000 | none |  |  |  |  |
