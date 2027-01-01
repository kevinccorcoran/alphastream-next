"""The clean layer: one row per company, per quarter, per version, built from the raw SEC tables.

Each version is what was known about that quarter at the moment it went public (public_at, the SEC's
acceptance time). A later filing that changes any number adds a version, so the model can use the
version that was public on its decision date. Rules built in:
  - a report whose figures the SEC's tables hold none of is read from its own data file, when it came with one
    (raw.sec_file_facts): Clorox's annual report of August 2026 is one. Only the period the report covers is read,
    ending on its own date: its earlier years stay as the reports that gave them before. A report the tables hold any
    figure of is read from the tables alone, but for its retained earnings under a name of the company's own where its
    balance sheet there gives none: Microsoft's reports from December 2010 to June 2012 gave its retained deficit only
    so. That line is read from the report's data file, on its own date, only where it is the one such line the file
    gives that day (own_retained). And for its weighted average share counts under names of the company's own where
    its statements give an EPS and no count: Hudson Pacific's 10-Q for its quarter to June 2013 gave its count only
    so. Such a count is read from the report's data file only where net income over it gives the report's EPS
    (own_shares)
  - a 10-K or 10-Q from before a company's first report with figures in the SEC's tables is read from its printed
    page (raw.sec_old_page_figures, src/engine/old_pages.py): fourteen core figures, such as revenue, net income and
    total assets, and the other lines of its income statement, balance sheet and cash flow statement, such as cost of
    revenue, inventory and capital spending (PAGE_LINES), for the period it covers. A 10-Q's cash flow statement is read
    only over its year so far, all it gives. A page only fills: its figure, and any worked out from it, stands only
    where the build from the filings alone has none at that moment, from the page's acceptance time until a filing
    first gives that figure for that quarter, or one it is worked out from (PAGE_GIVES_WAY). Everything the filings
    give reads as it does without the pages. A flow's
    period starts the day after the company's period end nearest its length before its end, so a fourth quarter is
    the year less the nine months of the third quarter's page. A page counts as no filed statement: it is read for a
    few lines only. Not read: a page filed under two companies, whose first statements are one company's, a page from
    before the company changed its name or stopped being a shell, by its first data file: its later reports may give
    another company's history, unless they repeat the figures from before the new name (NEW_NAME_REPEATS), and a figure
    its own page shows misread (_page_misreads)
  - a report filed by a parent together with its subsidiaries is read under the company that holds the figures of
    most of the reports they file together (JOINT_USUAL): from July 2026 the SEC put several parents' figures under
    a subsidiary, so Duke Energy's quarters to June and September 2026 sat under Duke Energy Progress. A co-filer
    outside the pool gives its figures to the member that holds most of the joint reports it files, over all of
    them: FirstEnergy's quarter to September 2026 sat under FirstEnergy Pennsylvania Electric, which first filed with
    it that quarter. A joint report's figures never go to a company outside the pool, and those that stay under one
    are not read, nor its own data file's figures under one
  - each report is dated by the day its own figures end. The SEC's index gives most reports that day, but some the
    day they were signed or a slip: Kadant's third quarter report of 2011 is indexed 2011-10-26, while its figures
    end 2011-10-01. A report dated on a day no figure of the company ends takes the last day of the period it covers,
    at most a quarter back and never a day another report holds: a few reports carry only the quarter before's figures
  - a quarter no report is dated on still gets its row where it lies whole quarters from the company's rows before and
    after it, and reports give one of its LATER_FIGURES or the totals it is worked out from (_later_quarters): Super
    Micro filed no reports for its fiscal 2018, and its reports of December 2019 give all four quarters. Each figure
    is public when the last report behind it was, often more than a year late. Where those reports give one two ways
    that disagree, the quarter's own figure and the year so far less the months before, it stays blank (disagreed)
  - a flow is kept when it spans one to four whole quarters, within 20 days. A nine months of 36 weeks counts as
    three: PepsiCo's and Costco's years are three 12 week quarters and one of 16, 23 days short of whole quarters
  - each number uses the highest priority name its filing reported (CONCEPTS). A name joined by +
    is the sum of its parts, for a filing that reports every part. Once a report gives a period's net income under its
    best name, the owners' share, a later report's other name never replaces it (BEST_NAME_STAYS): Walmart's later
    reports gave its quarter to April 2023 only as the whole group's profit
  - a quarter is read under the same name as its year so far (_one_name). A filed quarter under a lesser name gives way
    to the year so far less the months before where they disagree (HELD_TO_YEAR_SO_FAR): Bristol-Myers' note on the
    depreciation of property gave 166 million for its quarter to September 2024, where its cash flow statement comes to
    2,592. And a quarter worked out from two names takes both figures under one where a filing gives it so
    under a name as good (MONTHS_RENAMED, YEAR_RENAMED): Ark Restaurants' year to September 2014 comes from its cash flow statement, as its
    nine months do, not from a note
  - a stand-in name may hold only part of the number (STAND_INS). A company's stand-in is used only when
    it agrees with the total that company filed beside it, or when it never gave the two in one filing for the same
    date. Each such judgement counts only the filings public by then (#120): a later filing that changes it changes
    the number from the moment it went public, so a figure the judgement drops is emptied then, and one it takes in
    is read from then. A version before it stays as it was. A stand-in of a number in FILLS_ONLY, or one named in
    FILLS_ONLY_NAMES, only fills a date its own names
    have not given, and only above zero, or below for a per share figure, which a loss puts there. So does a revenue stand-in a company's total dropped, when it came within 2%
    of that total nearly always (NEAR_TOLERANCE): Quidel and Tredegar gave some quarters' sales only under it. Such a
    stand-in also fills a quarter where it agreed with the total within 1% on every date giving both within a year of
    it (NEARBY_DAYS), and there is one, unless the year's four quarters, each filed on its own, miss the company's own
    year by more than 1%: Bassett Furniture gave its quarters of 2013 only as sales of goods. For a
    per share figure only a period as long counts as given (FILLS_BY_LENGTH): Mammoth Energy's annual reports give the
    year per share and the fourth quarter per unit, and the year leaves the quarter to fill. A stand-in in SHOWN,
    such as debt's other names or revenue's other industry names, is read only at a company that gave it beside its
    own figure and agreed within 1%, and only where its filing gives no other such name with another figure for the
    period: two lines are two parts, such as notes beside loans. A balance's like name, such as a utility's net
    equipment, is read the same way once it has agreed at least twice, beside the company's own figure for the same
    date in any filing, from when both were public (LIKE_NAMES). It only fills a blank: never a date another of the
    number's names gave by then, nor one an old report's page gives (paged_dates). For current debt only the names
    the company reads at that moment count as a second part (PARTS_READ_ONLY). One in EVERYWHERE, the average count
    for basic and diluted at once, is read at every company, as the EPS for both at once is. It too only fills a date,
    and is never read from a filing that shows it is no such figure: another figure than the company's own counts for
    the same quarters, or on another share basis
  - flows are single quarters: Q4 is the full year minus nine months, and year to date figures,
    as cash flow is reported, become single quarters by subtracting the period before. A company that gives its
    first three quarters one by one, or its six months and third quarter, and no nine months gets nine months worked
    out from them, as each was known then, so its fourth quarter is the year less its three quarters. Such a quarter
    stays blank when it comes out below zero on a number that never is (NEVER_NEGATIVE): in the copy of 2026-12-22
    351 quarters are filled this way and 28 stay blank. On a cash flow line (CASH_FLOW_LINES) such nine months stands
    only where a nine months the company filed itself agrees with it, as 14 of 75 did in that copy: Aspen's quarterly
    reports tagged year to date figures as single quarters, which put its fourth quarter to June 2024 at 91.1 million
    where its reports imply 154.9 million. A figure restated in a later year's report, paired with one
    as first filed, never makes a cost negative (NEVER_NEGATIVE): HP's fiscal 2014 year, restated two years on after
    the split, minus its nine months as first filed gave -26.4 billion. Such a quarter keeps the value it had
  - six or nine months of buybacks, dividends or income tax whose months before no filing gives take the quarters
    before them, as each was known then. A quarter before whose own report filed the line's
    statement, with its anchor (ANCHORS), but left the line out counts as nothing: cash from operations for the cash
    flow, net income for the income statement. Boston Scientific's report for its first quarter of 2026 filed its
    cash flow with no buybacks, so its second quarter is its six months' 2.0 billion. A later report's columns for
    that quarter never stand in for its own (OWN_REPORT_DAYS): CBIZ's own report for its first quarter of 2026 is
    blank in the SEC's tables, and counts once its own data file is read. The quarter stays blank while a report before
    it is missing or blank, and the quarter before never takes a figure from it
  - a filing can give one quarter twice, with different starts and figures: net income from 1 July and from 2 July.
    The one that starts the day after the company's previous quarter ended, as known then, is read. Else the one
    nearest a quarter long. Two filings that went public at the same moment give the higher accession number's
    figure. So every rebuild of the same data reads the same figures
  - revenue worked out below zero stays only when the company's own figures confirm it, as Arvinas's put its
    fourth quarter of 2023 at -43.1 million. Otherwise it is worked out again from the largest figure each
    report gives: BNSF's annual reports file Revenues as about 100 million beside the full 23 billion under
    another name. Otherwise the quarter keeps the value it had, as HP's does
  - revenue below zero beside the same figure above zero is a slipped sign, as in ARKO's 2023 reports. Revenue below
    zero under a name that is only a part for the company, as Mohawk's Revenues beside its sales of goods, gives way
    to the largest figure the report gives. And a filed quarter below zero that mirrors what the year so far gives
    takes the year's: Uni-Pixel's annual reports gave its quarters below zero, its year so far the same above zero.
    A filed quarter above zero stays, as Movado's did when its year so far mirrored it, unless the year so far is
    itself below zero: Plug Power's first annual report for 2020 gave its fourth quarter as 309 million, its year as
    -93 million and its nine months as 216 million
  - a filing that gives a period's revenue and every cost below zero has turned its signs, as Genta's quarterly reports
    and one each of L3's and lululemon's did. Its revenue, costs, gross profit and operating income are turned back.
    Its profit below operating income is not read, since its sign cannot be told: lululemon's gave net income both ways
  - an annual report can give its quarters under the wrong year's dates: AT&T's for 2019 gave its 2018 quarters as
    2017's, and Amazon's for 2012 swapped its two years. When two or more of a report's quarters match no quarterly
    report's figure for that quarter, but match one for the same quarter a year later or a year before, the report's
    single quarters are not read, by every number. A report that dates them a year early still gives its own last
    quarter rightly, so that one is read
  - a figure that cannot be right is dealt with before the quarters are built (src/engine/checks.py): one whose
    own report's cash totals add up only with its sign turned, one filed again with its sign turned or a thousand
    times off, one far above the company's assets, a quarter that is the year so far, or a zero over a figure. Each
    one is kept in clean.bad_figures, with its kind and what is done with it. A sign its own report shows is turned
    back, as PVH's cash from operations for the nine months to October 2021 is. A copy that is plainly the wrong one
    is left out. A figure no report can settle is emptied from then on, and so is each quarter worked out from it. A
    quarter filed again with its sign turned is worked out from the year so far, as Interpublic's fourth quarter
    of 2016 comes to 317.6 million: its report for 2016 gave it as -336.9 million, the next year's as 336.9 million
  - once the quarters are built, the checks on the numbers (src/engine/faulty.py) empty each figure they find wrong
    from the version it went public in, or correct it where the company's own figures show how far off it is, as a
    share count in thousands read as shares, and keep every faulty figure in clean.faulty_records
  - an average share count does not add up across quarters, but the count times the days it spans does. A quarter no
    filing gives its own count for, as a fourth quarter after an annual report, takes its year so far's count times
    its days, less the months before's, over its own days: Apple's annual reports give no quarter to September. Its
    EPS is its net income over that count. A diluted count is worked out the same way, but in a quarter with a loss it
    is the quarter's basic count: such a quarter counts no options, while its year so far may, so the year less its
    quarters would give it options it never counted. The months before are their own figure, or each quarter
    before's, and the quarter stays blank while one is missing. A count is read only from its own year's reports,
    since a later year's restate it for a split. A basic count no report of its own year gives is read from the first
    later year's that do, and its months before from a start a few days off the year's (NEAR_START). One worked out
    more than AVERAGE_STEP away from the months before's stays blank: a split or a new share basis between them, as
    Apple's 4 for 1 split of August 2020 put its year on the new basis and its quarters on the old. A basic count whose
    year so far is within AVERAGE_STEP is kept, though, when it lies between the shares outstanding at the quarter's
    start and end (OUTSTANDING_MARGIN): many new shares in the quarter, on one basis. A count read from a later year,
    from a start off the year's or kept between the shares outstanding gets no EPS and gives no diluted count: they
    matched the company's own too rarely
  - a re-reported number that did not change is not a new version
  - each figure in dollars has a twin beside it (revenue_real), at the prices of one fixed month, August 2012
    (price_index.BASE_OF), so old dollars and new are the same size and past twins never move. A quarter's
    flows count at its three months' average prices, a balance at its last month's. A quarter ending in a month's
    first week takes the month before as its last. A month's prices come out during the next month, and a report out
    in that next month is first used at its end, a decision date, when they are out. So a report out before its
    quarter's last month ended has no twin, nor one whose prices are not out yet: its twin comes with them
The build ends with clean.fundamentals_trailing, the twelve months ending at each quarter, with the same rows and
columns (trailing.py)."""

import duckdb

from . import bars, checks, data_files, faulty, old_pages, pool, price_index, prices, sec, targets, trailing


def _gaap(*tags):
    return [f"us-gaap:{t}" for t in tags]


# concept: (flow over a period, average over a period, or stock at a date; unit; names in priority order).
# A name joined by + is the sum of its parts, taken when a filing reports all of them.
# The order is the statements' order, and the order of the columns in clean.fundamentals
CONCEPTS = {
    # Income statement
    "revenue": (
        "flow",
        "USD",
        _gaap(
            "Revenues",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "SalesRevenueNet",
            "RevenuesNetOfInterestExpense",
        ),
    ),
    "cost_of_revenue": (
        "flow",
        "USD",
        _gaap("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"),
    ),
    "gross_profit": ("flow", "USD", _gaap("GrossProfit")),
    "research_and_development": (
        "flow",
        "USD",
        _gaap("ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"),
    ),
    "selling_general_admin": ("flow", "USD", _gaap("SellingGeneralAndAdministrativeExpense")),
    "operating_expenses": ("flow", "USD", _gaap("OperatingExpenses")),
    "operating_income": ("flow", "USD", _gaap("OperatingIncomeLoss")),
    "interest_expense": ("flow", "USD", _gaap("InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt")),
    "pretax_income": (
        "flow",
        "USD",
        _gaap(
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        ),
    ),
    "income_tax": ("flow", "USD", _gaap("IncomeTaxExpenseBenefit")),
    "net_income": (
        "flow",
        "USD",
        _gaap("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"),
    ),
    "eps_basic": ("average", "USD/shares", _gaap("EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted")),
    "eps_diluted": ("average", "USD/shares", _gaap("EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted")),
    "shares_basic_average": ("average", "shares", _gaap("WeightedAverageNumberOfSharesOutstandingBasic")),
    "shares_diluted_average": ("average", "shares", _gaap("WeightedAverageNumberOfDilutedSharesOutstanding")),
    # Cash flow statement
    "operating_cash_flow": (
        "flow",
        "USD",
        _gaap(
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        ),
    ),
    "depreciation_amortization": (
        "flow",
        "USD",
        _gaap(
            "DepreciationDepletionAndAmortization",
            "DepreciationAndAmortization",
            "DepreciationAmortizationAndAccretionNet",
            "Depreciation",
        ),
    ),
    "stock_compensation": ("flow", "USD", _gaap("ShareBasedCompensation", "AllocatedShareBasedCompensationExpense")),
    # Capital spending. When a filing has neither of the usual two names, it takes the one that filing uses for the
    # same spending: Verizon's other productive assets, an oil company's oil and gas properties, a landlord's
    # capital improvements
    "capex": (
        "flow",
        "USD",
        _gaap(
            "PaymentsToAcquirePropertyPlantAndEquipment",
            "PaymentsToAcquireProductiveAssets",
            "PaymentsToAcquireOtherProductiveAssets",
            "PaymentsToAcquireOtherPropertyPlantAndEquipment",
            "PaymentsToAcquireMachineryAndEquipment",
            "PaymentsToExploreAndDevelopOilAndGasProperties",
            "PaymentsToAcquireOilAndGasPropertyAndEquipment",
            "PaymentsToAcquireOilAndGasProperty",
            "PaymentsForCapitalImprovements",
        ),
    ),
    "investing_cash_flow": (
        "flow",
        "USD",
        _gaap(
            "NetCashProvidedByUsedInInvestingActivities",
            "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations",
        ),
    ),
    "financing_cash_flow": (
        "flow",
        "USD",
        _gaap(
            "NetCashProvidedByUsedInFinancingActivities",
            "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
        ),
    ),
    "dividends_paid": ("flow", "USD", _gaap("PaymentsOfDividends", "PaymentsOfDividendsCommonStock")),
    "buybacks": ("flow", "USD", _gaap("PaymentsForRepurchaseOfCommonStock")),
    # Balance sheet
    "cash": (
        "stock",
        "USD",
        _gaap(
            "CashAndCashEquivalentsAtCarryingValue",
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
            "Cash",
        ),
    ),
    "short_term_investments": (
        "stock",
        "USD",
        _gaap("ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"),
    ),
    "receivables": ("stock", "USD", _gaap("AccountsReceivableNetCurrent", "ReceivablesNetCurrent")),
    "inventory": ("stock", "USD", _gaap("InventoryNet")),
    "current_assets": ("stock", "USD", _gaap("AssetsCurrent")),
    "property_plant_equipment": ("stock", "USD", _gaap("PropertyPlantAndEquipmentNet")),
    "goodwill": ("stock", "USD", _gaap("Goodwill")),
    "intangibles": ("stock", "USD", _gaap("IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet")),
    "total_assets": ("stock", "USD", _gaap("Assets")),
    "accounts_payable": ("stock", "USD", _gaap("AccountsPayableCurrent")),
    # companies report their debt under different names. Each column takes the first one the filing has
    "current_debt": ("stock", "USD", _gaap("DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings")),
    "current_liabilities": ("stock", "USD", _gaap("LiabilitiesCurrent")),
    "long_term_debt": (
        "stock",
        "USD",
        _gaap("LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"),
    ),
    "total_liabilities": ("stock", "USD", _gaap("Liabilities")),
    "retained_earnings": ("stock", "USD", _gaap("RetainedEarningsAccumulatedDeficit")),
    "equity": (
        "stock",
        "USD",
        _gaap("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
    ),
    # the cover page count is dated after the quarter, so it is filed under the quarter its filing reports
    "shares": ("stock", "shares", _gaap("CommonStockSharesOutstanding") + ["dei:EntityCommonStockSharesOutstanding"]),
}
# Total liabilities worked out where a company gives no total (DERIVED): its balance sheet's bottom line,
# LiabilitiesAndStockholdersEquity, less the first of these sets of lines under its liabilities that the filing gives
# in full. Equity with its minority interests first, then equity and minority interests apart, each less temporary
# equity where filed. Tested 2026-12-01 on the filing dates of the pool's companies: it agreed within 1% with the
# total filed beside it on 96% of 360,691 dates, and it gives 111,125 dates the total left empty. Like a stand-in, a
# company keeps it only where it agreed with its own total (STAND_IN_AGREEMENT) or never gave both
LIABILITIES_AND_EQUITY = "LiabilitiesAndStockholdersEquity"
EQUITY_LINES = [
    [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
    ],
    [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "TemporaryEquityCarryingAmountAttributableToParent",
    ],
    [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "RedeemableNoncontrollingInterestEquityCarryingAmount",
    ],
    ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    ["StockholdersEquity", "MinorityInterest", "TemporaryEquityCarryingAmountAttributableToParent"],
    ["StockholdersEquity", "MinorityInterest"],
    ["StockholdersEquity", "TemporaryEquityCarryingAmountAttributableToParent"],
    ["StockholdersEquity"],
]
# A partnership's names for its per share figures, per unit
PER_UNIT = {
    "eps_basic": "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax",
    "eps_diluted": "NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
    "shares_basic_average": "WeightedAverageLimitedPartnershipUnitsOutstanding",
}
# A partnership's other names for its EPS per unit, each for basic or diluted or both at once (#323): Natural Resource
# Partners gives its quarter to September 2013 only so
PER_UNIT_OTHER = {
    "eps_basic": (
        "NetIncomeLossPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasicAndDiluted",
        "NetIncomeLossPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasic",
    ),
    "eps_diluted": (
        "NetIncomeLossPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasicAndDiluted",
        "NetIncomeLossPerOutstandingLimitedPartnershipUnitDiluted",
    ),
}
# EPS from continuing operations, per share or per unit, each for basic or diluted or both at once (#323). A company
# with no business sold, closed or up for sale gives its EPS so: VeriSign's 10-Q for its quarter to June 2020 gives
# 1.32 only under these names. So each is read only for a period its filing shows no such business in
CONTINUING = {
    "eps_basic": (
        "IncomeLossFromContinuingOperationsPerBasicShare",
        "IncomeLossFromContinuingOperationsPerBasicAndDilutedShare",
        "IncomeLossFromContinuingOperationsPerOutstandingLimitedPartnershipUnitBasicNetOfTax",
        "IncomeLossFromContinuingOperationsPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasic",
        "IncomeLossFromContinuingOperationsPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasicAndDiluted",
    ),
    "eps_diluted": (
        "IncomeLossFromContinuingOperationsPerDilutedShare",
        "IncomeLossFromContinuingOperationsPerBasicAndDilutedShare",
        "IncomeLossFromContinuingOperationsNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
        "IncomeLossFromContinuingOperationsPerOutstandingLimitedPartnershipUnitDiluted",
        "IncomeLossFromContinuingOperationsPerOutstandingLimitedPartnershipAndGeneralPartnershipUnitBasicAndDiluted",
    ),
}
# Each of those, CONTINUING's and PER_UNIT_OTHER's, is read only for a period its filing prints: one ending on its
# report date, or a year or two before. And only where its filing gives, for the same period, net income over an
# average count with its sign, within half to twice its size (EPS_SPAN). The first test of #323 found Orexigen's 10-Q
# to March 2012 giving its quarter to December 2011, which it prints nowhere, Brainstorm's loss filed as 0.12 and
# SecureWorks' (0.02) filed as -20 (docs/continuing_eps_test.md)
EPS_SPAN = 2
EPS_INCOME = ("NetIncomeLossAvailableToCommonStockholdersBasic", "NetIncomeLoss", "ProfitLoss")  # in that order
EPS_COUNT = (  # in that order
    "WeightedAverageNumberOfSharesOutstandingBasic",
    "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
    "WeightedAverageLimitedPartnershipUnitsOutstanding",
)
# The average share count filed for basic and diluted at once, by a company whose two counts are the same, as a loss
# makes them. Graded 2026-12-23 on the copy beside each company's own count for the same period in the same filing:
# within 1% of the basic count on 13,713 of the 15,514 periods giving both (88%), and of the diluted on 12,046 of
# 14,281 (84%). 757 of the 964 companies giving both agreed on 90% of them for basic, 680 of 944 for diluted. It is
# read at every company all the same, as the EPS for basic and diluted at once is (EVERYWHERE), chosen 2026-12-23
BASIC_AND_DILUTED = "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"
# Revenue's other names: eight an industry files, and two a segment note gives. Graded 2026-12-23 on the copy beside
# each company's own total for the same period in the same filing, that total above zero: the industry names came
# within 1% on 0.1% to 23% of those periods, so they are mostly a part, such as gas sales beside the whole. The segment
# note's consolidated revenue came within 1% on 40 of 43, its revenue from outside customers on 33 of 52. So a company
# reads one only once it has shown it agrees (SHOWN), as 58 companies did for at least one name
REVENUE_SHOWN = (
    "ContractsRevenue",
    "OilAndGasSalesRevenue",
    "RegulatedOperatingRevenueGas",
    "UnregulatedOperatingRevenue",
    "HealthCareOrganizationRevenue",
    "RealEstateRevenueNet",
    "NaturalGasProductionRevenue",
    "RegulatedOperatingRevenue",
    "SegmentReportingEntityConsolidatedRevenue",
    "EntityWideInformationRevenueFromExternalCustomerAmount",
)
# Debt filed under other names: the part due within a year, and the rest. One name holds a company's whole debt of its
# kind, and only a part of another's, such as notes beside loans. Graded 2026-12-23 on the copy, beside each company's
# own figure for the same date in the same filing: none came within 1% on half of those dates, from 0% to 47%. So a
# company reads one only once it has shown it agrees (SHOWN), as 891 companies did for at least one name. Oracle's
# quarterly reports give its debt only as notes, and its annual reports its own figure for the part due within a year
# beside them, so its quarters get that part. A name for both parts at once, such as all notes payable, is not read:
# it holds the part due within a year, which would then be counted twice
CURRENT_DEBT = (
    "LongTermDebtAndCapitalLeaseObligationsCurrent",
    "NotesPayableCurrent",
    "LinesOfCreditCurrent",
    "ConvertibleNotesPayableCurrent",
    "NotesPayableRelatedPartiesClassifiedCurrent",
    "LoansPayableCurrent",
    "ConvertibleDebtCurrent",
    "SecuredDebtCurrent",
    "ShortTermBankLoansAndNotesPayable",
    "OtherLongTermDebtCurrent",
    "OtherNotesPayableCurrent",
    "LoansPayableToBankCurrent",
    "NotesAndLoansPayableCurrent",
    "OtherShortTermBorrowings",
    "CommercialPaper",
    "SeniorNotesCurrent",
    "NotesPayableToBankCurrent",
    "UnsecuredDebtCurrent",
    "OtherLoansPayableCurrent",
    "ShortTermNonBankLoansAndNotesPayable",
    "CommercialPaperAtCarryingValue",
    "ConvertibleSubordinatedDebtCurrent",
    "NotesPayableRelatedPartiesCurrent",
    "SubordinatedDebtCurrent",
    "LongTermCommercialPaperCurrent",
)
NONCURRENT_DEBT = (
    "LongTermNotesPayable",
    "LongTermLineOfCredit",
    "ConvertibleDebtNoncurrent",
    "ConvertibleLongTermNotesPayable",
    "LongTermLoansPayable",
    "NotesPayableRelatedPartiesNoncurrent",
    "OtherLongTermDebtNoncurrent",
    "SecuredLongTermDebt",
    "UnsecuredLongTermDebt",
    "LongTermNotesAndLoans",
    "LongTermLoansFromBank",
    "OtherLongTermNotesPayable",
    "NotesPayableToBankNoncurrent",
    "ConvertibleSubordinatedDebtNoncurrent",
    "OtherLoansPayableLongTerm",
    "SubordinatedLongTermDebt",
    "SeniorLongTermNotes",
    "JuniorSubordinatedLongTermNotes",
    "ConstructionLoanNoncurrent",
    "CommercialPaperNoncurrent",
)
# Stand-ins: names that hold the number for some companies and only part of it for others. Each was tested against
# the totals companies filed beside it in the same filing for the same date (2026-11-21 and 2026-11-30). A company
# keeps one only where it agreed (STAND_IN_AGREEMENT), or where it never gave the two in one filing for the same date.
# That is decided from its filings public by then: a later filing that changes it changes the number from the moment
# it went public, and a version before it stays as it was (#120). They rank after the concept's own names, except that
# a sum ranks above any of its parts.
STAND_INS = {
    # The names before 2018 for sales of goods and of services. Handy & Harman filed only sales of goods, 2010 to 2017.
    # Then an industry's own names for its whole revenue: a utility's operating revenue, which is all DTE Energy files,
    # an oil company's oil and gas revenue, a miner's mineral sales and an electric utility's revenue. Tested
    # 2026-12-22 on the dates they would fill, against what the filing's costs and operating income add up to: each
    # came out smaller, so a part, about as rarely as revenue's own names do (3 to 11%): 0%, 9%, 0.4% and 9%. Too often
    # a part to read like them: contracts 15%, real estate 16%, health care 17%, oil and gas sales 25%, regulated
    # operating revenue 72%. Those are read only where a company has shown they agree (REVENUE_SHOWN). Beside a total
    # under revenue's own names the four agree on 61%, 22%, 32% and 15% of dates: a filing that gives both often holds
    # the industry line as a part, and the company test drops it there. A shipping company's marine services, which
    # are all GulfMark Offshore files, graded the same way 2026-12-26 on the copy: they would fill only GulfMark's
    # dates, and came out smaller 0 times of the 102 its filings give costs and operating income, within 1% 101 times.
    # Beside a total under revenue's own names they agree 3 times of 10, at the two companies giving both: Antero
    # Midstream holds them as a part. A pipeline's regulated revenue is not read: the only filings it would fill, TC
    # Pipelines', give no operating income, so it could not be graded
    "revenue": _gaap(
        "SalesRevenueGoodsNet+SalesRevenueServicesNet",
        "SalesRevenueGoodsNet",
        "SalesRevenueServicesNet",
        "RegulatedAndUnregulatedOperatingRevenue",
        "OilAndGasRevenue",
        "RevenueMineralSales",
        "ElectricUtilityRevenue",
        "MarineServicesRevenue",
        *REVENUE_SHOWN,
    ),
    "cost_of_revenue": _gaap("CostOfGoodsSold+CostOfServices"),
    "research_and_development": _gaap("ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost"),
    # many companies file selling and admin costs as two lines with no total
    "selling_general_admin": _gaap(
        "SellingAndMarketingExpense+GeneralAndAdministrativeExpense", "SellingExpense+GeneralAndAdministrativeExpense"
    ),
    "income_tax": _gaap("IncomeTaxExpenseBenefitContinuingOperations"),
    # A partnership's earnings and average units per unit, which it files in place of per share: Enterprise Products
    # Partners files only them. Tested 2026-12-22 on the copy, on the quarters giving both: within 1% of basic
    # earnings per share on 147 of 155, of diluted on 111 of 118, and of basic average shares on 114 of 124
    # Then its other names per unit, and EPS from continuing operations, read only where no business was sold (#323)
    "eps_basic": _gaap(PER_UNIT["eps_basic"], *PER_UNIT_OTHER["eps_basic"], *CONTINUING["eps_basic"]),
    "eps_diluted": _gaap(PER_UNIT["eps_diluted"], *PER_UNIT_OTHER["eps_diluted"], *CONTINUING["eps_diluted"]),
    # and the average count for basic and diluted at once, read at every company (EVERYWHERE)
    "shares_basic_average": _gaap(BASIC_AND_DILUTED, PER_UNIT["shares_basic_average"]),
    "shares_diluted_average": _gaap(BASIC_AND_DILUTED),
    # The dividends paid to ordinary shareholders: Johnson & Johnson files the dividends it pays only under it, from
    # 2007 on. Graded 2026-12-23 on the copy beside the two names read before it: within 1% on 652 of the 940 dates
    # giving both (69%), and on 90% of its dates at 30 of the 56 companies giving both. So it only fills a date
    "dividends_paid": _gaap("PaymentsOfOrdinaryDividends"),
    # the name before 2018 for available-for-sale securities held as current assets, replaced by the debt-only name.
    # Apple filed it for most quarters from 2008 to its 2018 annual report. Tested 2026-11-30: it agreed with the
    # total beside it on half the filing dates giving both, so it only fills a date (FILLS_ONLY)
    "short_term_investments": _gaap("AvailableForSaleSecuritiesCurrent"),
    "receivables": _gaap("AccountsReceivableNet"),
    # An airline's fuel, parts and supplies, all the inventory Delta, American and SkyWest file. Graded 2026-12-26 on
    # the copy beside companies' own inventory in the same filing: within 1% 20 times of 26 (77%), all 20 at
    # StandardAero and Enlightify. The misses were Neonode's, whose touch sensors are no airline's, and United's, whose
    # 10-K for 2015 gave its own inventory as 7 million beside 738 million under this name: the company test drops it
    # at both. Short of 90%, it is read on Kevin's choice of 2026-12-26, and only fills a date (FILLS_ONLY_NAMES)
    "inventory": _gaap("AirlineRelatedInventoryNet"),
    # the name since 2019 when the equipment line includes finance leases
    "property_plant_equipment": _gaap(
        "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"
    ),
    "intangibles": _gaap("OtherIntangibleAssetsNet"),
    # The balance sheet's bottom line, which always equals total assets: CPS Technologies and Fonar file only it.
    # Tested 2026-12-22 on the copy: it agreed within 1% with total assets on 235,876 of the 237,061 dates giving both
    "total_assets": _gaap(LIABILITIES_AND_EQUITY),
    # debt's other names, read only where a company has shown they agree (SHOWN)
    "current_debt": _gaap(*CURRENT_DEBT),
    "long_term_debt": _gaap(*NONCURRENT_DEBT),
}
# Like names (faulty.SIMILAR_NAMES) for a balance that hold the whole figure at some companies and another line at
# most. Over all companies each came within 1% of the figure beside it too rarely to read: a utility's net equipment
# on 20% of 1,289 dates (2026-12-27). At NiSource it agreed on 17 of 18. So a company reads one as SHOWN's are read,
# once it has shown it agrees, and only from LIKE_AGREED dates on. Its own figure for the same date counts in any
# filing, from when both were public: NiSource's 10-Ks give both names, its 10-Qs only the utility's. Each names the
# whole figure. A flow's like name, as costs and expenses or interest and debt expense, is left to a look: its
# quarter is often worked out from the year so far, and one figure in ten that costs and expenses or a cost before
# depreciation gave was off its statement's totals. So is a name for a part, such as finished goods, and three the
# owner decides (#315). A like name only fills a blank. It never changes or empties a figure that stands: not one
# another of the number's names gave, nor a page's. Vitro Biopharma's page for October 2010 printed its payables,
# 44,429. A later annual report gave 23,031 under a like name, and the related parties' 21,398 apart
LIKE_NAMES = {
    "receivables": _gaap("AccountsAndOtherReceivablesNetCurrent"),
    "inventory": _gaap("RetailRelatedInventoryMerchandise", "PublicUtilitiesInventory"),
    "property_plant_equipment": _gaap("PublicUtilitiesPropertyPlantAndEquipmentNet"),
    "accounts_payable": _gaap("AccountsPayableCurrentAndNoncurrent", "AccountsPayable"),
}
STAND_INS |= {concept: [*STAND_INS.get(concept, []), *names] for concept, names in LIKE_NAMES.items()}
LIKE_AGREED = 2
# A stand-in is dropped for a company when it agreed within this share of the total in fewer than 90% of the
# filing dates where that company gave both in one filing
STAND_IN_TOLERANCE = 0.01
STAND_IN_AGREEMENT = 0.9
# Numbers whose stand-in only fills a date that has no figure: it is read until one of the number's own names gives
# that date, only above zero, and never for a day after its filing went public. Short-term investments' older name
# agreed on only half the dates giving both, and read without this it put Motorola's 2014 year end at 0 over the
# 246 million its own name gave, HCA's below zero and Penumbra's September a quarter early. Graded 2026-12-01 for
# this number only
FILLS_ONLY = ("short_term_investments",)
# Stand-ins that only fill a date, as FILLS_ONLY's do, while the number's other stand-ins read as before. Revenue's
# industry names, read like the others, changed 283 versions at 37 companies whose revenue was already there: AES's
# annual reports repeat its quarters under its utility name, some of them restated. Filling only, they change none.
# The balance sheet's bottom line fills total assets the same way, so a total a company gave always stands.
# A partnership's per unit figures fill the same way: on the copy, 39 quarters a partnership's own names gave came
# again per unit in a later report, over 1% apart, and read like the others they would have replaced them
FILLS_ONLY_NAMES = {
    "revenue": _gaap(
        "RegulatedAndUnregulatedOperatingRevenue",
        "OilAndGasRevenue",
        "RevenueMineralSales",
        "ElectricUtilityRevenue",
        "MarineServicesRevenue",
    ),
    "total_assets": _gaap(LIABILITIES_AND_EQUITY),
    **{concept: _gaap(name) for concept, name in PER_UNIT.items()},
    # and every stand-in of EPS (#323)
    **{concept: STAND_INS[concept] for concept in CONTINUING},
    "dividends_paid": _gaap("PaymentsOfOrdinaryDividends"),
    "inventory": _gaap("AirlineRelatedInventoryNet"),
}
# Stand-ins a company reads only once it has shown they agree: it gave one beside its own figure for the same period,
# that figure above zero, and they agreed (STAND_IN_AGREEMENT). A company that never gave the two together reads none.
# Each only fills a date, as FILLS_ONLY's do, so no figure a company gave changes. And each is read only where its
# filing gives no other of the number's stand-ins with another figure for that period: two lines are two parts
SHOWN = {
    "revenue": _gaap(*REVENUE_SHOWN),
    "current_debt": _gaap(*CURRENT_DEBT),
    "long_term_debt": _gaap(*NONCURRENT_DEBT),
    **LIKE_NAMES,
}
# SHOWN's numbers where only the names a company reads count as a second part: a name it agreed on is read beside one
# it never tested or that disagreed. Graded 2026-12-23 on the copy, on the filings that gave such a pair. Beside the
# company's own figure in the same filing, the name it agreed on came within 1% of it on 1,484 of 1,512 for current
# debt (98%), 771 of 801 for long-term debt (96%) and 47 of 47 for revenue. On the dates it fills, beside the company's
# own figure for that date in another filing: 411 of 439 for current debt (94%), but 114 of 127 for long-term debt
# (90% not reached) and 1 of 11 for revenue. So only current debt. Where two names the company agreed on gave
# different figures, one came within 1% on 3 of 6, so neither is read there
PARTS_READ_ONLY = ("current_debt",)
# Stand-ins every company reads, whatever it gave beside them, as eps_basic and eps_diluted read the EPS for basic and
# diluted at once among their own names. Each only fills a date, as FILLS_ONLY's do, so no figure a company gave
# changes. And none is read from a filing that shows it is no such figure: one of its figures more than 1% from the
# newest the company gave under the numbers' other names for as many quarters to the same day, in its filings public
# by then, or more than AVERAGE_STEP from one over more or fewer quarters. A count for basic and diluted at once that
# is not the company's basic count is not both, and Ernexa's annual report of 2012 gave its counts in thousands. On the copy of
# 2026-12-23, 1,325 filings' periods gave it beside one of the company's counts but not the other, more than 1% from it
EVERYWHERE = {
    "shares_basic_average": _gaap(BASIC_AND_DILUTED),
    "shares_diluted_average": _gaap(BASIC_AND_DILUTED),
}
# Per share figures, which a loss puts below zero: such a stand-in of one fills a date below zero too
FILLS_BELOW_ZERO = ("eps_basic", "eps_diluted")
# Per share figures, whose stand-in that only fills a date gives way only to the number's own names for a period as
# long. A year's earnings per share gives no quarter's, since a rate cannot be subtracted: Mammoth Energy's annual
# reports give each fourth quarter per unit beside the year per share, and its fourth quarters read none
FILLS_BY_LENGTH = ("eps_basic", "eps_diluted")
# A revenue stand-in a company's total dropped still fills a date, as one in FILLS_ONLY does, when it came within this
# share of that total on nearly all (STAND_IN_AGREEMENT) the dates giving both: the same figure, rounded or moved a
# little. Tested 2026-12-22 on the copy: of the 1,746 sales of goods or of services names companies dropped, 33 came
# this near, each at 98% to 100% of the total in the middle of its dates, and none above it. Quidel gave some quarters'
# sales only under it from 2010 to 2016, Tredegar from 2012 to 2018. Any wider takes in other figures: Ingredion's
# sales of goods sat 5% to 6% above its net sales on every date giving both, so it stays dropped
NEAR_TOLERANCE = 0.02
NEAR_FILLS = ("revenue",)
# A revenue stand-in a company's total dropped still fills a quarter, as a near one does, where it agreed within 1%
# (STAND_IN_TOLERANCE) with the total on every date giving both within this many days of the quarter's end, either side,
# and there is at least one. A company can file one name as its whole revenue for some years and as a part in others.
# Where the company's own names give the quarter's year, and each of its other quarters is filed on its own, not worked
# out from the year, the four quarters must add up to the year within 1%, or the quarter stays blank. Tested 2026-12-23
# on the copy: 849 blank newest quarters at 94 companies had a dropped name's quarter. 97 of them, at 29 companies,
# agreed on every date within a year, and the year could test 26 of those: all 26 added up. 14 of them checked against
# the printed report each print the figure as the company's whole revenue: Bassett's net sales of 79.8 million for its
# quarter to March 2013. Like every stand-in rule, it is decided from the company's filings public by then
NEARBY_DAYS = 366
# Worked out when a filing leaves them out: the formula, and its rule in plain words
GROSS_PROFIT = "coalesce(gross_profit.val, revenue.val - cost_of_revenue.val)"
DERIVED = {
    "gross_profit": (GROSS_PROFIT, "Works out gross profit when not filed: revenue minus cost of revenue"),
    "operating_expenses": (
        f"coalesce(operating_expenses.val, {GROSS_PROFIT} - operating_income.val)",
        "Works out operating expenses when not filed: gross profit minus operating income",
    ),
    # a total the company gave, as known at the version, always comes first: the worked-out one only fills
    "total_liabilities": (
        "coalesce(total_liabilities.val, worked_liabilities.val)",
        "Works out total liabilities when not filed: the balance sheet's bottom line less equity",
    ),
    # only for a company in worked_cost (cost_agrees). Tested 2026-12-22: where all three were given, revenue less
    # gross profit agreed within 1% with the cost filed beside them in 94% of 125,674 quarters. It gives 5,554 latest
    # quarters at 449 companies their cost, as Microsoft's four quarters to June 2008: its 2009 annual report gives
    # them only revenue, gross profit and net income. 163 companies' own cost disagreed, so they keep the blank
    "cost_of_revenue": (
        "coalesce(cost_of_revenue.val, case when worked_cost.cik is not null and revenue.val > gross_profit.val "
        "then revenue.val - gross_profit.val end)",
        "Works out cost of revenue when not filed: revenue minus gross profit, only above zero",
    ),
}
QUARTER_DAYS = 91.31
# A quarter its first report leaves unnamed ends whole quarters before the end of its fiscal year, give or take this
# many days: a year of 52 or 53 weeks drifts a few days, and a 16 week quarter, as PepsiCo's, ends three weeks off. A
# fiscal year ends on an annual report's own date (#277)
OFF_QUARTER = 25
# Such a quarter's fiscal year is numbered as the company numbers this many of its named quarters nearest it, the most
# of them deciding: Microsoft names the year to 30 June 2010 its fiscal 2010, Home Depot the one to 31 January 2010 its
# fiscal 2009, and some companies change how they number it
NAMED_NEAREST = 8
# The names a transition report may give its own period, where a 10-K or 10-Q gives FY or Q1 to Q4: Genie Energy's 10-QT
# for the quarter to 31 December 2011 names it T1. Such a quarter is left unnamed, so its company's year ends name it
TRANSITION_PERIODS = ("T1", "T2", "T3", "T4", "CY")
# A transition report dated this many days or fewer from a 10-K or 10-Q of the same company reports that one's quarter:
# Pilgrim's Pride filed a 10-Q to 26 December 2009 and a 10-QT to the 27th on the same day, with the same figures
SAME_QUARTER = 10
# A year of three 12 week quarters and one of 16, as PepsiCo's and Costco's, gives a nine months of 36 weeks: 251 days
# from its first day to its last, 23 short of three quarters. It counts as three
NINE_MONTHS_OF_WEEKS = 36 * 7 - 1
# The cash flow statement's lines. Nine months of one worked out from its quarters stands only where a nine months the
# company filed itself agrees with it, within CONFIRMED_WITHIN, from a start and to an end each within NEAR_DAYS of
# its own. Checked 2026-12-22 against the printed reports: of five fourth quarters worked out this way, 2 matched and 3
# were far off. Aspen's quarterly reports tagged year to date figures as single quarters, IPALCO's quarters came from
# its equity statement, and Exelon's mixed two kinds of depreciation. The company's own nine months confirmed 14 of
# the 75 such quarters in the copy of that day
CASH_FLOW_LINES = (
    "operating_cash_flow",
    "depreciation_amortization",
    "stock_compensation",
    "capex",
    "investing_cash_flow",
    "financing_cash_flow",
    "dividends_paid",
    "buybacks",
)
NEAR_DAYS = 10
CONFIRMED_WITHIN = 0.005
# A report its index misdates moves at most this many days back to the last day its figures cover: a report signed
# some weeks after its quarter, as Kadant's was. One whose figures all end further back has wrong dates on its
# figures, as Taylor Devices' report for its quarter to 2012-02-29 gives only figures for 2011-05-31
MOVED_BACK_AT_MOST = 92
# Numbers that are never below zero: revenue, costs and payments. A quarter of one worked out below zero from a
# restated figure and one as first filed is a mismatch, not a number. And a filing that gives one of them as zero
# under one name and as a figure under another means the figure: Dow's annual reports file Revenues as 0
# Numbers whose best name, once a report gives it for a period, no later report's other name replaces: net income's
# owners' share over the whole group's profit, which also holds what outside owners of its subsidiaries earn.
# Walmart's report for its quarter to April 2023 gave 1,673 million for its owners and 1,896 million for the group.
# Its next two reports gave that quarter again only as the group's, in their statements of equity, so the quarter
# read 1,673, 1,896, 1,673 and 1,896 million over four versions
BEST_NAME_STAYS = ("net_income",)
NEVER_NEGATIVE = (
    "revenue",
    "cost_of_revenue",
    "research_and_development",
    "selling_general_admin",
    "operating_expenses",
    "depreciation_amortization",
    "stock_compensation",
    "interest_expense",
    "capex",
    "dividends_paid",
    "buybacks",
)
# A quarter and its year so far can come from two lines: each filing's period is read under the best name it gives for
# that period alone. So each quarter is held to one name with its year so far (_one_name, #292), in two ways. Both were
# graded on three tenths of the companies.
# First, a filed quarter of these numbers gives way where its name is a lesser one than its year so far's and the two
# disagree: it is then the year so far less the months before, both under the year so far's name. Bristol-Myers' 10-Q
# for September 2024 gives the quarter's depreciation as 166 million in a note on property, and the nine months'
# depreciation and amortization as 7,720 million in its cash flow statement: the quarter is 2,592. Where another report
# gave such a quarter under the better name, the worked out one came within 1% of it on 131 of depreciation and
# amortization's 173, the filed one on 18; on stock compensation 35 and 16 of 67, most of the rest rounded in a note.
# Not revenue: its better name is often another line, as Triumph's condensed tables of its guarantors, whose Revenues
# for the year to March 2018 are 759 million beside net sales of 3,199. Nor cost of revenue, as Greenland's, nor pretax
# income, right 15 times and wrong 4. Nor net income: a quarter filed only as the whole group's profit stays (#245)
HELD_TO_YEAR_SO_FAR = (
    "interest_expense",
    "depreciation_amortization",
    "stock_compensation",
    "capex",
    "dividends_paid",
)
# Second, a quarter worked out from a year so far and months before of two names takes both under one, where a filing
# that gives one of them gives it under the other's name too: the months under the year so far's name for these numbers,
MONTHS_RENAMED = (
    "research_and_development",
    "interest_expense",
    "pretax_income",
    "depreciation_amortization",
    "capex",
    "dividends_paid",
)
# and the year so far under the months' name for these. Only to a name as good as the one read, or to a figure within 1%
# of it, as Ark Restaurants' year: a lesser name is often only a part. Roper's year 2024 reads 812.8 million of
# depreciation and amortization and its nine months 27.9 million of depreciation alone, and its year's depreciation is
# 37.1. Where a report gave such a quarter under its best name, the one worked out from a lesser name was within 1% of
# it 10 times of 74 when the year moved. Such a quarter stays as it was. Left out: the year so far of cost of revenue,
# the two cash flow totals, which too few reports can grade, and net income, whose change moves EPS and waits for the
# choice between its owners' share and the group's
YEAR_RENAMED = ("depreciation_amortization", "stock_compensation")
ONE_NAME = tuple(dict.fromkeys((*HELD_TO_YEAR_SO_FAR, *MONTHS_RENAMED, *YEAR_RENAMED)))
# Each average share count with the EPS worked out from it, for a quarter no filing gives its own. A quarter with a
# loss counts no options, as the accounting standard for EPS has it, so its diluted count is its basic count. Tested
# 2026-12-23 on the 4,201 fourth quarters companies gave their own diluted count for, beside their year and three
# quarters, as first filed: 3,484 are worked out, 84% within 1% of the company's own count and 94% within 5%, and
# their diluted EPS within a cent 86% of the time. The year less its quarters alone came within 1% 79% of the time
SHARES_EPS = {"shares_basic_average": "eps_basic", "shares_diluted_average": "eps_diluted"}
# A quarter's average share count worked out from its year so far is read only within this factor of the months
# before's count, either way. Further is a split or a new share basis between them. Tested 2026-12-22 on the 4,152
# fourth quarters companies gave themselves beside their year and three quarters, as first filed: worked out with no
# such guard, 6% came out over twice or under half their own count. Within it 3,794 stay, 97% of them within 5% of
# their own and 94% within 1%
AVERAGE_STEP = 1.25
# A basic count no report of its own year gives is read from the first later year's reports that give it: a company's
# first annual report gives the year before's count, and next year's quarterly reports give this year's nine months.
# Tested 2026-12-23 on the copy, on the 12,765 quarters at 6,036 companies that gave their own count, whose year so far
# or months before came only from a later year's reports: 94.9% came within 1% of the company's own count, 98.2%
# within 5%, and 91.3% of the 470 fourth quarters within 1%. Its EPS is not worked out: net income over it came within
# a cent of the company's own EPS only 80.9% of the time. The diluted count read the same way came within 1% of the
# company's own in 81.7% of fourth quarters, so it is read only from its own year's reports, as before.
# A basic count's months before may also start up to NEAR_START days off its year so far's start, as some reports date
# the same months: a figure for the nine months from 30 December beside a year from 1 January. They count from the
# year's start. Tested the same day on the 209 quarters at 132 companies that gave their own count, whose months
# before were filed only from such a start: 97.6% came within 1%. Counted from their own start, 7.7%. Again no EPS:
# 87.6% within a cent, and no diluted count: 83.6% within 1%
NEAR_START = 10
# A basic count worked out more than AVERAGE_STEP from the months before's, whose year so far is within it, is kept when
# it lies between the shares outstanding at the months before's end and at the quarter's, give or take this share: the
# company issued or bought back many shares in the quarter, on the same basis. Tested 2026-12-23 on the copy, on the
# 2,100 such quarters at 1,275 companies that gave their own count: 93.0% came within 1% of it, 96.8% within 5%, and
# 89.2% of the 83 fourth quarters within 1%. Of those not between, 62.4% came within 1%. Again no EPS: 86.3% within a
# cent, and no diluted count: 88.4% within 1%
OUTSTANDING_MARGIN = 0.02
# A quarter's report filed a statement when it gave the statement's anchor: cash from operations for the cash flow,
# net income for the income statement. A line that statement left out counts as nothing in the year so far after it:
# Boston Scientific's report for its first quarter of 2026 filed its cash flow with no buybacks. Graded 2026-12-23 on
# the copy, on the quarters companies gave themselves beside such a year so far, a quarter before counting as nothing
# only where its own report filed the statement (OWN_REPORT_DAYS). Within 0.5%: 118 of 130 buybacks (91%), 97 of 106
# dividends (92%) and 1,274 of 1,390 income tax (92%). Cash from financing matched 14 of 15, but 139 of the 1,217
# newest quarters it would fill rest on a quarter whose own months' financing, such as a share issue or a loan repaid,
# its reports gave: that quarter's total was not nothing. Every other line matched less: capex 40 of 46 (87%), revenue
# 75%, cash from investing 4 of 6, stock compensation 50%, depreciation 30%, and down to 3% for pretax income. So those
# stay blank, and the checks keep each as a year to date (faulty.py)
ANCHORS = {"operating_cash_flow": ("dividends_paid", "buybacks"), "net_income": ("income_tax",)}
# A quarter before counts as nothing only when its own report filed the statement: a report the build dates within
# this many days of the quarter's end gave the anchor up to a day as near it, in the SEC's tables or its own data file.
# A later report's columns for that quarter never stand in for it: CBIZ's report for its first quarter of 2026 holds
# no figures in the SEC's tables, and its second quarter's report gave the first quarter's cash flow, so until its data
# file was read its second quarter took all of its six months' buybacks, 67.5 million, where the right figure is 38.5
# million. Without this, 943 of the newest quarters filled from the quarters before rested on such a quarter in the
# copy of 2026-12-23: 673 of buybacks and 270 of dividends
OWN_REPORT_DAYS = 7
# A quarter no report is dated on gets a row once reports give one of these for it: a sum of one quarter, never a
# balance alone, which a report gives for many days
LATER_FIGURES = ("revenue", "pretax_income", "net_income", "operating_cash_flow")
# A revenue quarter worked out below zero is real only when the company's own figures confirm it: the months before
# it add up from their own quarters within this share, and the quarter takes back at most this share of them.
# More is a mismatch, as when the year's figure is only a part of the total
QUARTERS_AGREE = 0.01
MOST_TAKEN_BACK = 0.5
# Two revenue figures of one quarter this close in size but opposite in sign are one figure with a slipped sign
SIGN_SLIP = 0.005
# A company's revenue name whose figure is under this share of another revenue name's figure, in nearly all
# (STAND_IN_AGREEMENT) of its reports giving both public by then, is only a part for that company: Mohawk's Revenues
# beside its sales
PART_SHARE = 0.2
# An annual report gives quarters under the wrong year when at least MISDATED of its single quarters' net incomes are
# further than OWN_QUARTER from every earlier quarterly report's figure for that quarter, and within OTHER_YEAR of one
# for the same quarter a year later or a year before. One could be chance
OWN_QUARTER = 0.005
OTHER_YEAR = 0.001
MISDATED = 2
# The figures in dollars, each with a twin beside it at one month's prices (<figure>_real). Shares and per share
# figures stay as they are
MONEY = [c for c, (_, unit, _) in CONCEPTS.items() if unit == "USD"] + ["free_cash_flow"]
FLOWS = [c for c, (kind, _, _) in CONCEPTS.items() if kind == "flow"] + ["free_cash_flow"]
# A quarter's prices are those of its last month, counted from this many days before its end: a 52 week year's
# quarter that ends on 2 October covers July to September
LAST_MONTH_BACK = 7
ZONE = "America/New_York"  # a filing counts on a date when it was public by the end of that day here
# A report filed under two or more companies at once, a parent and its subsidiaries, carries the parent's figures. The
# SEC's tables put them under one of them, nearly always the parent. A company holding a joint report's figures gives
# them to another on it that holds at least twice as many of the reports the two file together, and at least four.
# A co-filer outside the pool gives them to a member that holds at least twice as many joint reports as it does over
# all, and at least four
JOINT_USUAL = 2
JOINT_AT_LEAST = 4
NONE_LEFT_OUT = "select null::integer as cik where false"  # without a pool, no company is left out
# The SEC's numbers as the clean layer reads them: raw.sec_facts with each joint report's figures under its owner, and
# the figures of each report's own data file whose figures the SEC's tables hold none of
FACTS = "facts"
# The reported numbers are read in passes, each a share of the companies: all at once took more than staging's
# 2 GB on 2026-12-23, once #250 read more names. A company's numbers are read on their own, so the rows are the same
PASSES = 4
FILE_FACTS = "raw.sec_file_facts"  # each data file's figures, held once the first one is fetched (src/engine/sec.py)
# each old report page's figures, held once the first page is read (sec-load-old-pages, src/engine/sec.py)
PAGE_FIGURES = "raw.sec_old_page_figures"
# The figures read from an old report's page: the core ones, and the other lines of its statements, each set checked on
# 30 fresh pages on 25 December 2026: the income statement's (docs/old_pages_reading_test_3.md), and the balance
# sheet's and the cash flow statement's (docs/old_pages_reading_test_4.md), and retained earnings by the names the
# reader learned later (old_pages.LATER_NAMES) on 30 fresh pages on 26 December 2026 (docs/old_pages_reading_test_6.md).
# A line or name the reader learns later is read here only once its own reading test passes
PAGE_LINES = old_pages.FIGURES + old_pages.INCOME_LINES + old_pages.BALANCE_LINES + old_pages.CASH_LINES
# A page's line that the clean layer works out from others (DERIVED) gives way once a filing first gives one of those
# others for its quarter: from then it is worked out, as it was before the page gave it, and the quarter adds up.
# AGX's page for its quarter to October 2010 printed a cost of revenue of 40,988 thousand. Its report a year on gave
# that quarter's gross profit restated, 7,380 thousand, and no cost: beside the page's revenue of 48,160 its cost is
# 40,780. #271's trial found 7 costs like it at 3 companies, each adding up before the page's cost and not after
PAGE_GIVES_WAY = {
    "cost_of_revenue": ("gross_profit",),
    "gross_profit": ("cost_of_revenue",),
    "operating_expenses": ("gross_profit", "operating_income"),
}
# The old report pages read: those filed before this day, the years the reading test checks
# (docs/old_pages_reading_test.md). A later one is most often a company's first report after it went public, whose
# page gives the new company's few months and not the business before it, as Transocean Partners' of 2014
PAGES_BEFORE = "2012-01-01"
# The balance sheet's figures in dollars a page gives. One read in the wrong unit is off by the same power of a thousand
# in all of them: lululemon's of February 2008 prints 155,092,142 in whole dollars, and was read in the thousands of
# another table. So a page's balance sheet is held against the company's nearest figures before it and after it, each
# within SHEET_BESIDE_DAYS, and read in the unit that brings it in line (_sheet_units, #283). Only where its total
# assets are off both ways by that power, within SHEET_SPAN times, and at least SHEET_LINES of its figures can be held
# against both sides and SHEET_AGREES of them are off by it, within SHEET_LINE_SPAN times. A new company's first
# money moves its total assets as far, but not the lines beside them: Arrow Resources' cash of September 2009 was 25,111
# dollars between 90 and 91, and its equity as before. Total assets more than twice, or less than half, its neighbours'
# once put right are another table's: Laureate's of December 2006 is one of restatements, 5,820 beside 2,058,413 and
# 2,340,154, and stays as read
PAGE_BALANCES = tuple(f for f in PAGE_LINES if CONCEPTS[f][:2] == ("stock", "USD"))
SHEET_SCALES = (1e3, 1e6, 1e-3, 1e-6)
SHEET_BESIDE_DAYS = 400
SHEET_SPAN = 2
SHEET_LINES = 3
SHEET_AGREES = 0.8
SHEET_LINE_SPAN = 30


def forms(amended: bool = False) -> str:
    """The reports numbers are read from (targets.REPORT_FORMS), and the transition reports a company files when it
    moves its year end (targets.TRANSITION_FORMS), as SQL reads a list. amended: their amendments too."""
    read = [*targets.REPORT_FORMS, *targets.TRANSITION_FORMS]
    chosen = [*read, *(f"{form}/A" for form in read if amended)]
    return "(" + ", ".join(f"'{form}'" for form in chosen) + ")"


def transition_forms() -> str:
    """The transition reports and their amendments (targets.TRANSITION_FORMS), as SQL reads a list."""
    chosen = [*targets.TRANSITION_FORMS, *(f"{form}/A" for form in targets.TRANSITION_FORMS)]
    return "(" + ", ".join(f"'{form}'" for form in chosen) + ")"


def report_dates(facts: str = "raw.sec_facts", pages: str | None = None) -> str:
    """Each report the numbers are read from, with its own date (report_date), as SQL: the date the SEC's index gives
    it, unless no figure of the company ends that day. Then the last day of the period the report covers: the last day,
    up to the day it was filed, that both a flow and a balance of the report end. facts: where the figures are read.
    pages: the old report pages' figures as the clean layer reads them (page_facts), a table or a query in brackets, or
    None while the warehouse holds none. A page is dated by the day its figures end, as page_facts dates them: the
    period the page gives where the SEC's index gives the day it was filed (#335). Pool Corp's 10-Q for its quarter to
    2007-09-30 is indexed 2007-10-30, a day before it was filed."""
    paged = (
        f"""
        -- rule: Dates an old report's page by the day its figures end, the period it gives
        left join (select cik, accn, max(period_end) as day from {pages} group by all) g
               on g.cik = i.cik and g.accn = i.accession_number"""
        if pages
        else ""
    )
    page_day = "when g.day is not null then g.day" if pages else ""
    return f"""
        with ends as (   -- each day a report's figures end, up to the day it was filed, and whether a flow and a
                         -- balance both end that day, as on the last day of the period a report covers
            select f.cik, f.accn, f.period_end as day,
                   bool_or(f.period_start is not null) and bool_or(f.period_start is null) as both
            from {facts} f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            where s.form in {forms(amended=True)} and f.taxonomy = 'us-gaap' and f.period_end <= s.filing_date
            group by all
        ),
        indexed as (
            select s.cik, s.accession_number, s.form, s.filing_date, s.acceptance_datetime, s.report_date,
                   max(e.day) filter (where e.both) as last_day
            from raw.sec_filings s
            left join ends e on e.cik = s.cik and e.accn = s.accession_number
            where s.form in {forms(amended=True)}
            group by s.cik, s.accession_number, s.form, s.filing_date, s.acceptance_datetime, s.report_date
        )
        select i.cik, i.accession_number, i.form, i.filing_date, i.acceptance_datetime,
               case {page_day}
                    -- rule: Dates a report by its period's last day when no company figure ends on its index date
                    when not exists (select 1 from ends e where e.cik = i.cik and e.day = i.report_date)
                         and i.last_day is not null
                         -- rule: Moves it a quarter back at most, and never onto a day another report holds
                         and i.last_day >= i.report_date - {MOVED_BACK_AT_MOST}
                         and not exists (select 1 from indexed x where x.cik = i.cik and x.form in {forms()}
                                           and x.report_date = i.last_day and x.accession_number <> i.accession_number)
                    then i.last_day else i.report_date end as report_date
        from indexed i{paged}"""


def _best_name_stays() -> str:
    """BEST_NAME_STAYS as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in BEST_NAME_STAYS) + ")"


def _never_negative() -> str:
    """NEVER_NEGATIVE as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in NEVER_NEGATIVE) + ")"


def _transition_periods() -> str:
    """TRANSITION_PERIODS as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in TRANSITION_PERIODS) + ")"


def _listed(numbers: tuple[str, ...]) -> str:
    """These numbers as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in numbers) + ")"


def _cash_flow_lines() -> str:
    """CASH_FLOW_LINES as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in CASH_FLOW_LINES) + ")"


def _shares() -> str:
    """The average share counts a quarter's is worked out from, SHARES_EPS's, as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in SHARES_EPS) + ")"


def _anchors() -> str:
    """ANCHORS as SQL rows: each line with its statement's anchor."""
    return ", ".join(f"('{line}', '{anchor}')" for anchor, lines in ANCHORS.items() for line in lines)


def _fills_only() -> str:
    """The numbers with a stand-in that only fills a date, FILLS_ONLY's, FILLS_ONLY_NAMES', SHOWN's and EVERYWHERE's,
    as SQL reads a list."""
    numbers = dict.fromkeys((*FILLS_ONLY, *FILLS_ONLY_NAMES, *SHOWN, *EVERYWHERE))
    return "(" + ", ".join(f"'{c}'" for c in numbers) + ")"


def _fills(row: str) -> str:
    """SQL for whether the row is a stand-in that only fills a date: any of a FILLS_ONLY number's, or one named in
    FILLS_ONLY_NAMES, SHOWN or EVERYWHERE."""
    numbers = ", ".join(f"'{c}'" for c in FILLS_ONLY)
    named = ", ".join(
        f"'{c}:{name}'"
        for listed in (FILLS_ONLY_NAMES, SHOWN, EVERYWHERE)
        for c, names in listed.items()
        for name in names
    )
    return (
        f"({row}.stand_in and ({row}.concept in ({numbers})"
        f" or {row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named})))"
    )


def _fills_below_zero() -> str:
    """FILLS_BELOW_ZERO as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in FILLS_BELOW_ZERO) + ")"


def _length(row: str) -> str:
    """SQL for the quarters a FILLS_BY_LENGTH number's period spans, which a figure for it must match to be given.
    Null for any other number: a figure for any period ending that day gives it."""
    numbers = ", ".join(f"'{c}'" for c in FILLS_BY_LENGTH)
    return (
        f"case when {row}.concept in ({numbers}) "
        f"then round(date_diff('day', {row}.period_start, {row}.period_end) / {QUARTER_DAYS}) end"
    )


def _near_fills() -> str:
    """NEAR_FILLS as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in NEAR_FILLS) + ")"


def _continuing(row: str) -> str:
    """SQL for whether the row's name is one in CONTINUING for its number: EPS from continuing operations."""
    named = ", ".join(f"'{c}:{name}'" for c, names in CONTINUING.items() for name in _gaap(*names))
    return f"({row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def _eps_checked(row: str) -> str:
    """SQL for whether the row's name is one in CONTINUING or PER_UNIT_OTHER for its number: read only where checked."""
    pairs = [(c, name) for c, names in CONTINUING.items() for name in _gaap(*names)]
    pairs += [(c, name) for c, names in PER_UNIT_OTHER.items() for name in _gaap(*names)]
    named = ", ".join(f"'{c}:{name}'" for c, name in pairs)
    return f"({row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def _eps_named() -> str:
    """SQL: each name an EPS is read under, as values (concept, taxonomy, tag, checked): checked for CONTINUING's and
    PER_UNIT_OTHER's, read only where their checks hold."""
    checked = {(c, name) for c, listed in (*CONTINUING.items(), *PER_UNIT_OTHER.items()) for name in _gaap(*listed)}
    named = sorted(
        (c, name.split(":")[0], tag, (c, name) in checked)
        for c in CONTINUING
        for name, _ in names(c)
        for tag in name.split(":")[1].split("+")
    )
    return "values " + ", ".join(f"('{c}', '{taxonomy}', '{tag}', {str(k).lower()})" for c, taxonomy, tag, k in named)


# The checks on share counts read a quarter's EPS beside its net income (faulty.py). They read none a filing gave
# only under CONTINUING's or PER_UNIT_OTHER's names (eps_stood_in), so #323 changes no count: one such stand-in
# gives them the quarter's EPS only from when one of the number's own names gave the same figure (eps_own_given)
def eps_stood_in(facts: str = "raw.sec_facts") -> str:
    """SQL: each filing's quarter that gives an EPS only under CONTINUING's or PER_UNIT_OTHER's names, none of the
    number's others, so what is read for it is one of their stand-ins: accn, concept, period_start, period_end."""
    return f"""
        select f.accn, n.concept, f.period_start, f.period_end
        from {facts} f
        join ({_eps_named()}) n (concept, taxonomy, tag, checked) on n.taxonomy = f.taxonomy and n.tag = f.tag
        where abs(date_diff('day', f.period_start, f.period_end) - {QUARTER_DAYS}) <= 20
        group by all
        -- rule: Finds each filing's quarter giving EPS only under CONTINUING's or PER_UNIT_OTHER's names
        having bool_and(n.checked)"""


def eps_own_given(facts: str = "raw.sec_facts") -> str:
    """SQL: each figure a report gave for a quarter's EPS under one of the number's own names, none of CONTINUING's or
    PER_UNIT_OTHER's, with when a report first gave it: cik, concept, q_end, val, public_at."""
    return f"""
        select f.cik, n.concept, f.period_end as q_end, f.val, min(s.acceptance_datetime::timestamptz) as public_at
        from {facts} f
        join ({_eps_named()}) n (concept, taxonomy, tag, checked) on n.taxonomy = f.taxonomy and n.tag = f.tag
        join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
        -- rule: Takes each quarter's EPS a report gave under one of the number's own names
        where not n.checked and s.form in {forms(amended=True)}
          and abs(date_diff('day', f.period_start, f.period_end) - {QUARTER_DAYS}) <= 20
          and f.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
        group by all"""


def eps_basis(facts: str, accns: str | None = None) -> str:
    """SQL: each filing's net income and average count for each period, the first EPS_INCOME and EPS_COUNT give: cik,
    accn, period_start, period_end, income, count. accns: only the filings this SQL gives."""

    def first(tags, unit):
        return "coalesce(" + ", ".join(f"max(val) filter (where tag = '{t}' and unit = '{unit}')" for t in tags) + ")"

    tags = ", ".join(f"'{tag}'" for tag in EPS_INCOME + EPS_COUNT)
    return f"""
        select cik, accn, period_start, period_end,
               {first(EPS_INCOME, "USD")} as income, {first(EPS_COUNT, "shares")} as count
        from {facts}
        where taxonomy = 'us-gaap' and tag in ({tags}){f" and accn in ({accns})" if accns else ""}
        group by all"""


def eps_agrees(basis: str, row: str) -> str:
    """SQL for whether a filing's net income over its count (basis, as eps_basis gives it) agrees with the EPS of row:
    the same sign, within half to twice (EPS_SPAN)."""
    return (
        f"({basis}.count > 0 and sign({basis}.income) = sign({row}.val)"
        f" and abs({row}.val) * {basis}.count between abs({basis}.income) / {EPS_SPAN}"
        f" and abs({basis}.income) * {EPS_SPAN})"
    )


def eps_dated(end: str, report_date: str) -> str:
    """SQL for whether a period ending on end is one its filing prints: ending on its report date, or a year or two
    before."""
    days = f"date_diff('day', {end}, {report_date})"
    return f"({days} between 0 and 740 and abs({days} - 365.25 * round({days} / 365.25)) <= 8)"


def _shown(row: str) -> str:
    """SQL for whether the row's name is one in SHOWN."""
    named = ", ".join(f"'{c}:{name}'" for c, names in SHOWN.items() for name in names)
    return f"({row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def _like(row: str) -> str:
    """SQL for whether the row's name is one in LIKE_NAMES."""
    named = ", ".join(f"'{c}:{name}'" for c, names in LIKE_NAMES.items() for name in names)
    return f"({row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def like_numbers() -> str:
    """The numbers with a name in LIKE_NAMES, as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in LIKE_NAMES) + ")"


def paged_dates(pages: bool = True) -> str:
    """SQL: each date an old report's page gives one of the numbers with like names for, read or not: cik, concept and
    period_end, the page's report date. A like name never fills such a date, so the page's figure stands as it did.
    pages: whether the warehouse holds the pages (pages_held)."""
    if not pages:
        return "select null::integer as cik, null::varchar as concept, null::date as period_end where false"
    return f"""
        select distinct g.cik, g.figure as concept, s.report_date as period_end
        from {PAGE_FIGURES} g
        join raw.sec_filings s on s.cik = g.cik and s.accession_number = g.accession_number
        where g.figure in {like_numbers()} and g.val is not null
          and s.form in {forms()} and s.filing_date < date '{PAGES_BEFORE}'"""


def _shown_numbers() -> str:
    """The numbers with a name in SHOWN, as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in SHOWN) + ")"


def _parts_read_only() -> str:
    """PARTS_READ_ONLY as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in PARTS_READ_ONLY) + ")"


def _everywhere(row: str, concept: str = "") -> str:
    """SQL for whether the row's name is one in EVERYWHERE for its number, or for the number the SQL concept gives."""
    named = ", ".join(f"'{c}:{name}'" for c, names in EVERYWHERE.items() for name in names)
    return f"({concept or f'{row}.concept'} || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def _everywhere_numbers() -> str:
    """The numbers with a name in EVERYWHERE, as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in EVERYWHERE) + ")"


def names(concept: str) -> list[tuple[str, bool]]:
    """A concept's names in priority order, each with whether it is a stand-in."""
    ordered = [(name, False) for name in CONCEPTS[concept][2]]
    for stand_in in STAND_INS.get(concept, []):
        taxonomy, tags = stand_in.split(":")
        parts = {f"{taxonomy}:{tag}" for tag in tags.split("+")}
        at = next((i for i, (name, _) in enumerate(ordered) if name in parts), len(ordered))
        ordered.insert(at, (stand_in, True))
    return ordered


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists clean")
    con.execute(
        "create or replace table clean.concepts (concept varchar, kind varchar, unit varchar, "
        "taxonomy varchar, tag varchar, priority integer, stand_in boolean)"
    )
    con.executemany(
        """insert into clean.concepts
        -- rule: Lists each number we keep and the SEC's names for it, best name first
        values (?, ?, ?, ?, ?, ?, ?)""",
        [
            (concept, kind, unit, *name.split(":"), priority, stand_in)
            for concept, (kind, unit, _) in CONCEPTS.items()
            for priority, (name, stand_in) in enumerate(names(concept))
        ],
    )
    _joint_reports(con)
    pool.subsidiaries(con)  # the members never ranked, read by the same test of who holds a joint report's figures
    con.execute(f"""
        create or replace temp table report_dates as   -- each report with its own date
        {report_dates(FACTS, "page_figures" if pages_held(con) else None)}""")
    _accepted(con)
    _reported(con)
    checks.find(con, facts=FACTS)
    _leave_out(con)
    _names_given(con)
    _quarter_values(con)
    _worked_liabilities(con)
    con.execute(f"create or replace temp table worked_cost as {cost_agrees()}")
    _prices(con)
    faulty.leave_out_wrong(con)
    # with old report pages the quarters between are found once they fill: a page may give the row beside a gap
    con.execute("create or replace temp table later_quarters (cik integer, q_end date)")
    if not pages_held(con):
        _later_quarters(con)
    _fundamentals(con)
    if pages_held(con):
        _fill_from_pages(con)
    # one row per company, quarter and version: a build that would double one stops here
    con.execute("create unique index fundamentals_key on clean.fundamentals (cik, quarter_end, version)")
    for table in ("reported", "quarter_values", "fundamentals"):
        print(f"clean.{table}  {con.execute(f'select count(*) from clean.{table}').fetchone()[0]:,} rows", flush=True)
    faulty.build(con)
    trailing.build(con)
    bars.build(con)
    prices.build(con)


def _prices(con) -> None:
    """Each month's prices from the price index, with the average of the three months to it: a quarter's. Empty while
    the warehouse has no price index, so every figure's twin stays empty."""
    held = con.execute(
        "select count(*) from duckdb_tables() where database_name = current_database() "
        "and schema_name = 'raw' and table_name = 'price_index'"
    ).fetchone()[0]
    if not held:
        con.execute("create or replace temp table prices (month date, value double, quarter double, base double)")
        return
    con.execute(f"""
        create or replace temp table prices as   -- each month's prices, and the quarter's to it
        with published as (
            -- rule: Takes each month's newest value
            select month, arg_max(value, fetched_at) as value from raw.price_index group by month
        ),
        months as (
            select unnest(generate_series(min(month), max(month), interval 1 month))::date as month from published
        ),
        filled as (
            select m.month, p.value
            from months m
            -- rule: Gives a month never published the value of the month before
            asof join published p on m.month >= p.month
        )
        select month, value,
               -- rule: Averages each month with the two before it, the prices of a quarter ending then
               avg(value) over (order by month rows between 2 preceding and current row) as quarter,
               -- rule: Measures every twin at the prices of one fixed month, BASE_OF
               (select value from filled where month = date '{price_index.BASE_OF}') as base
        from filled""")


def joint_holders() -> str:
    """Who usually holds the figures of the reports two companies file together, as the steps of a SQL query, for after
    its with: joint, each report filed under two or more companies at once, with each of them; held, which of them
    hold its figures; pairs, every two companies on one, and whether each holds its figures; counts, of the reports two
    companies file together, how many each one holds; and usual, each company with each other one that usually holds
    the figures of the reports the two file together (JOINT_USUAL), and how many that one holds (other_held).
    joint_reports() and the pool's subsidiaries (pool.py) both read them, so both use one test."""
    return f"""
        joint as (   -- each report filed under two or more companies at once, with each of them
            select distinct accession_number as accn, cik
            from raw.sec_filings
            where form in {forms(amended=True)}
              and accession_number in (select accession_number from raw.sec_filings where form in {forms(amended=True)}
                                       group by 1 having count(distinct cik) > 1)
        ),
        held as (   -- which of them the SEC's tables put the figures under
            select distinct cik, accn from raw.sec_facts where accn in (select accn from joint)
        ),
        pairs as (   -- every two companies on one joint report, and whether each holds its figures
            select a.accn, a.cik as one, b.cik as other, ha.cik is not null as one_holds, hb.cik is not null as other_holds
            from joint a
            join joint b on b.accn = a.accn and b.cik <> a.cik
            left join held ha on ha.cik = a.cik and ha.accn = a.accn
            left join held hb on hb.cik = b.cik and hb.accn = a.accn
        ),
        counts as (   -- of the reports two companies file together, how many each one holds
            select one, other, count(*) filter (where one_holds) as one_held, count(*) filter (where other_holds) as other_held
            from pairs
            group by all
        ),
        usual as (   -- each company with each other one usually holding the figures of the reports the two file together
            select * from counts
            -- rule: Takes as usual holder one holding far more of the reports the two file together
            where other_held >= {JOINT_USUAL} * one_held and other_held >= {JOINT_AT_LEAST}
        )"""


def left_out(con: duckdb.DuckDBPyConnection) -> str:
    """The companies the pool leaves out, as SQL. Raw holds one only as a co-filer of a member's report, for the
    member's figures (src/engine/sec.py). None without a pool."""
    return "select cik from clean.pool where not in_pool" if pool.exists(con) else NONE_LEFT_OUT


def joint_reports(outside: str = NONE_LEFT_OUT) -> str:
    """Each joint report whose figures the SEC put under a company other than their owner, as SQL: the report
    (accn), the company it came under (from_cik), its owner (to_cik), and whether the owner holds them too (dropped).
    outside: the companies the pool leaves out (left_out), as SQL."""
    return f"""
        with {joint_holders()},
        holds as (   -- of all the joint reports each company files, how many it holds
            select cik, count(*) as held from held group by cik
        )
        select p.accn, p.one as from_cik, p.other as to_cik, p.other_holds as dropped
        from pairs p
        join counts u on u.one = p.one and u.other = p.other
        left join usual v on v.one = p.one and v.other = p.other
        left join holds a on a.cik = p.one
        left join holds b on b.cik = p.other
        where p.one_holds
          -- rule: Never gives a joint report's figures to a company the pool leaves out
          and p.other not in ({outside})
          and (
            -- rule: Gives a joint report's figures to the one usually holding the two companies' reports
            v.one is not null
            -- rule: Gives a co-filer's outside the pool to a member usually holding the joint reports it files
            or (p.one in ({outside}) and b.held >= {JOINT_USUAL} * a.held and b.held >= {JOINT_AT_LEAST}))
        -- rule: Takes the one holding the most, when two could own them
        qualify row_number() over (partition by p.accn, p.one order by u.other_held desc, b.held desc, p.other) = 1"""


def owned_facts(moved: str = "moved", facts: str = "raw.sec_facts", outside: str = NONE_LEFT_OUT) -> str:
    """raw.sec_facts with each joint report's figures under their owner, as SQL. moved: the joint reports, a table or
    a query in brackets. facts: raw.sec_facts, or some of its rows as a query in brackets. outside: the companies the
    pool leaves out (left_out), as SQL."""
    return f"""
        -- rule: Reads each joint report's figures under their owner, and none twice
        select f.* replace (coalesce(m.to_cik, f.cik) as cik)
        from {facts} f
        left join {moved} m on m.from_cik = f.cik and m.accn = f.accn
        where m.dropped is not true
          -- rule: Reads no figures that stay under a company the pool leaves out
          and coalesce(m.to_cik, f.cik) not in ({outside})"""


def files_held(con: duckdb.DuckDBPyConnection) -> bool:
    """Whether the warehouse holds the data files' figures: from the first fetch of one on (sec-fetch-files)."""
    return bool(
        con.execute(
            "select count(*) from duckdb_tables() where database_name = current_database() "
            f"and schema_name = 'raw' and table_name = '{FILE_FACTS.split('.')[1]}'"
        ).fetchone()[0]
    )


def file_facts() -> str:
    """The figures of each report's own data file whose figures the SEC's tables hold none of, under any company, as
    SQL, in raw.sec_facts' columns. Only those of the period the report covers, ending on its own date: the last day,
    up to the day it was filed, that both a flow and a balance of the file end. Its figures for earlier periods are
    left as the reports that gave them before: a file's copy of an earlier year can be restated, or turned, as Stardust
    Power's of May 2024 gave its financing for the first quarter of 2023 above zero, where its own report gave it
    below. The cover's share count (dei) is the report's own too. And each report's retained earnings under a name of
    the company's own (own_retained), a report the SEC's tables hold, and its weighted average share counts under
    names of the company's own (own_shares)."""
    return f"""
        with ends as (   -- each day a data file's figures end, up to the day it was filed, and whether a flow and a
                         -- balance both end that day
            select cik, accession_number, period_end as day,
                   bool_or(period_start is not null) and bool_or(period_start is null) as both
            from {FILE_FACTS}
            where taxonomy = 'us-gaap' and period_end <= filed
            group by all
        ),
        own as (   -- each data file's own date: the last such day both end
            select e.cik, e.accession_number, max(e.day) as day from ends e where e.both group by all
        )
        select f.cik, f.taxonomy, f.tag, f.unit, f.period_start, f.period_end, f.val, f.accession_number as accn, f.fy,
               f.fp, f.form, f.filed, null::varchar as frame, f.fetched_at
        from {FILE_FACTS} f
        join own o on o.cik = f.cik and o.accession_number = f.accession_number
        where f.tag is not null
          -- rule: Reads a report's own data file only when the SEC's tables hold none of its figures
          and f.accession_number not in (select distinct accn from raw.sec_facts)
          -- rule: Reads only the period the report covers, ending on its own date, and its cover
          and (f.period_end = o.day or f.taxonomy = 'dei')
        union all
        select * from ({own_retained()})
        union all
        select * from ({own_shares()})"""


def own_retained() -> str:
    """Each report's retained earnings under a name of the company's own, from its data file, as SQL in raw.sec_facts'
    columns: under the standard name, filed when its report was. The data file of a report the SEC's tables hold is
    read for this alone, where its balance sheet there gives no retained earnings (sec.retained_files_to_read).
    Microsoft's 10-Q for its quarter to September 2011 gave its retained deficit of 4,101 million only as
    msft:RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax. Only a balance on the
    report's own date, the only such line its file gives that day, where the tables give that report no retained
    earnings by the standard name for that day. And only a name that is the standard one, or the standard one and
    another line after it, as Microsoft's adds its other comprehensive income. Any other ending names a part:
    Gain Therapeutics' ganx:RetainedEarningsAccumulatedDeficitExcludingCurrentPeriodEarningsLoss is its deficit
    before the period's loss, which its balance sheet prints beside it. Each figure so taken equals its printed
    balance sheet's line (docs/retained_own_names_test.md)."""
    retained = CONCEPTS["retained_earnings"][2][0].split(":")[1]
    standard = ", ".join(f"'{name}'" for _, name in data_files.TAXONOMIES)
    return f"""
        select cik, 'us-gaap' as taxonomy, '{retained}' as tag, unit, period_start, period_end, val,
               accession_number as accn, fy, fp, form, filed, null::varchar as frame, fetched_at
        from (
            select f.*
            from {FILE_FACTS} f
            join (select distinct cik, accession_number, report_date from raw.sec_filings) s
              on s.cik = f.cik and s.accession_number = f.accession_number
            -- rule: Reads a name of the company's own for retained earnings, as the standard name
            where f.taxonomy not in ({standard}) and starts_with(f.tag, '{retained}')
              -- rule: Only in dollars, and a balance on the report's own date
              and f.unit = 'USD' and f.period_start is null and f.period_end = s.report_date
              -- rule: Only where the SEC's tables give the report no retained earnings that day
              and not exists (select 1 from raw.sec_facts x
                              where x.cik = f.cik and x.accn = f.accession_number and x.period_end = f.period_end
                                and x.taxonomy = 'us-gaap' and x.tag = '{retained}' and x.period_start is null)
            -- rule: Only the one such line its file gives that day
            qualify count(*) over (partition by f.cik, f.accession_number, f.period_end) = 1
        )
        -- rule: Only the standard name, or it and another line after it: any other ending names a part
        where tag = '{retained}' or starts_with(tag, '{retained}And')"""


# Net income, as a weighted average share count under a name of the company's own is checked by it: net income over
# the count gives the report's EPS on its basis (own_shares)
OWN_COUNT_INCOME = {
    "basic": ("NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"),
    "diluted": (
        "NetIncomeLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
        "NetIncomeLossAvailableToCommonStockholdersDiluted",
    ),
}
# Words in a company's own name for an average count that mark one its EPS is not worked on: Marine Products'
# mpx:WeightedAverageNumberOfSharesIncludingParticipatingSecuritiesOutstandingDiluted counts restricted shares its EPS
# leaves out
NOT_ITS_EPS = ("antidilut", "participat")


def own_shares() -> str:
    """Each report's weighted average share counts under names of the company's own, from its data file, as SQL in
    raw.sec_facts' columns: under the standard name for its basis, filed when its report was. The data file is read for
    these alone where the report's statements give an EPS and no average count (sec.share_files_to_read). Hudson
    Pacific's 10-Q for its quarter to June 2013 gave its count, 56,075,747, only as
    hpp:WeightedAverageNumberSharesOutstandingBasicAndDiluted. A count is read only in shares, over a quarter or the
    year so far ending on the report's own date (sec.PERIOD_DAYS), and only on the basis its name says: Basic, Dilut or
    both, and none if it says one its EPS is not worked on (NOT_ITS_EPS). Only where the report's statements give no
    average count on that basis for that period (sec.AVERAGE_COUNTS), and give an EPS on that basis fine enough to check
    it (sec.PINS), which net income over the count gives within half its last digit (OWN_COUNT_INCOME). Not where any
    report gives that period a count on that basis more than 1% apart (STAND_IN_TOLERANCE): another share basis, as
    after a split. Read, one on the old basis would turn away every count a later report gives for basic and diluted
    at once (EVERYWHERE), its own year's too. And only the one value that passes for its basis and period. Its
    statements are its lines in the SEC's tables, or in its own data file where they hold none of its figures. A count
    for the year so far gives a quarter as one under the standard name does (SHARES_EPS). It names no fiscal year or
    quarter: a data file's fiscal year can be a year later than the SEC's tables give for the same report, as at 26 of
    487 companies. In the test, each count so taken equaled its printed income statement's line
    (docs/own_share_counts_test.md: 43 of 43)."""

    def names(*groups):
        return ", ".join(sorted({f"'{name}'" for group in groups for name in group}))

    def by_basis(group, row):
        return f"(case {row}.basis when 'basic' then [{names(group['basic'])}] else [{names(group['diluted'])}] end)"

    every = names(*sec.AVERAGE_COUNTS.values(), *sec.PER_SHARE.values(), *OWN_COUNT_INCOME.values())
    counts = names(*sec.AVERAGE_COUNTS.values())
    standard = names(name for _, name in data_files.TAXONOMIES)
    basic, diluted = (CONCEPTS[f"shares_{basis}_average"][2][0].split(":")[1] for basis in ("basic", "diluted"))
    return f"""
        with own as (   -- each line under a name of the company's own for a weighted average share count
            select * from {FILE_FACTS}
            -- rule: Reads a name of the company's own for a weighted average share count
            where taxonomy not in ({standard}) and starts_with(tag, '{data_files.AVERAGE_SHARES}')
        ),
        statements as (   -- the lines that check such a count, of each report that gives one: in the SEC's
                          -- tables, or in its own data file where they hold none of its figures
            select cik, accn, tag, unit, period_start, period_end, val from raw.sec_facts
            where taxonomy = 'us-gaap' and period_start is not null and tag in ({every})
              and accn in (select accession_number from own)
            union all
            select cik, accession_number, tag, unit, period_start, period_end, val from {FILE_FACTS}
            where taxonomy = 'us-gaap' and period_start is not null and tag in ({every})
              and accession_number in (select accession_number from own)
              and accession_number not in (select distinct accn from raw.sec_facts)
        ),
        counts as (   -- each count the SEC's tables give the company under the names the clean layer reads, any
                      -- report's, or a data file's where they hold none of its figures
            select cik, tag, period_start, period_end, val from raw.sec_facts
            where taxonomy = 'us-gaap' and unit = 'shares' and tag in ({counts})
              and cik in (select cik from own)
            union all
            select cik, tag, period_start, period_end, val from {FILE_FACTS}
            where taxonomy = 'us-gaap' and unit = 'shares' and tag in ({counts})
              and cik in (select cik from own) and accession_number not in (select distinct accn from raw.sec_facts)
        ),
        lines as (
            select f.*, b.basis
            from own f
            join (select distinct cik, accession_number, report_date from raw.sec_filings) s
              on s.cik = f.cik and s.accession_number = f.accession_number
            -- rule: Reads a count on the basis its name says: Basic, Dilut or both
            join (values ('basic', 'basic'), ('diluted', 'dilut')) b(basis, word) on contains(lower(f.tag), b.word)
            -- rule: And none whose name says its EPS is not worked on it
            where not regexp_matches(lower(f.tag), '{"|".join(NOT_ITS_EPS)}')
              -- rule: Only in shares, over a quarter or the year so far ending on the report's own date
              and f.unit = 'shares' and f.period_end = s.report_date
              and date_diff('day', f.period_start, f.period_end) between {sec.PERIOD_DAYS[0]} and {sec.PERIOD_DAYS[1]}
        ),
        checked as (
            select l.*,
                   count(distinct l.val) over (partition by l.cik, l.accession_number, l.basis, l.period_start,
                                                            l.period_end) as values_passing
            from lines l
            -- rule: Only where the report's statements give no average count on that basis for that period
            where not exists (
                select 1 from statements x
                where x.cik = l.cik and x.accn = l.accession_number and x.period_start = l.period_start
                  and x.period_end = l.period_end and list_contains({by_basis(sec.AVERAGE_COUNTS, "l")}, x.tag))
              -- rule: Only where no report gives the period a count on that basis 1% apart: another share basis
              and not exists (
                select 1 from counts x
                where x.cik = l.cik and x.period_start = l.period_start and x.period_end = l.period_end
                  and list_contains({by_basis(sec.AVERAGE_COUNTS, "l")}, x.tag)
                  and abs(x.val - l.val) > {STAND_IN_TOLERANCE} * abs(l.val))
              -- rule: Only where net income over it gives their EPS on that basis within half its last digit, an
              -- EPS fine enough to check it
              and exists (
                select 1
                from statements e
                join statements i on i.cik = e.cik and i.accn = e.accn and i.period_start = e.period_start
                                 and i.period_end = e.period_end
                where e.cik = l.cik and e.accn = l.accession_number and e.period_start = l.period_start
                  and e.period_end = l.period_end
                  and e.unit = 'USD/shares' and list_contains({by_basis(sec.PER_SHARE, "l")}, e.tag)
                  and {sec.half_digit("e.val")} <= {sec.PINS} * abs(e.val)
                  and i.unit = 'USD' and list_contains({by_basis(OWN_COUNT_INCOME, "l")}, i.tag)
                  and abs(i.val / l.val - e.val) <= {sec.half_digit("e.val")} + 1e-9)
        )
        select cik, 'us-gaap' as taxonomy, case basis when 'basic' then '{basic}' else '{diluted}' end as tag, unit,
               period_start, period_end, val, accession_number as accn,
               -- rule: Leaves the quarter's fiscal year and quarter to the report's other lines
               null::integer as fy, null::varchar as fp,
               form, filed, null::varchar as frame, fetched_at
        from checked
        -- rule: Only the one value that passes for its basis and period, read once
        where values_passing = 1
        qualify row_number() over (partition by cik, accession_number, basis, period_start, period_end order by tag) = 1"""


def pages_held(con: duckdb.DuckDBPyConnection) -> bool:
    """Whether the warehouse holds the old report pages' figures: from the first load of one on (sec-load-old-pages)."""
    return bool(
        con.execute(
            "select count(*) from duckdb_tables() where database_name = current_database() "
            f"and schema_name = 'raw' and table_name = '{PAGE_FIGURES.split('.')[1]}'"
        ).fetchone()[0]
    )


def page_names(every: bool = False) -> str:
    """Each figure read from an old report's page (PAGE_LINES) with the best name of the number it stands for
    (CONCEPTS), as SQL rows: figure, taxonomy, tag and unit. every: a row for each of its names, but no stand-in."""
    return ", ".join(
        f"('{figure}', '{name.split(':')[0]}', '{name.split(':')[1]}', '{CONCEPTS[figure][1]}')"
        for figure in PAGE_LINES
        for name in CONCEPTS[figure][2][: None if every else 1]
    )


# The words a company's name may gain or lose with no new name: its legal form, and ".com" as a word
LEGAL_FORMS = (
    "INC",
    "INCORPORATED",
    "CORP",
    "CORPORATION",
    "CO",
    "COMPANY",
    "LTD",
    "LIMITED",
    "PLC",
    "P L C",
    "LLC",
    "L L C",
    "LP",
    "L P",
    "LLP",
    "L L P",
    "NV",
    "N V",
    "SA",
    "S A",
    "AG",
    "SE",
    "BV",
    "PTE",
    "COM",
)


def name_letters(name: str) -> str:
    """A company's name as SQL, set to its letters and digits alone: upper case, with no spaces or punctuation, no
    legal form at its end (LEGAL_FORMS), no state tag such as /DE/, and no "The" before it. Two names that only differ
    in spelling, spacing or legal form give the same: "KFORCE  INC" and "KFORCE INC", "THESTREET COM" and
    "THESTREET, INC.", "Shire Ltd." and "Shire plc". name: the SQL of the name."""
    letters = f"upper(trim({name}))"
    letters = rf"regexp_replace({letters}, '\.COM\b', ' COM', 'g')"  # TheStreet.com: ".com" as a word
    letters = f"replace({letters}, '&', ' AND ')"
    letters = rf"regexp_replace({letters}, '\((NEW|OLD)\)', ' ', 'g')"
    letters = rf"regexp_replace({letters}, '/[A-Z ]*/?\s*$', '')"  # a state tag at its end, as /DE/
    letters = f"regexp_replace({letters}, '[.,''`\u2019]', '', 'g')"  # L.P. as LP, Kirkland's as Kirklands
    letters = f"trim(regexp_replace({letters}, '[^A-Z0-9]+', ' ', 'g'))"
    letters = f"regexp_replace({letters}, '( ({'|'.join(LEGAL_FORMS)}))+$', '')"
    letters = f"regexp_replace({letters}, '^THE ', '')"
    return f"replace({letters}, ' ', '')"


# A report the SEC's list dates within this many days of its filing is dated at its filing, not at the end of the
# period it covers: TheStreet's 10-Q for its quarter to 2010-09-30 is dated 2010-11-03, two days before it was filed.
# A rename that keeps the name still bars such a page (page_facts), judged by the date the SEC's list gives it. The
# clean layer now dates the page's figures by the period it gives (#335), so lifting that bar is left to a later fix
DATED_AT_FILING = 10
# The companies whose pages from before a rename stay barred, whatever it changed, each with why: the reader misreads
# their pages
STILL_BARRED = {
    6845: "Apogee: the reader takes no title Consolidated Results of Operations for an income statement, and reads a "
    "note's statement of its discontinued businesses instead (#314)",
    313478: "HKN, then Harken Energy: its annual report for 2005 prints its balance sheet in whole dollars, and the reader "
    "takes them for thousands: total assets of 153 billion for 153 million",
}


# A new name bars no page once the reports for periods after it repeat the figures printed before it: then they are one
# company's, as Apple Computer's and Apple's. Its report for the quarter to 2007-03-31 gives sales of 12,379 million
# for six months and 5,264 million for the quarter, so 7,115 million for the quarter to 2006-12-30, as the page from
# before the new name printed. At least this many figures repeat, and this share of those both sides give. After a
# reverse merger next to none do: none of the 12 Activision's reports give again after Vivendi's games business took
# it over in 2008. On production's copy of 2026-12-29, 215 of the 518 new names that barred pages are cleared so
NEW_NAME_REPEATS = 2
NEW_NAME_SHARE = 0.8


def still_barred() -> str:
    """The companies of STILL_BARRED, as SQL reads a list."""
    return "(" + (", ".join(str(cik) for cik in STILL_BARRED) or "null") + ")"


def renames() -> str:
    """Each former name of a company, as SQL: cik, the day it ended (day), and whether the name after it only changes
    its spelling, spacing or legal form (same). The name after it is the next former name to end, or the name the
    company has now. Same when the two give the same letters and digits (name_letters), or are one letter apart in a
    name of ten or more: "KFORCE  INC" to KFORCE INC, THESTREET COM to THESTREET, INC., STREEAMLINE to STREAMLINE. Not
    Brush Engineered Materials to Materion: a new name."""
    a, z = name_letters("name"), name_letters("next")
    return f"""
            select cik, day,
                   -- rule: A rename only changes spelling, spacing or legal form when its letters and digits stay
                   ({a} = {z}
                    -- rule: Or when it changes one letter of a name of ten or more, as STREEAMLINE to STREAMLINE
                    or (levenshtein({a}, {z}) <= 1 and length({a}) >= 10)) is true as same
            from (select cik, n.name, try_cast(left(n."to", 10) as date) as day,
                         coalesce(lead(n.name) over (partition by cik
                                                     order by try_cast(left(n."to", 10) as date),
                                                              try_cast(left(n."from", 10) as date), n.name),
                                  now) as next
                  from (select cik, name as now,
                               unnest(from_json(header->'formerNames',
                                                '[{{"name": "VARCHAR", "from": "VARCHAR", "to": "VARCHAR"}}]')) as n
                        from raw.sec_companies))"""


def _sheet_units() -> str:
    """The ctes of page_facts that find each page's balance sheet read in the wrong unit, sheet_units: cik,
    accession_number and scale, how many times too big its figures were read. They read its ctes names and as_read. The
    page's own reading, not a figure the company filed, is what is put right, so a report filed after it may show it:
    the figures printed stay the page's, only the unit it never named beside them changes."""
    balances = "(" + ", ".join(f"'{figure}'" for figure in PAGE_BALANCES) + ")"
    scales = ", ".join(f"({scale!r}::double)" for scale in SHEET_SCALES)

    def off(span: float) -> str:
        return " and ".join(
            f"b.val between b.{side} * k.scale / {span} and b.{side} * k.scale * {span}" for side in ("before", "after")
        )

    return f"""
        balances as (   -- each balance sheet figure a page or the SEC's tables give, as first filed for its day
            select cik, figure, period_end, first(val order by filed, accn, val) as val
            from (
                select cik, figure, period_end, abs(val) as val, filing_date as filed, accession_number as accn
                from as_read where days = 0 and figure in {balances} and val <> 0
                union all
                select f.cik, n.figure, f.period_end, abs(f.val), f.filed, f.accn
                from raw.sec_facts f
                join names n on n.taxonomy = f.taxonomy and n.tag = f.tag and n.unit = f.unit
                where f.period_start is null and n.figure in {balances} and f.val <> 0
                  and f.period_end < date '{PAGES_BEFORE}' + {SHEET_BESIDE_DAYS}
                  and f.cik in (select cik from as_read))
            group by all
        ),
        sides as (   -- each such figure's nearest before it and after it
            select cik, figure, period_end, lag(val) over w as before, lag(period_end) over w as day_before,
                   lead(val) over w as after, lead(period_end) over w as day_after
            from balances
            window w as (partition by cik, figure order by period_end)
        ),
        sheet_units as (   -- each page whose balance sheet was read in the wrong unit, and how many times too big
            select b.cik, b.accession_number, k.scale
            from (select p.cik, p.accession_number, p.figure, abs(p.val) as val, s.before, s.after
                  from as_read p
                  join sides s on s.cik = p.cik and s.figure = p.figure and s.period_end = p.period_end
                  where p.days = 0 and p.val <> 0 and p.period_end - s.day_before <= {SHEET_BESIDE_DAYS}
                    and s.day_after - p.period_end <= {SHEET_BESIDE_DAYS}) b
            cross join (values {scales}) k(scale)
            group by all
            -- rule: Finds a sheet whose total assets are a thousand or a million times off on both sides
            having bool_or(b.figure = 'total_assets' and {off(SHEET_SPAN)})
               -- rule: And whose other lines nearly all are too: a new company's first money is no misread
               and count(*) >= {SHEET_LINES}
               and count(*) filter ({off(SHEET_LINE_SPAN)}) >= {SHEET_AGREES} * count(*)
        ),"""


def page_facts(files: bool = True, worked: bool = False) -> str:
    """The figures each old report's printed page gives, as SQL, in raw.sec_facts' columns: each under the best name
    of the number it stands for, filed when its report was, with the period's start the page leaves unsaid. Only a page
    of a report the SEC's tables hold none of the figures of, nor its own data file, of a 10-K or 10-Q filed before
    PAGES_BEFORE, filed under one company alone. Not a page whose total assets are those another company gave for the
    same day, one it files joint reports with (joint_holders), unless it usually holds their figures: the page printed
    that company's statements first, as Spire Missouri's report of 2010 printed its parent's. And not a page from
    before the company changed its name, or reported it was no longer a shell, by its first report with figures in the
    tables: after a reverse merger its later reports give the history of the company that merged in, not the shell's.
    A rename that only changes the spelling, spacing or legal form of its name is no change (renames): Kforce's former
    name, "KFORCE  INC" with two spaces, ended two days before its first report in the tables, and barred its pages
    back to 2006. Nor is a new name one once the reports for periods after it repeat the figures printed before it
    (NEW_NAME_REPEATS), as Apple's do Apple Computer's. A page the later reports give two or more figures for, and
    repeat none of, may still be another company's, from before a merger under the old name: it stays barred, with
    every page before it. The end of a shell bars its pages whatever they give. Any of these renames still bars a page
    dated at its filing (DATED_AT_FILING) and the pages of a company the reader misreads (STILL_BARRED). A 10-Q's cash
    flow statement is read only over its year so far, all it gives, each of its lines (CASH_FLOW_LINES): the reader
    took Domino's two fiscal quarters to June 2010 for three months, and that figure would stand as the quarter's own
    over every later report's year so far. A balance sheet read a thousand or a million times too big or too small
    beside the company's own before and after it is read in the unit that brings it in line (_sheet_units). files:
    whether the warehouse holds the data files' figures (files_held). worked: instead, each page's total liabilities,
    printed or worked out from its bottom line less equity, one row each: cik, accn, period_end, val and printed:
    whether the page printed it for a balance sheet of the report's own date, give or take OWN_REPORT_DAYS. They only
    fill, as the clean layer's own
    worked-out ones (_worked_liabilities): later reports seldom print the total again, so a page's would stand over
    each later balance sheet. The figure read from Abbott's page for 2007, 1.0 billion, stood over the 21.9 billion
    its later reports work out."""
    data_files = (
        f"""
          -- rule: Nor one whose own data file is read
          and p.accession_number not in (select accession_number from {FILE_FACTS} where tag is not null)"""
        if files
        else ""
    )
    read_from = f"select accn from raw.sec_facts union select accession_number from {FILE_FACTS} where tag is not null"
    ctes = f"""
        with names (figure, taxonomy, tag, unit) as (values {page_names()}),
        {joint_holders()},
        own_ends as (   -- the day each page's figures end: the period its headings give
            select cik, accession_number, max(period_end) as day from {PAGE_FIGURES}
            where figure is not null group by all
        ),
        dated as (   -- each report with its own date
            select s.cik, s.accession_number, s.form, s.filing_date,
                   case
                       -- rule: Dates a page by the period it gives where the SEC's index gives the day it was filed
                       when abs(date_diff('day', s.report_date, s.filing_date)) <= {NEAR_DAYS} and o.day is not null
                       then o.day else s.report_date end as report_date
            from raw.sec_filings s
            left join own_ends o on o.cik = s.cik and o.accession_number = s.accession_number
        ),
        filings as (   -- each 10-K and 10-Q: its form, its own date and the day it was filed
            select distinct cik, accession_number, form, report_date, filing_date
            from dated
            where form in {forms()}
        ),
        first_filed as (   -- the day each company's first report the clean layer reads figures of went public
            select cik, min(timezone('{ZONE}', acceptance_datetime::timestamptz)::date) as day
            from raw.sec_filings
            where form in {forms(amended=True)}
              and accession_number in ({read_from if files else "select accn from raw.sec_facts"})
            group by all
        ),
        changed as (   -- each day a company's former name ended, and whether the name stayed (renames), or it
                       -- reported it was no longer a shell (8-K 5.06)
            select distinct cik, day, same, false as shell from ({renames()})
            union
            select distinct cik, filing_date, false, true from raw.sec_filings
            where form like '8-K%' and items like '%5.06%'
        ),
        assets as (   -- each company's total assets for each day, as the SEC's tables or a page gave them
            select cik, period_end, val from raw.sec_facts where tag = 'Assets' and taxonomy = 'us-gaap'
            union
            select cik, period_end, val from {PAGE_FIGURES} where figure = 'total_assets'
        ),
        own_pages as (   -- each page that may be read, whatever name its company had, with its filing
            select f.*
            from (select distinct cik, accession_number from {PAGE_FIGURES} where figure is not null) p
            join filings f on f.cik = p.cik and f.accession_number = p.accession_number
            -- rule: Reads a report's printed page only when the SEC's tables hold none of its figures
            where p.accession_number not in (select distinct accn from raw.sec_facts){data_files}
              -- rule: Reads only pages filed before 2012, the years the reading test checks
              and f.filing_date < date '{PAGES_BEFORE}'
              -- rule: Reads no page filed under two companies or more: its first statements are one company's
              and p.accession_number not in (select accession_number from raw.sec_filings
                                             group by all having count(distinct cik) > 1)
              -- rule: Nor one whose total assets a company it files with gave for that day: it printed theirs
              and not exists (select 1 from {PAGE_FIGURES} a
                               join (select distinct one, other from pairs) j on j.one = a.cik
                               join assets o on o.cik = j.other and o.period_end = a.period_end and o.val = a.val
                               where a.cik = p.cik and a.accession_number = p.accession_number
                                 and a.figure = 'total_assets'
                                 -- rule: Unless it usually holds the figures of the reports the two file together
                                 and not exists (select 1 from usual u where u.one = j.other and u.other = j.one))
        ),
        printed as (   -- each figure those pages print for their own report's period
            select g.cik, g.accession_number as accn, g.figure, g.days, g.val, p.report_date as day
            from {PAGE_FIGURES} g
            join own_pages p on p.cik = g.cik and p.accession_number = g.accession_number
            where g.val <> 0 and abs(date_diff('day', g.period_end, p.report_date)) <= {NEAR_DAYS}
        ),
        given_again as (   -- each figure a page prints beside what a later report gives for the same period: the SEC's
                           -- tables, or a later page, whose year so far less its own quarter is the quarters before
            select p.cik, p.accn, p.figure, p.days, p.day, p.val, f.val as later, r.report_date as later_day
            from printed p
            join (values {page_names(every=True)}) n (figure, taxonomy, tag, unit) on n.figure = p.figure
            join raw.sec_facts f on f.cik = p.cik and f.taxonomy = n.taxonomy and f.tag = n.tag and f.unit = n.unit
                                and abs(date_diff('day', f.period_end, p.day)) <= {OWN_REPORT_DAYS}
            join (select distinct cik, accession_number, report_date from raw.sec_filings
                  where form in {forms(amended=True)}) r on r.cik = f.cik and r.accession_number = f.accn
            where case when p.days > 0 then abs(f.period_end - f.period_start + 1 - p.days) <= {NEAR_DAYS}
                       else f.period_start is null end
            union all
            select p.cik, p.accn, p.figure, p.days, p.day, p.val, y.val - q.val, y.day
            from printed y
            join printed q on q.cik = y.cik and q.accn = y.accn and q.figure = y.figure
                          and q.days between 75 and 105 and y.days - q.days between 60 and 200
            join printed p on p.cik = y.cik and p.figure = y.figure and p.day < y.day
                          and abs(date_diff('day', p.day, y.day) - q.days) <= {NEAR_DAYS}
                          and abs(y.days - q.days - p.days) <= {NEAR_DAYS}
            where y.figure in ({", ".join(f"'{c}'" for c in FLOWS)})
        ),
        one_company as (   -- each new name whose later reports repeat the figures printed before it
            select cik, day
            from (select c.cik, c.day, g.accn, g.figure, g.days,
                         bool_or(abs(g.later - g.val) <= {OWN_QUARTER} * abs(g.val)) as repeats
                  from changed c
                  join given_again g on g.cik = c.cik and g.day < c.day and g.later_day >= c.day
                  group by all)
            group by cik, day
            -- rule: Takes a new name for the same company when its later reports repeat the older figures
            having count(*) filter (where repeats) >= greatest({NEW_NAME_REPEATS}, {NEW_NAME_SHARE} * count(*))
        ),
        none_again as (   -- each page none of whose figures a later report repeats, though it gives two or more
            select cik, day
            from (select cik, accn, day, figure, days,
                         bool_or(abs(later - val) <= {OWN_QUARTER} * abs(val)) as repeats
                  from given_again group by all)
            group by cik, accn, day
            having count(*) >= {NEW_NAME_REPEATS} and not bool_or(repeats)
        ),
        pages as (   -- each page read, with its filing
            select f.* from own_pages f
            -- rule: Reads no page from before the company changed its name or ended as a shell
            where not exists (
                select 1 from changed c join first_filed m on m.cik = c.cik
                where c.cik = f.cik and c.day > f.report_date and c.day <= m.day
                  and (c.shell
                       -- rule: Takes no rename that keeps the name, as KFORCE  INC to KFORCE INC
                       or (not c.same
                           -- rule: Nor a new name its later reports show is one company, as Apple Computer to Apple
                           and ((c.cik, c.day) not in (select cik, day from one_company)
                                -- rule: Unless that page, or one up to the new name, gives figures none repeats
                                or exists (select 1 from none_again o
                                           where o.cik = f.cik and o.day >= f.report_date and o.day < c.day)))
                       -- rule: Unless the page is dated at its filing, or its company is still barred
                       or exists (select 1 from raw.sec_filings x
                                  where x.cik = f.cik and x.accession_number = f.accession_number
                                    and date_diff('day', x.report_date, x.filing_date) <= {DATED_AT_FILING})
                       or c.cik in {still_barred()}))
        ),
        years as (   -- each day a company's fiscal year ended: its annual reports' own dates
            select cik, report_date as day from dated
            where regexp_matches(form, '^10-?K') and report_date is not null
        ),
        as_read as (   -- each figure as the reader read it
            -- rule: Dates each figure the report's own date: a page gives only the period its report covers
            select g.cik, g.accession_number, g.figure, g.val, p.report_date as period_end, g.days, g.fetched_at,
                   g.how, n.taxonomy, n.tag, n.unit, p.form, p.filing_date, g.period_end as printed_end
            from {PAGE_FIGURES} g
            join pages p on p.cik = g.cik and p.accession_number = g.accession_number
            -- rule: Reads each figure under the best name of the number it stands for
            join names n on n.figure = g.figure
            -- rule: Reads a 10-Q's cash flow statement only over its year so far, all it gives
            where p.form <> '10-Q' or g.figure not in {_cash_flow_lines()}
               or exists (select 1 from years y where y.cik = g.cik and y.day < p.report_date
                            and abs(date_diff('day', y.day, p.report_date) - g.days) <= {NEAR_DAYS})
        ),
{_sheet_units().lstrip(chr(10))}
        figures as (
            -- rule: Reads a sheet a thousand or a million times off the company's others in their unit
            select p.* replace (case when p.days = 0 and p.figure in ({", ".join(f"'{f}'" for f in PAGE_BALANCES)})
                                     then p.val / coalesce(u.scale, 1) else p.val end as val)
            from as_read p
            left join sheet_units u on u.cik = p.cik and u.accession_number = p.accession_number
        ),
        ends as (   -- each day one of a company's periods ends: its reports' own dates
            select cik, report_date as day from dated
            where regexp_matches(form, '^10-?[KQ]') and report_date is not null
        ),
        starts as (   -- each flow's start: the day after the period end nearest its length before its end
            select f.cik, f.accession_number, f.figure, f.period_end, f.days, e.day + 1 as period_start
            from (select distinct cik, accession_number, figure, period_end, days from figures where days > 0) f
            join ends e on e.cik = f.cik and e.day < f.period_end
                       and abs(date_diff('day', e.day, f.period_end) - f.days) <= {NEAR_DAYS}
            -- rule: Starts a flow the day after the company's period end nearest its length before its end
            qualify row_number() over (partition by f.cik, f.accession_number, f.figure, f.period_end, f.days
                                       order by abs(date_diff('day', e.day, f.period_end) - f.days), e.day desc) = 1
        )"""
    if worked:
        return f"""{ctes}
        select cik, accession_number as accn, period_end, val,
               -- rule: Says whether the page printed it, for a balance sheet of the report's own date
               how is distinct from 'worked out'
                   and abs(date_diff('day', printed_end, period_end)) <= {OWN_REPORT_DAYS} as printed
        from figures
        -- rule: Takes each page's total liabilities, printed or worked out
        where figure = 'total_liabilities'"""
    return f"""{ctes}
        select f.cik, f.taxonomy, f.tag, f.unit,
               case when f.days > 0 then coalesce(
                   s.period_start,
                   -- rule: With no such end, counts its months back from a month's end, else its days
                   case when last_day(f.period_end) = f.period_end
                        then last_day(f.period_end - to_months(round(f.days / 30.44)::integer)) + 1
                        else f.period_end - f.days + 1 end) end as period_start,
               f.period_end, f.val, f.accession_number as accn, null::integer as fy, null::varchar as fp, f.form,
               f.filing_date as filed, null::varchar as frame, f.fetched_at
        from figures f
        left join starts s on s.cik = f.cik and s.accession_number = f.accession_number and s.figure = f.figure
                          and s.period_end = f.period_end and s.days = f.days
        -- rule: Reads a page's total liabilities only to fill: a later report's balance sheet takes over
        where f.figure <> 'total_liabilities'"""


def read_facts(
    moved: str = "moved",
    files: str | None = "file_figures",
    facts: str = "raw.sec_facts",
    outside: str = NONE_LEFT_OUT,
    pages: str | None = None,
) -> str:
    """The SEC's numbers as the clean layer reads them, as SQL: raw.sec_facts with each joint report's figures under
    their owner, the figures of each report's own data file whose figures the tables hold none of, and those of each
    old report's printed page. moved: the joint reports, a table or a query in brackets. files: the data files'
    figures, a table or a query in brackets, or None while the warehouse holds none. facts: raw.sec_facts, or some of
    its rows as a query in brackets. outside: the companies the pool leaves out (left_out), as SQL: none of the figures
    under one is read, a data file's or a page's either. pages: the old report pages' figures (page_facts), a table or a
    query in brackets, or None while the warehouse holds none."""
    read = owned_facts(moved, facts, outside)
    if files is not None:
        read += f"""
        union all
        select * from {files}
        -- rule: Reads no data file's figures under a company the pool leaves out
        where cik not in ({outside})"""
    if pages is not None:
        read += f"""
        union all
        select * from {pages}
        -- rule: Reads no printed page's figures under a company the pool leaves out
        where cik not in ({outside})"""
    return read


def _joint_reports(con) -> None:
    """The temp table moved: each joint report whose figures the SEC put under a company other than their owner. The
    temp table file_figures: the figures of each report's own data file whose figures the SEC's tables hold none of.
    And the temp view facts, raw.sec_facts with each joint report's figures under their owner and none left under a
    company the pool leaves out, and those figures beside them, also none under such a company. Raw itself stays as
    received. The temp table page_figures: the figures of each old report's printed page, kept apart from the facts:
    they only fill the build from the filings (_fill_from_pages). And page_liabilities: each page's total liabilities,
    which only fill (_worked_liabilities)."""
    outside = left_out(con)
    con.execute(f"create or replace temp table moved as {joint_reports(outside)}")
    if files_held(con):
        con.execute(f"create or replace temp table file_figures as {file_facts()}")
    if pages_held(con):
        con.execute(f"""
            create or replace temp table page_figures as
            select * from ({page_facts(files_held(con))})
            -- rule: Reads no printed page's figures under a company the pool leaves out
            where cik not in ({outside})""")
        con.execute(f"""
            create or replace temp table page_liabilities as
            select * from ({page_facts(files_held(con), worked=True)}) where cik not in ({outside})""")
    _filings(con, outside)


def _filings(con, outside: str) -> None:
    """The temp view facts: the filings' figures as the clean layer reads them (read_facts), the joint reports' under
    their owner and the data files' beside them, none under a company the pool leaves out (outside, as SQL)."""
    files = "file_figures" if files_held(con) else None
    con.execute(f"create or replace temp view {FACTS} as {read_facts(files=files, outside=outside)}")


def _accepted(con) -> None:
    """The temp table accepted: when each filing the numbers are read from went public, its SEC acceptance time, the
    moment it counts from in any judgement of a figure by the company's other figures (#120). Any form counts: a
    current report's figures are evidence too."""
    files = " union select accn from file_figures" if files_held(con) else ""
    files += " union select accn from page_figures" if pages_held(con) else ""
    con.execute(f"""
        create or replace temp table accepted as   -- when each filing went public
        -- rule: Notes when each filing went public, for every filing the numbers are read from
        select accession_number as accn, min(acceptance_datetime::timestamptz) as since
        from raw.sec_filings
        where acceptance_datetime is not null and accession_number in (select accn from raw.sec_facts{files})
        group by all""")


def _trusted(t: str, row: str = "") -> str:
    """SQL: whether a stand-in is kept by how its company's figures agreed by then, t a row of read_trust (beside,
    agreed, near), row the stand-in's (its concept, taxonomy and name, t's by default): it agreed with the total nearly
    always, or it never met one and is not in SHOWN, or it is a revenue name not in SHOWN that came within 2% nearly
    always. A like name must have agreed on at least LIKE_AGREED dates too."""
    row = row or t
    return (
        f"(case when coalesce({t}.beside, 0) = 0 then not {_shown(row)} "
        f"when {_like(row)} then {t}.agreed >= {STAND_IN_AGREEMENT} * {t}.beside and {t}.agreed >= {LIKE_AGREED} "
        f"else {t}.agreed >= {STAND_IN_AGREEMENT} * {t}.beside "
        f"or ({row}.concept in {_near_fills()} and {t}.near >= {STAND_IN_AGREEMENT} * {t}.beside "
        f"and not {_shown(row)}) end)"
    )


def _filling(t: str) -> str:
    """SQL: whether a stand-in only fills a date by how its company's figures agreed by then, t a row of read_trust:
    it met the total, and agreed less than nearly always."""
    return f"(coalesce({t}.beside, 0) > 0 and {t}.agreed < {STAND_IN_AGREEMENT} * {t}.beside)"


def _reported(con) -> None:
    """Every reported number we use, before the checks: the temp table reported_all, each filing's figure for each
    period as it was read when the filing went public, one row per change. And the temp table turned: for each period
    whose reading changed after a filing, each filing's figure at each moment its reading changed. A rule that judges
    a figure by the company's other figures counts only those public by then (#120), so a later report that changes
    the judgement changes the period from that moment on, and the versions before it stay as they were.
    A flow, or an average share count a quarter's is worked out from (SHARES_EPS), is kept only when it spans whole
    quarters, or a flow the nine months of a year of 12 and 16 week quarters. Any other average is kept only when it
    spans one quarter. A figure for a day after its report went public is a slip in the filing and is
    never read: Energy Focus's report of August 2012 gave figures for the quarter ending December 2019. Reads
    report_dates and accepted. Read in PASSES, each a share of the companies: a company's numbers are read on their
    own."""
    for share in range(PASSES):
        facts = f"(select * from {FACTS} where hash(cik) % {PASSES} = {share})"
        con.execute(f"""
        create or replace temp table read_candidates as   -- each figure under one of our names, with when its
                                                         -- filing went public
        with named as (
            select f.cik, c.concept, c.kind, c.priority, c.stand_in, c.tag as name, c.taxonomy,
                   f.period_start, f.period_end, f.val, f.accn
            -- rule: Takes each number filed under one of our names
            from {facts} f
            join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit
        ),
        parts as (   -- each name joined by +, once per part
            select concept, kind, priority, stand_in, taxonomy, unit, tag as name,
                   unnest(string_split(tag, '+')) as part
            from clean.concepts
            where tag like '%+%'
        ),
        summed as (
            -- rule: Adds up a number's parts when a filing gives them all for the same period
            select cik, concept, kind, priority, stand_in, name, taxonomy, period_start, period_end, sum(val) as val, accn
            from (select f.cik, p.concept, p.kind, p.priority, p.stand_in, p.taxonomy, p.name, f.tag,
                         f.period_start, f.period_end, f.accn, min(f.val) as val
                  from {facts} f
                  join parts p on p.taxonomy = f.taxonomy and p.part = f.tag and p.unit = f.unit
                  group by all)
            group by cik, concept, kind, priority, stand_in, name, taxonomy, period_start, period_end, accn
            having count(*) = len(string_split(name, '+'))
        ),
        filed as (select * from named union all by name select * from summed),
        flipped as (   -- a filing's period that gives revenue and every cost we read below zero: its signs are turned
            select cik, accn, period_start, period_end
            from filed
            where concept in ('revenue', 'cost_of_revenue', 'research_and_development', 'selling_general_admin',
                              'operating_expenses')
              and period_start is not null
            group by all
            having bool_or(concept = 'revenue' and val < 0) and not bool_or(concept = 'revenue' and val > 0)
               and bool_or(concept <> 'revenue' and val < 0) and not bool_or(concept <> 'revenue' and val > 0)
        )
        select c.* replace (
                   -- rule: Turns back the signs of a filing that gives a period's revenue and costs all below zero
                   case when x.cik is null then c.val
                        when c.concept in ('revenue', 'cost_of_revenue', 'research_and_development',
                                           'selling_general_admin', 'operating_expenses', 'interest_expense')
                             then abs(c.val)
                        when c.concept in ('gross_profit', 'operating_income') then -c.val
                        else c.val end as val),
               a.since
        from filed c
        -- rule: Notes when each figure's filing went public: the moment it counts from in any judgement
        join accepted a on a.accn = c.accn
        left join flipped x on x.cik = c.cik and x.accn = c.accn and x.period_start = c.period_start
                           and x.period_end = c.period_end
        -- rule: Reads no profit below operating income from such a filing, whose sign it cannot tell
        where x.cik is null or c.concept not in ('pretax_income', 'income_tax', 'net_income')""")
        con.execute(f"""
        create or replace temp table read_parts as   -- whether each own revenue name is only a part for its company,
                                                    -- from each moment on, by the reports public by then
        with seen as (   -- each report giving a company's own revenue name beside another for one period, and whether
                         -- under a fifth of it
            select a.cik, a.concept, a.name, a.since, a.accn, a.period_start, a.period_end,
                   bool_or(abs(a.val) < {PART_SHARE} * b.val) as small
            from read_candidates a
            join read_candidates b on b.cik = a.cik and b.concept = a.concept and b.accn = a.accn
                                  and b.period_end = a.period_end and b.period_start is not distinct from a.period_start
                                  and b.name <> a.name
            where a.concept = 'revenue' and not a.stand_in
            group by all
        )
        select cik, concept, name, since,
               -- rule: Finds a revenue name under a fifth of another in nearly all reports giving both by then
               sum(small) over w >= {STAND_IN_AGREEMENT} * sum(seen) over w as part
        from (select cik, concept, name, since, count(*) as seen, count(*) filter (where small) as small
              from seen group by all)
        window w as (partition by cik, concept, name order by since)""")
        con.execute(f"""
        create or replace temp table read_beside as   -- each stand-in next to the total its filing gives under the
                                                     -- number's own names ranked above it, from its filing on and
                                                     -- again each moment one of those names became or stopped being
                                                     -- only a part. A like name next to the total any filing gives,
                                                     -- from when both were public
        with turns as (   -- each moment a revenue name became only a part, or stopped being one
            select cik, concept, name, since
            from read_parts
            window w as (partition by cik, concept, name order by since)
            qualify part <> coalesce(lag(part) over w, false)
        ),
        pairs as (   -- each stand-in beside each of the number's own names ranked above it, in one filing and period
            select s.cik, s.concept, s.taxonomy, s.name, s.accn, s.period_start, s.period_end, s.val, s.since,
                   s.since as known, m.name as total_name, m.priority as total_priority, m.val as total
            from read_candidates s
            join read_candidates m on m.cik = s.cik and m.concept = s.concept and m.accn = s.accn
                                  and m.period_end = s.period_end and m.period_start is not distinct from s.period_start
                                  and not m.stand_in and m.priority < s.priority
            where s.stand_in
            union all
            -- rule: Holds a like name against the company's own figure for its period in any other filing too
            select s.cik, s.concept, s.taxonomy, s.name, s.accn, s.period_start, s.period_end, s.val, s.since,
                   greatest(s.since, m.since), m.name, m.priority, m.val
            from read_candidates s
            join read_candidates m on m.cik = s.cik and m.concept = s.concept and m.accn <> s.accn
                                  and m.period_end = s.period_end and m.period_start is not distinct from s.period_start
                                  and not m.stand_in and m.priority < s.priority
            where s.stand_in and {_like("s")}
        ),
        moments as (
            select distinct cik, concept, taxonomy, name, accn, period_start, period_end, val, known as moment from pairs
            union
            select p.cik, p.concept, p.taxonomy, p.name, p.accn, p.period_start, p.period_end, p.val, t.since
            from pairs p
            join turns t on t.cik = p.cik and t.concept = p.concept and t.name = p.total_name and t.since > p.since
        )
        select m.cik, m.concept, m.taxonomy, m.name, m.accn, m.period_start, m.period_end, m.val, m.moment,
               -- rule: Tests a stand-in against no name only a part at that moment, the newest public then
               first(p.total order by p.total_priority, p.known desc, p.total)
                   filter (where not coalesce(x.part, false)) as total
        from moments m
        join pairs p on p.cik = m.cik and p.concept = m.concept and p.taxonomy = m.taxonomy and p.name = m.name
                    and p.accn = m.accn and p.period_start is not distinct from m.period_start
                    and p.period_end = m.period_end and p.val = m.val and p.known <= m.moment
        asof left join read_parts x on x.cik = p.cik and x.concept = p.concept and x.name = p.total_name
                                   and x.since <= m.moment
        group by all""")
        con.execute(f"""
        create or replace temp table read_trust as   -- how often each company's stand-in agreed with the total it filed
                                                    -- beside it, and came near it, from each moment on
        with moves as (   -- how each stand-in beside a total changed its company's counts at each moment
            select cik, concept, taxonomy, name, moment,
                   counts::integer - coalesce(lag(counts::integer) over r, 0) as beside,
                   agrees::integer - coalesce(lag(agrees::integer) over r, 0) as agreed,
                   nears::integer - coalesce(lag(nears::integer) over r, 0) as near
            from (select *,
                         -- rule: Counts only a total above zero for a name in SHOWN: a zero beside a zero shows nothing
                         coalesce(total is not null and (not {_shown("b")} or total > 0), false) as counts,
                         coalesce(total is not null and (not {_shown("b")} or total > 0)
                                  and abs(val - total) <= {STAND_IN_TOLERANCE} * abs(total), false) as agrees,
                         coalesce(total is not null and (not {_shown("b")} or total > 0)
                                  and abs(val - total) <= {NEAR_TOLERANCE} * abs(total), false) as nears
                  from read_beside b)
            window r as (partition by cik, concept, taxonomy, name, accn, period_start, period_end, val order by moment)
        )
        select cik, concept, taxonomy, name, moment as since,
               -- rule: Counts how often it agreed, and came near, in the filings public by then
               sum(beside) over w as beside, sum(agreed) over w as agreed, sum(near) over w as near
        from (select cik, concept, taxonomy, name, moment, sum(beside) as beside, sum(agreed) as agreed,
                     sum(near) as near
              from moves group by all)
        window w as (partition by cik, concept, taxonomy, name order by moment)""")
        con.execute(f"""
        create or replace temp table read_nearby as   -- whether a dropped revenue stand-in's quarter still fills, by
                                                     -- the dates near it and by its year, from each moment on
        with turns as (   -- each moment a revenue name became only a part, or stopped being one
            select cik, concept, name, since
            from read_parts
            window w as (partition by cik, concept, name order by since)
            qualify part <> coalesce(lag(part) over w, false)
        ),
        in_doubt as (   -- each quarter a revenue stand-in gives, of a name its company dropped at some moment
            select distinct c.cik, c.concept, c.taxonomy, c.name, c.period_start, c.period_end
            from read_candidates c
            semi join (select distinct cik, concept, taxonomy, name from read_trust t
                       where coalesce(t.beside, 0) > 0 and not {_trusted("t")}) d
                   on d.cik = c.cik and d.concept = c.concept and d.taxonomy = c.taxonomy and d.name = c.name
            where c.stand_in and c.concept in {_near_fills()} and c.period_start is not null
              and abs(date_diff('day', c.period_start, c.period_end) - {QUARTER_DAYS}) <= 20
              -- rule: Leaves out a name in SHOWN: it is read only where the company agreed as a whole
              and not {_shown("c")}
        ),
        near_moves as (   -- how each date giving both within a year changed such a quarter's test, at each moment
            select q.cik, q.concept, q.taxonomy, q.name, q.period_start, q.period_end, b.moment,
                   (b.total is not null)::integer - coalesce(lag((b.total is not null)::integer) over r, 0) as seen,
                   coalesce(abs(b.val - b.total) > {STAND_IN_TOLERANCE} * abs(b.total), false)::integer
                       - coalesce(lag(coalesce(abs(b.val - b.total) > {STAND_IN_TOLERANCE} * abs(b.total), false)
                                      ::integer) over r, 0) as off
            from in_doubt q
            -- rule: Grades a dropped revenue stand-in's quarter by the dates giving both within a year
            join read_beside b on b.cik = q.cik and b.concept = q.concept and b.taxonomy = q.taxonomy
                              and b.name = q.name and abs(date_diff('day', b.period_end, q.period_end)) <= {NEARBY_DAYS}
            window r as (partition by q.cik, q.concept, q.taxonomy, q.name, q.period_start, q.period_end, b.accn,
                                      b.period_start, b.period_end, b.val order by b.moment)
        ),
        nearby as (   -- whether such a quarter agreed on every date giving both within a year, and there is one
            select cik, concept, taxonomy, name, period_start, period_end, moment as since,
                   -- rule: Passes the quarter only when every one of those dates agreed within 1%
                   sum(seen) over w > 0 and sum(off) over w = 0 as nearby
            from (select cik, concept, taxonomy, name, period_start, period_end, moment, sum(seen) as seen,
                         sum(off) as off
                  from near_moves group by all)
            window w as (partition by cik, concept, taxonomy, name, period_start, period_end order by moment)
        ),
        passing as (   -- each such quarter that passed by the dates near it at some moment: only those take the
                       -- test by the year
            select distinct cik, concept, taxonomy, name, period_start, period_end from nearby where nearby
        ),
        revenue_at as (   -- each revenue figure of a company with such a quarter, under one name, with when its
                          -- report went public
            select c.cik, c.concept, c.name, c.stand_in, c.priority, c.period_start, c.period_end, c.val,
                   s.acceptance_datetime::timestamptz as public_at
            from read_candidates c
            join report_dates s on s.cik = c.cik and s.accession_number = c.accn
            where c.concept in {_near_fills()} and c.period_start is not null and s.form in {forms(amended=True)}
              and c.cik in (select cik from passing)
        ),
        year_moments as (   -- each moment a figure that could test such a quarter by its year went public, or a
                            -- revenue name of the company became or stopped being only a part
            select distinct q.*, f.public_at as moment
            from passing q
            join revenue_at f on f.cik = q.cik and f.concept = q.concept and (not f.stand_in or f.name = q.name)
                             and abs(date_diff('day', f.period_end, q.period_end)) <= 400
            union
            select distinct q.*, t.since from passing q join turns t on t.cik = q.cik and t.concept = q.concept
        ),
        year_known as (   -- each such figure at each such moment, from the reports public by then
            select m.cik, m.concept, m.taxonomy, m.name, m.period_start, m.period_end, m.moment, f.stand_in,
                   f.priority, f.period_start as f_start, f.period_end as f_end, f.val, f.public_at
            from year_moments m
            join revenue_at f on f.cik = m.cik and f.concept = m.concept and (not f.stand_in or f.name = m.name)
                             and abs(date_diff('day', f.period_end, m.period_end)) <= 400 and f.public_at <= m.moment
            asof left join read_parts x on x.cik = f.cik and x.concept = f.concept and x.name = f.name
                                       and x.since <= m.moment
            -- rule: Tests with no name that is only a part at that moment
            where not coalesce(x.part, false)
        ),
        years as (   -- each year the company's own names give, as first filed by that moment
            select cik, concept, taxonomy, name, period_start, period_end, moment, f_start as year_start,
                   f_end as year_end, first(val order by public_at, priority) as val
            from year_known
            where not stand_in and abs(date_diff('day', f_start, f_end) - 4 * {QUARTER_DAYS}) <= 20
            group by all
        ),
        year_quarters as (   -- each quarter of the year holding such a quarter, as first filed by that moment: under
                             -- the company's own names first, else under the stand-in
            select y.cik, y.concept, y.taxonomy, y.name, y.period_start, y.period_end, y.moment, y.year_start,
                   y.year_end, y.val as year_val, f.f_end as quarter_end,
                   first(f.val order by f.stand_in, f.public_at, f.priority) as val
            from years y
            join year_known f on f.cik = y.cik and f.concept = y.concept and f.taxonomy = y.taxonomy
                             and f.name = y.name and f.period_start = y.period_start and f.period_end = y.period_end
                             and f.moment = y.moment
                             -- rule: Tests a quarter by its year only with quarters filed on their own, none worked out
                             and abs(date_diff('day', f.f_start, f.f_end) - {QUARTER_DAYS}) <= 20
                             and f.f_start >= y.year_start - {NEAR_DAYS} and f.f_end <= y.year_end + {NEAR_DAYS}
            where y.period_start >= y.year_start - {NEAR_DAYS} and y.period_end <= y.year_end + {NEAR_DAYS}
            group by all
        ),
        year_off as (   -- whether such a quarter's year's four quarters miss the company's own year, at each moment
            select m.cik, m.concept, m.taxonomy, m.name, m.period_start, m.period_end, m.moment,
                   coalesce(o.off, false) as off
            from year_moments m
            left join (select cik, concept, taxonomy, name, period_start, period_end, moment,
                              -- rule: Fails a quarter whose year's four quarters miss the year by more than 1%
                              bool_or(quarters = 4 and abs(total - year_val) > {STAND_IN_TOLERANCE} * abs(year_val))
                                  as off
                       from (select cik, concept, taxonomy, name, period_start, period_end, moment, year_start,
                                    year_end, year_val, count(*) as quarters, sum(val) as total
                             from year_quarters group by all)
                       group by all) o
                   on o.cik = m.cik and o.concept = m.concept and o.taxonomy = m.taxonomy and o.name = m.name
                  and o.period_start = m.period_start and o.period_end = m.period_end and o.moment = m.moment
        ),
        steps as (   -- each moment either test of such a quarter could change
            select cik, concept, taxonomy, name, period_start, period_end, since from nearby
            union
            select cik, concept, taxonomy, name, period_start, period_end, moment from year_moments
        )
        select s.cik, s.concept, s.taxonomy, s.name, s.period_start, s.period_end, s.since,
               -- rule: Passes a quarter by the dates near it unless its year's four quarters miss the year
               coalesce(n.nearby, false) and not coalesce(o.off, false) as passes
        from steps s
        asof left join nearby n on n.cik = s.cik and n.concept = s.concept and n.taxonomy = s.taxonomy
                               and n.name = s.name and n.period_start = s.period_start
                               and n.period_end = s.period_end and n.since <= s.since
        asof left join year_off o on o.cik = s.cik and o.concept = s.concept and o.taxonomy = s.taxonomy
                                 and o.name = s.name and o.period_start = s.period_start
                                 and o.period_end = s.period_end and o.moment <= s.since""")
        con.execute(f"""
        create or replace temp table read_apart as   -- whether a filing's figures under a name in EVERYWHERE are not
                                                    -- the company's own, from each moment on
        with own_counts as (   -- each figure of EVERYWHERE's numbers under the numbers' other names, with when its
                               -- report went public
            select n.cik, n.concept, n.period_end,
                   round(date_diff('day', n.period_start, n.period_end) / {QUARTER_DAYS}) as nq, n.val, n.accn,
                   s.acceptance_datetime::timestamptz as public_at
            from read_candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where n.concept in {_everywhere_numbers()} and not {_everywhere("n")} and s.form in {forms(amended=True)}
        ),
        shows as (   -- each such figure beside each of the company's own to the same day, and whether it shows the
                     -- figure wrong
            select e.cik, e.taxonomy, e.name, e.accn, e.concept, e.period_start, e.period_end, e.val,
                   o.concept as own_concept, o.nq, o.public_at, o.accn as own_accn, o.val as own_val,
                   case when o.nq = round(date_diff('day', e.period_start, e.period_end) / {QUARTER_DAYS})
                        -- rule: Finds one more than 1% from the company's own figure for as many quarters to that day
                        then abs(e.val - o.val) > {STAND_IN_TOLERANCE} * abs(o.val)
                        -- rule: Finds one over AVERAGE_STEP from one over more or fewer quarters: another share basis
                        else e.val not between o.val / {AVERAGE_STEP} and o.val * {AVERAGE_STEP} end as wrong
            from read_candidates e
            join own_counts o on o.cik = e.cik and o.period_end = e.period_end and {_everywhere("e", "o.concept")}
            where {_everywhere("e")}
        ),
        moves as (   -- how each own figure, the newest of its kind once public, changed what shows the figure wrong
            select cik, taxonomy, name, accn, public_at,
                   coalesce(wrong, false)::integer - coalesce(lag(coalesce(wrong, false)::integer) over r, 0) as wrong
            from shows
            window r as (partition by cik, taxonomy, name, accn, concept, period_start, period_end, val, own_concept, nq
                         order by public_at, own_accn, own_val)
        )
        select cik, taxonomy, name, accn, public_at as since,
               -- rule: Finds a filing whose figures under it the newest of the company's own by then show wrong
               sum(wrong) over w > 0 as apart
        from (select cik, taxonomy, name, accn, public_at, sum(wrong) as wrong from moves group by all)
        window w as (partition by cik, taxonomy, name, accn order by public_at)""")
        con.execute(f"""
        create or replace temp table eps_unread as   -- each EPS under CONTINUING's or PER_UNIT_OTHER's names that their
                                                    -- checks keep out: made apart, so the build stays in its memory
        with checked as (
            select n.cik, n.concept, n.accn, n.taxonomy, n.name, n.period_start, n.period_end, n.val, s.report_date
            from read_candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where {_eps_checked("n")}
        ),
        sold as (   -- the periods each such filing shows a business sold, closed or up for sale in
            select distinct cik, accn, period_end
            from {facts}
            where tag ilike '%DiscontinuedOperation%' and val <> 0 and accn in (select accn from checked)
        ),
        basis as ({eps_basis(facts, "select accn from checked")})
        select distinct n.cik, n.concept, n.accn, n.taxonomy, n.name, n.period_start, n.period_end, n.val
        from checked n
        left join basis b on b.cik = n.cik and b.accn = n.accn and b.period_start = n.period_start
                         and b.period_end = n.period_end
        -- rule: Reads EPS from continuing operations only for a period with no business sold
        where ({_continuing("n")} and exists (select 1 from sold x where x.cik = n.cik and x.accn = n.accn
                                              and x.period_end = n.period_end))
           -- rule: Reads a continuing or per unit EPS only for its report date, or a year or two before
           or not {eps_dated("n.period_end", "n.report_date")}
           -- rule: And only where its filing's net income over its count has its sign, within half to twice
           or not coalesce({eps_agrees("b", "n")}, false)""")
        con.execute(f"""
        create or replace temp table read_states as   -- what each filing gives for each period, when it went public and
                                                     -- at each later moment a judgement behind it changed
        with quarter_income as (   -- net income for one quarter, as each report gave it
            select cik, accn, form, filed, period_start, period_end, val
            from {facts}
            where taxonomy = 'us-gaap' and tag = 'NetIncomeLoss' and unit = 'USD'
              and abs(date_diff('day', period_start, period_end) - {QUARTER_DAYS}) <= 20
              and form in {forms(amended=True)}
        ),
        other_year as (   -- an annual report's quarter that no earlier quarterly report gave for that quarter, but one
                          -- gave for the same quarter a year later (early) or a year before (late)
            select k.cik, k.accn, k.period_end,
                   exists (select 1 from quarter_income q where q.cik = k.cik and q.form like '10-Q%' and q.filed <= k.filed
                             and q.period_end between k.period_end + 350 and k.period_end + 380
                             and abs(q.val - k.val) <= {OTHER_YEAR} * abs(q.val)) as early,
                   exists (select 1 from quarter_income q where q.cik = k.cik and q.form like '10-Q%' and q.filed <= k.filed
                             and q.period_end between k.period_end - 380 and k.period_end - 350
                             and abs(q.val - k.val) <= {OTHER_YEAR} * abs(q.val)) as late
            from quarter_income k
            where k.form like '10-K%' and k.val <> 0
              and exists (select 1 from quarter_income q where q.cik = k.cik and q.form like '10-Q%' and q.filed <= k.filed
                            and q.period_start = k.period_start and q.period_end = k.period_end)
              and not exists (select 1 from quarter_income q where q.cik = k.cik and q.form like '10-Q%' and q.filed <= k.filed
                                and q.period_start = k.period_start and q.period_end = k.period_end
                                and abs(q.val - k.val) <= {OWN_QUARTER} * abs(q.val))
        ),
        misdated as (   -- annual reports that give quarters under the wrong year, and whether a year late
            select cik, accn, count(distinct period_end) filter (where late) >= {MISDATED} as late
            from other_year
            group by cik, accn
            having count(distinct period_end) filter (where early) >= {MISDATED}
                or count(distinct period_end) filter (where late) >= {MISDATED}
        ),
        lines as (   -- each filing's period where two stand-ins of a number with a SHOWN name give different figures,
                     -- but for PARTS_READ_ONLY's numbers, whose names count by what the company reads at each moment
            select cik, concept, accn, period_start, period_end
            from read_candidates
            where stand_in and concept in {_shown_numbers()} and concept not in {_parts_read_only()}
            group by all
            having max(val) - min(val) > {STAND_IN_TOLERANCE} * max(abs(val))
        ),
        given as (
            -- rule: Notes when one of a number's own names first gave each date, in a report we read
            select n.cik, n.concept, n.period_end, min(s.acceptance_datetime::timestamptz) as public_at,
                   -- rule: Keeps each length apart for a per share figure: a year gives no quarter's
                   {_length("n")} as quarters
            from read_candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where (n.concept in {_fills_only()} or n.concept in {_near_fills()}) and not n.stand_in
              and s.form in {forms(amended=True)}
              -- rule: Takes no date from a report that went public before that day
              and n.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
            group by all
        ),
        given_other as (
            -- rule: Notes when another name of a number with like names first gave each date
            select n.cik, n.concept, n.period_end, min(s.acceptance_datetime::timestamptz) as public_at
            from read_candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where n.concept in {like_numbers()} and not {_like("n")} and s.form in {forms(amended=True)}
              and n.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
            group by all
        ),
        paged as ({paged_dates(pages_held(con))}),   -- each date a page gives such a number for
        sold as (   -- the periods each filing shows a business sold, closed or up for sale in
            select distinct cik, accn, period_end
            from {facts}
            where tag ilike '%DiscontinuedOperation%' and val <> 0
        ),
        readable as (   -- each figure as it can be read, but for how the judgements behind its name stand
            -- rule: Keeps annual and quarterly reports, with when each went public
            select n.cik, n.concept, n.kind, n.priority, n.name, n.taxonomy, n.stand_in,
                   case when n.kind <> 'stock' then n.period_start end as period_start,
                   case when n.taxonomy = 'dei' then s.report_date else n.period_end end as period_end,
                   n.period_start as filed_start, n.period_end as filed_end,
                   n.val, n.accn, s.form, s.acceptance_datetime::timestamptz as public_at, s.report_date,
                   -- rule: Reads a stand-in that only fills a date until the number's own names give it
                   (g.public_at is null or g.public_at > s.acceptance_datetime::timestamptz)
                   -- rule: Reads a like name only until another name gives the date, and never where a page does
                   and (not {_like("n")} or ((o.public_at is null or o.public_at > s.acceptance_datetime::timestamptz)
                                             and p.cik is null))
                   -- rule: Reads such a stand-in only above zero, never for a day after it went public
                   and (n.val > 0
                        -- rule: Reads one of a per share figure below zero too, as a loss gives it
                        or n.concept in {_fills_below_zero()})
                   and n.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date as fills_ok
            from read_candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            left join given g on g.cik = n.cik and g.concept = n.concept and g.period_end = n.period_end
                             and g.quarters is not distinct from {_length("n")}
            left join given_other o on o.cik = n.cik and o.concept = n.concept and o.period_end = n.period_end
            left join paged p on p.cik = n.cik and p.concept = n.concept and p.period_end = n.period_end
            left join eps_unread u on u.cik = n.cik and u.accn = n.accn and u.concept = n.concept
                                  and u.taxonomy = n.taxonomy and u.name = n.name and u.period_start = n.period_start
                                  and u.period_end = n.period_end and u.val = n.val
            where s.form in {forms(amended=True)} and (n.kind = 'stock' or n.period_start is not null)
              -- rule: Reads no continuing or per unit EPS its checks keep out (eps_unread)
              and u.cik is null
              -- rule: Reads a SHOWN stand-in only where no other in its filing gives another figure: two parts
              and not ({_shown("n")} and exists (select 1 from lines l where l.cik = n.cik and l.concept = n.concept
                                                   and l.accn = n.accn and l.period_end = n.period_end
                                                   and l.period_start is not distinct from n.period_start))
              -- rule: Reads only its own last quarter from an annual report that misdates two or more quarters
              and not (n.period_start is not null
                       and abs(date_diff('day', n.period_start, n.period_end) - {QUARTER_DAYS}) <= 20
                       and exists (select 1 from misdated m where m.cik = n.cik and m.accn = n.accn
                                     and (m.late or n.period_end <> s.report_date)))
              -- rule: Reads no figure for a day after its report went public
              and (case when n.taxonomy = 'dei' then s.report_date else n.period_end end)
                  <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
        ),
        turns as (   -- each moment a judgement behind a name changed: whether it is only a part, how the company's
                     -- figures agreed with it, how the dates near a quarter agreed, or the company's own counts
            select 'part' as judgement, cik, concept, null::varchar as taxonomy, name, null::varchar as accn,
                   null::date as period_start, null::date as period_end, since
            from (select * from read_parts window w as (partition by cik, concept, name order by since)
                  qualify part <> coalesce(lag(part) over w, false))
            union all
            select 'trust', cik, concept, taxonomy, name, null, null, null, since
            from (select * from (select t.*, {_trusted("t")} as kept, {_filling("t")} as fills,
                                        not {_shown("t")} as kept_before
                                 from read_trust t)
                  window w as (partition by cik, concept, taxonomy, name order by since)
                  qualify kept <> coalesce(lag(kept) over w, kept_before) or fills <> coalesce(lag(fills) over w, false))
            union all
            select 'nearby', cik, concept, taxonomy, name, null, period_start, period_end, since
            from (select * from read_nearby
                  window w as (partition by cik, concept, taxonomy, name, period_start, period_end order by since)
                  qualify passes <> coalesce(lag(passes) over w, false))
            union all
            select 'apart', cik, null, taxonomy, name, accn, null, null, since
            from (select * from read_apart window w as (partition by cik, taxonomy, name, accn order by since)
                  qualify apart <> coalesce(lag(apart) over w, false))
        ),
        moments as (   -- each moment a filing's figures for a period are read: when it went public, and each later
                       -- moment a judgement behind one of its names changed
            select distinct cik, concept, period_start, period_end, accn, public_at as moment from readable
            union
            select r.cik, r.concept, r.period_start, r.period_end, r.accn, t.since
            from readable r
            join turns t on t.cik = r.cik and t.name = r.name and t.since > r.public_at
                        and case t.judgement
                                 when 'part' then t.concept = r.concept and r.val < 0
                                 when 'trust' then t.concept = r.concept and t.taxonomy = r.taxonomy
                                 when 'nearby' then t.concept = r.concept and t.taxonomy = r.taxonomy
                                                    and t.period_start = r.filed_start and t.period_end = r.filed_end
                                 else t.taxonomy = r.taxonomy and t.accn = r.accn end
        ),
        judged as (   -- each figure at each such moment, with how the judgements behind its name stood then
            select r.*, m.moment, coalesce(x.part, false) as part, t.beside, t.agreed, t.near,
                   coalesce(n.passes, false) as passes, coalesce(a.apart, false) as apart
            from moments m
            join readable r on r.cik = m.cik and r.concept = m.concept and r.accn = m.accn
                           and r.period_start is not distinct from m.period_start and r.period_end = m.period_end
            asof left join read_parts x on x.cik = r.cik and x.concept = r.concept and x.name = r.name
                                       and x.since <= m.moment
            asof left join read_trust t on t.cik = r.cik and t.concept = r.concept and t.taxonomy = r.taxonomy
                                       and t.name = r.name and t.since <= m.moment
            asof left join read_nearby n on n.cik = r.cik and n.concept = r.concept and n.taxonomy = r.taxonomy
                                        and n.name = r.name and n.period_start = r.filed_start
                                        and n.period_end = r.filed_end and n.since <= m.moment
            asof left join read_apart a on a.cik = r.cik and a.taxonomy = r.taxonomy and a.name = r.name
                                       and a.accn = r.accn and a.since <= m.moment
        ),
        standing as (
            select c.*,
                   -- rule: Marks the stand-ins that only fill a date: FILLS_ONLY's, named ones and near ones dropped
                   {_fills("c")} or (c.stand_in and {_filling("c")}) as fills_only,
                   -- rule: Keeps a stand-in that agrees with the company's own total, as known at that moment
                   not c.stand_in or {_trusted("c")}
                   -- rule: Keeps one in EVERYWHERE at every company, whatever it gave beside it
                   or {_everywhere("c")}
                   -- rule: Keeps a dropped one's quarter that agreed on every date within a year, only to fill
                   or c.passes as kept
            from judged c
        ),
        ranked as (
            select s.* exclude (read, other_largest, part_largest, parts_max, parts_min, parts_size),
                   -- rule: Reads a SHOWN current debt stand-in only where no name read then gives another figure
                   s.read and not (s.shown_part and s.two_parts) as read,
                   -- the largest figure the filing gives for the number and period, under any name read then
                   case when s.two_parts then s.other_largest else greatest(s.other_largest, s.part_largest) end
                       as largest
            from (select s.*,
                         -- rule: Counts for current debt only the names the company reads: one it does not read is no part
                         coalesce(s.parts_max - s.parts_min > {STAND_IN_TOLERANCE} * s.parts_size, false) as two_parts
                  from (select s.*,
                               max(s.val) filter (where s.read and not s.shown_part) over w as other_largest,
                               max(s.val) filter (where s.read and s.shown_part) over w as part_largest,
                               max(s.val) filter (where s.stand_in and s.kept and s.parts_read) over w as parts_max,
                               min(s.val) filter (where s.stand_in and s.kept and s.parts_read) over w as parts_min,
                               max(abs(s.val)) filter (where s.stand_in and s.kept and s.parts_read) over w as parts_size
                        from (select s.*,
                                     s.kept and (not s.fills_only or s.fills_ok)
                                     -- rule: Reads one in EVERYWHERE only from a filing whose figures under it are the company's own
                                     and not ({_everywhere("s")} and s.apart) as read,
                                     s.concept in {_parts_read_only()} as parts_read,
                                     {_shown("s")} and s.concept in {_parts_read_only()} as shown_part
                              from standing s) s
                        window w as (partition by s.cik, s.concept, s.period_start, s.period_end, s.accn, s.moment)) s) s
        ),
        first_best as (   -- when a report first gave each period of a number in BEST_NAME_STAYS under its best name,
                          -- as a figure: a zero there beside another name's figure is none
            select cik, concept, period_start, period_end, min(public_at) as public_at
            from readable
            where concept in {_best_name_stays()} and priority = 0 and val <> 0
            group by all
        ),
        best as (
            select r.cik, r.concept, r.kind, r.period_start, r.period_end,
                   -- rule: Takes a positive revenue figure over one below zero that is a sign slip or a part
                   case when r.concept = 'revenue' and r.val < 0 and r.largest > 0
                             and (r.part or abs(r.largest + r.val) <= {SIGN_SLIP} * r.largest)
                        then r.largest else r.val end as val,

                   r.accn, r.form, r.public_at, r.priority,
                   case when r.kind <> 'stock'
                        then round(date_diff('day', r.period_start, r.period_end) / {QUARTER_DAYS})::integer end as nq,
                   -- which year's reports showed it, counted from its own: 0 in the reports of its own fiscal year,
                   -- 1 or more when a later year's report shows it again, perhaps restated
                   floor((date_diff('day', r.period_end, r.report_date) + 45) / 365.25)::integer as years_later,
                   -- rule: Notes the largest figure the filing gives under any name, and a business it sold
                   r.largest, x.cik is not null as business_sold,
                   r.moment, r.read and not r.stays as read
            from (select r.*,
                         -- rule: Reads no other name for a period once a report gave its best name, for BEST_NAME_STAYS
                         r.concept in {_best_name_stays()} and r.priority > 0
                         and exists (select 1 from first_best b where b.cik = r.cik and b.concept = r.concept
                                       and b.period_start = r.period_start and b.period_end = r.period_end
                                       and b.public_at <= r.public_at) as stays
                  from ranked r) r
            left join sold x on x.cik = r.cik and x.accn = r.accn and x.period_end = r.period_end
            where r.period_end is not null
            -- rule: Keeps one number per filing and period, from the best name, not a zero beside a figure
            qualify row_number() over (partition by r.cik, r.concept, r.period_start, r.period_end, r.accn, r.moment
                                       order by not (r.read and not r.stays),
                                                r.concept in {_never_negative()} and r.val = 0, r.priority, r.val) = 1
        )
        select * from best
        -- rule: Keeps only periods of one to four whole quarters
        where kind = 'stock' or (nq between 1 and 4
                                 and abs(date_diff('day', period_start, period_end) - nq * {QUARTER_DAYS}) <= 20
                                 -- rule: Keeps an average over more than one quarter only for a share count
                                 and (kind = 'flow' or nq = 1 or concept in {_shares()}))
              -- rule: Keeps a nine months of 36 weeks, from a year of 12 week quarters and one of 16
              or (kind = 'flow' and date_diff('day', period_start, period_end) = {NINE_MONTHS_OF_WEEKS})
        -- rule: Keeps what a filing gives for a period again only when it changed
        qualify row(read, val, largest) is distinct from lag(row(read, val, largest))
                    over (partition by cik, concept, period_start, period_end, accn order by moment)""")
        head = "create or replace temp table {} as" if share == 0 else "insert into {}"
        con.execute(f"""
        {head.format("reported_all")}
        select cik, concept, kind, period_start, period_end, val, accn, form, public_at, nq, years_later, largest,
               business_sold
        from read_states
        -- rule: Reads each filing's figures as they could be read when it went public
        where read and moment = public_at
        -- rule: Keeps a number only when it changed
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)""")
        con.execute(f"""
        {head.format("turned")}
        select s.* exclude (priority)
        from read_states s
        -- rule: Keeps every reading of a period whose reading changed after a filing
        semi join (select distinct cik, concept, period_start, period_end from read_states
                   group by cik, concept, period_start, period_end, accn having count(*) > 1) c
               on c.cik = s.cik and c.concept = s.concept and c.period_start is not distinct from s.period_start
              and c.period_end = s.period_end""")
        con.execute(f"""
        {head.format("read_names")}
        with best as (
            select r.cik, r.concept, r.period_start, r.period_end, r.nq, r.accn, r.public_at, r.years_later,
                   r.priority, r.val
            from read_states r
            -- rule: Takes each flow as read, with its name, where its reading never changed after its filing
            where r.concept in {_listed(ONE_NAME)} and r.read and r.moment = r.public_at
              and not exists (select 1 from turned t where t.cik = r.cik and t.concept = r.concept
                                and t.period_start = r.period_start and t.period_end = r.period_end)
        )
        select * from best
        union
        -- rule: And each other of the number's own names its filing gives the same period under
        select b.* replace (c.priority as priority, c.val as val)
        from best b
        join read_candidates c on c.cik = b.cik and c.concept = b.concept and c.accn = b.accn
                              and c.period_start = b.period_start and c.period_end = b.period_end
                              and not c.stand_in and c.priority <> b.priority""")
    for table in (
        "read_candidates",
        "read_parts",
        "read_beside",
        "read_trust",
        "read_nearby",
        "read_apart",
        "read_states",
    ):
        con.execute(f"drop table {table}")  # their rows now live in reported_all and turned


def _checked(source: str, only: str = "true", first: str = "", bad: str = "clean.bad_figures") -> str:
    """SQL CTEs, after a with: checked, the rows of reported_all for which only holds, after what the checks found,
    but for a period whose reading changed after a filing; and timeline, such a period's rows as read at each moment:
    from the newest filing of those that then gives a figure the build can read, empty from a moment none does.
    source names what the rows are kept from in the rule that keeps them. first, SQL over a row, orders those filings
    before their age does: the lowest first. bad: the bad figures found (checks.find)."""
    return f"""
        checked as (
            select r.* replace (
                       case b.fix
                            -- rule: Turns back a sign its own report's cash totals show turned
                            when '{checks.TURNED_BACK}' then -r.val
                            -- rule: Empties a figure no report can settle, from then on
                            when '{checks.EMPTIED}' then null
                            else r.val end as val)
            from reported_all r
            left join {bad} b on b.cik = r.cik and b.concept = r.concept and b.accn = r.accn
                                         and b.period_start is not distinct from r.period_start
                                         and b.period_end = r.period_end
            -- rule: Leaves out each other figure a check found bad
            where b.fix is distinct from '{checks.LEFT_OUT}' and {only.replace("{row}", "r")}
              -- rule: Reads a period whose reading changed after a filing from each filing's readings instead
              and not exists (select 1 from turned t where t.cik = r.cik and t.concept = r.concept
                                 and t.period_start is not distinct from r.period_start and t.period_end = r.period_end)
        ),
        readings as (   -- each filing's figure for such a period at each moment its reading changed, after the checks
            select t.* replace (
                       case b.fix when '{checks.TURNED_BACK}' then -t.val when '{checks.EMPTIED}' then null
                                  else t.val end as val,
                       -- rule: Reads no figure a check left out, at any moment
                       t.read and b.fix is distinct from '{checks.LEFT_OUT}' as read)
            from turned t
            left join {bad} b on b.cik = t.cik and b.concept = t.concept and b.accn = t.accn
                                         and b.period_start is not distinct from t.period_start
                                         and b.period_end = t.period_end
            where {only.replace("{row}", "t")}
        ),
        held as (   -- at each such moment, what each of those filings public by then gave for the period
            select e.moment as since, s.* exclude (moment)
            from (select distinct cik, concept, period_start, period_end, moment from readings) e
            join (select distinct cik, concept, period_start, period_end, accn, public_at from readings) f
              on f.cik = e.cik and f.concept = e.concept and f.period_start is not distinct from e.period_start
             and f.period_end = e.period_end and f.public_at <= e.moment
            asof join readings s on s.cik = f.cik and s.concept = f.concept
                                and s.period_start is not distinct from f.period_start and s.period_end = f.period_end
                                and s.accn = f.accn and s.moment <= e.moment
        ),
        newest as (
            select * from held
            -- rule: Reads at each moment the newest filing {source} that gives a figure it can read
            qualify row_number() over (partition by cik, concept, period_start, period_end, since
                                       order by read desc, {first + ", " if first else ""}public_at desc, accn desc) = 1
        ),
        timeline as (
            select cik, concept, kind, period_start, period_end,
                   -- rule: Empties the period from a moment no such filing gives a figure the build can read
                   case when read then val end as val,
                   accn, form, since as public_at, nq, years_later, case when read then largest end as largest,
                   business_sold
            from newest
            -- rule: Starts a period at the first moment such a filing gives a figure the build can read
            qualify bool_or(read) over (partition by cik, concept, period_start, period_end order by since)
        )"""


def _given(row: str) -> str:
    """SQL: whether a row of clean.reported or own_year_counts gives its period at its moment. A row with no figure and
    no largest figure gives none: from then no filing gives a figure the build can read, as if none gave the period
    (#120). A figure the checks emptied is given: it cannot be known from then on."""
    return f"({row}.val is not null or {row}.largest is not null)"


def _leave_out(con, into: str = "table clean.reported", bad: str = "clean.bad_figures") -> None:
    """clean.reported: every reported number we use, one row per change, after what the checks found: a sign its own
    report shows turned is turned back, a copy that is plainly the wrong one is left out, and a figure no report can
    settle stays as an empty version, so every quarter worked out from it is empty from then on. A period whose
    reading changed after a filing (turned) is read at each moment from the newest filing that then gives a figure the
    build can read, and is empty from a moment none does. And the temp table own_year_counts: each average share count
    a quarter's is worked out from (SHARES_EPS) as its own year's reports give it, read the same way among those
    reports alone, so a count one of them gave stops counting from the moment it can no longer be read. A basic count
    its own year's reports never give comes from the first later year's that do, read the same way. into: the table
    written, as SQL creates it. bad: the bad figures found (checks.find)."""
    con.execute(f"""
        create or replace {into} as
        with {_checked("of all", bad=bad)}
        select * exclude (turned)
        from (select *, false as turned from checked union all by name select *, true as turned from timeline)
        -- rule: Keeps a number only when it changed
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)
            -- rule: Or, where a judgement changed the largest figure its filing gives beside it, when that did
            or (turned and largest is distinct from lag(largest) over (partition by cik, concept, period_start, period_end
                                                                      order by public_at, accn))""")
    counts = _checked(  # a basic count's own year's reports first, then the first later year's
        "of the first year",
        f"{{row}}.concept in {_shares()} and ({{row}}.years_later = 0 "
        f"or ({{row}}.concept = 'shares_basic_average' and {{row}}.years_later > 0))",
        first="years_later",
        bad=bad,
    )
    con.execute(f"""
        create or replace temp table own_year_counts as   -- each average share count from the first year's reports
                                                          -- that give it
        with {counts}
        select * from (
            (select * from checked
             -- rule: Reads a count from its own year's reports, else a basic one from the first later year's
             qualify years_later = min(years_later) over (partition by cik, concept, period_start, period_end))
            union all by name
            select * from timeline)
        -- rule: Keeps a count only when it changed
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)""")
    con.execute("drop table reported_all")  # its rows now live in clean.reported: free the memory before the quarters
    con.execute("drop table turned")


def _names_given(con) -> None:
    """The temp table named: each flow a filing gives, once per name it gives it under, for each company's number read
    under more than one name: so a quarter, its year so far and the months before can be read under one (_one_name).
    priority: the name's place in the number's names, the best first. From the filings alone, after what the checks
    found: an old report's page names no line as the SEC's names do."""
    con.execute(f"""
        create or replace temp table named as   -- each flow as a filing gives it, once per name it gives it under
        select r.* replace (case when b.fix is null then r.val else -r.val end as val)
        from read_names r
        left join clean.bad_figures b on b.cik = r.cik and b.concept = r.concept and b.accn = r.accn
                                     and b.period_start = r.period_start and b.period_end = r.period_end
        -- rule: Keeps only a company's number read under more than one name
        semi join (select cik, concept from read_names group by all having count(distinct priority) > 1) m
             on m.cik = r.cik and m.concept = r.concept
        -- rule: Takes none a check found bad, but for a sign turned back
        where b.fix is null or (b.fix = '{checks.TURNED_BACK}' and b.val = r.val)
        -- rule: Keeps the higher accession number's figure when two filings went public at once
        qualify row_number() over (partition by r.cik, r.concept, r.period_start, r.period_end, r.priority, r.public_at
                                   order by r.accn desc, r.val) = 1""")
    con.execute("drop table read_names")


def not_a_page(con: duckdb.DuckDBPyConnection, row: str) -> str:
    """SQL: the row's figure came from a filing other than an old report's printed page, which is read for a few lines
    only and so shows no statement filed whole. True while the warehouse holds no page."""
    return f"{row}.accn not in (select accn from page_figures)" if pages_held(con) else "true"


def _quarter_values(con, into: str = "table clean.quarter_values") -> None:
    """Every version of every single quarter number: cik, concept, quarter end, value, public_at. Reads report_dates.
    into: the table written, as SQL creates it."""
    con.execute(f"""
        create or replace temp table flows as   -- every flow figure, and nine months and months before worked out.
                                                -- given: it gives its period at that moment
        with own as (   -- each single quarter and six months as filed
            select cik, concept, period_start, period_end, nq, val, public_at, accn, years_later, {_given("r")} as given
            from clean.reported r where kind = 'flow' and nq in (1, 2)
        ),
        spans as (select distinct cik, concept, period_start, period_end, nq from own),
        years as (
            select distinct cik, concept, period_start as s, period_end as e
            from clean.reported
            -- rule: Works out nine months for every year: the quarters take it where no filing then gives one
            where kind = 'flow' and nq = 4
        ),
        chains as (   -- the parts nine months is made of: ending e1, e2 and e3, or e1 and e2 with no third
            select y.cik, y.concept, y.s, a.period_end as e1, b.period_end as e2, c.period_end as e3
            from years y
            -- rule: From three quarters in a row: the first starts the year, the last ends a quarter before it
            join spans a on a.cik = y.cik and a.concept = y.concept and a.nq = 1 and a.period_start = y.s
            join spans b on b.cik = y.cik and b.concept = y.concept and b.nq = 1 and b.period_start = a.period_end + 1
            join spans c on c.cik = y.cik and c.concept = y.concept and c.nq = 1 and c.period_start = b.period_end + 1
                        and abs(date_diff('day', c.period_end, y.e) - {QUARTER_DAYS}) <= 30
            union all
            select y.cik, y.concept, y.s, h.period_end as e1, c.period_end as e2, null::date as e3
            from years y
            -- rule: Or from six months and the quarter after it, which ends a quarter before the year
            join spans h on h.cik = y.cik and h.concept = y.concept and h.nq = 2 and h.period_start = y.s
            join spans c on c.cik = y.cik and c.concept = y.concept and c.nq = 1 and c.period_start = h.period_end + 1
                        and abs(date_diff('day', c.period_end, y.e) - {QUARTER_DAYS}) <= 30
        ),
        chosen as (
            select * from chains
            -- rule: Takes the three quarters over six months and a quarter when a year has both
            qualify row_number() over (partition by cik, concept, s, coalesce(e3, e2) order by e3 is null, e1, e2) = 1
        ),
        moments as (   -- each moment one of the parts changed
            select distinct c.*, o.public_at as t
            from chosen c
            join own o on o.cik = c.cik and o.concept = c.concept
                      and ((o.period_start = c.s and o.period_end = c.e1)
                           or (o.period_start = c.e1 + 1 and o.period_end = c.e2)
                           or (o.period_start = c.e2 + 1 and o.period_end = c.e3))
        ),
        worked as (
            -- rule: Adds the parts up as each was known at that moment, once all of them are known
            select m.cik, m.concept, 'flow' as kind, m.s as period_start, coalesce(m.e3, m.e2) as period_end,
                   a.val + b.val + case when m.e3 is null then 0 else c.val end as val, '' as accn,
                   m.t as public_at, 3 as nq,
                   greatest(a.years_later, b.years_later, coalesce(c.years_later, a.years_later)) as years_later,
                   a.val + b.val + case when m.e3 is null then 0 else c.val end as largest,
                   null::boolean as business_sold, true as worked,
                   -- rule: Gives nine months only while each of its parts gives its period
                   a.given and b.given and coalesce(c.given, true) as given
            from moments m
            asof join own a on a.cik = m.cik and a.concept = m.concept and a.period_start = m.s
                           and a.period_end = m.e1 and a.public_at <= m.t
            asof join own b on b.cik = m.cik and b.concept = m.concept and b.period_start = m.e1 + 1
                           and b.period_end = m.e2 and b.public_at <= m.t
            asof left join own c on c.cik = m.cik and c.concept = m.concept and c.period_start = m.e2 + 1
                                and c.period_end = m.e3 and c.public_at <= m.t
            where m.e3 is null or c.public_at is not null
        ),
        confirmed as (
            select w.* from worked w
            -- rule: Keeps a cash flow line's worked out nine months only where its own nine months agrees
            where w.concept not in {_cash_flow_lines()}
               or exists (select 1 from clean.reported n
                          where n.cik = w.cik and n.concept = w.concept and n.kind = 'flow' and n.nq = 3
                            and abs(date_diff('day', n.period_start, w.period_start)) <= {NEAR_DAYS}
                            and abs(date_diff('day', n.period_end, w.period_end)) <= {NEAR_DAYS}
                            and n.public_at <= w.public_at
                            and abs(n.val - w.val) <= {CONFIRMED_WITHIN} * greatest(abs(w.val), 1))
        ),
        anchors (concept, anchor) as (values {_anchors()}),
        statements as (   -- the statement's anchor as each report gave it, with the report's own date
            select r.cik, r.concept, r.period_end, p.report_date, r.public_at
            from clean.reported r
            join report_dates p on p.cik = r.cik and p.accession_number = r.accn
            where r.kind = 'flow' and r.concept in (select anchor from anchors)
              -- rule: Counts no printed page as a filed statement: it is read for a few lines only
              and {not_a_page(con, "r")}
        ),
        alone as (   -- a six or nine months, the quarters before it ending e1 and e2, and when each one's own report
                     -- first gave the statement's anchor: the quarters take the months before worked out from them
                     -- where no filing then gives the months before
            select d.cik, d.concept, d.period_start as s, a.period_end as e1, b.period_end as e2,
                   min(o1.public_at) as k1, min(o2.public_at) as k2
            from clean.reported d
            join anchors x on x.concept = d.concept
            -- rule: Finds the quarters before by the statement's anchor, from the same start
            join clean.reported a on a.cik = d.cik and a.concept = x.anchor and a.kind = 'flow' and a.nq = 1
                                 and a.period_start = d.period_start
            left join clean.reported b on d.nq = 3 and b.cik = d.cik and b.concept = x.anchor and b.kind = 'flow'
                                      and b.nq = 2 and b.period_start = d.period_start and b.period_end > a.period_end
            -- rule: Counts a quarter before as nothing only once its own report gave the anchor to its end
            left join statements o1 on o1.cik = d.cik and o1.concept = x.anchor
                                   and abs(date_diff('day', o1.report_date, a.period_end)) <= {OWN_REPORT_DAYS}
                                   and abs(date_diff('day', o1.period_end, a.period_end)) <= {OWN_REPORT_DAYS}
            left join statements o2 on o2.cik = d.cik and o2.concept = x.anchor
                                   and abs(date_diff('day', o2.report_date, b.period_end)) <= {OWN_REPORT_DAYS}
                                   and abs(date_diff('day', o2.period_end, b.period_end)) <= {OWN_REPORT_DAYS}
            where d.kind = 'flow' and d.nq in (2, 3) and (d.nq = 2 or b.cik is not null)
              and abs(date_diff('day', coalesce(b.period_end, a.period_end), d.period_end) - {QUARTER_DAYS}) <= 30
            group by d.cik, d.concept, d.period_start, a.period_end, b.period_end
            qualify row_number() over (partition by d.cik, d.concept, d.period_start, coalesce(b.period_end, a.period_end)
                                       order by a.period_end) = 1
        ),
        others as (   -- each figure a filing gives for the line for another period ending with a quarter before,
                      -- until the moment its period next changed
            select z.cik, z.concept, z.period_start, z.period_end, z.public_at, {_given("z")} as given,
                   lead(z.public_at) over (partition by z.cik, z.concept, z.period_start, z.period_end
                                           order by z.public_at, z.accn) as until
            from clean.reported z
            where z.kind = 'flow'
              and exists (select 1 from alone m where m.cik = z.cik and m.concept = z.concept
                                and ((z.period_end = m.e1 and z.period_start <> m.s)
                                     or (z.period_end = m.e2 and z.period_start <> m.e1 + 1)))
        ),
        alone_moments as (   -- each moment a quarter before changed, its own report first filed its statement, or
                             -- another period ending with a quarter before changed
            select distinct m.*, o.public_at as t
            from alone m
            join own o on o.cik = m.cik and o.concept = m.concept and o.nq = 1
                      and ((o.period_start = m.s and o.period_end = m.e1)
                           or (o.period_start = m.e1 + 1 and o.period_end = m.e2))
            union
            select m.*, m.k1 as t from alone m where m.k1 is not null
            union
            select m.*, m.k2 as t from alone m where m.k2 is not null
            union
            select m.*, z.public_at as t
            from alone m
            join others z on z.cik = m.cik and z.concept = m.concept
                         and ((z.period_end = m.e1 and z.period_start <> m.s)
                              or (z.period_end = m.e2 and z.period_start <> m.e1 + 1))
        ),
        before as (
            -- rule: Adds up the quarters before as each was known then
            select m.cik, m.concept, 'flow' as kind, m.s as period_start, coalesce(m.e2, m.e1) as period_end,
                   -- rule: Counts a quarter before whose filed statement left the line out as nothing
                   case when a.public_at is null then 0 else a.val end
                       + case when b.public_at is null then 0 else b.val end as val,

                   '' as accn, m.t as public_at, case when m.e2 is null then 1 else 2 end as nq,
                   greatest(coalesce(a.years_later, 0), coalesce(b.years_later, 0)) as years_later,
                   case when a.public_at is null then 0 else a.val end
                       + case when b.public_at is null then 0 else b.val end as largest,
                   null::boolean as business_sold, true as worked,
                   -- rule: Gives the months before only while each quarter before that gave the line gives it
                   coalesce(a.given, true) and coalesce(b.given, true)
                   -- rule: Never while a filing gives the line for another period ending with a quarter before
                   and not exists (select 1 from others z
                                    where z.cik = m.cik and z.concept = m.concept and z.given
                                      and z.public_at <= m.t and (z.until is null or z.until > m.t)
                                      and ((z.period_end = m.e1 and z.period_start <> m.s)
                                           or (z.period_end = m.e2 and z.period_start <> m.e1 + 1))) as given
            from alone_moments m
            asof left join own a on a.cik = m.cik and a.concept = m.concept and a.period_start = m.s
                                and a.period_end = m.e1 and a.public_at <= m.t
            asof left join own b on b.cik = m.cik and b.concept = m.concept and b.period_start = m.e1 + 1
                                and b.period_end = m.e2 and b.public_at <= m.t
            -- rule: Waits until each quarter before gave the line or filed its statement
            where (a.public_at is not null or m.k1 <= m.t)
              and (m.e2 is null or b.public_at is not null or m.k2 <= m.t)
        )
        select cik, concept, kind, period_start, period_end, val, accn, public_at, nq, years_later, largest,
               business_sold, false as worked, {_given("r")} as given
        from clean.reported r where kind = 'flow'
        union all by name
        select * from confirmed
        union all by name
        select * from before""")
    con.execute("""
        create or replace temp table durations as   -- each period a number is filed for or worked out, and when it
                                                    -- first went public
        select cik, concept, period_start as s, period_end as e, nq, worked, min(public_at) as known
        from flows
        group by cik, concept, period_start, period_end, nq, worked""")
    con.execute("""
        create or replace temp table quarters as   -- each way to work a quarter out: a year to date figure and the one
                                                   -- a quarter shorter from the same start
        select d.cik, d.concept, d.e as q_end, d.s, d.nq, p.e as prev_e, p.worked as p_worked
        from durations d
        join durations p on p.cik = d.cik and p.concept = d.concept and p.s = d.s and p.nq = d.nq - 1
        -- rule: Uses worked out months only as the months before a year so far
        where d.nq >= 2 and not d.worked""")
    con.execute("""
        create or replace temp table flow_events as   -- each moment a number behind a quarter changed
        select cik, concept, period_end as q_end, public_at as t
        from flows
        -- rule: Never writes worked out months into a quarter before as its own figure
        where nq = 1 and not worked
        union
        select q.cik, q.concept, q.q_end, r.public_at
        from quarters q
        join flows r on r.cik = q.cik and r.concept = q.concept and r.period_start = q.s
         and ((r.period_end = q.q_end and not r.worked) or (r.period_end = q.prev_e and r.worked = q.p_worked))""")
    con.execute(f"""
        create or replace temp table flow_pairs as   -- at each moment, a quarter's own figure or the two it comes from
        with ytd as (
            select cik, concept, period_start, period_end, val, public_at, accn, nq, years_later, largest,
                   business_sold, worked, given,
                   -- a figure that differs from its period's first one is restated
                   val is distinct from first_value(val) over w as restated
            from flows
            window w as (partition by cik, concept, period_start, period_end, worked order by public_at, accn)
            -- rule: Keeps the higher accession number's figure when two filings went public at once
            qualify public_at is distinct from lead(public_at) over w
        ),
        ends as (   -- each day one of the company's periods ends, and when that was first public
            select cik, e, min(known) as known from durations group by all
        ),
        own as (   -- each quarter's own figure as filed, with when the filing it is read from went public
            select f.*, a.since as filed_at
            from ytd f
            join accepted a on a.accn = f.accn
            -- rule: Reads a quarter's own figure only as filed, never from months worked out
            where f.nq = 1 and not f.worked
        ),
        direct as (   -- each quarter's own figure at each moment, the period it is read from, and whether it changed then
            select ev.cik, ev.concept, ev.q_end, ev.t, o.val, o.public_at, o.period_start, o.public_at = ev.t as moved
            from flow_events ev
            join (select distinct cik, concept, period_start, period_end from own) g
              on g.cik = ev.cik and g.concept = ev.concept and g.period_end = ev.q_end
            asof join own o on o.cik = g.cik and o.concept = g.concept and o.period_start = g.period_start
                           and o.period_end = g.period_end and o.public_at <= ev.t
            left join ends n on n.cik = o.cik and n.e = o.period_start - 1 and n.known <= o.filed_at
            -- rule: Reads a quarter's own figure at each moment only from the periods that then give it
            where o.given
            -- rule: Takes the newest filing's when periods with different starts end that day
            qualify row_number() over (
                partition by ev.cik, ev.concept, ev.q_end, ev.t
                order by o.filed_at desc,
                -- rule: Then the one starting the day after the company's previous quarter ended, as known then
                         n.e is null,
                -- rule: Then the one nearest a quarter long, then the earlier start
                         abs(date_diff('day', o.period_start, o.period_end) - {QUARTER_DAYS}), o.period_start) = 1
        ),
        pairs as (   -- at each moment, the year so far and the months before the quarter is worked out from
            select ev.cik, ev.concept, ev.q_end, ev.t, q.s, q.prev_e,
                   y.val as y_val, y.years_later as y_later, y.restated as y_restated, y.largest as y_largest,
                   y.business_sold as y_sold,
                   p.val as p_val, p.years_later as p_later, p.restated as p_restated, p.largest as p_largest,
                   p.nq as p_nq, p.worked as p_worked, y.public_at = ev.t or p.public_at = ev.t as moved
            from flow_events ev
            join quarters q on q.cik = ev.cik and q.concept = ev.concept and q.q_end = ev.q_end
            -- rule: Uses only what was public at that moment
            asof join ytd y on y.cik = q.cik and y.concept = q.concept and y.period_start = q.s
                           and y.period_end = q.q_end and not y.worked and y.public_at <= ev.t
            asof join ytd p on p.cik = q.cik and p.concept = q.concept and p.period_start = q.s
                           and p.period_end = q.prev_e and p.worked = q.p_worked and p.public_at <= ev.t
            -- rule: Works a quarter out at each moment only from figures that then give their periods
            where y.given and p.given
            -- rule: Prefers months before that a filing gives over worked out ones, for a year so far
            qualify row_number() over (partition by ev.cik, ev.concept, ev.q_end, ev.t
                                       order by q.p_worked and q.nq < 4, q.s desc,
                                       -- rule: And filed nine months over worked out ones from the same start
                                                q.p_worked, q.prev_e desc) = 1
        ),
        events as (   -- at each moment, the quarter's own figure and the two it comes from, as then given
            select ev.cik, ev.concept, ev.q_end, w.s, w.prev_e, ev.t as public_at, d.val as filed,
                   d.public_at as filed_at, d.period_start as filed_start, w.y_val, w.y_later, w.y_restated, w.y_largest, w.y_sold,
                   w.p_val, w.p_later, w.p_restated, w.p_largest, w.p_nq, w.p_worked,
                   -- a figure the checks emptied is there, with no value: it cannot be known from that moment on
                   (d.public_at is not null and d.val is null) or (w.t is not null and (w.y_val is null or w.p_val is null))
                   -- rule: Empties a quarter from a moment nothing then gives it
                   or (d.public_at is null and w.t is null) as in_doubt,
                   coalesce(d.moved, false) or coalesce(w.moved, false) as moved,
                   row(d.period_start, w.s, w.prev_e, w.p_worked) as way
            from flow_events ev
            left join direct d on d.cik = ev.cik and d.concept = ev.concept and d.q_end = ev.q_end and d.t = ev.t
            left join pairs w on w.cik = ev.cik and w.concept = ev.concept and w.q_end = ev.q_end and w.t = ev.t
        )
        -- y is the year so far, ending with the quarter. p is the figure a quarter shorter, from the same start
        select * exclude (moved, way) from (
            select * from events
            -- rule: Works a quarter out again only when a figure it comes from, or the way it comes, changed
            qualify moved or way is distinct from lag(way) over (partition by cik, concept, q_end order by public_at))""")
    _one_name(con)
    con.execute(f"""
        create or replace temp table revenue_below_zero as   -- each moment revenue works out below zero, and what it becomes
        with below as (select * from flow_pairs where concept = 'revenue' and filed is null and y_val < p_val),
        own_quarters as (   -- the single quarters the months before are made of, each as known at that moment
            select cik, q_end, public_at, count(*) as quarters, sum(val) as total
            from (select b.cik, b.q_end, b.public_at, d.q_end as quarter, arg_max(d.filed, d.public_at) as val
                  from below b
                  -- rule: Reads each quarter's own figure as the quarters do, one a moment
                  join flow_pairs d on d.cik = b.cik and d.concept = 'revenue' and d.filed_at is not null
                   and d.q_end > b.s and d.q_end <= b.prev_e and d.public_at <= b.public_at
                  group by all)
            group by all
        )
        select b.cik, b.concept, b.q_end, b.public_at,
               -- rule: Keeps revenue below zero only when the company's own figures confirm it
               coalesce(b.y_val = b.y_largest and b.p_val = b.p_largest       -- each the full figure its report gives
                        and b.y_later = b.p_later and not (b.y_restated or b.p_restated)  -- one year's, as first filed
                        and not b.y_sold                                      -- and no business sold that year
                        and o.quarters = b.p_nq and abs(o.total - b.p_val) <= {QUARTERS_AGREE} * b.p_val  -- they add up
                        and b.p_val > 0 and b.y_val >= (1 - {MOST_TAKEN_BACK}) * b.p_val,  -- it takes back half at most
                        false) as confirmed,
               -- rule: Else works it out again from the largest figure each report gives
               case when b.y_largest >= b.p_largest                       -- not below zero
                         and b.y_largest - b.p_largest <= b.p_largest     -- and no bigger than the months before it
                         and (b.y_largest > b.y_val or b.p_largest > b.p_val)
                    then b.y_largest - b.p_largest end as full_quarter
        from below b
        left join own_quarters o on o.cik = b.cik and o.q_end = b.q_end and o.public_at = b.public_at""")
    con.execute(f"""
        create or replace temp table disagreed as   -- each moment the reports give two figures for a quarter no report
                                                    -- is dated on: its own, and the year so far less the months before
        with both_ways as (
            select f.cik, f.concept, f.q_end, f.public_at, f.filed, f.y_val - f.p_val as worked,
                   -- rule: Counts one unit the figures are rounded to as no difference
                   case when f.filed % 1e6 = 0 and f.y_val % 1e6 = 0 and f.p_val % 1e6 = 0 then 1e6
                        when f.filed % 1e5 = 0 and f.y_val % 1e5 = 0 and f.p_val % 1e5 = 0 then 1e5
                        when f.filed % 1e3 = 0 and f.y_val % 1e3 = 0 and f.p_val % 1e3 = 0 then 1e3 else 1 end as unit
            from flow_pairs f
            -- rule: Judges only a quarter no report of its own is dated on
            anti join (select cik, report_date from report_dates where form in {forms()}) r
                 on r.cik = f.cik and r.report_date = f.q_end
            where f.filed is not null and f.y_val is not null and f.p_val is not null
        )
        select cik, concept, q_end, public_at from both_ways
        -- rule: Finds two figures more than 1% apart
        where abs(filed - worked) > greatest({STAND_IN_TOLERANCE} * greatest(abs(filed), abs(worked)), unit)""")
    never_negative = _never_negative()
    # DuckDB guesses from the conditions in tiled that the share count steps after it hold a few rows. So it would
    # match each of their moments to the figure read then by trying every pair of rows, a nested loop: 48 minutes on
    # production's copy of 2026-12-24, where its ASOF join takes seconds. There each figure it matches has one row a
    # moment, so both find the same row.
    con.execute("set asof_loop_join_threshold = 0")
    con.execute(f"""
        create or replace {into} as
        with flows as (
            select f.cik, f.concept, f.q_end, f.public_at,
                   -- rule: Leaves a quarter no report is dated on blank while its reports disagree
                   case when d.cik is null then
                   -- rule: Takes each quarter as filed, or works it out from the year so far
                   coalesce(
                            -- rule: Takes the year so far over a filed revenue quarter below zero that mirrors it
                            case when f.concept = 'revenue' and f.filed < 0 and f.y_val - f.p_val > 0
                                      and abs(f.filed + f.y_val - f.p_val) <= {SIGN_SLIP} * (f.y_val - f.p_val)
                                 then f.y_val - f.p_val
                                 -- rule: Takes a year so far below zero over a filed quarter above zero that mirrors it
                                 when f.concept = 'revenue' and f.filed > 0 and f.y_val < 0
                                      and abs(f.filed + f.y_val - f.p_val) <= {SIGN_SLIP} * f.filed
                                 then f.y_val - f.p_val
                                 else f.filed end,

                            case
                                 -- rule: Months worked out from the quarters before never turn revenue or a cost negative
                                 when f.p_worked and f.concept in {never_negative} and f.y_val < f.p_val then null
                                 -- rule: Revenue below zero stays only when confirmed, else comes from full figures
                                 when f.concept = 'revenue' and f.y_val < f.p_val
                                      then case when b.confirmed then f.y_val - f.p_val else b.full_quarter end
                                 -- rule: A restated figure paired with one as first filed never turns a cost negative
                                 when f.concept in {never_negative} and f.y_val < f.p_val
                                      and f.y_later <> f.p_later and (f.y_restated or f.p_restated) then null
                                 else f.y_val - f.p_val end) end as val,
                   f.in_doubt or d.cik is not null as in_doubt
            from flow_pairs f
            left join disagreed d on d.cik = f.cik and d.concept = f.concept and d.q_end = f.q_end
                                 and d.public_at = f.public_at
            left join revenue_below_zero b on b.cik = f.cik and b.concept = f.concept and b.q_end = f.q_end
                                          and b.public_at = f.public_at
        ),
        changes as (
            select * from flows
            -- rule: Empties a quarter from the moment a figure it is worked out from cannot be known
            where val is not null or in_doubt
            -- rule: Keeps a new version only when the number changed
            qualify val is distinct from lag(val) over (partition by cik, concept, q_end order by public_at)
        ),
        spans as (   -- each average share count from the first year's reports that give it, and the days it spans.
                     -- own_row: this reading came from its own year's reports. given: it gives its period then
            select cik, concept, period_start, period_end, nq, val, public_at, years_later = 0 as own_row,
                   {_given("c")} as given, date_diff('day', period_start, period_end) + 1 as days
            -- rule: Reads a count from the first year whose reports give it, as each read then
            from own_year_counts c
        ),
        periods as (   -- own_year: a reading of the period came from its own year's reports
            select cik, concept, period_start, period_end, nq, days, bool_or(own_row) as own_year
            from spans
            group by all
        ),
        targets as (
            select y.cik, y.concept, y.period_start as s, y.period_end as q_end, y.nq, y.own_year
            from periods y
            -- rule: Works out a count for each year so far, for quarters no filing gives their own
            where y.nq between 2 and 4
        ),
        ways as (   -- the months before each, from its own year's reports and start: their own figure (1), or each
                    -- quarter before, one by one (2); for a basic count, else the same from a later year's reports
                    -- or a start a few days off the year's (3, 4). Each piece counts from ps, its figure filed from vs
            select t.cik, t.concept, t.s, t.q_end, 1 as way, p.period_start as ps, p.period_start as vs,
                   p.period_end as pe, p.days
            from targets t
            join periods p on p.cik = t.cik and p.concept = t.concept and p.period_start = t.s and p.nq = t.nq - 1
            where t.own_year and p.own_year
            union all
            select t.cik, t.concept, t.s, t.q_end, 2 as way, q.period_start, q.period_start, q.period_end, q.days
            from targets t
            join periods q on q.cik = t.cik and q.concept = t.concept and q.nq = 1 and q.period_start >= t.s
                          and q.period_end < t.q_end
            where t.own_year and q.own_year
            union all
            select t.cik, t.concept, t.s, t.q_end, 3 as way, t.s, p.period_start, p.period_end,
                   date_diff('day', t.s, p.period_end) + 1
            from targets t
            join periods p on p.cik = t.cik and p.concept = t.concept and p.nq = t.nq - 1
                          -- rule: Or a basic count's months before from a start a few days off the year's
                          and abs(date_diff('day', p.period_start, t.s)) <= {NEAR_START}
            where t.concept = 'shares_basic_average'
            -- rule: Takes the nearest such start, the year's own first
            qualify rank() over (partition by t.cik, t.s, t.q_end order by abs(date_diff('day', p.period_start, t.s))) = 1
            union all
            select t.cik, t.concept, t.s, t.q_end, 4 as way, q.period_start, q.period_start, q.period_end, q.days
            from targets t
            join periods q on q.cik = t.cik and q.concept = t.concept and q.nq = 1 and q.period_start >= t.s
                          and q.period_end < t.q_end
            where t.concept = 'shares_basic_average'
        ),
        tiled as (   -- each way the months before can be pieced together
            select cik, concept, s, q_end, way, max(pe) as prev_e, sum(days) as days
            from ways
            group by cik, concept, s, q_end, way
            -- rule: Takes months before that run from the year's start to a quarter before, with no gap
            having min(ps) = s and sum(days) = date_diff('day', s, max(pe)) + 1 and count(*) = count(distinct ps)
               and abs(date_diff('day', max(pe), q_end) - {QUARTER_DAYS}) <= 30
        ),
        pieces as (
            select w.*, t.prev_e, t.days as before_days
            from ways w
            join tiled t using (cik, concept, s, q_end, way)
        ),
        moments as (   -- each moment a year so far or a piece of the months before changed
            select distinct p.cik, p.concept, p.q_end, v.public_at as t
            from pieces p
            join spans v on v.cik = p.cik and v.concept = p.concept
                        and ((v.period_start = p.vs and v.period_end = p.pe)
                             or (v.period_start = p.s and v.period_end = p.q_end))
        ),
        before as (   -- each way's months before at each moment: count times days, once each piece is known
            select m.cik, m.concept, m.q_end, m.t, p.s, p.way, p.prev_e, p.before_days,
                   case when count(v.val) = count(*) then sum(v.val * p.days) end as share_days,
                   bool_and(v.given) as given,
                   bool_and(v.own_row) as own_year,                    -- each from its own year's reports
                   bool_and(v.own_row and p.ps = p.vs) as pieces_own,  -- and from its own start
                   bool_or(v.public_at = m.t) as moved,                -- a piece changed at that moment
                   max(v.public_at) as figures_at                      -- when the newest piece was read
            from moments m
            join pieces p on p.cik = m.cik and p.concept = m.concept and p.q_end = m.q_end
            asof left join spans v on v.cik = p.cik and v.concept = p.concept and v.period_start = p.vs
                                  and v.period_end = p.pe and v.public_at <= m.t
            group by m.cik, m.concept, m.q_end, m.t, p.s, p.way, p.prev_e, p.before_days
            -- rule: Waits until each piece of the months before is known
            having count(v.public_at) = count(*)
        ),
        chosen as (   -- the way each quarter's count is worked out at each moment. moved: a figure it uses changed then
            select b.* replace (b.moved or y.public_at = b.t as moved, greatest(b.figures_at, y.public_at) as figures_at),
                   y.val as so_far, y.own_row as so_far_own
            from before b
            asof join spans y on y.cik = b.cik and y.concept = b.concept and y.period_start = b.s
                             and y.period_end = b.q_end and y.public_at <= b.t
            -- rule: Works a count out at each moment only from figures that then give their periods
            where b.given and y.given
              -- rule: Reads the first two ways at each moment from its own year's reports alone
              and (b.way > 2 or (b.own_year and y.own_row))
            -- rule: Takes its own year's reports first, and the months before's own figure over quarters
            qualify row_number() over (partition by b.cik, b.concept, b.q_end, b.t order by b.way, b.s desc) = 1
        ),
        ways_then as (   -- at each moment, the way the count is worked out, if any
            select m.cik, m.concept, m.q_end, m.t, c.* exclude (cik, concept, q_end, t),
                   row(c.s, c.way) as way_then
            from (select distinct cik, concept, q_end, t from before) m
            -- rule: Leaves it blank at a moment no way's figures give their periods
            left join chosen c on c.cik = m.cik and c.concept = m.concept and c.q_end = m.q_end and c.t = m.t
            -- rule: Works it out again only when a figure it uses, or the way it is worked out, changed
            qualify c.moved or c.cik is null
                    or way_then is distinct from lag(way_then) over (partition by m.cik, m.concept, m.q_end order by m.t)
        ),
        worked as (
            select cik, concept, q_end, t as public_at, prev_e, figures_at,
                   -- rule: Worked out another way, it is its own year's while each figure it uses is
                   way < 3 or (pieces_own and so_far_own) as own,
                   so_far,
                   -- rule: Works out the count from the year so far's and the months before's, times their days
                   (so_far * (date_diff('day', s, q_end) + 1) - share_days) / date_diff('day', prev_e, q_end) as val,
                   share_days / before_days as before_average
            from ways_then
        ),
        outstanding as (select cik, period_end, public_at, val from clean.reported where concept = 'shares' and val > 0),
        guarded as (   -- within_step: within AVERAGE_STEP of the months before's count
            select w.cik, w.concept, w.q_end, w.public_at, w.own,
                   w.val between w.before_average / {AVERAGE_STEP} and w.before_average * {AVERAGE_STEP} as within_step,
                   case
                       -- rule: Leaves it blank further than AVERAGE_STEP from the months before's count
                       when within_step then w.val
                       -- rule: Unless a basic count on its year's basis lies between the shares outstanding then
                       when w.concept = 'shares_basic_average' and w.own
                            and w.so_far between w.before_average / {AVERAGE_STEP} and w.before_average * {AVERAGE_STEP}
                            and w.val between least(a.val, z.val) * (1 - {OUTSTANDING_MARGIN})
                                          and greatest(a.val, z.val) * (1 + {OUTSTANDING_MARGIN})
                            then w.val
                   end as val
            from worked w
            -- the shares outstanding at the months before's end and at the quarter's, as known when its figures were
            -- rule: Checks a count against the shares outstanding as known when the figures it uses were read
            asof left join outstanding a on a.cik = w.cik and a.period_end = w.prev_e and a.public_at <= w.figures_at
            asof left join outstanding z on z.cik = w.cik and z.period_end = w.q_end and z.public_at <= w.figures_at
        ),
        own_rows as (   -- each average share count and EPS a filing gives for one quarter, with when it went public
            select r.cik, r.concept, r.period_start, r.period_end as q_end, r.val, r.public_at,
                   {_given("r")} as given, a.since as filed_at
            from clean.reported r
            join accepted a on a.accn = r.accn
            -- rule: Takes per share numbers over one quarter as filed
            where r.kind = 'average' and r.nq = 1
        ),
        own_moments as (select distinct cik, concept, q_end, public_at as t from own_rows),
        own_read as (   -- each quarter's own figure at each moment one changed
            select m.cik, m.concept, m.q_end, m.t, r.val
            from own_moments m
            join (select distinct cik, concept, period_start, q_end from own_rows) g
              on g.cik = m.cik and g.concept = m.concept and g.q_end = m.q_end
            asof join own_rows r on r.cik = g.cik and r.concept = g.concept and r.period_start = g.period_start
                                and r.q_end = g.q_end and r.public_at <= m.t
            -- rule: Reads a quarter's own count or EPS at each moment only from the periods that then give it
            where r.given
            -- rule: Takes the newest filing's when periods with different starts end that day, else the lowest
            qualify row_number() over (partition by m.cik, m.concept, m.q_end, m.t order by r.filed_at desc, r.val) = 1
        ),
        own_counts as (   -- each quarter's own count or EPS at each moment one changed. given: a filing then gives it
            select m.cik, m.concept, m.q_end, m.t as public_at, o.val, o.cik is not null as given
            from own_moments m
            left join own_read o on o.cik = m.cik and o.concept = m.concept and o.q_end = m.q_end and o.t = m.t
        ),
        own_last as (   -- the last moment a filing gave each quarter's own count or EPS. Before it, none is worked
                        -- out: counts and EPS worked out before the quarter's own was filed matched it in under 90%
                        -- of cases (#120), too few for a rule to fill. A figure no longer read does not count
            select cik, concept, q_end, max(public_at) as last_at from own_rows where given group by all
        ),
        basic_counts as (   -- each quarter's basic count at each moment: its own while a filing gives it, else the one
                            -- worked out, blank while not its own year's, so none before it counts then
            select m.cik, m.q_end, m.t as public_at,
                   case when o.given then o.val
                        -- rule: Works none out while a later filing gives the quarter's own
                        when m.t < l.last_at then null
                        -- rule: Gives a diluted count only a basic count of its own year's reports, within AVERAGE_STEP
                        when g.own and g.within_step then g.val end as val
            from (select cik, q_end, public_at as t from own_counts where concept = 'shares_basic_average'
                  union
                  select cik, q_end, public_at from guarded where concept = 'shares_basic_average') m
            asof left join own_counts o on o.cik = m.cik and o.concept = 'shares_basic_average' and o.q_end = m.q_end
                                       and o.public_at <= m.t
            asof left join guarded g on g.cik = m.cik and g.concept = 'shares_basic_average' and g.q_end = m.q_end
                                    and g.public_at <= m.t
            left join own_last l on l.cik = m.cik and l.concept = 'shares_basic_average' and l.q_end = m.q_end
        ),
        diluted_moments as (   -- each moment a diluted count, its quarter's net income or basic count changed
            select cik, q_end, public_at as t from guarded where concept = 'shares_diluted_average'
            union
            select d.cik, d.q_end, x.public_at
            from (select distinct cik, q_end from guarded where concept = 'shares_diluted_average') d
            join (select cik, q_end, public_at from changes where concept = 'net_income'
                  union all
                  select cik, q_end, public_at from basic_counts) x on x.cik = d.cik and x.q_end = d.q_end
        ),
        known as (   -- whether each quarter's diluted year so far could be read at each moment: a figure a later
                     -- report shows the build cannot read stops counting from then (#120)
            select m.cik, m.q_end, m.t as public_at, coalesce(bool_or(y.given and y.val is not null), false) as year_known
            from (select distinct cik, q_end, t from before where concept = 'shares_diluted_average') m
            join (select distinct cik, s, q_end from tiled where concept = 'shares_diluted_average') g
              on g.cik = m.cik and g.q_end = m.q_end
            asof left join spans y on y.cik = g.cik and y.concept = 'shares_diluted_average' and y.period_start = g.s
                                  and y.period_end = g.q_end and y.public_at <= m.t
            group by m.cik, m.q_end, m.t
        ),
        diluted as (
            select m.cik, 'shares_diluted_average' as concept, m.q_end, m.t as public_at,
                   case
                       -- rule: A quarter with a loss counts no options: its diluted count is its basic count
                       when n.val < 0 and k.year_known then b.val
                       -- rule: Else its diluted count is worked out as a basic one is
                       when n.val >= 0 then d.val
                   end as val
            from diluted_moments m
            asof join guarded d on d.cik = m.cik and d.concept = 'shares_diluted_average' and d.q_end = m.q_end
                               and d.public_at <= m.t
            asof left join changes n on n.cik = m.cik and n.concept = 'net_income' and n.q_end = m.q_end
                                    and n.public_at <= m.t
            asof left join basic_counts b on b.cik = m.cik and b.q_end = m.q_end and b.public_at <= m.t
            -- rule: Only while its diluted year so far can be read
            asof join known k on k.cik = m.cik and k.q_end = m.q_end and k.public_at <= m.t
        ),
        worked_averages as (   -- each quarter's average share count worked out, as it changed. gives_eps: of its
                               -- own year's reports and start, within AVERAGE_STEP
            select * from (
                select cik, concept, q_end, public_at, val, own and within_step as gives_eps from guarded
                where concept <> 'shares_diluted_average'
                union all
                select *, true from diluted
            )
            -- rule: Keeps a new version only when the number changed
            qualify val is distinct from lag(val) over (partition by cik, concept, q_end order by public_at)
        ),
        counts as (   -- each quarter's average share count at each moment: its own while a filing gives it, else the
                      -- one worked out. gives_eps: the one worked out, and it gives EPS
            select m.cik, m.concept, m.q_end, m.t as public_at,
                   -- rule: Takes a quarter's own count while a filing gives it, else the one worked out
                   case when o.given then o.val
                        -- rule: Works none out while a later filing gives the quarter's own
                        when m.t < l.last_at then null
                        else w.val end as val,
                   coalesce(o.given or m.t < l.last_at, false) as own_given,
                   coalesce(o.public_at = m.t, false) as own_moment,
                   not coalesce(o.given or m.t < l.last_at, false) and coalesce(w.gives_eps, false) as gives_eps
            from (select cik, concept, q_end, public_at as t from own_counts where concept in {_shares()}
                  union
                  select cik, concept, q_end, public_at from worked_averages) m
            asof left join own_counts o on o.cik = m.cik and o.concept = m.concept and o.q_end = m.q_end
                                       and o.public_at <= m.t
            asof left join worked_averages w on w.cik = m.cik and w.concept = m.concept and w.q_end = m.q_end
                                            and w.public_at <= m.t
            left join own_last l on l.cik = m.cik and l.concept = m.concept and l.q_end = m.q_end
        ),
        eps_of (shares, concept) as (values {", ".join(f"('{a}', '{e}')" for a, e in SHARES_EPS.items())}),
        eps_moments as (   -- each moment a count worked out, or the quarter's net income, changed
            select w.cik, e.concept, w.concept as shares, w.q_end, c.public_at as t
            from (select distinct cik, concept, q_end from worked_averages) w
            join eps_of e on e.shares = w.concept
            join counts c on c.cik = w.cik and c.concept = w.concept and c.q_end = w.q_end
            union
            select w.cik, e.concept, w.concept, w.q_end, n.public_at
            from (select distinct cik, concept, q_end from worked_averages) w
            join eps_of e on e.shares = w.concept
            join changes n on n.cik = w.cik and n.concept = 'net_income' and n.q_end = w.q_end
        ),
        eps as (
            -- rule: Works out EPS: the quarter's net income over its worked out count, as known then
            select m.cik, m.concept, m.q_end, m.t as public_at,
                   -- rule: Never over a count at or below zero, which the checks on the numbers empty
                   case when w.val > 0
                             -- rule: Only over a count of its own year's reports and start, within AVERAGE_STEP
                             and w.gives_eps
                        then n.val / w.val end as eps
            from eps_moments m
            asof join counts w on w.cik = m.cik and w.concept = m.shares and w.q_end = m.q_end
                              and w.public_at <= m.t
            asof join changes n on n.cik = m.cik and n.concept = 'net_income' and n.q_end = m.q_end
                               and n.public_at <= m.t
            -- rule: Keeps a new version only when the number changed
            qualify eps is distinct from lag(eps) over (partition by m.cik, m.concept, m.q_end order by m.t)
        ),
        per_share as (   -- each quarter's EPS at each moment: its own while a filing gives it, else the one worked out
            select m.cik, m.concept, m.q_end, m.t as public_at,
                   -- rule: Takes a quarter's own EPS while a filing gives it, else the one worked out
                   case when o.given then o.val
                        -- rule: Works none out while a later filing gives the quarter's own
                        when m.t < l.last_at then null
                        else w.eps end as val,
                   coalesce(o.given or m.t < l.last_at, false) as own_given,
                   coalesce(o.public_at = m.t, false) as own_moment
            from (select cik, concept, q_end, public_at as t from own_counts where concept not in {_shares()}
                  union
                  select cik, concept, q_end, public_at from eps) m
            asof left join own_counts o on o.cik = m.cik and o.concept = m.concept and o.q_end = m.q_end
                                       and o.public_at <= m.t
            asof left join eps w on w.cik = m.cik and w.concept = m.concept and w.q_end = m.q_end
                                and w.public_at <= m.t
            left join own_last l on l.cik = m.cik and l.concept = m.concept and l.q_end = m.q_end
        ),
        everything as (
            select cik, concept, q_end, val, public_at from changes
            union all
            -- rule: Takes balance sheet numbers as filed
            select cik, concept, period_end as q_end, val, public_at from clean.reported where kind = 'stock'
            union all
            select cik, concept, q_end, val, public_at from counts
            -- rule: Keeps a count or EPS worked out only while no filing gives its own, then or later
            where own_moment or not own_given
            union all
            select cik, concept, q_end, val, public_at from per_share where own_moment or not own_given
        )
        -- rule: Keeps one value when two filings went public at once, the same on every rebuild
        select * from everything
        qualify row_number() over (partition by cik, concept, q_end, public_at order by val) = 1""")
    con.execute("reset asof_loop_join_threshold")  # every other statement as DuckDB plans it


def _rounded_to(value: str) -> str:
    """SQL: the unit a figure in dollars is rounded to, a million, a hundred thousand, a thousand or one dollar."""
    return f"(case when {value} % 1e6 = 0 then 1e6 when {value} % 1e5 = 0 then 1e5 when {value} % 1e3 = 0 then 1e3 else 1 end)"


def _one_name(con) -> None:
    """Holds each quarter in flow_pairs to one name with its year so far (#292), from the names its filings give each
    period under (named). Two things change, each from the moment the figures behind it were public:
    - the year so far and the months before a quarter is worked out from are read under one name, where they are not
      and their filings give both under one. Ark Restaurants' annual report of 2014 gave its depreciation and
      amortization as 4,596 thousand in a note and 4,619 in its cash flow statement, whose line the nine months are
    - a filed quarter of a number in HELD_TO_YEAR_SO_FAR gives way to those two where its name is a lesser one than
      theirs and the two disagree. It stays where its name gives the year so far the same figure: one line, two names.
    A quarter with no two figures under one name stays as it was."""
    con.execute(f"""
        create or replace temp table renamed as   -- each quarter read another way once held to one name, at each
                                                  -- moment it is read
        with spans as (select distinct cik, concept, period_start, period_end from named),
        quarters as (   -- each quarter worked out from filed figures, both given under names known here
            select distinct w.cik, w.concept, w.q_end, w.s, w.prev_e
            from flow_pairs w
            semi join spans y on y.cik = w.cik and y.concept = w.concept and y.period_start = w.s
                             and y.period_end = w.q_end
            semi join spans p on p.cik = w.cik and p.concept = w.concept and p.period_start = w.s
                             and p.period_end = w.prev_e
            where not w.p_worked
        ),
        moments as (   -- each moment such a quarter, or a figure behind it under any name, changed
            select w.cik, w.concept, w.q_end, w.public_at as t
            from flow_pairs w
            semi join quarters q on q.cik = w.cik and q.concept = w.concept and q.q_end = w.q_end
            union
            select q.cik, q.concept, q.q_end, n.public_at
            from quarters q
            join named n on n.cik = q.cik and n.concept = q.concept and n.period_start = q.s
                        and n.period_end in (q.q_end, q.prev_e)
        ),
        held as (   -- how each such quarter is read at each moment
            select m.t, w.*
            from moments m
            asof join flow_pairs w on w.cik = m.cik and w.concept = m.concept and w.q_end = m.q_end
                                  and w.public_at <= m.t
        ),
        so_far as (   -- its year so far under each name each filing gave by then. is_read: the figure read for it.
                      -- beside: the filing gives the figure read too
            select h.cik, h.concept, h.q_end, h.t, n.priority, n.val, n.public_at, n.years_later,
                   n.val = h.y_val as is_read,
                   bool_or(n.val = h.y_val) over (partition by h.cik, h.concept, h.q_end, h.t, n.accn) as beside,
                   -- as_good: under no lesser name than the figure read, or within 1% of it
                   n.priority <= min(n.priority) filter (where n.val = h.y_val)
                                     over (partition by h.cik, h.concept, h.q_end, h.t)
                       or abs(n.val - h.y_val) <= {STAND_IN_TOLERANCE} * abs(h.y_val) as as_good,
                   abs(n.val - h.y_val) >= greatest({_rounded_to("n.val")}, {_rounded_to("h.y_val")}) as other_line
            from held h
            join named n on n.cik = h.cik and n.concept = h.concept and n.period_start = h.s
                        and n.period_end = h.q_end and n.public_at <= h.t
            where not h.p_worked
        ),
        before as (   -- and the months before it
            select h.cik, h.concept, h.q_end, h.t, n.priority, n.val, n.public_at, n.years_later,
                   n.val = h.p_val as is_read,
                   bool_or(n.val = h.p_val) over (partition by h.cik, h.concept, h.q_end, h.t, n.accn) as beside,
                   -- as_good: under no lesser name than the figure read, or within 1% of it
                   n.priority <= min(n.priority) filter (where n.val = h.p_val)
                                     over (partition by h.cik, h.concept, h.q_end, h.t)
                       or abs(n.val - h.p_val) <= {STAND_IN_TOLERANCE} * abs(h.p_val) as as_good,
                   abs(n.val - h.p_val) >= greatest({_rounded_to("n.val")}, {_rounded_to("h.p_val")}) as other_line
            from held h
            join named n on n.cik = h.cik and n.concept = h.concept and n.period_start = h.s
                        and n.period_end = h.prev_e and n.public_at <= h.t
            where not h.p_worked
        ),
        chosen as (   -- the two figures the quarter is worked out from, under one name
            select y.cik, y.concept, y.q_end, y.t, y.priority as one_name, y.val as y_one, p.val as p_one
            from so_far y
            join before p on p.cik = y.cik and p.concept = y.concept and p.q_end = y.q_end and p.t = y.t
                         and p.priority = y.priority
            where ((y.is_read and p.is_read)
                   -- rule: Takes the months under the year so far's name only for a number in MONTHS_RENAMED
                   or (y.is_read and y.concept in {_listed(MONTHS_RENAMED)})
                   -- rule: Takes the year so far under the months' name only for a number in YEAR_RENAMED
                   or (p.is_read and y.concept in {_listed(YEAR_RENAMED)}))
              -- rule: Takes either only from a filing that gives the figure read for it too
              and y.beside and p.beside
              -- rule: Takes none under a lesser name, which is often only a part, unless within 1%
              and (y.is_read or y.as_good) and (p.is_read or p.as_good)
              -- rule: Takes no zero beside the figure its filing gives under another name
              and (y.is_read or y.val <> 0) and (p.is_read or p.val <> 0)
              -- rule: Nor one that only rounds it: that is one line under two names
              and (y.is_read or y.other_line) and (p.is_read or p.other_line)
              -- rule: Takes no two figures that put a number below zero that never is
              and (y.concept not in {_never_negative()} or y.val >= p.val)
            -- rule: Keeps the two as read where any filings gave both under one name, the best when under more
            qualify row_number() over (partition by y.cik, y.concept, y.q_end, y.t
                                       order by not (y.is_read and p.is_read),
                                                case when y.is_read and p.is_read then y.priority end,
            -- rule: Else takes the months under the year so far's name, else the year so far under the months'
                                                not y.is_read, y.public_at desc, p.public_at desc, y.priority,
                                                y.val, p.val) = 1
        ),
        filed_names as (   -- the best name any filing gave each filed quarter under by then
            select h.cik, h.concept, h.q_end, h.t, min(f.priority) as filed_name
            from held h
            join named f on f.cik = h.cik and f.concept = h.concept and f.period_start = h.filed_start
                        and f.period_end = h.q_end and f.public_at <= h.t and f.val = h.filed
            group by all
        ),
        judged as (
            select h.*, c.one_name, c.y_one, c.p_one, n.filed_name,
                   -- rule: Finds a filed quarter whose name gives the same year so far: one line, two names
                   exists (select 1 from so_far l
                           where l.cik = h.cik and l.concept = h.concept and l.q_end = h.q_end and l.t = h.t
                             and l.priority = n.filed_name
                             and abs(l.val - c.y_one) <= {STAND_IN_TOLERANCE} * abs(c.y_one)) as same_line
            from held h
            left join chosen c on c.cik = h.cik and c.concept = h.concept and c.q_end = h.q_end and c.t = h.t
            left join filed_names n on n.cik = h.cik and n.concept = h.concept and n.q_end = h.q_end and n.t = h.t
        ),
        lesser as (   -- each filed quarter under a lesser name than its year so far's, and the year whose reports give
                      -- both the year so far and the months before: a later year's may restate one before the other
            select j.cik, j.concept, j.q_end, j.t, j.one_name, j.filed,
                   least((select arg_max(y.years_later, y.public_at) from so_far y
                          where y.cik = j.cik and y.concept = j.concept and y.q_end = j.q_end and y.t = j.t
                            and y.priority = j.one_name),
                         (select arg_max(p.years_later, p.public_at) from before p
                          where p.cik = j.cik and p.concept = j.concept and p.q_end = j.q_end and p.t = j.t
                            and p.priority = j.one_name)) as years
            from judged j
            -- rule: Finds a filed quarter under a lesser name than its year so far's, for HELD_TO_YEAR_SO_FAR
            where j.concept in {_listed(HELD_TO_YEAR_SO_FAR)} and j.one_name < j.filed_name
              -- rule: But not where its name gives the year so far the same figure: one line, two names
              and not j.same_line
        ),
        worked as (   -- such a quarter worked out from the newest of each in that year's reports
            select l.*,
                   -- rule: Works such a quarter out from a year so far and months before of one year's reports
                   (select arg_max(y.val, y.public_at) from so_far y
                    where y.cik = l.cik and y.concept = l.concept and y.q_end = l.q_end and y.t = l.t
                      and y.priority = l.one_name and y.years_later <= l.years) as y_same,
                   (select arg_max(p.val, p.public_at) from before p
                    where p.cik = l.cik and p.concept = l.concept and p.q_end = l.q_end and p.t = l.t
                      and p.priority = l.one_name and p.years_later <= l.years) as p_same
            from lesser l
        ),
        giving_way as (
            select * from worked
            -- rule: Takes it over the filed quarter only where the two are more than 1% apart
            where abs(filed - (y_same - p_same)) > {STAND_IN_TOLERANCE} * greatest(abs(filed), abs(y_same - p_same))
              -- rule: And never where it leaves nothing of a number that is never below zero
              and (concept not in {_never_negative()} or y_same > p_same)
        ),
        decided as (
            select j.* replace (coalesce(g.y_same, j.y_one) as y_one, coalesce(g.p_same, j.p_one) as p_one),
                   g.cik is not null as gives_way
            from judged j
            left join giving_way g on g.cik = j.cik and g.concept = j.concept and g.q_end = j.q_end and g.t = j.t
        )
        select h.* exclude (t, one_name, y_one, p_one, filed_name, same_line, gives_way)
                 replace (h.t as public_at,
                          case when h.gives_way then null else h.filed end as filed,
                          case when h.gives_way then null else h.filed_at end as filed_at,
                          coalesce(h.y_one, h.y_val) as y_val, coalesce(h.p_one, h.p_val) as p_val)
        from decided h
        -- rule: Changes only a quarter these rules read another way at some moment
        qualify bool_or(h.gives_way or (h.one_name is not null and (h.y_one <> h.y_val or h.p_one <> h.p_val)))
                over (partition by h.cik, h.concept, h.q_end)""")
    con.execute("""
        create or replace temp table flow_pairs as   -- the same pairs, each of those quarters read the other way
        select f.* from flow_pairs f
        anti join renamed r on r.cik = f.cik and r.concept = f.concept and r.q_end = f.q_end
        union all by name
        -- rule: Reads each such quarter so at every moment it is read
        select * from renamed""")
    con.execute("drop table renamed")


def _worked_liabilities(con, pages: bool = False) -> None:
    """The temp table worked_liabilities: total liabilities worked out from each balance sheet (EQUITY_LINES), one row
    per company, quarter end and change, like clean.quarter_values. clean.fundamentals reads it only where the
    company gave no total. Its own small step, beside the quarters: the build's largest query never reads it. pages:
    with each old report page's total liabilities too (page_liabilities), once the pages fill: no filed total stands
    beside them, so they never count in the company's test. And the test judges only a total worked out: one a page
    printed is the page's own line, so it fills whatever the company's worked-out totals did. Emmis's agreed with its
    filed ones in 58 of 70 quarters, and the test dropped the totals its pages printed with them (#325). Only where the
    page's balance sheet is of its report's own date: a 10-Q the SEC's filing list dates the day it was signed, a
    month after its quarter, would put its total on a quarter that does not exist (#335)."""
    tags = sorted({"Liabilities", LIABILITIES_AND_EQUITY, *(t for lines in EQUITY_LINES for t in lines)})
    lines = ",\n                   ".join(f"min(val) filter (where tag = '{t}') as {t}" for t in tags)
    sets = ",\n                            ".join(" - ".join([LIABILITIES_AND_EQUITY, *ls]) for ls in EQUITY_LINES)
    pages = (
        """
            union all
            -- rule: And each printed page's, which only fills as these do
            select cik, accn, period_end, null, val, printed from page_liabilities"""
        if pages
        else ""
    )
    con.execute(f"""
        create or replace temp table worked_liabilities as
        with sheet as (
            -- rule: Reads each filing's bottom line and the equity lines under it, one row a date
            select cik, accn, period_end,
                   {lines}
            from {FACTS}
            where taxonomy = 'us-gaap' and unit = 'USD' and period_start is null and tag in {tuple(tags)}
            group by all
        ),
        figures as (
            -- rule: Works out total liabilities: the bottom line less the first full set of equity lines given
            select cik, accn, period_end, Liabilities as filed,
                   coalesce({sets}) as val, false as printed
            from sheet{pages}
        ),
        trust as (   -- how often each company's worked-out total agreed with the total it filed beside it
            select cik, count(filed) as beside,
                   count(*) filter (where abs(val - filed) <= {STAND_IN_TOLERANCE} * abs(filed)) as agreed
            from figures
            where val is not null
            group by cik
        ),
        dated as (
            select f.cik, f.period_end as q_end, f.val, s.acceptance_datetime::timestamptz as public_at
            from figures f
            join trust t on t.cik = f.cik
            join report_dates s on s.cik = f.cik and s.accession_number = f.accn
            -- rule: Keeps it for a company whose worked-out total agreed with its own, or never met one
            where (t.beside = 0 or t.agreed >= {STAND_IN_AGREEMENT} * t.beside
                   -- rule: And a total an old report page printed for its report's own date, whatever the company's
                   -- worked-out ones did
                   or f.printed)
              -- rule: Reads it from annual and quarterly reports, only above zero, never for a later day
              and s.form in {forms(amended=True)} and f.val > 0
              and f.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
            -- rule: Keeps one figure when two filings went public at once, the same on every rebuild
            qualify row_number() over (partition by f.cik, f.period_end, public_at order by f.val) = 1
        )
        select * from dated
        -- rule: Keeps a figure only when it changed
        qualify val is distinct from lag(val) over (partition by cik, q_end order by public_at)""")


def cost_agrees() -> str:
    """The companies that keep cost of revenue worked out from revenue and gross profit (DERIVED), one row each. As a
    stand-in: one whose revenue less gross profit agreed with the cost it filed beside them (STAND_IN_AGREEMENT), or
    that never gave all three for one quarter. Decided from each quarter's figures as last known: from the filings',
    then once the old report pages fill, those the pages' quarters keep are added (_fill_from_pages)."""
    return f"""
        with latest as (
            -- rule: Reads each quarter's revenue, cost of revenue and gross profit as last known
            select cik, q_end, concept, val
            from clean.quarter_values
            where concept in ('revenue', 'cost_of_revenue', 'gross_profit')
            qualify row_number() over (partition by cik, concept, q_end order by public_at desc) = 1
        ),
        quarters as (
            select cik,
                   min(val) filter (where concept = 'revenue') - min(val) filter (where concept = 'gross_profit') as val,
                   min(val) filter (where concept = 'cost_of_revenue') as filed
            from latest
            group by cik, q_end
        ),
        trust as (   -- how often each company's revenue less gross profit agreed with the cost it filed beside them
            select cik, count(filed) as beside,
                   count(*) filter (where abs(val - filed) <= {STAND_IN_TOLERANCE} * abs(filed)) as agreed
            from quarters
            where val is not null
            group by cik
        )
        -- rule: Keeps worked out cost where the company's own cost agreed, or it never gave all three
        select cik from trust where beside = 0 or agreed >= {STAND_IN_AGREEMENT} * beside"""


def _name_from_year_ends(con) -> None:
    """Names each quarter its first report leaves unnamed (#277), as one filed before the company's first data file:
    Microsoft's to 30 September 2006 is the first quarter of its fiscal 2007. Its place is counted in whole quarters
    back from the end of the fiscal year it falls in, an annual report's own date or a 10-KT's, the new year end a
    change of year end brings (OFF_QUARTER), or on from the year before where no annual report ends its year. Its year
    is numbered as the company numbers its nearest named quarters (NAMED_NEAREST), or at a company with none, as most
    do whose year ends in that month. A quarter no fiscal year end places stays unnamed. Rewrites the temp table
    quarter_ends, and reads report_dates."""
    con.execute(f"""
        create or replace temp table quarter_ends as
        with year_ends as (
            -- rule: Takes each annual report's own date as the end of a fiscal year, a 10-KT's too
            select distinct cik, report_date as year_end from report_dates
            where form in ('10-K', '10-KT') and report_date is not null
        ),
        after as (
            select q.*, e.year_end as next_end
            from quarter_ends q
            -- rule: Finds the first fiscal year end on or after the quarter's end, give or take OFF_QUARTER
            asof left join year_ends e on e.cik = q.cik and e.year_end >= q.q_end - {OFF_QUARTER}
        ),
        around as (
            select a.*, e.year_end as prev_end,
                   round(date_diff('day', a.q_end, a.next_end) / {QUARTER_DAYS}) as before_end,
                   round(date_diff('day', e.year_end, a.q_end) / {QUARTER_DAYS}) as after_end,
                   abs(date_diff('day', a.q_end, a.next_end) - before_end * {QUARTER_DAYS}) <= {OFF_QUARTER} as on_end,
                   abs(date_diff('day', e.year_end, a.q_end) - after_end * {QUARTER_DAYS}) <= {OFF_QUARTER} as on_prev
            from after a
            -- rule: And the fiscal year end before it, for a year no annual report ends
            asof left join year_ends e on e.cik = a.cik and e.year_end < a.q_end - {OFF_QUARTER}
        ),
        placed as (
            select cik, q_end, fiscal_year, fiscal_quarter,
                   case
                       -- rule: Places a quarter whole quarters before the end of the fiscal year it falls in
                       when on_end and before_end between 0 and 3 then 4 - before_end
                       -- rule: Else whole quarters after the fiscal year before ends
                       when on_prev and after_end between 1 and 4 then after_end
                   end::integer as place,
                   case
                       when on_end and before_end between 0 and 3 then next_end
                       when on_prev and after_end between 1 and 4 then (prev_end + interval 1 year)::date
                   end as fiscal_end
            from around
        ),
        counted as (   -- each fiscal year counted in years from the company's last, so a year of 52 weeks counts one
            select p.*, round(date_diff('day', l.last_end, p.fiscal_end) / 365.25)::integer as years_on
            from placed p
            left join (select cik, max(year_end) as last_end from year_ends group by cik) l on l.cik = p.cik
        ),
        named as (
            select * from counted where fiscal_year is not null and fiscal_quarter in ('Q1', 'Q2', 'Q3', 'Q4')
        ),
        nearest as (
            select u.cik, u.q_end, n.fiscal_year - n.years_on as numbering
            from counted u
            join named n on n.cik = u.cik and n.years_on is not null
            where u.fiscal_year is null and u.fiscal_quarter is null and u.years_on is not null
            -- rule: Numbers its fiscal year as the company numbers its NAMED_NEAREST nearest named quarters
            qualify row_number() over (partition by u.cik, u.q_end
                                       order by abs(date_diff('day', u.q_end, n.q_end)), n.q_end) <= {NAMED_NEAREST}
        ),
        numbered as (select cik, q_end, mode(numbering) as numbering from nearest group by all),
        by_month as (   -- how most companies number a fiscal year that ends in each month
            select month(fiscal_end) as month, mode(fiscal_year - year(fiscal_end)) as numbering
            from named
            where fiscal_end is not null
            group by all
        ),
        worked as (
            select c.*,
                   -- rule: A company with no named quarter numbers it as most do whose year ends that month
                   coalesce(c.years_on + u.numbering, year(c.fiscal_end) + m.numbering)::integer as year_worked
            from counted c
            left join numbered u on u.cik = c.cik and u.q_end = c.q_end
            left join by_month m on m.month = month(c.fiscal_end)
        )
        select cik, q_end,
               -- rule: Keeps the fiscal names the quarter's first report gives, else the worked out ones
               case when fiscal_year is null and fiscal_quarter is null then year_worked else fiscal_year end
                   as fiscal_year,
               case when fiscal_year is null and fiscal_quarter is null and year_worked is not null
                    then 'Q' || place::varchar else fiscal_quarter end as fiscal_quarter
        from worked""")


def _later_quarters(con) -> None:
    """The temp table later_quarters: each quarter no report of the company is dated on, between two that have a row,
    whose figures other reports give (LATER_FIGURES), or the totals it is worked out from. It lies whole quarters from
    both, within NEAR_DAYS: a period that ends on the day a company was bought, as Immucor's on 2011-08-19, is no
    quarter. Its figures are clean.quarter_values' own, each public when the last report behind it was, so nothing here
    dates or works out a figure. Reads report_dates."""
    con.execute(f"""
        create or replace temp table later_quarters as
        with dated as (   -- each quarter a report is dated on that has a figure: one with a row
            select distinct v.cik, v.q_end
            from clean.quarter_values v
            semi join (select cik, report_date from report_dates where form in {forms()}) r
                 on r.cik = v.cik and r.report_date = v.q_end
        ),
        gaps as (   -- each two in a row, the quarters between them missing
            select cik, q_end as before, lead(q_end) over (partition by cik order by q_end) as after
            from dated
            qualify date_diff('day', before, after) > 1.5 * {QUARTER_DAYS}
        ),
        given as (   -- each quarter the reports give one of LATER_FIGURES for, and how many
            select cik, q_end, count(distinct concept) as figures, min(public_at) as first_at
            from clean.quarter_values
            where concept in ({", ".join(f"'{c}'" for c in LATER_FIGURES)}) and val is not null
            group by all
        ),
        placed as (
            select g.*, b.before, round(date_diff('day', b.before, g.q_end) / {QUARTER_DAYS}) as place,
                   round(date_diff('day', g.q_end, b.after) / {QUARTER_DAYS}) as to_come
            from gaps b
            -- rule: Finds the quarters reports give between two a report is dated on
            join given g on g.cik = b.cik and g.q_end > b.before and g.q_end < b.after
            -- rule: Takes one whole quarters from both, within NEAR_DAYS
            where place >= 1 and abs(date_diff('day', b.before, g.q_end) - place * {QUARTER_DAYS}) <= {NEAR_DAYS}
              and to_come >= 1 and abs(date_diff('day', g.q_end, b.after) - to_come * {QUARTER_DAYS}) <= {NEAR_DAYS}
        )
        select cik, q_end from placed
        -- rule: Takes one day for each quarter: the one most figures are given for, then the first given
        qualify row_number() over (partition by cik, before, place order by figures desc, first_at, q_end) = 1""")


def _fundamentals(con, into: str = "table clean.fundamentals") -> None:
    """One row per company, per quarter, per version, with every number as known at that version's public_at. into: the
    table written, as SQL creates it."""
    con.execute(f"""
        create or replace temp table quarter_ends as   -- the quarters each company reports, with their fiscal names
        with firsts as (
            select cik, report_date as q_end, arg_min(accession_number, acceptance_datetime || accession_number) as accn
            from report_dates r
            -- rule: Lists the quarters each company reported in a 10-K or 10-Q, or a transition report
            where form in {forms()} and report_date is not null
                -- rule: Lists no transition report's date within SAME_QUARTER days of a 10-K's or 10-Q's
                and not (form in {transition_forms()} and exists (
                    select 1 from report_dates o where o.cik = r.cik and o.form in ('10-K', '10-Q')
                    and o.report_date <> r.report_date
                    and abs(date_diff('day', o.report_date, r.report_date)) <= {SAME_QUARTER}))
            group by all
            union all
            -- rule: And each quarter between them that only other reports give (_later_quarters)
            select cik, q_end, null as accn from later_quarters
        )
        -- rule: Names each quarter by its fiscal year and quarter, from its first filing
        select q.cik, q.q_end,
               -- rule: Leaves a quarter unnamed whose first filing names a transition report's own period
               case when max(f.fp) in {_transition_periods()} then null else max(f.fy) end as fiscal_year,
               case when max(f.fp) = 'FY' then 'Q4' when max(f.fp) in {_transition_periods()} then null else max(f.fp)
               end as fiscal_quarter
        from firsts q
        left join {FACTS} f on f.cik = q.cik and f.accn = q.accn
        group by all""")
    _name_from_year_ends(con)
    con.execute("""
        update quarter_ends set fiscal_year = null, fiscal_quarter = null
        from (   -- each quarter with a row, its place in its company's fiscal years, and its neighbors'
            select q.cik, q.q_end, q.fiscal_year * 4 + try_cast(q.fiscal_quarter[2:] as integer) as place,
                   lag(place) over w as place_before, lead(place) over w as place_after
            from quarter_ends q
            semi join clean.quarter_values v on v.cik = q.cik and v.q_end = q.q_end
            window w as (partition by q.cik order by q.q_end)
        ) n
        -- rule: Leaves such a quarter unnamed where its name does not fit between its neighbors'
        where n.cik = quarter_ends.cik and n.q_end = quarter_ends.q_end
          and (n.cik, n.q_end) in (select cik, q_end from later_quarters)
          and (n.place <= n.place_before or n.place >= n.place_after)""")
    joins = "\n        ".join(
        [
            f"asof left join (select * from kept_values where concept = '{c}') {c} "
            f"on {c}.cik = v.cik and {c}.q_end = v.q_end and {c}.public_at <= v.public_at"
            for c in CONCEPTS
        ]
        + [
            "asof left join worked_liabilities on worked_liabilities.cik = v.cik "
            "and worked_liabilities.q_end = v.q_end and worked_liabilities.public_at <= v.public_at",
            "left join worked_cost on worked_cost.cik = v.cik",
        ]
    )
    # each column on its own line. A worked out one comes with its rule, and a blank line ends what the rule explains
    columns = "\n                   ".join(
        f"-- rule: {DERIVED[c][1]}\n                   {DERIVED[c][0]} as {c},\n"
        if c in DERIVED
        else f"{c}.val as {c},"
        for c in CONCEPTS
    )
    twins = ",\n               ".join(
        f"{c} * {'flow_rise' if c in FLOWS else 'balance_rise'} as {c}_real" for c in MONEY
    )
    with_pool = pool.exists(con)
    con.execute(f"""
        create or replace {into} as
        with versions as (
            -- rule: Makes a new version each time one of the quarter's numbers changed
            select distinct v.cik, v.q_end, v.public_at
            from clean.quarter_values v
            join quarter_ends q on q.cik = v.cik and q.q_end = v.q_end
        ),
        numbers as (
            -- ticker, exchange, industry and type are today's, for finding a company. A delisted one has no ticker.
            -- The type is the pool's (ordinary, reit, spac...), empty while the warehouse has no pool
            select v.cik, c.name, c.tickers[1] as ticker, c.exchanges[1] as exchange, c.sic_description as industry,
                   {"p.type" if with_pool else "null::varchar"} as type,
                   v.q_end as quarter_end, q.fiscal_year, q.fiscal_quarter,
                   row_number() over (partition by v.cik, v.q_end order by v.public_at)::integer as version,
                   v.public_at,
                   {columns}
                   -- rule: Works out free cash flow: operating cash flow minus capital spending
                   operating_cash_flow.val - capex.val as free_cash_flow
            from versions v
            join quarter_ends q on q.cik = v.cik and q.q_end = v.q_end
            -- rule: Adds today's name, ticker, industry and type
            left join raw.sec_companies c on c.cik = v.cik
            {"left join clean.pool p on p.cik = v.cik" if with_pool else ""}
            -- rule: Puts every number side by side, each as known at that version
            {joins}
        ),
        rises as (
            select n.*,
                   -- rule: Leaves the twin empty for a report out before its quarter's last month ended
                   case when date_trunc('month', timezone('{ZONE}', n.public_at)) > p.month
                        then p.base / p.quarter end as flow_rise,
                   case when date_trunc('month', timezone('{ZONE}', n.public_at)) > p.month
                        then p.base / p.value end as balance_rise
            from numbers n
            -- rule: Takes the prices of the quarter's last month, counted from a week before its end
            left join prices p on p.month = date_trunc('month', n.quarter_end - interval {LAST_MONTH_BACK} day)
        )
        select * exclude (flow_rise, balance_rise),
               -- rule: Adds 2012 dollars: a quarter's flows at its average prices, a balance at its month's
               {twins}
        from rises""")


def _page_misreads(con) -> None:
    """The temp table misread: each figure of page_figures its own page shows the reader took from the wrong line, in
    clean.bad_figures' columns, then left out of page_figures. A net income that is the page's EPS for the same period
    times its scale, one, a thousand or a million (checks.EPS_AS_INCOME): the reader took the EPS line for it. And a
    share count a thousand times off, either way, the page's own net income over its EPS for the same period, within
    faulty.SCALE_SPAN (checks.COUNT_OFF): an average count beside the EPS on its basis, the shares outstanding beside
    the basic EPS of any period the page gives. A page misread whole, its net income in the same wrong scale as its
    counts, shows nothing: their ratio holds."""
    names = f"(values {page_names()}) n(figure, taxonomy, tag, unit)"
    low, high = 1000 / faulty.SCALE_SPAN, 1000 * faulty.SCALE_SPAN
    con.execute(f"""
        create or replace temp table misread as
        with g as (
            select p.*, n.figure
            from page_figures p
            join {names} on n.taxonomy = p.taxonomy and n.tag = p.tag and n.unit = p.unit
        ),
        eps_as_income as (
            select i.*, e.val as against, '{checks.EPS_AS_INCOME}' as kind
            from g i
            join g e on e.cik = i.cik and e.accn = i.accn and e.period_end = i.period_end
                    and e.period_start is not distinct from i.period_start
            -- rule: Finds a page's net income that is its EPS times its scale: the EPS line read for it
            where i.figure = 'net_income' and e.figure in ('eps_basic', 'eps_diluted') and e.val <> 0
              and (abs(i.val - e.val) < 0.0001 or abs(i.val - e.val * 1000) < 0.5 or abs(i.val - e.val * 1000000) < 0.5)
            qualify row_number() over (partition by i.cik, i.accn, i.period_start, i.period_end order by e.figure) = 1
        ),
        ratios as (   -- the page's own net income over its EPS, for each period it gives both
            select i.cik, i.accn, i.period_start, i.period_end, e.figure as eps, i.val / e.val as shares
            from g i
            join g e on e.cik = i.cik and e.accn = i.accn and e.period_end = i.period_end
                    and e.period_start is not distinct from i.period_start
            where i.figure = 'net_income' and i.val <> 0 and e.figure in ('eps_basic', 'eps_diluted') and e.val <> 0
              and not exists (select 1 from eps_as_income x where x.cik = i.cik and x.accn = i.accn
                                and x.period_end = i.period_end and x.period_start is not distinct from i.period_start)
        ),
        count_off as (
            select c.*, r.shares as against, '{checks.COUNT_OFF}' as kind
            from g c
            join ratios r on r.cik = c.cik and r.accn = c.accn and r.period_end = c.period_end
                         -- rule: Holds an average count beside the EPS on its basis, for its own period
                         and ((c.figure = 'shares_basic_average' and r.eps = 'eps_basic'
                               and r.period_start = c.period_start)
                              or (c.figure = 'shares_diluted_average' and r.eps = 'eps_diluted'
                                  and r.period_start = c.period_start)
                              -- rule: And the shares outstanding beside the basic EPS of any period the page gives
                              or (c.figure = 'shares' and r.eps = 'eps_basic'))
            -- rule: Finds a count a thousand times off the page's own net income over its EPS, either way
            where c.val > 0 and (abs(c.val / r.shares) between {low} and {high}
                                 or abs(r.shares / c.val) between {low} and {high})
            qualify row_number() over (partition by c.cik, c.accn, c.figure, c.period_start, c.period_end
                                       order by r.period_start) = 1
        )
        select m.cik, m.figure as concept, m.kind, '{checks.LEFT_OUT}' as fix, m.period_start, m.period_end,
               case when m.period_start is not null
                    then round(date_diff('day', m.period_start, m.period_end) / {QUARTER_DAYS})::integer end as nq,
               m.accn, m.form, a.since as public_at, m.val, m.against
        from (select * from eps_as_income union all by name select * from count_off) m
        left join accepted a on a.accn = m.accn""")
    con.execute(f"""
        delete from page_figures p
        -- rule: Leaves out each figure its own page shows misread
        where exists (select 1 from misread m join {names} on n.figure = m.concept
                      where m.cik = p.cik and m.accn = p.accn and n.taxonomy = p.taxonomy and n.tag = p.tag
                        and n.unit = p.unit and m.period_end = p.period_end
                        and m.period_start is not distinct from p.period_start)""")


def _fill_from_pages(con) -> None:
    """Fills the blanks of the filings' build from the old report pages (page_figures), once their misreads are left
    out (_page_misreads): each page's figure, and any worked out from it, only where the filings' build has none at that
    moment. Every row the filings' build made in clean.reported, clean.bad_figures and clean.quarter_values stays as
    it made it, and every cell of clean.fundamentals it filled at any moment, but a share count, or EPS over one, that
    only the pages' figures show too small: corrected or emptied (faulty.leave_out_wrong_of). The pages are read alone,
    as the filings are (_reported, checks.find, _leave_out): a page is held only against pages. Their rows join the
    filings' in clean.reported and clean.bad_figures, and their counts the filings' own year's counts. The quarters are
    then worked out again from both (_quarter_values): a version that comes from the pages is taken only before the
    filings' build first gives that figure for that quarter, or where it never does. From then the filings' stands, as
    a later report's takes over from its own time. A figure clean works out from others ends where a filing first gives
    one of them (PAGE_GIVES_WAY): from then it is worked out. faulty judges the versions the pages added, and of the
    filings' only that count. The pages' total liabilities join the worked-out ones, which only fill, and the companies
    whose cost of revenue is worked out gain those the pages' quarters keep (cost_agrees). Then clean.fundamentals
    takes each cell from the filings' build wherever it is not blank at that moment, and from the build with the pages
    only where it is."""
    _page_misreads(con)
    con.execute("create or replace temp table filed_counts as select * from own_year_counts")
    print("old report pages, read alone:", flush=True)
    con.execute(f"create or replace temp view {FACTS} as select * from page_figures")
    _reported(con)
    checks.find(con, facts=FACTS, into="temp table page_bad")
    _leave_out(con, into="temp table page_reported", bad="page_bad")
    _filings(con, left_out(con))  # the filings' figures again, for the quarters' fiscal names
    # the pages' numbers, bad figures and counts join the filings', which stay as they are
    con.execute("insert into clean.reported select * from page_reported")
    con.execute("insert into clean.bad_figures select * from page_bad union all by name select * from misread")
    con.execute("create or replace temp table page_counts as select * from own_year_counts")
    con.execute(
        "create or replace temp table own_year_counts as select * from filed_counts union all select * from page_counts"
    )
    _quarter_values(con, into="temp table page_quarters")
    con.execute("""
        create or replace temp table filed_firsts as   -- when the filings first give each quarter each figure
        select cik, concept, q_end, min(public_at) as first_at from clean.quarter_values group by all""")
    ways = ", ".join(f"('{line}', '{other}')" for line, others in PAGE_GIVES_WAY.items() for other in others)
    con.execute(f"""
        create or replace temp table page_values as   -- each version that comes from the pages, where the filings'
                                                      -- build has no figure yet
        select v.*
        from page_quarters v
        left join filed_firsts f on f.cik = v.cik and f.concept = v.concept and f.q_end = v.q_end
        -- rule: Takes a page's version only before the filings first give the quarter's figure
        where (f.first_at is null or v.public_at < f.first_at)
          -- rule: And before they first give one it is worked out from (PAGE_GIVES_WAY)
          and not exists (select 1 from (values {ways}) w (concept, other)
                          join filed_firsts o on o.concept = w.other
                          where w.concept = v.concept and o.cik = v.cik and o.q_end = v.q_end
                            and o.first_at <= v.public_at)""")
    con.execute("insert into clean.quarter_values select * from page_values")
    faulty.leave_out_wrong_of(con, "page_values")
    lines = ", ".join(f"'{line}'" for line in PAGE_GIVES_WAY)
    con.execute(f"""
        create or replace temp table kept_values as   -- clean.fundamentals reads each figure as known at a version here
        select * from kept_values
        union all by name
        select k.cik, k.concept, k.q_end, null::double as val, min(o.first_at) as public_at
        from (select distinct cik, concept, q_end from kept_values where concept in ({lines})) k
        join (values {ways}) w (concept, other) on w.concept = k.concept
        join filed_firsts o on o.cik = k.cik and o.concept = w.other and o.q_end = k.q_end
        left join filed_firsts f on f.cik = k.cik and f.concept = k.concept and f.q_end = k.q_end
        -- rule: Ends a page's figure when the filings first give one it is worked out from
        group by k.cik, k.concept, k.q_end, f.first_at
        having f.first_at is null or min(o.first_at) < f.first_at""")
    _worked_liabilities(con, pages=True)
    # The pages' quarters add the companies whose cost of revenue they keep worked out: one whose filings never gave
    # revenue and gross profit for one quarter, as MIPS Technologies', is decided by its pages. They take none away: a
    # page's cost beside a gross profit restated a year on disagrees only by the mix. The filings' build keeps its own
    con.execute(f"insert into worked_cost select cik from ({cost_agrees()}) except select cik from worked_cost")
    _later_quarters(con)
    _fundamentals(con, into="temp table page_fundamentals")
    _fill_fundamentals(con)
    for table in (
        "filed_counts",
        "page_counts",
        "page_bad",
        "page_reported",
        "page_quarters",
        "filed_firsts",
        "page_values",
        "read_names",
    ):
        con.execute(f"drop table {table}")
    con.execute("drop table page_fundamentals")


def _fill_fundamentals(con) -> None:
    """clean.fundamentals once the pages fill: at each moment either build has a version at, each cell as the filings'
    build (clean.fundamentals) gave it then, and as the build with the pages (page_fundamentals) gave it only where
    that is blank. A version that changes no cell is dropped, unless the filings' build kept it so. In the filings'
    build a share count, or EPS over one, only the pages show too small is corrected or emptied first
    (faulty.leave_out_wrong_of), as its check would have done without them."""
    columns = [
        c
        for (c,) in con.execute(
            "select column_name from duckdb_columns() where database_name = current_database() "
            "and schema_name = 'clean' and table_name = 'fundamentals' order by column_index"
        ).fetchall()
    ]
    values = [c for c in columns if c not in ("cik", "quarter_end", "version", "public_at")]
    cells = ",\n                   ".join(f"coalesce(f.{c}, p.{c}) as {c}" for c in values)
    row = f"row({', '.join(values)})"
    number = "row_number() over (partition by cik, quarter_end order by public_at)::integer as version"
    numbered = ", ".join(number if c == "version" else c for c in columns)
    con.execute(f"""
        create or replace temp table filed_fundamentals as   -- the filings' build, with what only the pages show
                                                             -- wrong corrected or emptied
        {faulty.shown_figures("clean.fundamentals")}""")
    con.execute(f"""
        create or replace temp table filled_fundamentals as
        with moments as (
            select cik, quarter_end, public_at from filed_fundamentals
            union
            select cik, quarter_end, public_at from page_fundamentals
        ),
        known as (   -- each build's version as known at each moment
            select m.*, f.public_at as filed_at, p.public_at as page_at
            from moments m
            asof left join (select cik, quarter_end, public_at from filed_fundamentals) f
                 on f.cik = m.cik and f.quarter_end = m.quarter_end and f.public_at <= m.public_at
            asof left join (select cik, quarter_end, public_at from page_fundamentals) p
                 on p.cik = m.cik and p.quarter_end = m.quarter_end and p.public_at <= m.public_at
        ),
        filed_same as (   -- a version of the filings' build that repeats the one before it
            select cik, quarter_end, public_at
            from filed_fundamentals
            qualify {row} is not distinct from lag({row}) over (partition by cik, quarter_end order by public_at)
        ),
        filled as (
            select a.cik, a.quarter_end, a.public_at, s.cik is not null as filed_same,
                   -- rule: Takes each cell as the filings' build gave it, the pages' only where that is blank
                   {cells}
            from known a
            left join filed_fundamentals f on f.cik = a.cik and f.quarter_end = a.quarter_end and f.public_at = a.filed_at
            left join page_fundamentals p on p.cik = a.cik and p.quarter_end = a.quarter_end and p.public_at = a.page_at
            left join filed_same s on s.cik = a.cik and s.quarter_end = a.quarter_end and s.public_at = a.public_at
        ),
        changed as (
            select * from filled
            -- rule: Makes a new version only where a number changed, as the filings' build did
            qualify filed_same or {row} is distinct from lag({row}) over (partition by cik, quarter_end order by public_at)
        )
        select {numbered} from changed""")
    con.execute("create or replace table clean.fundamentals as select * from filled_fundamentals")
    con.execute("drop table filled_fundamentals")
    con.execute("drop table filed_fundamentals")
