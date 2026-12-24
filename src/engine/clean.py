"""The clean layer: one row per company, per quarter, per version, built from the raw SEC tables.

Each version is what was known about that quarter at the moment it went public (public_at, the SEC's
acceptance time). A later filing that changes any number adds a version, so the model can use the
version that was public on its decision date. Rules built in:
  - a report whose figures the SEC's tables hold none of is read from its own data file, when it came with one
    (raw.sec_file_facts): Clorox's annual report of August 2026 is one. Only the period the report covers is read,
    ending on its own date: its earlier years stay as the reports that gave them before. A report the tables hold any
    figure of is read from the tables alone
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
  - a flow is kept when it spans one to four whole quarters, within 20 days. A nine months of 36 weeks counts as
    three: PepsiCo's and Costco's years are three 12 week quarters and one of 16, 23 days short of whole quarters
  - each number uses the highest priority name its filing reported (CONCEPTS). A name joined by +
    is the sum of its parts, for a filing that reports every part. Once a report gives a period's net income under its
    best name, the owners' share, a later report's other name never replaces it (BEST_NAME_STAYS): Walmart's later
    reports gave its quarter to April 2023 only as the whole group's profit
  - a stand-in name may hold only part of the number (STAND_INS). A company's stand-in is used only when
    it agrees with the total that company filed beside it, or when it never gave the two in one filing for the same
    date. A stand-in of a number in FILLS_ONLY, or one named in FILLS_ONLY_NAMES, only fills a date its own names
    have not given, and only above zero, or below for a per share figure, which a loss puts there. So does a revenue stand-in a company's total dropped, when it came within 2%
    of that total nearly always (NEAR_TOLERANCE): Quidel and Tredegar gave some quarters' sales only under it. Such a
    stand-in also fills a quarter where it agreed with the total within 1% on every date giving both within a year of
    it (NEARBY_DAYS), and there is one, unless the year's four quarters, each filed on its own, miss the company's own
    year by more than 1%: Bassett Furniture gave its quarters of 2013 only as sales of goods. For a
    per share figure only a period as long counts as given (FILLS_BY_LENGTH): Mammoth Energy's annual reports give the
    year per share and the fourth quarter per unit, and the year leaves the quarter to fill. A stand-in in SHOWN,
    such as debt's other names or revenue's other industry names, is read only at a company that gave it beside its
    own figure and agreed within 1%, and only where its filing gives no other such name with another figure for the
    period: two lines are two parts, such as notes beside loans. One in EVERYWHERE, the average count for basic and
    diluted at once, is read at every company, as the EPS for both at once is. It too only fills a date, and is never
    read from a filing that shows it is no such figure: another figure than the company's own counts for the same
    quarters, or on another share basis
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
  - six or nine months of buybacks or dividends whose months before no filing gives take the quarters before them, as
    each was known then. A quarter before whose own report filed its cash flow, with cash from operations (ANCHORS),
    but left the payment out counts as nothing: Boston Scientific's report for its first quarter of 2026 filed its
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
    from the version it went public in, and keep every faulty figure in clean.faulty_records
  - an average share count does not add up across quarters, but the count times the days it spans does. A quarter no
    filing gives its own count for, as a fourth quarter after an annual report, takes its year so far's count times
    its days, less the months before's, over its own days: Apple's annual reports give no quarter to September. Its
    EPS is its net income over that count. A diluted count is worked out the same way, but in a quarter with a loss it
    is the quarter's basic count: such a quarter counts no options, while its year so far may, so the year less its
    quarters would give it options it never counted. The months before are their own figure, or each quarter
    before's, and the quarter stays blank while one is missing. A count is read only from its own year's reports,
    since a later year's restate it for a split. One worked out more than AVERAGE_STEP away from the months before's
    stays blank: a split or a new share basis between them, as Apple's 4 for 1 split of August 2020 put its year on the
    new basis and its quarters on the old
  - a re-reported number that did not change is not a new version
  - retained earnings a company left out are worked out from its equity less its other lines, only while its own
    agreed with them by then (worked_retained). When a later report brings its days up to that, or below it, a quarter
    that still has none of its own gets a version at that moment, with every other number as the quarter stood then
  - each figure in dollars has a twin beside it (revenue_real), at the prices of one fixed month, August 2012
    (price_index.BASE_OF), so old dollars and new are the same size and past twins never move. A quarter's
    flows count at its three months' average prices, a balance at its last month's. A quarter ending in a month's
    first week takes the month before as its last. A month's prices come out during the next month, and a report out
    in that next month is first used at its end, a decision date, when they are out. So a report out before its
    quarter's last month ended has no twin, nor one whose prices are not out yet: its twin comes with them"""

import duckdb

from . import checks, faulty, pool, price_index, targets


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
# Retained earnings worked out where a company gives none (DERIVED): its equity less the other lines of equity the same
# report gives for the same day. Equity is its own total, else the total with minority interests less them. Paid-in
# capital is common stock and paid-in capital as one line, else common stock and additional paid-in capital, each as
# given. Treasury stock and the amounts owed for shares count back in, whatever their sign. Only from a report that
# gives a line of paid-in capital. A version shows it only while the company's days public by then agreed with its own
# retained earnings within 1% on 90% of the days a report gave both (STAND_IN_AGREEMENT), one day at least: never by
# agreement seen later. The report that brings the days up to that, or below it, gives each quarter still without its
# own a version at that moment (clean.fundamentals). Graded 2026-12-24 on the copy, on each day a report gave retained
# earnings too, from the first report giving it. Plain, it matched within 0.5% on 91.5% of 225,970 days, but on 86.9% of
# 14,176 at the 451 companies whose statement left the line out elsewhere, as Microsoft's report for its quarter to
# September 2011. Kept as above, each day judged only by the company's other days public by then, it matched 98.4% of
# 186,405 days, and 97.0% of 10,299 at those companies. One that never gave both keeps the blank: nothing shows its
# lines are whole
RETAINED_LINES = {
    "retained": "RetainedEarningsAccumulatedDeficit",
    "equity": "StockholdersEquity",
    "with_minority": "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "minority": "MinorityInterest",
    "paid_in": "CommonStocksIncludingAdditionalPaidInCapital",
    "paid_in_singular": "CommonStockIncludingAdditionalPaidInCapital",
    "common": "CommonStockValue",
    "common_outstanding": "CommonStockValueOutstanding",
    "additional": "AdditionalPaidInCapital",
    "additional_common": "AdditionalPaidInCapitalCommonStock",
    "additional_preferred": "AdditionalPaidInCapitalPreferredStock",
    "preferred_paid_in": "PreferredStockIncludingAdditionalPaidInCapital",
    "preferred": "PreferredStockValue",
    "preferred_outstanding": "PreferredStockValueOutstanding",
    "other_comprehensive": "AccumulatedOtherComprehensiveIncomeLossNetOfTax",
    "other_equity": "StockholdersEquityOther",
    "treasury": "TreasuryStockValue",
    "treasury_common": "TreasuryStockCommonValue",
    "treasury_preferred": "TreasuryStockPreferredValue",
    "subscriptions": "StockholdersEquityNoteSubscriptionsReceivable",
    "subscribed": "CommonStockSharesSubscribedButUnissuedSubscriptionsReceivable",
    "unearned_esop": "UnearnedESOPShares",
    "deferred_pay": "DeferredCompensationEquity",
    "owed": "ReceivableFromShareholdersOrAffiliatesForIssuanceOfCapitalStock",
}
PAID_IN_LINES = ("paid_in", "paid_in_singular", "common", "common_outstanding", "additional", "additional_common")
WORKED_RETAINED = """coalesce(equity, with_minority - coalesce(minority, 0))
                   - coalesce(paid_in, paid_in_singular,
                              coalesce(common, common_outstanding, 0)
                              + coalesce(additional, additional_common + coalesce(additional_preferred, 0),
                                         additional_common, 0))
                   - coalesce(preferred_paid_in, preferred, preferred_outstanding, 0)
                   - coalesce(other_comprehensive, 0) - coalesce(other_equity, 0)
                   + abs(coalesce(treasury, treasury_common, 0)) + abs(coalesce(treasury_preferred, 0))
                   + coalesce(subscriptions, 0) + coalesce(subscribed, 0) + coalesce(unearned_esop, 0)
                   + coalesce(deferred_pay, 0) + coalesce(owed, 0)"""
# A partnership's names for its per share figures, per unit
PER_UNIT = {
    "eps_basic": "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax",
    "eps_diluted": "NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
    "shares_basic_average": "WeightedAverageLimitedPartnershipUnitsOutstanding",
}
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
# That is decided from all its filings, later ones too, so a version can depend on filings after it. They rank after
# the concept's own names, except that a sum ranks above any of its parts.
STAND_INS = {
    # The names before 2018 for sales of goods and of services. Handy & Harman filed only sales of goods, 2010 to 2017.
    # Then an industry's own names for its whole revenue: a utility's operating revenue, which is all DTE Energy files,
    # an oil company's oil and gas revenue, a miner's mineral sales and an electric utility's revenue. Tested
    # 2026-12-22 on the dates they would fill, against what the filing's costs and operating income add up to: each
    # came out smaller, so a part, about as rarely as revenue's own names do (3 to 11%): 0%, 9%, 0.4% and 9%. Too often
    # a part to read like them: contracts 15%, real estate 16%, health care 17%, oil and gas sales 25%, regulated
    # operating revenue 72%. Those are read only where a company has shown they agree (REVENUE_SHOWN). Beside a total
    # under revenue's own names the four agree on 61%, 22%, 32% and 15% of dates: a filing that gives both often holds
    # the industry line as a part, and the company test drops it there
    "revenue": _gaap(
        "SalesRevenueGoodsNet+SalesRevenueServicesNet",
        "SalesRevenueGoodsNet",
        "SalesRevenueServicesNet",
        "RegulatedAndUnregulatedOperatingRevenue",
        "OilAndGasRevenue",
        "RevenueMineralSales",
        "ElectricUtilityRevenue",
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
    "eps_basic": _gaap(PER_UNIT["eps_basic"]),
    "eps_diluted": _gaap(PER_UNIT["eps_diluted"]),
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
        "RegulatedAndUnregulatedOperatingRevenue", "OilAndGasRevenue", "RevenueMineralSales", "ElectricUtilityRevenue"
    ),
    "total_assets": _gaap(LIABILITIES_AND_EQUITY),
    **{concept: _gaap(name) for concept, name in PER_UNIT.items()},
    "dividends_paid": _gaap("PaymentsOfOrdinaryDividends"),
}
# Stand-ins a company reads only once it has shown they agree: it gave one beside its own figure for the same period,
# that figure above zero, and they agreed (STAND_IN_AGREEMENT). A company that never gave the two together reads none.
# Each only fills a date, as FILLS_ONLY's do, so no figure a company gave changes. And each is read only where its
# filing gives no other of the number's stand-ins with another figure for that period: two lines are two parts
SHOWN = {
    "revenue": _gaap(*REVENUE_SHOWN),
    "current_debt": _gaap(*CURRENT_DEBT),
    "long_term_debt": _gaap(*NONCURRENT_DEBT),
}
# Stand-ins every company reads, whatever it gave beside them, as eps_basic and eps_diluted read the EPS for basic and
# diluted at once among their own names. Each only fills a date, as FILLS_ONLY's do, so no figure a company gave
# changes. And none is read from a filing that shows it is no such figure: one of its figures more than 1% from the
# newest the company gave under the numbers' other names for as many quarters to the same day, from all its filings,
# or more than AVERAGE_STEP from one over more or fewer quarters. A count for basic and diluted at once that is not the
# company's basic count is not both, and Ernexa's annual report of 2012 gave its counts in thousands. On the copy of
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
# quarter to March 2013. Like every stand-in rule, it is decided from all of the company's filings, later ones too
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
    # only while the company's own retained earnings had agreed with it by then (worked_retained)
    "retained_earnings": (
        "coalesce(retained_earnings.val, worked_retained.val)",
        "Works out retained earnings when not filed: equity less its other lines",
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
# A quarter's report filed its cash flow statement when it gave cash from operations, the statement's anchor. Buybacks
# or dividends that statement left out count as nothing in the year so far after it: Boston Scientific's report for
# its first quarter of 2026 filed its cash flow with no buybacks. Tested 2026-12-22 on the quarters companies gave
# themselves beside such a year so far: it matched 90% of 145 buybacks and 89% of 107 dividends within 0.5%. Every
# other line matched less, down to 2% for pretax income: it was mostly there under a name the build does not read.
# Those stay blank until their other names are read
ANCHORS = {"operating_cash_flow": ("dividends_paid", "buybacks")}
# A quarter before counts as nothing only when its own report filed the statement: a report the build dates within
# this many days of the quarter's end gave the anchor up to a day as near it, in the SEC's tables or its own data file.
# A later report's columns for that quarter never stand in for it: CBIZ's report for its first quarter of 2026 holds
# no figures in the SEC's tables, and its second quarter's report gave the first quarter's cash flow, so until its data
# file was read its second quarter took all of its six months' buybacks, 67.5 million, where the right figure is 38.5
# million. Without this, 943 of the newest quarters filled from the quarters before rested on such a quarter in the
# copy of 2026-12-23: 673 of buybacks and 270 of dividends
OWN_REPORT_DAYS = 7
# A revenue quarter worked out below zero is real only when the company's own figures confirm it: the months before
# it add up from their own quarters within this share, and the quarter takes back at most this share of them.
# More is a mismatch, as when the year's figure is only a part of the total
QUARTERS_AGREE = 0.01
MOST_TAKEN_BACK = 0.5
# Two revenue figures of one quarter this close in size but opposite in sign are one figure with a slipped sign
SIGN_SLIP = 0.005
# A company's revenue name whose figure is under this share of another revenue name's figure, in nearly all
# (STAND_IN_AGREEMENT) of its reports giving both, is only a part for that company: Mohawk's Revenues beside its sales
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


def forms(amended: bool = False) -> str:
    """The reports numbers are read from (targets.REPORT_FORMS), as SQL reads a list. amended: their amendments too."""
    chosen = [*targets.REPORT_FORMS, *(f"{form}/A" for form in targets.REPORT_FORMS if amended)]
    return "(" + ", ".join(f"'{form}'" for form in chosen) + ")"


def report_dates(facts: str = "raw.sec_facts") -> str:
    """Each report the numbers are read from, with its own date (report_date), as SQL: the date the SEC's index gives
    it, unless no figure of the company ends that day. Then the last day of the period the report covers: the last day,
    up to the day it was filed, that both a flow and a balance of the report end. facts: where the figures are read."""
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
               case
                    -- rule: Dates a report by its period's last day when no company figure ends on its index date
                    when not exists (select 1 from ends e where e.cik = i.cik and e.day = i.report_date)
                         and i.last_day is not null
                         -- rule: Moves it a quarter back at most, and never onto a day another report holds
                         and i.last_day >= i.report_date - {MOVED_BACK_AT_MOST}
                         and not exists (select 1 from indexed x where x.cik = i.cik and x.form in {forms()}
                                           and x.report_date = i.last_day and x.accession_number <> i.accession_number)
                    then i.last_day else i.report_date end as report_date
        from indexed i"""


def _best_name_stays() -> str:
    """BEST_NAME_STAYS as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in BEST_NAME_STAYS) + ")"


def _never_negative() -> str:
    """NEVER_NEGATIVE as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in NEVER_NEGATIVE) + ")"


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


def _shown(row: str) -> str:
    """SQL for whether the row's name is one in SHOWN."""
    named = ", ".join(f"'{c}:{name}'" for c, names in SHOWN.items() for name in names)
    return f"({row}.concept || ':' || {row}.taxonomy || ':' || {row}.name in ({named}))"


def _shown_numbers() -> str:
    """The numbers with a name in SHOWN, as SQL reads a list."""
    return "(" + ", ".join(f"'{c}'" for c in SHOWN) + ")"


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
        {report_dates(FACTS)}""")
    _reported(con)
    checks.find(con, facts=FACTS)
    _leave_out(con)
    _quarter_values(con)
    _worked_liabilities(con)
    _worked_retained(con)
    con.execute(f"create or replace temp table worked_cost as {cost_agrees()}")
    _prices(con)
    faulty.leave_out_wrong(con)
    _fundamentals(con)
    faulty.build(con)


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
    below. The cover's share count (dei) is the report's own too."""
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
          and (f.period_end = o.day or f.taxonomy = 'dei')"""


def read_facts(
    moved: str = "moved", files: str | None = "file_figures", facts: str = "raw.sec_facts", outside: str = NONE_LEFT_OUT
) -> str:
    """The SEC's numbers as the clean layer reads them, as SQL: raw.sec_facts with each joint report's figures under
    their owner, and the figures of each report's own data file whose figures the tables hold none of. moved: the joint
    reports, a table or a query in brackets. files: the data files' figures, a table or a query in brackets, or None
    while the warehouse holds none. facts: raw.sec_facts, or some of its rows as a query in brackets. outside: the
    companies the pool leaves out (left_out), as SQL: none of the figures under one is read, a data file's either."""
    if files is None:
        return owned_facts(moved, facts, outside)
    return f"""{owned_facts(moved, facts, outside)}
        union all
        select * from {files}
        -- rule: Reads no data file's figures under a company the pool leaves out
        where cik not in ({outside})"""


def _joint_reports(con) -> None:
    """The temp table moved: each joint report whose figures the SEC put under a company other than their owner. The
    temp table file_figures: the figures of each report's own data file whose figures the SEC's tables hold none of.
    And the temp view facts, raw.sec_facts with each joint report's figures under their owner and none left under a
    company the pool leaves out, and those figures beside them, also none under such a company. Raw itself stays as
    received."""
    outside = left_out(con)
    con.execute(f"create or replace temp table moved as {joint_reports(outside)}")
    if files_held(con):
        con.execute(f"create or replace temp table file_figures as {file_facts()}")
    files = "file_figures" if files_held(con) else None
    con.execute(f"create or replace temp view {FACTS} as {read_facts(files=files, outside=outside)}")


def _reported(con) -> None:
    """Every reported number we use, one row per change, before the checks: the temp table reported_all.
    A flow, or an average share count a quarter's is worked out from (SHARES_EPS), is kept only when it spans whole
    quarters, or a flow the nine months of a year of 12 and 16 week quarters. Any other average is kept only when it
    spans one quarter. A figure for a day after its report went public is a slip in the filing and is
    never read: Energy Focus's report of August 2012 gave figures for the quarter ending December 2019. Reads
    report_dates. Read in PASSES, each a share of the companies: a company's numbers are read on their own."""
    for share in range(PASSES):
        facts = f"(select * from {FACTS} where hash(cik) % {PASSES} = {share})"
        head = "create or replace temp table reported_all as" if share == 0 else "insert into reported_all"
        con.execute(f"""
        {head}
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
        named as (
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
        ),
        candidates as (
            select c.* replace (
                       -- rule: Turns back the signs of a filing that gives a period's revenue and costs all below zero
                       case when x.cik is null then c.val
                            when c.concept in ('revenue', 'cost_of_revenue', 'research_and_development',
                                               'selling_general_admin', 'operating_expenses', 'interest_expense')
                                 then abs(c.val)
                            when c.concept in ('gross_profit', 'operating_income') then -c.val
                            else c.val end as val)
            from filed c
            left join flipped x on x.cik = c.cik and x.accn = c.accn and x.period_start = c.period_start
                               and x.period_end = c.period_end
            -- rule: Reads no profit below operating income from such a filing, whose sign it cannot tell
            where x.cik is null or c.concept not in ('pretax_income', 'income_tax', 'net_income')
        ),
        part as (   -- a company's revenue name under a fifth of another name's figure in nearly all its reports giving
                    -- both: only a part, as Mohawk's Revenues beside its sales of goods
            select a.cik, a.concept, a.name
            from candidates a
            join candidates b on b.cik = a.cik and b.concept = a.concept and b.accn = a.accn and b.period_end = a.period_end
                             and b.period_start is not distinct from a.period_start and b.name <> a.name
            where a.concept = 'revenue' and not a.stand_in
            group by a.cik, a.concept, a.name
            having count(distinct concat_ws('|', a.accn, a.period_start, a.period_end))
                       filter (where abs(a.val) < {PART_SHARE} * b.val)
                   >= {STAND_IN_AGREEMENT} * count(distinct concat_ws('|', a.accn, a.period_start, a.period_end))
        ),
        beside as (   -- each stand-in next to the total its filing gives under the concept's own names ranked above it
            select s.cik, s.concept, s.taxonomy, s.name, s.period_end, s.val,
                   first(m.val order by m.priority, m.val) as total
            from candidates s
            join candidates m on m.cik = s.cik and m.concept = s.concept and m.accn = s.accn
                             and m.period_end = s.period_end and m.period_start is not distinct from s.period_start
                             and not m.stand_in and m.priority < s.priority
            where s.stand_in
              -- a part is no total to test a stand-in against
              and not exists (select 1 from part x where x.cik = m.cik and x.concept = m.concept and x.name = m.name)
            group by s.cik, s.concept, s.taxonomy, s.name, s.accn, s.period_start, s.period_end, s.val
        ),
        trust as (   -- how often each company's stand-in agreed with the total it filed beside it, and came near it
            select cik, concept, name, count(*) as beside,
                   count(*) filter (where abs(val - total) <= {STAND_IN_TOLERANCE} * abs(total)) as agreed,
                   count(*) filter (where abs(val - total) <= {NEAR_TOLERANCE} * abs(total)) as near
            from beside
            -- rule: Counts only a total above zero for a name in SHOWN: a zero beside a zero shows nothing
            where not {_shown("beside")} or total > 0
            group by all
        ),
        nearby as (   -- each quarter a dropped revenue stand-in gives where it agreed with the total on every date
                      -- giving both within a year of it, and there is one
            select q.cik, q.concept, q.name, q.period_start, q.period_end
            from (select distinct c.cik, c.concept, c.name, c.period_start, c.period_end
                  from candidates c
                  join trust t on t.cik = c.cik and t.concept = c.concept and t.name = c.name
                  where c.stand_in and c.concept in {_near_fills()} and c.period_start is not null
                    and abs(date_diff('day', c.period_start, c.period_end) - {QUARTER_DAYS}) <= 20
                    -- rule: Leaves out a name in SHOWN: it is read only where the company agreed as a whole
                    and not {_shown("c")}
                    and t.agreed < {STAND_IN_AGREEMENT} * t.beside and t.near < {STAND_IN_AGREEMENT} * t.beside) q
            -- rule: Grades a dropped revenue stand-in's quarter by the dates giving both within a year
            join beside b on b.cik = q.cik and b.concept = q.concept and b.name = q.name
                         and abs(date_diff('day', b.period_end, q.period_end)) <= {NEARBY_DAYS}
            group by all
            -- rule: Passes the quarter only when every one of those dates agreed within 1%
            having bool_and(abs(b.val - b.total) <= {STAND_IN_TOLERANCE} * abs(b.total))
        ),
        filed_at as (   -- each revenue figure of a company with such a quarter, under one name, with when its report
                        -- went public
            select c.cik, c.concept, c.name, c.stand_in, c.priority, c.period_start, c.period_end, c.val,
                   s.acceptance_datetime::timestamptz as public_at
            from candidates c
            join report_dates s on s.cik = c.cik and s.accession_number = c.accn
            where c.concept in {_near_fills()} and c.period_start is not null and s.form in {forms(amended=True)}
              and c.cik in (select cik from nearby)
              -- a part is no total to test a stand-in against
              and not exists (select 1 from part x where x.cik = c.cik and x.concept = c.concept and x.name = c.name)
        ),
        years as (   -- each year the company's own names give, as first filed
            select cik, concept, period_start, period_end, first(val order by public_at, priority) as val
            from filed_at
            where not stand_in and abs(date_diff('day', period_start, period_end) - 4 * {QUARTER_DAYS}) <= 20
            group by all
        ),
        year_quarters as (   -- each quarter of the year holding such a quarter, as first filed: under the company's
                             -- own names first, else under the stand-in
            select q.cik, q.concept, q.name, q.period_start, q.period_end, y.period_start as year_start,
                   y.period_end as year_end, y.val as year_val, f.period_end as quarter_end,
                   first(f.val order by f.stand_in, f.public_at, f.priority) as val
            from nearby q
            join years y on y.cik = q.cik and y.concept = q.concept and q.period_start >= y.period_start - {NEAR_DAYS}
                        and q.period_end <= y.period_end + {NEAR_DAYS}
            -- rule: Tests a quarter by its year only with quarters filed on their own, none worked out
            join filed_at f on f.cik = q.cik and f.concept = q.concept and (not f.stand_in or f.name = q.name)
                           and abs(date_diff('day', f.period_start, f.period_end) - {QUARTER_DAYS}) <= 20
                           and f.period_start >= y.period_start - {NEAR_DAYS}
                           and f.period_end <= y.period_end + {NEAR_DAYS}
            group by all
        ),
        year_off as (   -- such a quarter whose year's four quarters miss the company's own year by more than 1%
            select cik, concept, name, period_start, period_end
            from year_quarters
            group by cik, concept, name, period_start, period_end, year_start, year_end, year_val
            -- rule: Fails a quarter whose year's four quarters miss the year by more than 1%
            having count(*) = 4 and abs(sum(val) - year_val) > {STAND_IN_TOLERANCE} * abs(year_val)
        ),
        lines as (   -- each filing's period where two stand-ins of a number with a SHOWN name give different figures
            select cik, concept, accn, period_start, period_end
            from candidates
            where stand_in and concept in {_shown_numbers()}
            group by all
            having max(val) - min(val) > {STAND_IN_TOLERANCE} * max(abs(val))
        ),
        own_newest as (   -- the newest figure a company gave for each period of EVERYWHERE's numbers, other names
            select n.cik, n.concept, n.period_end,
                   round(date_diff('day', n.period_start, n.period_end) / {QUARTER_DAYS}) as nq,
                   arg_max(n.val, (s.acceptance_datetime::timestamptz, n.accn)) as val
            from candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where n.concept in {_everywhere_numbers()} and not {_everywhere("n")} and s.form in {forms(amended=True)}
            group by all
        ),
        apart as (   -- each filing giving a name in EVERYWHERE that one of those, to the same day, shows is wrong
            select distinct e.cik, e.taxonomy, e.name, e.accn
            from candidates e
            join own_newest o on o.cik = e.cik and o.period_end = e.period_end and {_everywhere("e", "o.concept")}
            where {_everywhere("e")}
              and case when o.nq = round(date_diff('day', e.period_start, e.period_end) / {QUARTER_DAYS})
                       -- rule: Finds one more than 1% from the company's own figure for as many quarters to that day
                       then abs(e.val - o.val) > {STAND_IN_TOLERANCE} * abs(o.val)
                       -- rule: Finds one over AVERAGE_STEP from one over more or fewer quarters: another share basis
                       else e.val not between o.val / {AVERAGE_STEP} and o.val * {AVERAGE_STEP} end
        ),
        kept as (
            select c.*,
                   -- rule: Marks the stand-ins that only fill a date: FILLS_ONLY's, named ones and near ones dropped
                   {_fills("c")} or (c.stand_in and coalesce(t.agreed < {STAND_IN_AGREEMENT} * t.beside, false))
                       as fills_only
            from candidates c
            left join trust t on t.cik = c.cik and t.concept = c.concept and t.name = c.name
            -- rule: Drops a stand-in that disagrees with the company's own total
            where not c.stand_in or t.agreed >= {STAND_IN_AGREEMENT} * t.beside
               -- rule: Keeps one never given beside the total, unless it is in SHOWN
               or (t.beside is null and not {_shown("c")})
               -- rule: Keeps one in EVERYWHERE at every company, whatever it gave beside it
               or {_everywhere("c")}
               -- rule: Keeps a revenue stand-in not in SHOWN that came within 2% nearly always, only to fill
               or (c.concept in {_near_fills()} and t.near >= {STAND_IN_AGREEMENT} * t.beside and not {_shown("c")})
               -- rule: Keeps a dropped one's quarter that agreed on every date within a year, only to fill
               or (exists (select 1 from nearby q where q.cik = c.cik and q.concept = c.concept and q.name = c.name
                                                  and q.period_start = c.period_start and q.period_end = c.period_end)
                   -- rule: Unless its year's four quarters, each filed on its own, miss the year
                   and not exists (select 1 from year_off o where o.cik = c.cik and o.concept = c.concept
                                     and o.name = c.name and o.period_start = c.period_start
                                     and o.period_end = c.period_end))
        ),
        given as (
            -- rule: Notes when one of a number's own names first gave each date, in a report we read
            select n.cik, n.concept, n.period_end, min(s.acceptance_datetime::timestamptz) as public_at,
                   -- rule: Keeps each length apart for a per share figure: a year gives no quarter's
                   {_length("n")} as quarters
            from candidates n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            where (n.concept in {_fills_only()} or n.concept in {_near_fills()}) and not n.stand_in
              and s.form in {forms(amended=True)}
              -- rule: Takes no date from a report that went public before that day
              and n.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
            group by all
        ),
        sold as (   -- the periods each filing shows a business sold, closed or up for sale in
            select distinct cik, accn, period_end
            from {facts}
            where tag ilike '%DiscontinuedOperation%' and val <> 0
        ),
        picked as (
            -- rule: Keeps annual and quarterly reports, with when each went public
            select n.cik, n.concept, n.kind, n.priority, n.name,
                   case when n.kind <> 'stock' then n.period_start end as period_start,
                   case when n.taxonomy = 'dei' then s.report_date else n.period_end end as period_end,
                   n.val, n.accn, s.form, s.acceptance_datetime::timestamptz as public_at, s.report_date
            from kept n
            join report_dates s on s.cik = n.cik and s.accession_number = n.accn
            left join given g on g.cik = n.cik and g.concept = n.concept and g.period_end = n.period_end
                             and g.quarters is not distinct from {_length("n")}
            where s.form in {forms(amended=True)} and (n.kind = 'stock' or n.period_start is not null)
              -- rule: Reads a stand-in that only fills a date until the number's own names give it
              and (not n.fills_only or g.public_at is null or g.public_at > s.acceptance_datetime::timestamptz)
              -- rule: Reads a SHOWN stand-in only where no other in its filing gives another figure: two parts
              and not ({_shown("n")} and exists (select 1 from lines l where l.cik = n.cik and l.concept = n.concept
                                                   and l.accn = n.accn and l.period_end = n.period_end
                                                   and l.period_start is not distinct from n.period_start))
              -- rule: Reads one in EVERYWHERE only from a filing whose figures under it are the company's own
              and not ({_everywhere("n")} and exists (select 1 from apart a where a.cik = n.cik and a.accn = n.accn
                                                        and a.taxonomy = n.taxonomy and a.name = n.name))
              -- rule: Reads such a stand-in only above zero, never for a day after it went public
              and (not n.fills_only
                   -- rule: Reads one of a per share figure below zero too, as a loss gives it
                   or ((n.val > 0 or n.concept in {_fills_below_zero()})
                       and n.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date))
              -- rule: Reads only its own last quarter from an annual report that misdates two or more quarters
              and not (n.period_start is not null
                       and abs(date_diff('day', n.period_start, n.period_end) - {QUARTER_DAYS}) <= 20
                       and exists (select 1 from misdated m where m.cik = n.cik and m.accn = n.accn
                                     and (m.late or n.period_end <> s.report_date)))
              -- rule: Reads no figure for a day after its report went public
              and (case when n.taxonomy = 'dei' then s.report_date else n.period_end end)
                  <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
        ),
        ranked as (
            select p.*,
                   -- the largest figure the filing gives for the number and period, under any of its names
                   max(p.val) over (partition by p.cik, p.concept, p.period_start, p.period_end, p.accn) as largest,
                   x.cik is not null as part
            from picked p
            left join part x on x.cik = p.cik and x.concept = p.concept and x.name = p.name
        ),
        first_best as (   -- when a report first gave each period of a number in BEST_NAME_STAYS under its best name,
                          -- as a figure: a zero there beside another name's figure is none
            select cik, concept, period_start, period_end, min(public_at) as public_at
            from ranked
            where concept in {_best_name_stays()} and priority = 0 and val <> 0
            group by all
        ),
        best as (
            select r.cik, r.concept, r.kind, r.period_start, r.period_end,
                   -- rule: Takes a positive revenue figure over one below zero that is a sign slip or a part
                   case when r.concept = 'revenue' and r.val < 0 and r.largest > 0
                             and (r.part or abs(r.largest + r.val) <= {SIGN_SLIP} * r.largest)
                        then r.largest else r.val end as val,

                   r.accn, r.form, r.public_at,
                   case when r.kind <> 'stock'
                        then round(date_diff('day', r.period_start, r.period_end) / {QUARTER_DAYS})::integer end as nq,
                   -- which year's reports showed it, counted from its own: 0 in the reports of its own fiscal year,
                   -- 1 or more when a later year's report shows it again, perhaps restated
                   floor((date_diff('day', r.period_end, r.report_date) + 45) / 365.25)::integer as years_later,
                   -- rule: Notes the largest figure the filing gives under any name, and a business it sold
                   r.largest, x.cik is not null as business_sold
            from ranked r
            left join sold x on x.cik = r.cik and x.accn = r.accn and x.period_end = r.period_end
            where r.period_end is not null
              -- rule: Reads no other name for a period once a report gave its best name, for BEST_NAME_STAYS
              and not (r.concept in {_best_name_stays()} and r.priority > 0
                       and exists (select 1 from first_best b where b.cik = r.cik and b.concept = r.concept
                                     and b.period_start = r.period_start and b.period_end = r.period_end
                                     and b.public_at <= r.public_at))
            -- rule: Keeps one number per filing and period, from the best name, not a zero beside a figure
            qualify row_number() over (partition by r.cik, r.concept, r.period_start, r.period_end, r.accn
                                       order by r.concept in {_never_negative()} and r.val = 0, r.priority, r.val) = 1
        )
        select * from best
        -- rule: Keeps only periods of one to four whole quarters
        where kind = 'stock' or (nq between 1 and 4
                                 and abs(date_diff('day', period_start, period_end) - nq * {QUARTER_DAYS}) <= 20
                                 -- rule: Keeps an average over more than one quarter only for a share count
                                 and (kind = 'flow' or nq = 1 or concept in {_shares()}))
              -- rule: Keeps a nine months of 36 weeks, from a year of 12 week quarters and one of 16
              or (kind = 'flow' and date_diff('day', period_start, period_end) = {NINE_MONTHS_OF_WEEKS})
        -- rule: Keeps a number only when it changed
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)""")


def _leave_out(con) -> None:
    """clean.reported: every reported number we use, one row per change, after what the checks found: a sign its own
    report shows turned is turned back, a copy that is plainly the wrong one is left out, and a figure no report can
    settle stays as an empty version, so every quarter worked out from it is empty from then on."""
    con.execute(f"""
        create or replace table clean.reported as
        with checked as (
            select r.* replace (
                       case b.fix
                            -- rule: Turns back a sign its own report's cash totals show turned
                            when '{checks.TURNED_BACK}' then -r.val
                            -- rule: Empties a figure no report can settle, from then on
                            when '{checks.EMPTIED}' then null
                            else r.val end as val)
            from reported_all r
            left join clean.bad_figures b on b.cik = r.cik and b.concept = r.concept and b.accn = r.accn
                                         and b.period_start is not distinct from r.period_start
                                         and b.period_end = r.period_end
            -- rule: Leaves out each other figure a check found bad
            where b.fix is distinct from '{checks.LEFT_OUT}'
        )
        select * from checked
        -- rule: Keeps a number only when it changed
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)""")
    con.execute("drop table reported_all")  # its rows now live in clean.reported: free the memory before the quarters


def _quarter_values(con) -> None:
    """Every version of every single quarter number: cik, concept, quarter end, value, public_at. Reads report_dates."""
    con.execute(f"""
        create or replace temp table flows as   -- every flow figure, and nine months worked out where none is filed
        with own as (   -- each single quarter and six months as filed
            select cik, concept, period_start, period_end, nq, val, public_at, accn, years_later
            from clean.reported where kind = 'flow' and nq in (1, 2)
        ),
        spans as (select distinct cik, concept, period_start, period_end, nq from own),
        years as (
            select distinct y.cik, y.concept, y.period_start as s, y.period_end as e
            from clean.reported y
            where y.kind = 'flow' and y.nq = 4
              -- rule: Works out nine months only for a year no filing gives nine months of
              and not exists (select 1 from clean.reported n
                               where n.cik = y.cik and n.concept = y.concept and n.kind = 'flow' and n.nq = 3
                                 and n.period_start = y.period_start)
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
                   null::boolean as business_sold, true as worked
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
        ),
        alone as (   -- a six or nine months with no months before it filed, the quarters before it ending e1 and e2,
                     -- and when each one's own report first gave the statement's anchor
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
              -- rule: Works out the months before only for a year so far no filing gives them for
              and not exists (select 1 from clean.reported n
                               where n.cik = d.cik and n.concept = d.concept and n.kind = 'flow' and n.nq = d.nq - 1
                                 and n.period_start = d.period_start)
              -- rule: Never where a filing gives the line for another period ending with a quarter before
              and not exists (select 1 from clean.reported z
                               where z.cik = d.cik and z.concept = d.concept and z.kind = 'flow'
                                 and ((z.period_end = a.period_end and z.period_start <> d.period_start)
                                      or (z.period_end = b.period_end and z.period_start <> a.period_end + 1)))
            group by d.cik, d.concept, d.period_start, a.period_end, b.period_end
            qualify row_number() over (partition by d.cik, d.concept, d.period_start, coalesce(b.period_end, a.period_end)
                                       order by a.period_end) = 1
        ),
        alone_moments as (   -- each moment a quarter before changed, or its own report first filed its statement
            select distinct m.*, o.public_at as t
            from alone m
            join own o on o.cik = m.cik and o.concept = m.concept and o.nq = 1
                      and ((o.period_start = m.s and o.period_end = m.e1)
                           or (o.period_start = m.e1 + 1 and o.period_end = m.e2))
            union
            select m.*, m.k1 as t from alone m where m.k1 is not null
            union
            select m.*, m.k2 as t from alone m where m.k2 is not null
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
                   null::boolean as business_sold, true as worked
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
               business_sold, false as worked
        from clean.reported where kind = 'flow'
        union all by name
        select * from confirmed
        union all by name
        select * from before""")
    con.execute("""
        create or replace temp table durations as   -- each period a number is filed for, and when it first went public
        select cik, concept, period_start as s, period_end as e, nq, min(public_at) as known, bool_or(worked) as worked
        from flows
        group by cik, concept, period_start, period_end, nq""")
    con.execute("""
        create or replace temp table quarters as
        with pairs as (   -- a year to date figure and the one a quarter shorter from the same start
            select d.cik, d.concept, d.e as q_end, d.s, p.e as prev_e
            from durations d
            join durations p on p.cik = d.cik and p.concept = d.concept and p.s = d.s and p.nq = d.nq - 1
            -- rule: Uses worked out months only as the months before a year so far
            where d.nq >= 2 and not d.worked
            -- rule: Prefers months before that a filing gives over worked out ones, for a year so far
            qualify row_number() over (partition by d.cik, d.concept, d.e
                                       order by p.worked and d.nq < 4, d.s desc, p.e desc) = 1
        )
        select cik, concept, q_end, max(s) as s, max(prev_e) as prev_e
        -- rule: Never writes worked out months into a quarter before as its own figure
        from (select cik, concept, e as q_end, null::date as s, null::date as prev_e from durations
              where nq = 1 and not worked
              union all by name
              select * from pairs)
        group by all""")
    con.execute("""
        create or replace temp table flow_events as   -- each moment a number behind a quarter changed
        select distinct q.*, r.public_at as t
        from quarters q
        join flows r on r.cik = q.cik and r.concept = q.concept
         and ((r.period_end = q.q_end and (r.nq = 1 or r.period_start = q.s))
              or (r.period_start = q.s and r.period_end = q.prev_e))""")
    con.execute(f"""
        create or replace temp table flow_pairs as   -- at each moment, a quarter's own figure or the two it comes from
        with ytd as (
            select cik, concept, period_start, period_end, val, public_at, nq, years_later, largest, business_sold,
                   worked,
                   -- a figure that differs from its period's first one is restated
                   val is distinct from first_value(val) over w as restated
            from flows
            window w as (partition by cik, concept, period_start, period_end order by public_at, accn)
            -- rule: Keeps the higher accession number's figure when two filings went public at once
            qualify public_at is distinct from lead(public_at) over w
        ),
        ends as (   -- each day one of the company's periods ends, and when that was first public
            select cik, e, min(known) as known from durations group by all
        ),
        direct as (   -- each quarter's own figure, one a moment
            select f.cik, f.concept, f.period_end, f.val, f.public_at
            from ytd f
            left join ends n on n.cik = f.cik and n.e = f.period_start - 1 and n.known <= f.public_at
            -- rule: Reads a quarter's own figure only as filed, never from months worked out
            where f.nq = 1 and not f.worked
            -- rule: Takes one figure when a filing gives a quarter twice, with different starts
            qualify row_number() over (
                partition by f.cik, f.concept, f.period_end, f.public_at
                -- rule: First the one starting the day after the company's previous quarter ended, as known then
                order by n.e is null,
                -- rule: Then the one nearest a quarter long, then the earlier start
                         abs(date_diff('day', f.period_start, f.period_end) - {QUARTER_DAYS}), f.period_start) = 1
        )
        -- y is the year so far, ending with the quarter. p is the figure a quarter shorter, from the same start
        select ev.cik, ev.concept, ev.q_end, ev.s, ev.prev_e, ev.t as public_at, d.val as filed, d.public_at as filed_at,
               y.val as y_val, y.years_later as y_later, y.restated as y_restated, y.largest as y_largest,
               y.business_sold as y_sold,
               p.val as p_val, p.years_later as p_later, p.restated as p_restated, p.largest as p_largest, p.nq as p_nq,
               p.worked as p_worked,
               -- a figure the checks emptied is there, with no value: it cannot be known from that moment on
               (d.public_at is not null and d.val is null) or (y.public_at is not null and y.val is null)
               or (p.public_at is not null and p.val is null) as in_doubt
        from flow_events ev
        -- rule: Uses only what was public at that moment
        asof left join direct d on d.cik = ev.cik and d.concept = ev.concept and d.period_end = ev.q_end
                               and d.public_at <= ev.t
        asof left join ytd y on y.cik = ev.cik and y.concept = ev.concept and y.period_start = ev.s
                            and y.period_end = ev.q_end and y.public_at <= ev.t
        asof left join ytd p on p.cik = ev.cik and p.concept = ev.concept and p.period_start = ev.s
                            and p.period_end = ev.prev_e and p.public_at <= ev.t""")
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
    never_negative = _never_negative()
    shares = _shares()
    con.execute(f"""
        create or replace table clean.quarter_values as
        with flows as (
            select f.cik, f.concept, f.q_end, f.public_at,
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
                                 else f.y_val - f.p_val end) as val,
                   f.in_doubt
            from flow_pairs f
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
        spans as (   -- each average share count from its own year's reports, and the days it spans
            select cik, concept, period_start, period_end, nq, val, public_at,
                   date_diff('day', period_start, period_end) + 1 as days
            from clean.reported
            -- rule: Reads a count only from its own year's reports: a later year's restate it for splits
            where concept in {shares} and years_later = 0
        ),
        periods as (select distinct cik, concept, period_start, period_end, nq, days from spans),
        targets as (
            select y.cik, y.concept, y.period_start as s, y.period_end as q_end, y.nq
            from periods y
            where y.nq between 2 and 4
              -- rule: Works out a quarter's count only when no filing gives its own
              and not exists (select 1 from clean.reported q where q.cik = y.cik and q.concept = y.concept
                                 and q.nq = 1 and q.period_end = y.period_end)
        ),
        ways as (   -- the months before each: their own figure (1), or each quarter before, one by one (2)
            select t.cik, t.concept, t.s, t.q_end, 1 as way, p.period_start as ps, p.period_end as pe, p.days
            from targets t
            join periods p on p.cik = t.cik and p.concept = t.concept and p.period_start = t.s and p.nq = t.nq - 1
            union all
            select t.cik, t.concept, t.s, t.q_end, 2 as way, q.period_start, q.period_end, q.days
            from targets t
            join periods q on q.cik = t.cik and q.concept = t.concept and q.nq = 1 and q.period_start >= t.s
                          and q.period_end < t.q_end
        ),
        tiled as (
            select cik, concept, s, q_end, way, max(pe) as prev_e, sum(days) as days
            from ways
            group by cik, concept, s, q_end, way
            -- rule: Takes months before that run from the year's start to a quarter before, with no gap
            having min(ps) = s and sum(days) = date_diff('day', s, max(pe)) + 1 and count(*) = count(distinct ps)
               and abs(date_diff('day', max(pe), q_end) - {QUARTER_DAYS}) <= 30
            -- rule: Takes the months before's own figure over the quarters before
            qualify row_number() over (partition by cik, concept, q_end order by way, s desc) = 1
        ),
        pieces as (
            select w.*, t.prev_e, t.days as before_days
            from ways w
            join tiled t using (cik, concept, s, q_end, way)
        ),
        moments as (   -- each moment the year so far or a piece of the months before changed
            select distinct p.cik, p.concept, p.s, p.q_end, p.prev_e, p.before_days, v.public_at as t
            from pieces p
            join spans v on v.cik = p.cik and v.concept = p.concept
                        and ((v.period_start = p.ps and v.period_end = p.pe)
                             or (v.period_start = p.s and v.period_end = p.q_end))
        ),
        before as (   -- the months before's count times days at each moment, once each piece is known
            select m.cik, m.concept, m.s, m.q_end, m.prev_e, m.before_days, m.t,
                   case when count(v.val) = count(*) then sum(v.val * p.days) end as share_days
            from moments m
            join pieces p on p.cik = m.cik and p.concept = m.concept and p.s = m.s and p.q_end = m.q_end
            asof left join spans v on v.cik = p.cik and v.concept = p.concept and v.period_start = p.ps
                                  and v.period_end = p.pe and v.public_at <= m.t
            group by m.cik, m.concept, m.s, m.q_end, m.prev_e, m.before_days, m.t
            -- rule: Waits until each piece of the months before is known
            having count(v.public_at) = count(*)
        ),
        worked as (
            -- rule: Works out the count from the year so far's and the months before's, times their days
            select b.cik, b.concept, b.q_end, b.t as public_at,
                   (y.val * (date_diff('day', b.s, b.q_end) + 1) - b.share_days) / date_diff('day', b.prev_e, b.q_end)
                       as val,
                   b.share_days / b.before_days as before_average
            from before b
            asof join spans y on y.cik = b.cik and y.concept = b.concept and y.period_start = b.s
                             and y.period_end = b.q_end and y.public_at <= b.t
        ),
        guarded as (
            select cik, concept, q_end, public_at,
                   -- rule: Leaves it blank further than AVERAGE_STEP from the months before's count
                   case when val between before_average / {AVERAGE_STEP} and before_average * {AVERAGE_STEP}
                        then val end as val
            from worked
        ),
        basic_counts as (   -- each quarter's basic count: its own, else the one worked out
            select cik, period_end as q_end, public_at, val from clean.reported
            where concept = 'shares_basic_average' and kind = 'average' and nq = 1
            union all
            select cik, q_end, public_at, val from guarded where concept = 'shares_basic_average'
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
        diluted as (
            select m.cik, 'shares_diluted_average' as concept, m.q_end, m.t as public_at,
                   case
                       -- rule: A quarter with a loss counts no options: its diluted count is its basic count
                       when n.val < 0 then b.val
                       -- rule: Else its diluted count is worked out as a basic one is
                       when n.val >= 0 then d.val
                   end as val
            from diluted_moments m
            asof join guarded d on d.cik = m.cik and d.concept = 'shares_diluted_average' and d.q_end = m.q_end
                               and d.public_at <= m.t
            asof left join changes n on n.cik = m.cik and n.concept = 'net_income' and n.q_end = m.q_end
                                    and n.public_at <= m.t
            asof left join basic_counts b on b.cik = m.cik and b.q_end = m.q_end and b.public_at <= m.t
        ),
        worked_averages as (   -- each quarter's average share count no filing gives, as it changed
            select * from (
                select * from guarded where concept <> 'shares_diluted_average'
                union all
                select * from diluted
            )
            -- rule: Keeps a new version only when the number changed
            qualify val is distinct from lag(val) over (partition by cik, concept, q_end order by public_at)
        ),
        eps_of (shares, concept) as (values {", ".join(f"('{a}', '{e}')" for a, e in SHARES_EPS.items())}),
        eps_moments as (   -- each moment a worked out count or the quarter's net income changed
            select w.cik, e.concept, w.concept as shares, w.q_end, w.public_at as t
            from worked_averages w
            join eps_of e on e.shares = w.concept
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
                   case when w.val > 0 then n.val / w.val end as eps
            from eps_moments m
            asof join worked_averages w on w.cik = m.cik and w.concept = m.shares and w.q_end = m.q_end
                                       and w.public_at <= m.t
            asof join changes n on n.cik = m.cik and n.concept = 'net_income' and n.q_end = m.q_end
                               and n.public_at <= m.t
            -- rule: Only for a quarter no filing gives its own EPS for
            where not exists (select 1 from clean.reported r where r.cik = m.cik and r.concept = m.concept
                                and r.nq = 1 and r.period_end = m.q_end)
            -- rule: Keeps a new version only when the number changed
            qualify eps is distinct from lag(eps) over (partition by m.cik, m.concept, m.q_end order by m.t)
        ),
        everything as (
            select cik, concept, q_end, val, public_at from changes
            union all
            -- rule: Takes balance sheet numbers as filed, and per share numbers over one quarter
            select cik, concept, period_end as q_end, val, public_at from clean.reported
            where kind = 'stock' or (kind = 'average' and nq = 1)
            union all
            select cik, concept, q_end, val, public_at from worked_averages
            union all
            select cik, concept, q_end, eps as val, public_at from eps
        )
        -- rule: Keeps one value when two filings went public at once, the same on every rebuild
        select * from everything
        qualify row_number() over (partition by cik, concept, q_end, public_at order by val) = 1""")


def _worked_liabilities(con) -> None:
    """The temp table worked_liabilities: total liabilities worked out from each balance sheet (EQUITY_LINES), one row
    per company, quarter end and change, like clean.quarter_values. clean.fundamentals reads it only where the
    company gave no total. Its own small step, beside the quarters: the build's largest query never reads it."""
    tags = sorted({"Liabilities", LIABILITIES_AND_EQUITY, *(t for lines in EQUITY_LINES for t in lines)})
    lines = ",\n                   ".join(f"min(val) filter (where tag = '{t}') as {t}" for t in tags)
    sets = ",\n                            ".join(" - ".join([LIABILITIES_AND_EQUITY, *ls]) for ls in EQUITY_LINES)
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
                   coalesce({sets}) as val
            from sheet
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
            where (t.beside = 0 or t.agreed >= {STAND_IN_AGREEMENT} * t.beside)
              -- rule: Reads it from annual and quarterly reports, only above zero, never for a later day
              and s.form in {forms(amended=True)} and f.val > 0
              and f.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
            -- rule: Keeps one figure when two filings went public at once, the same on every rebuild
            qualify row_number() over (partition by f.cik, f.period_end, public_at order by f.val) = 1
        )
        select * from dated
        -- rule: Keeps a figure only when it changed
        qualify val is distinct from lag(val) over (partition by cik, q_end order by public_at)""")


def worked_retained(facts: str, filings: str) -> str:
    """Retained earnings worked out from each report's lines of equity (RETAINED_LINES, WORKED_RETAINED), as SQL: cik,
    q_end, public_at, next_at, val, one row each time the figure shown for a quarter's last day came, changed or went.
    Only from a report that gives a line of paid-in capital. A figure shows only while the company's days public by
    then agreed with the retained earnings it gave beside them, within STAND_IN_TOLERANCE, on STAND_IN_AGREEMENT of
    them, with one day beside at least. Before that it is blank, and a later drop below takes it away again (val
    empty). next_at: when the next change came, empty for the last. facts: where the figures are read. filings: each
    report's form and when it went public."""
    lines = ",\n                   ".join(
        f"min(val) filter (where tag = '{t}') as {k}" for k, t in RETAINED_LINES.items()
    )
    paid_in = " or ".join(f"{k} is not null" for k in PAID_IN_LINES)
    return f"""
        with lines as (
            -- rule: Reads each report's equity and the lines under it, one row a day
            select cik, accn, period_end,
                   {lines}
            from {facts}
            where taxonomy = 'us-gaap' and unit = 'USD' and period_start is null
              and tag in {tuple(RETAINED_LINES.values())}
            group by cik, accn, period_end
        ),
        figures as (
            -- rule: Works out retained earnings: equity less the other lines of equity given
            select cik, accn, period_end, retained as filed,
                   {WORKED_RETAINED} as val
            from lines
            -- rule: Only from a report that gives a line of paid-in capital
            where {paid_in}
        ),
        dated as (   -- each report's figure for each day, with the retained earnings it gave, and when it went public
            select f.cik, f.period_end as q_end, s.acceptance_datetime::timestamptz as public_at, f.filed, f.val
            from figures f
            join {filings} s on s.cik = f.cik and s.accession_number = f.accn
            -- rule: Reads it from annual and quarterly reports, never for a later day
            where s.form in {forms(amended=True)}
              and f.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
              and f.val is not null
        ),
        trust as (   -- each moment a company's days public by then came to agree, or stopped
            select cik, public_at, trusted
            from (
                select cik, public_at, sum(agreed) over w >= {STAND_IN_AGREEMENT} * sum(beside) over w as trusted
                from (
                    select cik, public_at, count(*) as beside,
                           count(*) filter (where abs(val - filed) <= {STAND_IN_TOLERANCE} * abs(filed)) as agreed
                    from dated
                    where filed is not null
                    group by cik, public_at
                )
                -- rule: Counts each company's days giving both, public by each moment
                window w as (partition by cik order by public_at)
            )
            qualify trusted is distinct from lag(trusted) over (partition by cik order by public_at)
        ),
        worked as (
            select cik, q_end, public_at, min(val) as val
            from dated
            -- rule: Keeps one figure when two filings went public at once, the same on every rebuild
            group by cik, q_end, public_at
        ),
        moments as (   -- each moment a quarter's figure or its company's agreement changed, from its first report on
            select cik, q_end, public_at from worked
            union
            select w.cik, w.q_end, t.public_at
            from (select cik, q_end, min(public_at) as first from worked group by cik, q_end) w
            join trust t on t.cik = w.cik and t.public_at > w.first
        ),
        shown as (
            select m.cik, m.q_end, m.public_at,
                   -- rule: Shows it only while the company's days public by then agree
                   case when t.trusted then w.val end as shown
            from moments m
            asof left join worked w on w.cik = m.cik and w.q_end = m.q_end and w.public_at <= m.public_at
            asof left join trust t on t.cik = m.cik and t.public_at <= m.public_at
        ),
        changes as (
            select cik, q_end, public_at, shown as val
            from shown
            -- rule: Keeps a figure only when it came, changed or went
            qualify shown is distinct from lag(shown) over (partition by cik, q_end order by public_at)
        )
        select cik, q_end, public_at, lead(public_at) over (partition by cik, q_end order by public_at) as next_at, val
        from changes"""


def _worked_retained(con) -> None:
    """The temp table worked_retained: retained earnings worked out from each report's lines of equity, one row each
    time the figure shown for a quarter came, changed or went (worked_retained). clean.fundamentals reads it only where
    the company gave none."""
    con.execute(f"create or replace temp table worked_retained as {worked_retained(FACTS, 'report_dates')}")


def cost_agrees() -> str:
    """The companies that keep cost of revenue worked out from revenue and gross profit (DERIVED), one row each. As a
    stand-in: one whose revenue less gross profit agreed with the cost it filed beside them (STAND_IN_AGREEMENT), or
    that never gave all three for one quarter. Decided from each quarter's figures as last known."""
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


def _fundamentals(con) -> None:
    """One row per company, per quarter, per version, with every number as known at that version's public_at."""
    con.execute(f"""
        create or replace temp table quarter_ends as   -- the quarters each company reports, with their fiscal names
        with firsts as (
            select cik, report_date as q_end, arg_min(accession_number, acceptance_datetime || accession_number) as accn
            from report_dates
            -- rule: Lists the quarters each company reported in a 10-K or 10-Q
            where form in {forms()} and report_date is not null
            group by all
        )
        -- rule: Names each quarter by its fiscal year and quarter, from its first filing
        select q.cik, q.q_end, max(f.fy) as fiscal_year,
               case max(f.fp) when 'FY' then 'Q4' else max(f.fp) end as fiscal_quarter
        from firsts q
        left join {FACTS} f on f.cik = q.cik and f.accn = q.accn
        group by all""")
    joins = "\n        ".join(
        [
            f"asof left join (select * from kept_values where concept = '{c}') {c} "
            f"on {c}.cik = v.cik and {c}.q_end = v.q_end and {c}.public_at <= v.public_at"
            for c in CONCEPTS
        ]
        + [
            "asof left join worked_liabilities on worked_liabilities.cik = v.cik "
            "and worked_liabilities.q_end = v.q_end and worked_liabilities.public_at <= v.public_at",
            "asof left join worked_retained on worked_retained.cik = v.cik "
            "and worked_retained.q_end = v.q_end and worked_retained.public_at <= v.public_at",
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
        create or replace table clean.fundamentals as
        with versions as (
            -- rule: Makes a new version each time one of the quarter's numbers changed
            select distinct v.cik, v.q_end, v.public_at
            from clean.quarter_values v
            join quarter_ends q on q.cik = v.cik and q.q_end = v.q_end
            union
            select w.cik, w.q_end, w.public_at
            from worked_retained w
            join quarter_ends q on q.cik = w.cik and q.q_end = w.q_end
            -- rule: And when worked out retained earnings came or went, once the quarter's report was public
            join (select cik, q_end, min(public_at) as first from clean.quarter_values group by cik, q_end) f
              on f.cik = w.cik and f.q_end = w.q_end and f.first <= w.public_at
            asof left join (select * from kept_values where concept = 'retained_earnings') r
                   on r.cik = w.cik and r.q_end = w.q_end and r.public_at <= w.public_at
            -- rule: Only where the company had given no retained earnings of its own by then
            where r.val is null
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
    # one row per company, quarter and version: a build that would double one stops here
    con.execute("create unique index fundamentals_key on clean.fundamentals (cik, quarter_end, version)")
    for table in ("reported", "quarter_values", "fundamentals"):
        print(f"clean.{table}  {con.execute(f'select count(*) from clean.{table}').fetchone()[0]:,} rows", flush=True)
