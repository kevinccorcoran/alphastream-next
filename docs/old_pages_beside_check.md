# Balance sheets read in the unit of the company's others, checked (#283)

The question: on every old report page whose balance sheet the clean layer now reads in another unit than the reader
did, is that the unit the page prints?

Checked on 2026-12-29, on production's copy of 28 December 2026.

## The rule

A page's balance sheet is held against the company's nearest figures before it and after it, each within 400 days, from
its other pages and the SEC's tables (`clean._sheet_units`). It is read a thousand or a million times bigger or smaller
when its total assets are off by that much on both sides, and at least four in five of its lines are too. Three lines
at least must have a figure on both sides. Only its balance sheet moves: not its share counts, nor its other statements.

## The pages

The rule changes nine pages at eight companies, of all the pages the clean layer reads. The last column says what shows
the unit, beside the figures before and after it.

| Company | Page | Day | Total assets as read | Total assets now | What shows it |
|---|---|---|---|---|---|
| ARC Document Solutions | 0000950123-11-047305 | 2011-03-31 | 569,594 | 569,594,000 | The SEC's tables give its cash for that day: 22,672,000. Its goodwill, 294,759, is December's 294,759,000 |
| Arcadia Resources | 0000950124-07-000869 | 2006-12-31 | 126,160,698,000 | 126,160,698 | Size alone: 109,537,747 before it and 117,227,773 after it, and all eight lines agree |
| Dana | 0000950152-08-003869 | 2008-03-31 | 7,703 | 7,703,000,000 | A web search's extract of the report gives its cash as 1,283 million |
| Force Protection | 0001104659-06-035077 | 2006-03-31 | 44,118,817,000 | 44,118,817 | A web search's extract of the report gives total assets of $44,118,817 |
| Gas Natural | 0000950123-11-032614 | 2010-12-31 | 137,727,936,000 | 137,727,936 | The SEC's tables give total assets for that day: 137,727,936 |
| Nevada Gold & Casinos | 0001144204-06-030398 | 2006-04-30 | 88,143,090,000 | 88,143,090 | A web search's extract of the report gives $88,143,090. Its goodwill is July's 5,462,918 |
| Thor Industries | 0000950152-06-009638 | 2006-10-31 | 971,086 | 971,086,000 | Its goodwill, 165,663, is January's 165,663,000 |
| Thor Industries | 0000950123-09-066895 | 2009-10-31 | 979,120 | 979,120,000 | The SEC's tables give its cash for that day: 223,202,000 |
| lululemon | 0000909567-08-000415 | 2008-02-03 | 155,092,142,000 | 155,092,142 | A web search's extract of its results release gives 155,092 thousand |

The printed pages themselves were not opened for this check. Arcadia's is the one page shown by size alone.

## Left as read

- Laureate Education, 0001104659-07-015586, 2006-12-31: another table is read as its balance sheet, one of
  restatements. A thousand times bigger it is still more than twice the company's size, so the rule leaves it.
- Arrow Resources, 0001144204-09-060994 and 0001144204-10-061915: right as printed. Its cash moved, its equity did not.
- Oiltanking Partners, 0000950123-11-078705: right as printed. A new company's page, before its assets came in.
