# Balance sheets read in the unit of the company's others, checked (#283)

The question: on every old report page whose balance sheet the clean layer now reads in another unit than the reader
did, is that the unit the page prints?

The answer: yes, on all nine pages. Each printed page was opened and read by hand, and 90 of 90 figures match.

Checked on 2026-12-30, on production's copy of that day, with main of that day merged into the fix. The first check,
of 2026-12-29, had not opened the pages. It rested on the figures before and after each page and on web searches.

## The rule

A page's balance sheet is held against the company's nearest figures before it and after it, each within 400 days, from
its other pages and the SEC's tables (`clean._sheet_units`). It is read a thousand or a million times bigger or smaller
when its total assets are off by that much on both sides, and at least four in five of its lines are too. Three lines
at least must have a figure on both sides. Only its balance sheet moves: not its share counts, nor its other statements.

## How the pages were read

- The rule changes nine pages at eight companies, of all the pages the clean layer reads. On today's copy they are the
  same nine as on the copy of 28 December, though main now reads more old pages (#376).
- Each page was opened on sec.gov on 2026-12-30, one at a time, with the engine's own request code (`sec._open`). Its
  link is under its name below.
- Each figure below was read on the page by hand and typed here, then held against what the rule reads now.
- The unit: seven pages name none beside the balance sheet. All nine print their common stock at par, which shows it.
  Thor's 57,150,286 shares at $.10 par are 5,715,029 dollars, printed as 5,715: thousands.
- A page's total liabilities are read apart from its other lines (`page_facts(worked=True)`), and the rule moves them
  too. Thor's two pages print no total: it is worked out from total assets less equity, and equals the page's lines.

## The pages

| Company | Page | Day | Total assets as read | Total assets now | The page prints | Its unit | Figures that match |
|---|---|---|---|---|---|---|---|
| ARC Document Solutions | 0000950123-11-047305 | 2011-03-31 | 569,594 | 569,594,000 | 569,594 | thousands | 13 of 13 |
| Arcadia Resources | 0000950124-07-000869 | 2006-12-31 | 126,160,698,000 | 126,160,698 | 126,160,698 | whole dollars | 9 of 9 |
| Dana | 0000950152-08-003869 | 2008-03-31 | 7,703 | 7,703,000,000 | 7,703 | millions | 12 of 12 |
| Force Protection | 0001104659-06-035077 | 2006-03-31 | 44,118,817,000 | 44,118,817 | 44,118,817 | whole dollars | 11 of 11 |
| Gas Natural | 0000950123-11-032614 | 2010-12-31 | 137,727,936,000 | 137,727,936 | 137,727,936 | whole dollars | 10 of 10 |
| Nevada Gold & Casinos | 0001144204-06-030398 | 2006-04-30 | 88,143,090,000 | 88,143,090 | 88,143,090 | whole dollars | 12 of 12 |
| Thor Industries | 0000950152-06-009638 | 2006-10-31 | 971,086 | 971,086,000 | 971,086 | thousands | 10 of 10 |
| Thor Industries | 0000950123-09-066895 | 2009-10-31 | 979,120 | 979,120,000 | 979,120 | thousands | 10 of 10 |
| lululemon | 0000909567-08-000415 | 2008-02-03 | 155,092,142,000 | 155,092,142 | 155,092,142 | whole dollars | 3 of 3 |

### ARC Document Solutions, 2011-03-31

0000950123-11-047305, https://www.sec.gov/Archives/edgar/data/1305168/000095012311047305/c16708e10vq.htm

No unit beside its balance sheet. Its notes say "(Dollars in thousands, except per share data)". Its common stock, 46,193,156 shares at $0.001 par, is printed as 46. So it prints thousands.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 22,672 | 22,672,000 | 22,672 | Cash and cash equivalents | yes |
| receivables | 60,791 | 60,791,000 | 60,791 | Accounts receivable, net of allowances | yes |
| inventory | 11,824 | 11,824,000 | 11,824 | Inventories, net | yes |
| current_assets | 123,330 | 123,330,000 | 123,330 | Total current assets | yes |
| property_plant_equipment | 57,862 | 57,862,000 | 57,862 | Property and equipment, net | yes |
| goodwill | 294,759 | 294,759,000 | 294,759 | Goodwill | yes |
| intangibles | 57,941 | 57,941,000 | 57,941 | Other intangible assets, net | yes |
| total_assets | 569,594 | 569,594,000 | 569,594 | Total assets | yes |
| accounts_payable | 22,869 | 22,869,000 | 22,869 | Accounts payable | yes |
| current_liabilities | 90,147 | 90,147,000 | 90,147 | Total current liabilities | yes |
| total_liabilities | 307,807 | 307,807,000 | 307,807 | Total liabilities | yes |
| retained_earnings | 169,816 | 169,816,000 | 169,816 | Retained earnings | yes |
| equity | 255,618 | 255,618,000 | 255,618 | Total American Reprographics Company stockholders' equity | yes |

### Arcadia Resources, 2006-12-31

0000950124-07-000869, https://www.sec.gov/Archives/edgar/data/1071941/000095012407000869/k12288e10vq.htm

No unit beside its balance sheet. Its common stock, 105,558,992 shares at $.001 par, is printed as 105,559. So it prints whole dollars.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 11,033,943,000 | 11,033,943 | 11,033,943 | Cash and cash equivalents | yes |
| receivables | 36,659,142,000 | 36,659,142 | 36,659,142 | Accounts receivable, net of allowance | yes |
| inventory | 2,896,885,000 | 2,896,885 | 2,896,885 | Inventory, net | yes |
| current_assets | 55,710,826,000 | 55,710,826 | 55,710,826 | Total current assets | yes |
| total_assets | 126,160,698,000 | 126,160,698 | 126,160,698 | The assets' total, a line with no name | yes |
| current_liabilities | 18,183,525,000 | 18,183,525 | 18,183,525 | Total current liabilities | yes |
| total_liabilities | 59,159,894,000 | 59,159,894 | 59,159,894 | Total liabilities | yes |
| retained_earnings | -17,219,320,000 | -17,219,320 | (17,219,320) | Accumulated deficit | yes |
| equity | 66,613,377,000 | 66,613,377 | 66,613,377 | Total stockholders' equity | yes |

### Dana, 2008-03-31

0000950152-08-003869, https://www.sec.gov/Archives/edgar/data/26780/000095015208003869/l31422ae10vq.htm

No unit beside its balance sheet. Its income statement says "(In millions, except per share amounts)". Prior Dana's common stock, 150,245,250 shares at $1.00 par, is printed as 150. So it prints millions.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 1,283 | 1,283,000,000 | 1,283 | Cash and cash equivalents | yes |
| current_assets | 4,231 | 4,231,000,000 | 4,231 | Total current assets | yes |
| property_plant_equipment | 2,049 | 2,049,000,000 | 2,049 | Property, plant and equipment, net | yes |
| goodwill | 310 | 310,000,000 | 310 | Goodwill | yes |
| intangibles | 678 | 678,000,000 | 678 | Intangibles | yes |
| total_assets | 7,703 | 7,703,000,000 | 7,703 | Total assets | yes |
| accounts_payable | 1,214 | 1,214,000,000 | 1,214 | Accounts payable | yes |
| current_liabilities | 2,306 | 2,306,000,000 | 2,306 | Total current liabilities | yes |
| long_term_debt | 1,321 | 1,321,000,000 | 1,321 | Long-term debt | yes |
| total_liabilities | 4,649 | 4,649,000,000 | 4,649 | Total liabilities | yes |
| retained_earnings | -29 | -29,000,000 | (29) | Retained earnings (deficit) | yes |
| equity | 3,054 | 3,054,000,000 | 3,054 | Total stockholders' equity (deficit) | yes |

### Force Protection, 2006-03-31

0001104659-06-035077, https://www.sec.gov/Archives/edgar/data/1032863/000110465906035077/a06-9951_110q.htm

No unit beside its balance sheet. "(000's)" stands over its cash flow statement only. Its common stock, 38,734,639 shares at $0.001 par, is printed as 38,735. So it prints whole dollars.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 6,146,738,000 | 6,146,738 | 6,146,738 | Cash | yes |
| receivables | 1,416,729,000 | 1,416,729 | 1,416,729 | Accounts receivable | yes |
| inventory | 33,587,108,000 | 33,587,108 | 33,587,108 | Inventories | yes |
| current_assets | 41,521,712,000 | 41,521,712 | 41,521,712 | Total current assets | yes |
| property_plant_equipment | 2,597,105,000 | 2,597,105 | 2,597,105 | Property and equipment, net | yes |
| total_assets | 44,118,817,000 | 44,118,817 | 44,118,817 | Total Assets | yes |
| accounts_payable | 19,551,390,000 | 19,551,390 | 19,551,390 | Accounts payable | yes |
| current_liabilities | 42,945,718,000 | 42,945,718 | 42,945,718 | Total Current Liabilities | yes |
| total_liabilities | 42,945,718,000 | 42,945,718 | 42,945,718 | Total Liabilities | yes |
| retained_earnings | -50,132,899,000 | -50,132,899 | (50,132,899) | Accumulated deficit | yes |
| equity | 1,173,099,000 | 1,173,099 | 1,173,099 | Total Shareholders' Equity | yes |

### Gas Natural, 2010-12-31

0000950123-11-032614, https://www.sec.gov/Archives/edgar/data/43350/000095012311032614/l42167e10vk.htm

No unit beside its balance sheet. Its common stock, 8,149,801 shares at $.15 par, is printed as 1,222,470. So it prints whole dollars.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 13,026,585,000 | 13,026,585 | 13,026,585 | Cash and cash equivalents | yes |
| short_term_investments | 274,950,000 | 274,950 | 274,950 | Marketable securities | yes |
| current_assets | 41,737,690,000 | 41,737,690 | 41,737,690 | Total current assets | yes |
| property_plant_equipment | 76,134,401,000 | 76,134,401 | 76,134,401 | PROPERTY, PLANT AND EQUIPMENT, net | yes |
| goodwill | 14,607,952,000 | 14,607,952 | 14,607,952 | Goodwill | yes |
| total_assets | 137,727,936,000 | 137,727,936 | 137,727,936 | TOTAL ASSETS | yes |
| current_liabilities | 38,916,464,000 | 38,916,464 | 38,916,464 | Total current liabilities | yes |
| total_liabilities | 64,026,434,000 | 64,026,434 | 64,026,434 | Total liabilities | yes |
| retained_earnings | 30,522,375,000 | 30,522,375 | 30,522,375 | Retained earnings | yes |
| equity | 73,701,502,000 | 73,701,502 | 73,701,502 | Total stockholders' equity | yes |

### Nevada Gold & Casinos, 2006-04-30

0001144204-06-030398, https://www.sec.gov/Archives/edgar/data/277058/000114420406030398/v048556_10k.htm

No unit beside its balance sheet. Its common stock, 13,912,330 shares issued at $0.12 par, is printed as 1,669,479. So it prints whole dollars.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 4,296,154,000 | 4,296,154 | 4,296,154 | Cash and cash equivalents | yes |
| receivables | 940,177,000 | 940,177 | 940,177 | Accounts receivable | yes |
| current_assets | 6,164,862,000 | 6,164,862 | 6,164,862 | Total current assets | yes |
| property_plant_equipment | 2,580,093,000 | 2,580,093 | 2,580,093 | Property and equipment, net of accumulated depreciation | yes |
| goodwill | 5,462,918,000 | 5,462,918 | 5,462,918 | Goodwill | yes |
| total_assets | 88,143,090,000 | 88,143,090 | 88,143,090 | Total assets | yes |
| current_debt | 3,779,345,000 | 3,779,345 | 3,779,345 | Long-term debt, current portion | yes |
| current_liabilities | 5,729,646,000 | 5,729,646 | 5,729,646 | Total current liabilities | yes |
| long_term_debt | 56,687,315,000 | 56,687,315 | 56,687,315 | Long-term debt, net of current portion and discount | yes |
| total_liabilities | 62,981,226,000 | 62,981,226 | 62,981,226 | Total liabilities | yes |
| retained_earnings | 14,873,589,000 | 14,873,589 | 14,873,589 | Retained earnings | yes |
| equity | 24,883,190,000 | 24,883,190 | 24,883,190 | Total stockholders' equity | yes |

### Thor Industries, 2006-10-31

0000950152-06-009638, https://www.sec.gov/Archives/edgar/data/730263/000095015206009638/l23441ae10vq.htm

Above Item 1: "Unless otherwise indicated, all amounts presented in thousands of dollars except unit, share and per share data." Its common stock, 57,150,286 shares at $.10 par, is printed as 5,715. So it prints thousands.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 95,963 | 95,963,000 | 95,963 | Cash and cash equivalents | yes |
| inventory | 215,155 | 215,155,000 | 215,155 | Inventories | yes |
| current_assets | 617,514 | 617,514,000 | 617,514 | Total current assets | yes |
| goodwill | 165,663 | 165,663,000 | 165,663 | Goodwill | yes |
| total_assets | 971,086 | 971,086,000 | 971,086 | TOTAL ASSETS | yes |
| accounts_payable | 95,399 | 95,399,000 | 95,399 | Accounts payable | yes |
| current_liabilities | 271,661 | 271,661,000 | 271,661 | Total current liabilities | yes |
| total_liabilities | 285,523 | 285,523,000 | 285,523 | Not printed. Total current liabilities 271,661 and Deferred income taxes and other liabilities 13,862 | yes |
| retained_earnings | 650,559 | 650,559,000 | 650,559 | Retained earnings | yes |
| equity | 685,563 | 685,563,000 | 685,563 | Total stockholders' equity | yes |

### Thor Industries, 2009-10-31

0000950123-09-066895, https://www.sec.gov/Archives/edgar/data/730263/000095012309066895/l38175e10vq.htm

Above Item 1: "Unless otherwise indicated, all amounts presented in thousands except units, share and per share data." Its common stock, 57,318,263 shares at $.10 par, is printed as 5,732. So it prints thousands.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 223,202 | 223,202,000 | 223,202 | Cash and cash equivalents | yes |
| inventory | 134,029 | 134,029,000 | 134,029 | Inventories | yes |
| current_assets | 633,034 | 633,034,000 | 633,034 | Total current assets | yes |
| goodwill | 148,411 | 148,411,000 | 148,411 | Goodwill | yes |
| total_assets | 979,120 | 979,120,000 | 979,120 | TOTAL ASSETS | yes |
| accounts_payable | 96,485 | 96,485,000 | 96,485 | Accounts payable | yes |
| current_liabilities | 219,599 | 219,599,000 | 219,599 | Total current liabilities | yes |
| total_liabilities | 282,160 | 282,160,000 | 282,160 | Not printed. Total current liabilities 219,599 and Total long term liabilities 62,561 | yes |
| retained_earnings | 669,375 | 669,375,000 | 669,375 | Retained earnings | yes |
| equity | 696,960 | 696,960,000 | 696,960 | Total stockholders' equity | yes |

### lululemon, 2008-02-03

0000909567-08-000415, https://www.sec.gov/Archives/edgar/data/1397187/000090956708000415/o39896e10vk.htm

No unit beside its balance sheet. Its common stock, 46,684,700 shares at $0.01 par, is printed as 466,847. So it prints whole dollars.

| Figure | As read | Now | The page prints | On its line | Match |
|---|---|---|---|---|---|
| cash | 53,339,326,000 | 53,339,326 | 53,339,326 | Cash and cash equivalents | yes |
| total_assets | 155,092,142,000 | 155,092,142 | 155,092,142 | The assets' total, a line with no name | yes |
| retained_earnings | -29,834,956,000 | -29,834,956 | (29,834,956) | Accumulated deficit | yes |

## Left as read

These four pages were opened the same way on 2026-12-30. The rule leaves each as the reader read it.

- Laureate Education, 0001104659-07-015586, 2006-12-31: misread, and still to fix. The reader took a note's table of
  what an accounting change added, "Increase (decrease) to", for the balance sheet: total assets of 5,820 thousand.
  The page's balance sheet prints total assets of 2,203,013 thousand. A thousand times bigger, 5,820 is still more
  than twice the company's size, so the rule leaves it.
  https://www.sec.gov/Archives/edgar/data/912766/000110465907015586/a07-5495_110k.htm
- Arrow Resources, 0001144204-09-060994, 2009-09-30: right as printed. Total assets of $25,111, all cash, beside total
  liabilities of 16,841,632. Its common stock, 666,852,244 shares at $0.00001 par, is printed as 6,669: whole dollars.
  https://www.sec.gov/Archives/edgar/data/795255/000114420409060994/v167112_10q.htm
- Arrow Resources, 0001144204-10-061915, 2010-09-30: right as printed. Total assets of $806, all cash, beside total
  liabilities of 23,718,906.
  https://www.sec.gov/Archives/edgar/data/795255/000114420410061915/v203189_10q.htm
- Oiltanking Partners, 0000950123-11-078705, 2011-06-30: right as printed. "(In thousands)" over the balance sheet,
  and total assets of $245: a new company's page, before its assets came in.
  https://www.sec.gov/Archives/edgar/data/1516007/000095012311078705/h84242e10vq.htm

## Not checked here

The rule moves only the balance sheet, and only the balance sheets were read for this check. The first check found
that on five of the nine pages another statement, or a share count, is still read in the wrong unit: ARC's income and
cash flow statements, Arcadia's and Gas Natural's cash flow statements, Force Protection's income and cash flow
statements, and Nevada Gold's net income and share counts. They are what is left of #283.
