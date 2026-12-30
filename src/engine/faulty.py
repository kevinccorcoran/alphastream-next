"""The checks on the numbers. Once the quarters are built, checks run on them and keep each faulty figure in
clean.faulty_records: one row per company, quarter, figure, version and check (found_by), with the ticket it counts
under, what is done with it (action), the ticket of the fix that can mend it, and the figure as it stood. A figure is
faulty when it is wrong, or blank where the company's reports do not explain it.

What is done with a faulty figure (action):
  - fixable: an approved fix's own rule fills it (FIXES, fix_ticket). Once the fix is in, it is filled and leaves the
    table. Whatever the fix leaves blank is a record removed
  - look: a name like the figure's, which the clean layer never reads, or reads only where a company has shown it
    agrees (clean.LIKE_NAMES), is filed for the quarter (similar_name). It stays faulty until someone looks at it. A
    name looked at and found to be another line, or only a part of one, is no like name (ANOTHER_LINE), as a SPAC's
    redemptions are beside its buybacks. Nor is one that often disagreed with the figure beside it over all
    companies, but at a company where it nearly always agreed with the company's own figure (SIMILAR_AT_COMPANY)
  - remove record: the company's quarter is left out of anything that needs the figure. A wrong figure is emptied in
    clean.fundamentals, so every table and view built on the numbers does without it. A blank one is blank already
Taking a company out of the ranks is only proposed (remove_ticker): one faulty with no fix in at least half its
quarters for at least half the core figures (CORE). No company leaves the ranks until Kevin confirms it, one by one.
RANKS_TAKEN_OUT in targets.py lists each he confirmed, and each keeps its figures.

A blank that is the company as it is, is expected, never faulty, and gets no row: a sum the year's annual report gives
and none of its quarterly reports do, revenue a company with no sales yet never gives, cost of revenue where gross
profit equals revenue, which leaves no cost, and outside the core figures a line the company never gives, such as a
bank's inventory, one its filed statement leaves out because it held nothing, or one blank before the company first
gives it, beside its filed statement.

A wrong figure is judged only by what was public when it went public, and is emptied from that version on, unless the
company's own figures show how far off it is: then it is corrected. An emptied one's record sits in that version, and
in the quarter's newest version while its blank stands there. Five checks find the wrong figures the checks on the
filings (checks.py) let through:
  - too big: a figure over a million dollars, over ten times the total assets known for its quarter, and over 500 times
    each of the company's two quarters before it, as filed by then, each at least 100,000 dollars: a slip of a
    thousand. Day One Biopharmaceuticals' annual reports give a year's loss of 72.7 billion dollars beside assets of
    290 million. CRISPR's 900 million dollars of revenue in its quarter to June 2021, an upfront payment, stands: it
    is under its assets
  - sign turned: a figure that turned the sign of the version before it, the same size within 2%. The checks on the
    filings judge the closer turns (checks.FLIPPED), so this takes the ones they never saw. Nothing shows which sign is
    right, so the turned figure is emptied
  - not above zero: a share count at or below zero, an average one or the shares outstanding. No company that files
    its numbers has none. A subsidiary's cover page gives 0 for the shares its parent holds, and Paysign's annual
    report for 2015 gives its diluted count for the year as 0. EPS is never worked out over such a count
  - too small: a share count a thousand or a million times too small, a count in thousands or millions read as shares.
    Hub Group's report for its third quarter of 2010 gave its average basic count in thousands: 37,118 where its next
    year's report gave 37,118,000. The quarter's own figures, as known then, show how far off it is. Where its net
    income over its own EPS comes to a thousand or a million times the count, within half to twice (SCALE_SPAN), the
    count is corrected by that factor. A quarter with no such EPS, as a fourth quarter worked out from its year, is
    judged by the company's count for its quarter before and by its other count: the shares outstanding beside an
    average count, the basic count beside the shares outstanding. Where one of them, as known then and as corrected,
    comes to a thousand or a million times the count, within clean.AVERAGE_STEP, and neither comes near the count
    itself, the count is emptied: corrected by that factor too, it matched the company's own figures too rarely. A
    count its EPS beside its net income bears out stays, however far below the company's other quarters: a reverse
    split, as LogicMark's of 1 for 750 in October 2025. EPS worked out over a count found too small is corrected or
    emptied with it
  - EPS off scale: a filed EPS about a hundred, a thousand or a million times its quarter's net income over its average
    count, or about a hundredth of it, or the count itself. Halliburton's 10-Q for its quarter to March 2022 prints
    $0.29 and tags it 290,000. Ultralife's 10-Q for June 2020 prints the quarter to June 2019 as .14 and tags only the
    14, where its 10-Q of 2019 gave 0.14. An EPS is printed in cents, so one a hundred times or more too big is a
    whole number, and one a hundred times too small is finer than a cent. One that is neither, as Interpace's -29.89
    after -0.30, is an EPS on the shares of after a reverse split, and stays (#86). So does one whose company's newest
    shares outstanding show such a split. It is corrected where an earlier filing gave the figure the factor leads to,
    else emptied. One a quarterly report gives for an earlier quarter of its own year is only ever emptied: the report
    prints its own quarter and the one a year before, so no page shows the figure, as Catalent's 440,000 for December
    2022 in its 10-Q for March 2023. One a thousand or a million times off, or the count, whose earlier filing's EPS
    meets net income over the count is left as it is: that is a later report's EPS that does not fit (#297)

Each blank figure of a quarter's newest version is put down to one cause, the first that fits (found_by):
  - emptied: a figure the checks on the filings emptied, a sign nothing settles
  - per unit: a partnership's EPS or average units, which it files per unit
  - per share: EPS or average shares whose year or year so far is filed and not the quarter: a rate or an average
    cannot be subtracted
  - liabilities and equity: total assets blank beside a balance sheet
  - gross profit equals revenue, gross profit tops revenue, cost disagreed: cost of revenue blank beside revenue and
    gross profit, put down to what the two show. Gross profit equal to revenue leaves no cost. Above revenue, or at a
    company whose own cost disagreed with revenue less gross profit, they cannot give it, so revenue less gross profit
    (#174) leaves it blank
  - other name: a figure the company files for the quarter, or for a longer period ending then, only under another
    name, one the clean layer reads only where it agrees with the company's own figures. Here it does not: the name
    disagreed with them, was never given beside them, or its filing gives a second part beside it
  - year to date, first for a second or third quarter whose six or nine months is filed and no filing gives the months
    before, after quarters that filed its statement: a quarterly report gave its year so far, so it is never only
    yearly. The build works such a quarter out only on the lines where a quarter that left the line out counts as
    nothing (clean.ANCHORS). On the others, such as capex, it stays blank and is kept here
  - fourth quarter: a sum's fourth quarter blank though its year and three quarters are filed, with no nine months.
    A filing gave its quarters, so it is never only yearly, even where no quarterly report of the year is held: FTE
    Networks filed no quarterly report for 2019, and its annual report gave the year's cash flow and its first three
    quarters. The build works out no fourth quarter of a cash flow line from its quarters alone (clean.CASH_FLOW_LINES)
  - only yearly: a sum the year's annual report gives and none of its quarterly reports do
  - year to date: a sum whose year so far is filed and not its quarter
  - never filed, before first filed: a figure the company never gives, or one blank before it first gives it
  - missing between: net income or cash from operations blank between two quarters that have it
  - left out, no statement: a line a filed statement leaves out, or a quarter with no statement for the figure
Whatever its cause, a blank is fixable only where the rule of an approved fix not yet in the numbers fills it (FIXES).
None waits now."""

from dataclasses import dataclass

import duckdb

from . import checks

TABLE = "clean.faulty_records"
# The figures of each statement, in clean.CONCEPTS' order
INCOME = (
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "research_and_development",
    "selling_general_admin",
    "operating_expenses",
    "operating_income",
    "interest_expense",
    "pretax_income",
    "income_tax",
    "net_income",
    "eps_basic",
    "eps_diluted",
    "shares_basic_average",
    "shares_diluted_average",
)
CASH_FLOW = (
    "operating_cash_flow",
    "depreciation_amortization",
    "stock_compensation",
    "capex",
    "investing_cash_flow",
    "financing_cash_flow",
    "dividends_paid",
    "buybacks",
)
BALANCE = (
    "cash",
    "short_term_investments",
    "receivables",
    "inventory",
    "current_assets",
    "property_plant_equipment",
    "goodwill",
    "intangibles",
    "total_assets",
    "accounts_payable",
    "current_debt",
    "current_liabilities",
    "long_term_debt",
    "total_liabilities",
    "retained_earnings",
    "equity",
    "shares",
)
FIGURES = INCOME + CASH_FLOW + BALANCE
# The figures every company that files its statements has
CORE = (
    "revenue",
    "net_income",
    "pretax_income",
    "eps_basic",
    "eps_diluted",
    "shares_basic_average",
    "shares_diluted_average",
    "operating_cash_flow",
    "cash",
    "total_assets",
    "total_liabilities",
    "equity",
    "retained_earnings",
    "shares",
)
AVERAGES = ("eps_basic", "eps_diluted", "shares_basic_average", "shares_diluted_average")  # a rate or an average
SUMS = tuple(f for f in INCOME + CASH_FLOW if f not in AVERAGES)  # a quarter is the year so far less the one before
# A partnership's per unit names for its EPS and average units, which the clean layer reads as stand-ins
OTHER_NAMES = {
    "eps_basic": "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax",
    "eps_diluted": "NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
    "shares_basic_average": "WeightedAverageLimitedPartnershipUnitsOutstanding",
}
PER_UNIT = tuple(OTHER_NAMES)
# A filed period's length in days: about a quarter, a year so far, a year
QUARTER = (80, 100)
YEAR_TO_DATE = (101, 300)
YEAR = (301, 380)
# The approved fixes not yet in the numbers, each by the ticket it mends, with its own rule in build (mended). A blank
# is fixable only where such a rule fills it, and once the fix is in, it is filled and leaves the table. Whatever a fix
# leaves blank is a record removed, or expected, by its cause. None waits now: the three before are in, and their rules
# went with them. They worked out average shares from the year so far (#178), payments from the year so far (#181) and
# cost of revenue as revenue less gross profit (#174). On the copy of 2026-12-26 their rules still marked 1,213 blanks
# fixable that the numbers leave blank: 938 basic average share counts and EPS, 934 of them emptied once a later report
# gave the year again, and 275 costs at companies kept only once the old pages' quarters count, which the clean layer
# now adds
FIXES: dict[str, int] = {}
# Names like each figure's, in its unit, which the clean layer may not read. Any company's own names count
SIMILAR_NAMES = {
    "revenue": ["%Revenue%", "%SalesRevenue%", "%NetSales%"],
    "cost_of_revenue": [
        "%CostOfRevenue%",
        "%CostOfGoods%",
        "%CostOfServices%",
        "%CostOfPurchased%",
        "%CostsOfRevenue%",
        "%CostDirect%",
    ],
    "gross_profit": ["%GrossProfit%", "%GrossMargin%"],
    "research_and_development": ["%ResearchAndDevelopment%"],
    "selling_general_admin": ["%SellingGeneral%", "%GeneralAndAdministrative%", "%SellingAndMarketing%"],
    "operating_expenses": ["%OperatingExpense%", "%CostsAndExpenses%"],
    "operating_income": ["%OperatingIncome%"],
    "interest_expense": ["%InterestExpense%", "%InterestAndDebtExpense%"],
    "pretax_income": ["%BeforeIncomeTax%"],
    "income_tax": ["%IncomeTaxExpense%"],
    "net_income": ["%NetIncomeLoss%", "%ProfitLoss%"],
    "eps_basic": ["%PerShareBasic%", "%PerUnitBasic%", "%BasicNetOfTax%"],
    "eps_diluted": ["%PerShareDiluted%", "%PerUnitDiluted%", "%DilutedNetOfTax%"],
    "shares_basic_average": ["%WeightedAverage%"],
    "shares_diluted_average": ["%WeightedAverage%Diluted%", "%DilutedShares%"],
    "operating_cash_flow": ["%OperatingActivities%"],
    "depreciation_amortization": ["%Depreciation%Amortization%", "%DepreciationDepletion%"],
    "stock_compensation": ["%ShareBasedCompensation%", "%StockBasedCompensation%"],
    "capex": [
        "%PaymentsToAcquire%Property%",
        "%PaymentsToAcquire%Equipment%",
        "%PaymentsToAcquireProductiveAssets%",
        "%CapitalExpenditure%",
    ],
    "investing_cash_flow": ["%InvestingActivities%"],
    "financing_cash_flow": ["%FinancingActivities%"],
    "dividends_paid": ["%PaymentsOf%Dividends%", "%DividendsPaid%", "%PaymentsOfDistributions%"],
    "buybacks": ["%PaymentsForRepurchase%"],
    "cash": ["%CashAndCashEquivalents%", "%CashAndDueFromBanks%"],
    "short_term_investments": ["%ShortTermInvestments%", "%MarketableSecuritiesCurrent%", "%Securities%Current%"],
    "receivables": ["%AccountsReceivable%", "%ReceivablesNetCurrent%", "%TradeReceivable%"],
    "inventory": ["%Inventor%"],
    "current_assets": ["%AssetsCurrent%"],
    "property_plant_equipment": ["%PropertyPlantAndEquipment%"],
    "goodwill": ["%Goodwill%"],
    "intangibles": ["%IntangibleAssets%"],
    "total_assets": ["%LiabilitiesAndStockholdersEquity%", "%LiabilitiesAndEquity%"],
    "accounts_payable": ["%AccountsPayable%"],
    "current_debt": ["%Debt%Current%", "%ShortTermBorrowings%", "%CommercialPaper%", "%NotesPayableCurrent%"],
    "current_liabilities": ["%LiabilitiesCurrent%"],
    "long_term_debt": ["%LongTermDebt%", "%Debt%Noncurrent%", "%NotesPayable%Noncurrent%"],
    "total_liabilities": ["us-gaap:Liabilities"],
    "retained_earnings": ["%RetainedEarnings%", "%AccumulatedDeficit%"],
    "equity": ["%StockholdersEquity%", "%PartnersCapital%", "%MembersEquity%"],
    "shares": ["%SharesOutstanding%"],
}
# Words that make a name a change, a payment, a gain or a total of two figures: not another name for the figure. A
# payment is one only for the figures paid out
NOT_SIMILAR = (
    "Proceeds|IncreaseDecrease|Allowance|GainLoss|GainsLosses|Impairment|Deferred|Securities|LiabilitiesAnd|Unpriced|"
    "Discontinued|Reconciliation|ClosedBlock|ProForma|Assumption|Maturity|PolicyBenefit|Acquired|StockOwnershipPlan|"
    "Cumulative|Preferred|Arrangement|RetailLand"
)
PAID = ("capex", "dividends_paid", "buybacks")
# Like names looked at one by one, on the look records of production's copy of 2026-12-25, and found to be another
# line or only a part of one: never the figure itself. They are no like name, so a blank beside one is judged as if
# none were filed. Each by figure, grouped by why. Seven names that may be the whole line at some companies were
# graded as the clean layer's stand-ins are, on that copy: inventory and payables beside the company's own figure for
# the same period in the same filing, that figure above zero, within 1% 90% of the time, and revenue as revenue's
# industry names were (clean.STAND_INS). Marine services passed, and the clean layer reads them. Five that failed
# are not read, and are here. A pipeline's regulated revenue failed too: beside the company's own revenue in the same
# filing it came within 1% 0 times of 71, at three companies. But it is all the revenue TC Pipelines files, whose
# filings give no operating income to grade it against, so it stays a like name to look at: here, its blanks would
# read as a company with no sales yet. The IFRS names are not looked at yet either: DAVIDsTEA's 10-Ks give IFRS
# figures, which need a reading of their own
ANOTHER_LINE = {
    "revenue": [
        # one kind of revenue: a broker's clearing fees, investment banking and principal transactions, market data,
        # a guarantor's premiums, rent and environmental work
        "us-gaap:ClearingFeesRevenue",
        "us-gaap:InvestmentBankingRevenue",
        "us-gaap:PrincipalTransactionsRevenue",
        "us-gaap:MarketDataRevenue",
        "us-gaap:FinancialGuaranteeInsuranceContractsAcceleratedPremiumRevenueAmount",
        "us-gaap:RevenueFromLeaseOrRentalOfPropertyOrEquipment",
        "us-gaap:RevenueEnvironmentalRemediationServices",
        # the sales of an oil and gas company's producing activities alone, in their note
        "us-gaap:ResultsOfOperationsSalesRevenueToUnaffiliatedEnterprises",
        # an equity method investee's own figures, not the company's
        "us-gaap:EquityMethodInvestmentSummarizedFinancialInformationNetSalesOrGrossRevenue",
        "us-gaap:EquityMethodInvestmentSummarizedFinancialInformationCostOfSalesOrRevenue",
    ],
    "cost_of_revenue": [
        # a part of the cost: a water utility's purchased water, overhead, direct taxes and licenses, and a lease's
        "us-gaap:CostOfPurchasedWater",
        "us-gaap:CostOfServicesOverhead",
        "us-gaap:CostOfGoodsSoldDirectTaxesAndLicensesCosts",
        "us-gaap:CostOfGoodsSoldDirectFinancingLease",
    ],
    "selling_general_admin": [
        # the admin costs of an oil and gas company's producing activities alone, in their note, and those a
        # contractor carries in its inventory of long contracts
        "us-gaap:ResultsOfOperationsGeneralAndAdministrativeRelatedToOilAndGasProducingActivities",
        "us-gaap:InventoryForLongTermContractsOrProgramsGeneralAndAdministrativeExpenseIncurred",
    ],
    "operating_expenses": [
        # a part of them: a utility's products and services and the power it buys, government assistance, and an
        # insurer's other operating costs in its schedule
        "us-gaap:UtilitiesOperatingExpenseProductsAndServices",
        "us-gaap:UtilitiesOperatingExpensePurchasedPowerUnderLongTermContracts",
        "us-gaap:GovernmentAssistanceOperatingExpense",
        "us-gaap:GovernmentAssistanceNonoperatingExpense",
        "us-gaap:SupplementaryInsuranceInformationOtherOperatingExpense",
    ],
    "interest_expense": [
        # a part of the interest: on subordinated debentures, on liabilities from before a bankruptcy, on short-term
        # borrowings, medium-term notes, trading liabilities, deposits, repurchase agreements, a consolidated
        # entity's notes or other interest-bearing liabilities alone, and a hedge's loss moved into it
        "us-gaap:InterestExpenseJuniorSubordinatedDebentures",
        "us-gaap:InterestExpenseOnPrepetitionLiabilitiesRecognizedInStatementOfOperations",
        "us-gaap:InterestExpenseOtherShortTermBorrowings",
        "us-gaap:InterestExpenseMediumTermNotes",
        "us-gaap:InterestExpenseTradingLiabilities",
        "us-gaap:InterestExpenseDemandDepositAccounts",
        "us-gaap:InterestExpenseDomesticDepositLiabilitiesWithdrawalPenalties",
        "us-gaap:InterestExpenseNOWAccountsMoneyMarketAccountsAndSavingsDeposits",
        "us-gaap:InterestExpenseSavingsDeposits",
        "us-gaap:InterestExpenseTimeDepositsLessThan100000",
        "us-gaap:RepurchaseAgreementsInterestExpenseAmount",
        "us-gaap:InterestExpenseBeneficialInterestsIssuedByConsolidatedVariableInterestEntities",
        "us-gaap:InterestExpenseInterestBearingLiability",
        "us-gaap:CashFlowHedgeLossReclassifiedToInterestExpense",
        # costs other than interest: a fund's transfer agent, printing and distribution fees, a segment's other costs
        "us-gaap:NoninterestExpenseTransferAgentAndCustodianFees",
        "us-gaap:NoninterestExpensePrintingAndFulfillment",
        "us-gaap:NoninterestExpenseDistributionAndServicingFees",
        "us-gaap:SegmentReportingInformationOtherNoninterestExpense",
    ],
    "income_tax": [
        # the tax of an oil and gas company's producing activities alone, and the future tax on its reserves, in their
        # notes, and the tax on extraordinary items alone
        "us-gaap:ResultsOfOperationsIncomeTaxExpense",
        "us-gaap:DiscountedFutureNetCashFlowsRelatingToProvedOilAndGasReservesFutureIncomeTaxExpense",
        "us-gaap:DiscountedFutureNetCashFlowsRelatingToProvedOilAndGasReservesFutureIncomeTaxExpense1",
        "us-gaap:IncomeTaxExpenseBenefitExtraordinaryItems",
    ],
    "shares_basic_average": [
        # the general partner's units alone, and a price in a note on options
        "us-gaap:WeightedAverageGeneralPartnershipUnitsOutstanding",
        "us-gaap:ShareBasedCompensationSharesAuthorizedUnderStockOptionPlansExercisePriceRangeExercisableOptionsWeightedAverageExercisePrice",
    ],
    "depreciation_amortization": [
        # the depreciation built up on property sold, not the period's charge
        "us-gaap:AccumulatedDepreciationDepletionAndAmortizationSaleOfPropertyPlantAndEquipment",
    ],
    "stock_compensation": [
        # the equity statement's line for shares not yet vested alone, and dividends paid on awards in shares
        "us-gaap:AdjustmentsToAdditionalPaidInCapitalShareBasedCompensationNonvestedSharesRequisiteServicePeriodRecognition",
        "us-gaap:DividendsSharebasedCompensationPaidInKind",
        # prices and terms in a note on options
        "us-gaap:ShareBasedCompensationSharesAuthorizedUnderStockOptionPlansExercisePriceRangeExercisableOptionsWeightedAverageExercisePrice",
        "us-gaap:ShareBasedCompensationSharesAuthorizedUnderStockOptionPlansExercisePriceRangeExercisableOptionsWeightedAverageRemainingContractualTerm",
        "us-gaap:ShareBasedCompensationSharesAuthorizedUnderStockOptionPlansExercisePriceRangeOutstandingOptionsWeightedAverageExercisePriceBeginningBalance",
        "us-gaap:ShareBasedCompensationSharesAuthorizedUnderStockOptionPlansExercisePriceRangeOutstandingOptionsWeightedAverageRemainingContractualTerm",
    ],
    "dividends_paid": [
        # dividends the company's own investees pay it
        "us-gaap:CashDividendsPaidToParentCompanyBy50PercentOrLessOwnedPersons",
    ],
    "buybacks": [
        # a SPAC paying out the shares its holders redeem, sold at its listing or privately
        "us-gaap:PaymentsForRepurchaseOfInitialPublicOffering",
        "us-gaap:PaymentsForRepurchaseOfPrivatePlacement",
        # shares withheld for the taxes on awards, left blank on purpose since #272
        "us-gaap:PaymentsForRepurchaseOfCommonStockForEmployeeTaxWithholdingObligations",
    ],
    "inventory": [
        # a part of it: land held for sale, buildings, building materials, other real estate, mortgage loans held as
        # inventory, a homebuilder's other inventory, an airline's fuel alone, and parts and components
        "us-gaap:InventoryLandHeldForSale",
        "us-gaap:InventoryBuildingsAndImprovements",
        "us-gaap:RealEstateInventoryConstructionMaterials",
        "us-gaap:InventoryRealEstateOther",
        "us-gaap:InventoryRealEstateMortgageLoansHeldInInventory",
        "us-gaap:InventoryOperativeBuildersOther",
        "us-gaap:AirlineRelatedInventoryAircraftFuel",
        "us-gaap:InventoryPartsAndComponents",
        # the reserve against an airline's inventory, inventory held beyond a year, and a note's fair value
        "us-gaap:AirlineRelatedInventoryValuationReserves",
        "us-gaap:InventoryDrillingNoncurrent",
        "us-gaap:InventoryNoncurrentFairValueDisclosure",
        # a bankrupt company's figure before its plan was confirmed
        "us-gaap:PreconfirmationInventories",
        # the whole inventory of a homebuilder, of a timeshare company and of an airline before its reserve, graded
        # and failed. Given beside the company's own inventory in the same filing, the homebuilder's came within 1% 2
        # times of 27 and the timeshare company's 0 of 24, and the airline's before its reserve was never given beside
        # it. On the dates they would fill, beside the company's newest own figure for the date in another filing: 1
        # of 1, 0 of 1 and 0 of 1. The airline's after its reserve is read (clean.STAND_INS)
        "us-gaap:InventoryOperativeBuilders",
        "us-gaap:InventoryRealEstateTimeshareAvailableForSale",
        "us-gaap:AirlineRelatedInventory",
    ],
    "property_plant_equipment": [
        # a part of it: a utility's acquisition adjustments and their depreciation, and its nuclear fuel; and a
        # collection of art, which is not capitalized at all
        "us-gaap:PublicUtilitiesPropertyPlantAndEquipmentAmountOfAcquisitionAdjustments",
        "us-gaap:PublicUtilitiesPropertyPlantAndEquipmentAmountOfAcquisitionAdjustmentsRelatedAccumulatedDepreciation1",
        "us-gaap:PublicUtilitiesPropertyPlantAndEquipmentNuclearFuelUnderCapitalLease",
        "us-gaap:PropertyPlantAndEquipmentCollectionsNotCapitalized",
    ],
    "goodwill": [
        # goodwill written off with a business sold: a change
        "us-gaap:GoodwillWrittenOffRelatedToSaleOfBusinessUnit",
    ],
    "intangibles": [
        # a bankrupt company's figure before its plan was confirmed, and the period's amortization
        "us-gaap:PreconfirmationAmortizableIntangibleAssetsNet",
        "us-gaap:AmortizationOfIntangibleAssets",
    ],
    "accounts_payable": [
        # a line that adds another, accrued liabilities, the company's and a segment's, left blank on purpose since #272
        "us-gaap:AccountsPayableAndAccruedLiabilities",
        "us-gaap:SegmentReportingInformationAccountsPayableAndAccruedLiabilities",
        # a part of it: payables to related parties, other payables, those to a SPAC's underwriters, promoters and
        # staff, and a health care company's to the payors
        "us-gaap:AccountsPayableRelatedParties",
        "us-gaap:AccountsPayableOther",
        "us-gaap:AccountsPayableUnderwritersPromotersAndEmployeesOtherThanSalariesAndWagesCurrentAndNoncurrent",
        "us-gaap:HealthCareOrganizationAccountsPayableToThirdPartyPayor",
        # a bankrupt company's figures before and after its plan was confirmed
        "us-gaap:PreconfirmationAccountsPayable",
        "us-gaap:PostconfirmationAccountsPayable",
        # trade payables, which may be all of it, graded and failed: never given beside the company's own payables
        # in the same filing, so never shown to agree. On the 4 dates they would fill, at two companies, they came
        # within 1% of the company's newest own figure for the date in another filing
        "us-gaap:AccountsPayableTrade",
    ],
    "current_debt": [
        # the part due after a year, and a bankrupt company's borrowings after its plan was confirmed
        "us-gaap:RelatedPartyDebtNoncurrent",
        "us-gaap:PostconfirmationShortTermBorrowings",
    ],
    "long_term_debt": [
        # a part of it: debt to related parties, bonds, notes and other debt alone; and interest, not debt
        "us-gaap:RelatedPartyDebtNoncurrent",
        "us-gaap:LongTermDebtComponentsBondsPayable",
        "us-gaap:LongTermDebtComponentsNotesPayable",
        "us-gaap:LongTermDebtComponentsOtherDebt",
        "us-gaap:InterestExpenseLongTermDebt",
    ],
    "equity": [
        # one class of partners' capital alone, a balance restated for a new rule, and what changed it in the period
        "us-gaap:GeneralPartnersCapitalAccountValue",
        "us-gaap:LimitedPartnersCapitalAccountValue",
        "us-gaap:PartnersCapitalAdjustedBalance1",
        "us-gaap:PartnersCapitalAccountContributions",
        "us-gaap:PartnersCapitalAccountDistributions",
        "us-gaap:PartnersCapitalAccountSaleOfUnits",
        "us-gaap:PartnersCapitalAccountPublicSaleOfUnitsNetOfOfferingCosts",
    ],
    "shares": [
        # the change dilution makes to an average count, and another series of shares alone
        "us-gaap:WeightedAverageNumberDilutedSharesOutstandingAdjustment",
        "us-gaap:CommonStockAdditionalSeriesSharesOutstanding",
    ],
}
# A like name filed beside the figure at least this often, and the same within 1% less than nine times in ten, is
# another thing
SIMILAR_PAIRS = 30
SIMILAR_AGREES = 0.9
SIMILAR_SAME = 0.01
# but it stays a like name at a company where it came within 1% of the company's own figure at least this often,
# and nine times in ten. NiSource's utility equipment agreed on 17 of 18, though on 264 of 1,289 over all (#315)
SIMILAR_AT_COMPANY = 2
# Too big: over this many dollars, ten times the quarter's assets (checks.ABOVE_ASSETS), and this many times each of
# the company's quarters before it within this many days, each at least this many dollars
TOO_BIG_FLOOR = 1e6
TOO_BIG = 500
DAYS_BEFORE = 200
BEFORE_FLOOR = 1e5
# Sign turned: a figure over this many dollars and the next version this close in size, opposite in sign
TURNED_FLOOR = 1e6
SAME_SIZE = 0.02
# Too small: how far off a count in thousands or in millions read as shares is
SCALES = (1e3, 1e6)
# A quarter's net income over its own EPS shows a count's scale when it comes within this factor of the count times a
# scale, either way. Tested 2026-12-24 on production's copy, on the 5,993 counts it corrects that another filing gives
# for the quarter on the same share basis (its EPS within a cent): 5,725, 95.5%, came within 1% of the company's own
# count. By a thousand 95.4% of 5,641, by a million 98.0% of 352, and of the shares outstanding 92.5% of 268. Most
# misses, 154 of 268, are a count another filing gave in thousands too
SCALE_SPAN = 2
# The EPS whose net income over it gives each count: diluted beside a diluted count, basic beside the others
EPS = ("eps_basic", "eps_diluted")
EPS_BESIDE = {"shares_basic_average": "eps_basic", "shares_diluted_average": "eps_diluted", "shares": "eps_basic"}
# The count beside each count, which judges one with no such EPS: the shares outstanding beside an average count, the
# basic count beside the shares outstanding. A count they find is emptied, never corrected. Tested 2026-12-24 on
# production's copy, on the 379 they find that another filing gives for the quarter: corrected by the factor they show,
# 84.4% would have come within 1% of the company's own count, and 89.6% of the 211 where both show it. Under 90%. Yet
# 92.6% are a slip: another filing gives 300 times the count or more
COUNT_BESIDE = {"shares_basic_average": "shares", "shares_diluted_average": "shares", "shares": "shares_basic_average"}
# EPS off scale: an EPS a thousand or a million times too big is at least this much, as the ticket counts it (#309), and
# one that is the count itself is over this and within this share of it
EPS_BIG = 5
EPS_COUNT_FLOOR = 1e3
EPS_COUNT_SAME = 0.01
# An EPS in cents read as dollars, or in dollars read as cents, is off by this
CENTS = 100
# Unless the company's newest shares outstanding are this many times the quarter's average count, either way: a split
# came between them. Guardion's -7.0 for March 2022, after -0.07, came with its reverse split of 2023, and its next
# report gave -6.77
SPLIT_SINCE = 10
# Two figures are the same one a scale apart within this share
EXACT = 1e-6
# An EPS meets net income over the count within a cent and this share of it, added
EPS_CENT = 0.01
EPS_PART = 0.005
# A quarterly report prints its own quarter and the same one a year before. An EPS it gives for an earlier quarter of
# its own year may stand on no page: Catalent's 10-Q for March 2023 gave its quarter to December 2022 as 440,000 only
# in the page's hidden data, and the reports before and after it print 0.45, not 0.44
QUARTERLY = "10-Q"
# Taking a company out is proposed when, for this many core figures, its quarters faulty with no fix are this share
TICKER_SHARE = 0.5
TICKER_FIGURES = len(CORE) // 2


@dataclass(frozen=True)
class Check:
    about: str  # what it finds, in plain words
    figures: tuple[str, ...]  # the figures it checks
    wrong: bool = False  # it finds wrong figures, emptied in the numbers; else blank ones


CHECKS = {
    "too big": Check(
        "A figure far above the company's quarters before it and its own assets: a slip of a thousand.",
        ("net_income", "operating_cash_flow", "revenue"),
        wrong=True,
    ),
    "sign turned": Check(
        "A figure that turned the sign of the version before it, the same size, that no check settled.",
        ("net_income", "operating_cash_flow"),
        wrong=True,
    ),
    "not above zero": Check(
        "A share count at or below zero: no company that files its numbers has none.",
        ("shares_basic_average", "shares_diluted_average", "shares"),
        wrong=True,
    ),
    "too small": Check(
        "A share count a thousand or a million times too small, a count in thousands or millions read as shares.",
        ("shares_basic_average", "shares_diluted_average", "shares"),
        wrong=True,
    ),
    "EPS off scale": Check(
        "An EPS a hundred, a thousand or a million times its net income over its average share count, a hundredth of "
        "it, or the count itself.",
        EPS,
        wrong=True,
    ),
    "emptied": Check(
        "A figure the checks on the filings emptied: a sign nothing settles.", ("net_income", "operating_cash_flow")
    ),
    "per unit": Check("A partnership's EPS or average units, filed per unit.", PER_UNIT),
    "per share": Check("EPS or average shares whose year or year so far is filed, not the quarter.", AVERAGES),
    "liabilities and equity": Check("Total assets blank beside a balance sheet.", ("total_assets",)),
    "gross profit equals revenue": Check(
        "Cost of revenue blank where gross profit equals revenue: there is no cost.", ("cost_of_revenue",)
    ),
    "gross profit tops revenue": Check(
        "Cost of revenue blank where gross profit is above revenue.", ("cost_of_revenue",)
    ),
    "cost disagreed": Check(
        "Cost of revenue blank beside revenue and gross profit, at a company whose own cost disagreed with revenue "
        "less gross profit.",
        ("cost_of_revenue",),
    ),
    "other name": Check(
        "A figure filed for the quarter only under another name, which the clean layer reads only where it agrees "
        "with the company's own figures.",
        FIGURES,
    ),
    "only yearly": Check("A sum the annual report gives and none of the year's quarterly reports do.", SUMS),
    "fourth quarter": Check("A sum's fourth quarter blank though its year and three quarters are filed.", SUMS),
    "year to date": Check("A sum whose year so far is filed, not its quarter.", SUMS),
    "never filed": Check("A figure the company never gives.", FIGURES),
    "before first filed": Check("A figure blank before the company first gives it.", FIGURES),
    "missing between": Check(
        "Net income or cash from operations blank between two quarters that have it.",
        ("net_income", "operating_cash_flow"),
    ),
    "left out": Check("A line a filed statement leaves out.", FIGURES),
    "no statement": Check("A quarter with no statement for the figure.", FIGURES),
}
# Cost of revenue blank beside revenue and gross profit, by what the two show (#174)
COST_BLANKS = ("gross profit equals revenue", "gross profit tops revenue", "cost disagreed")
EXPECTED = ("only yearly", "gross profit equals revenue")  # blanks that are the company as it is, whatever the figure
EXPECTED_BEYOND_CORE = ("never filed", "left out")  # and outside the core figures, with one before first filed
# Blanks a like name filed for the quarter may explain: a quarterly report that gives one gives the quarter
LOOKED_AT = ("other name", "only yearly", "never filed", "before first filed", "left out", *COST_BLANKS)
# The ticket each faulty figure counts under: by check and figure, else by check, else by figure. Each figure has a
# ticket of its own for its blanks
TICKETS: dict[str | tuple[str, str], int] = {
    ("too big", "net_income"): 78,
    ("too big", "operating_cash_flow"): 73,
    ("too big", "revenue"): 107,
    ("sign turned", "net_income"): 75,
    ("sign turned", "operating_cash_flow"): 71,
    ("emptied", "net_income"): 75,
    ("emptied", "operating_cash_flow"): 71,
    ("missing between", "net_income"): 77,
    ("missing between", "operating_cash_flow"): 72,
    "fourth quarter": 111,
    "not above zero": 251,
    "too small": 260,
    "EPS off scale": 309,
    "gross profit equals revenue": 174,
    "gross profit tops revenue": 174,
    "cost disagreed": 174,
    "revenue": 189,
    "cost_of_revenue": 190,
    "gross_profit": 191,
    "research_and_development": 192,
    "selling_general_admin": 193,
    "operating_expenses": 194,
    "operating_income": 195,
    "interest_expense": 196,
    "pretax_income": 197,
    "income_tax": 198,
    "net_income": 199,
    "eps_basic": 200,
    "eps_diluted": 201,
    "shares_basic_average": 202,
    "shares_diluted_average": 203,
    "operating_cash_flow": 204,
    "depreciation_amortization": 205,
    "stock_compensation": 206,
    "capex": 207,
    "investing_cash_flow": 208,
    "financing_cash_flow": 209,
    "dividends_paid": 210,
    "buybacks": 211,
    "cash": 212,
    "short_term_investments": 213,
    "receivables": 214,
    "inventory": 215,
    "current_assets": 216,
    "property_plant_equipment": 217,
    "goodwill": 218,
    "intangibles": 219,
    "total_assets": 220,
    "accounts_payable": 221,
    "current_debt": 222,
    "current_liabilities": 223,
    "long_term_debt": 224,
    "total_liabilities": 225,
    "retained_earnings": 226,
    "equity": 227,
    "shares": 228,
}


def ticket(found_by: str, figure: str) -> int | None:
    """The ticket a faulty figure counts under, as clean.faulty_records gives it."""
    return TICKETS.get((found_by, figure), TICKETS.get(found_by, TICKETS.get(figure)))


def _listed(names) -> str:
    return "(" + ", ".join(f"'{n}'" for n in names) + ")"


def _like_names() -> list[str]:
    """The like names the clean layer reads where a company has shown they agree (clean.LIKE_NAMES), each as
    figure:taxonomy:tag."""
    from . import clean  # loaded by the time anything asks for the SQL

    return [f"{figure}:{name}" for figure, names in clean.LIKE_NAMES.items() for name in names]


def _rows(rows: list[tuple]) -> str:
    """SQL values, null for none."""
    return ", ".join("(" + ", ".join("null" if v is None else repr(v) for v in row) + ")" for row in rows)


def _given(figure: str) -> str:
    """SQL for the line that shows a quarter's statement of the figure was filed: the statement's bottom line, or for
    the bottom line itself the statement's other totals."""
    if figure in INCOME:
        return "coalesce(revenue, pretax_income, operating_income)" if figure == "net_income" else "net_income"
    if figure in CASH_FLOW:
        return (
            "coalesce(investing_cash_flow, financing_cash_flow)"
            if figure == "operating_cash_flow"
            else "operating_cash_flow"
        )
    if figure == "total_assets":
        return "coalesce(total_liabilities, current_assets, current_liabilities)"
    return "total_assets"


def _days(low_high: tuple[int, int]) -> str:
    return f"date_diff('day', f.period_start, f.period_end) between {low_high[0]} and {low_high[1]}"


def _scale(ratio: str, span: float) -> str:
    """SQL: the scale (SCALES) a figure's ratio to a count comes to, within span either way, else null."""
    whens = " ".join(f"when {ratio} between {scale / span} and {scale * span} then {scale}" for scale in SCALES)
    return f"case {whens} end"


def _beside(column: str, pairs: dict[str, str]) -> str:
    """SQL: the figure each pair names beside the one the column holds."""
    whens = " ".join(f"when '{figure}' then '{other}'" for figure, other in pairs.items())
    return f"case {column} {whens} end"


def _meets(eps: str, worked: str) -> str:
    """SQL for whether an EPS meets a quarter's net income over its average count, worked."""
    return f"abs({eps} - {worked}) <= {EPS_CENT} + {EPS_PART} * abs({worked}) + 1e-9"


def _times(eps: str, other: str, scales: tuple[float, ...]) -> str:
    """SQL: the scale an EPS is exactly times another, else null."""
    whens = " ".join(f"when abs({eps} / {other} / {scale} - 1) < {EXACT} then {scale}" for scale in scales)
    return f"case when {other} = 0 then null {whens} end"


def _wrong_figures() -> str:
    """SQL: each figure of clean.quarter_values a check finds wrong, with the check that found it (found_by), and what
    it is multiplied by to correct it (factor): none where it is emptied."""
    from . import clean  # loaded by the time anything asks for the SQL

    big, turned = CHECKS["too big"].figures, CHECKS["sign turned"].figures
    counts, small = CHECKS["not above zero"].figures, CHECKS["too small"].figures
    step = clean.AVERAGE_STEP
    big_or_small = (CENTS, 1 / CENTS)
    worked_over = _beside("e.concept", {eps: count for count, eps in clean.SHARES_EPS.items()})
    return f"""
        with checked as (
            select cik, concept, q_end, public_at, val
            from clean.quarter_values
            -- rule: Checks each version of the figures a slip of size or sign would swamp
            where concept in {_listed(sorted(set(big + turned)))} and val is not null
        ),
        sized as (
            select c.*
            from checked c
            -- rule: Reads the total assets known for the figure's quarter when it went public
            asof join (select cik, q_end, public_at, val from clean.quarter_values where concept = 'total_assets') a
                   on a.cik = c.cik and a.q_end = c.q_end and a.public_at <= c.public_at
            -- rule: Finds a figure over a million dollars and over ten times its quarter's assets
            where c.concept in {_listed(big)} and abs(c.val) > {TOO_BIG_FLOOR} and a.val > 0
              and abs(c.val) > {checks.ABOVE_ASSETS} * a.val
        ),
        before as (
            select s.*, b.q_end as before_end, b.val as before_val
            from sized s
            -- rule: Reads the company's quarters before it, each as last filed by then
            join checked b on b.cik = s.cik and b.concept = s.concept and b.q_end < s.q_end
                          and b.q_end >= s.q_end - interval {DAYS_BEFORE} day and b.public_at <= s.public_at
            qualify row_number() over (partition by s.cik, s.concept, s.q_end, s.public_at, b.q_end
                                       order by b.public_at desc) = 1
        ),
        too_big as (
            select cik, concept, q_end, public_at, val, 'too big' as found_by
            from before
            group by all
            -- rule: Keeps one over 500 times each of two quarters before, each at least 100,000 dollars
            having count(*) >= 2 and min(abs(before_val)) >= {BEFORE_FLOOR}
               and abs(val) > {TOO_BIG} * max(abs(before_val))
        ),
        turns as (
            select *, lag(val) over (partition by cik, concept, q_end order by public_at) as before_val
            from checked
            where concept in {_listed(turned)}
        ),
        turned as (
            select cik, concept, q_end, public_at, val, 'sign turned' as found_by
            from turns
            -- rule: Finds a figure that turned the sign of the version before, the same size within 2%
            where sign(val) <> sign(before_val) and abs(before_val) > {TURNED_FLOOR}
              and abs(val + before_val) <= {SAME_SIZE} * abs(before_val)
              -- rule: Leaves the closer turns to the checks on the filings, which judged them
              and abs(val + before_val) > {checks.FLIPPED} * abs(before_val)
        ),
        not_above_zero as (
            select cik, concept, q_end, public_at, val, 'not above zero' as found_by
            from clean.quarter_values
            -- rule: Finds a share count at or below zero, each version of it
            where concept in {_listed(counts)} and val <= 0
        ),
        counts as (
            select cik, concept, q_end, public_at, val
            from clean.quarter_values
            -- rule: Checks each version of a share count above zero for a slip of a thousand or more
            where concept in {_listed(small)} and val > 0
        ),
        incomes as (
            select v.cik, v.q_end, v.public_at,
                   -- rule: Reads no net income another check found wrong
                   case when w.cik is null then v.val end as val
            from clean.quarter_values v
            left join (select cik, q_end, public_at from too_big where concept = 'net_income'
                       union
                       select cik, q_end, public_at from turned where concept = 'net_income') w
                   on w.cik = v.cik and w.q_end = v.q_end and w.public_at = v.public_at
            where v.concept = 'net_income'
        ),
        filed_eps as (   -- each quarter's EPS as each filing gave it, when it went public
            select cik, concept, period_end as q_end, public_at, val, form, years_later
            from clean.reported
            where concept in {_listed(EPS)} and nq = 1
        ),
        tagged_eps as (   -- each of those, with whether its filing gave it only under the names read with checks
            select r.cik, r.concept, r.period_end as q_end, r.public_at, r.val, s.accn is not null as stood_in
            from clean.reported r
            -- rule: Notes each EPS a filing gave only under the names read with their checks (eps_stood_in)
            left join ({clean.eps_stood_in()}) s on s.accn = r.accn and s.concept = r.concept
                                                and s.period_start = r.period_start and s.period_end = r.period_end
            where r.concept in {_listed(EPS)} and r.nq = 1
        ),
        confirmed as (   -- such a stand-in the quarter took, from when one of the number's own names gave it too
            select g.cik, g.concept, g.q_end, g.public_at, g.val
            from ({clean.eps_own_given()}) g
            -- rule: Reads the quarter's EPS as known when one of its own names gave a figure for it
            asof join clean.quarter_values v on v.cik = g.cik and v.concept = g.concept and v.q_end = g.q_end
                                            and v.public_at <= g.public_at
            -- rule: Takes a stand-in read with checks from then, where its own names gave the same
            semi join tagged_eps t on t.cik = v.cik and t.concept = v.concept and t.q_end = v.q_end
                                  and t.public_at = v.public_at and t.val = v.val and t.stood_in
            where v.val = g.val
        ),
        own_eps as (
            select v.cik, v.concept, v.q_end, v.public_at, v.val
            from clean.quarter_values v
            -- rule: Reads a quarter's EPS only as a filing gave it, never one worked out
            semi join tagged_eps r on r.cik = v.cik and r.concept = v.concept and r.q_end = v.q_end
                                  and r.public_at = v.public_at and r.val is not distinct from v.val
                                  -- rule: Nor one a filing gave only under the names read with checks
                                  and not r.stood_in
            where v.concept in {_listed(EPS)}
            union all
            select * from confirmed
        ),
        witnessed as (
            select c.*, n.val / e.val / c.val as ratio
            from counts c
            -- rule: Reads the quarter's net income and its own EPS beside the count, each as known then
            asof join incomes n on n.cik = c.cik and n.q_end = c.q_end and n.public_at <= c.public_at
            asof join own_eps e on e.cik = c.cik and e.q_end = c.q_end and e.public_at <= c.public_at
                               and e.concept = {_beside("c.concept", EPS_BESIDE)}
            where n.val <> 0 and e.val <> 0
        ),
        by_eps as (
            select cik, concept, q_end, public_at, val, 'too small' as found_by,
                   -- rule: Corrects a count net income over EPS puts a thousand or a million times higher
                   {_scale("ratio", SCALE_SPAN)} as factor
            from witnessed
            where {_scale("ratio", SCALE_SPAN)} is not null
        ),
        leveled as (   -- each count as its EPS corrects it
            select c.cik, c.concept, c.q_end, c.public_at, c.val * coalesce(b.factor, 1) as val
            from counts c
            left join by_eps b on b.cik = c.cik and b.concept = c.concept and b.q_end = c.q_end
                              and b.public_at = c.public_at
        ),
        unwitnessed as (
            select c.*
            from counts c
            -- rule: Judges a count with no EPS beside net income by the company's other counts
            anti join witnessed w on w.cik = c.cik and w.concept = c.concept and w.q_end = c.q_end
                                 and w.public_at = c.public_at
        ),
        before_counts as (
            select u.cik, u.concept, u.q_end, u.public_at, p.val
            from unwitnessed u
            -- rule: Reads the company's count for its nearest quarter before, as last known by then
            join leveled p on p.cik = u.cik and p.concept = u.concept and p.q_end < u.q_end
                          and p.q_end >= u.q_end - interval {DAYS_BEFORE} day and p.public_at <= u.public_at
            qualify row_number() over (partition by u.cik, u.concept, u.q_end, u.public_at
                                       order by p.q_end desc, p.public_at desc) = 1
        ),
        beside_counts as (
            select u.cik, u.concept, u.q_end, u.public_at, o.val
            from unwitnessed u
            -- rule: Reads the quarter's other count as known then, as its EPS corrects it
            asof join leveled o on o.cik = u.cik and o.q_end = u.q_end and o.public_at <= u.public_at
                               and o.concept = {_beside("u.concept", COUNT_BESIDE)}
        ),
        by_counts as (
            select u.cik, u.concept, u.q_end, u.public_at, u.val, 'too small' as found_by, null::double as factor
            from unwitnessed u
            left join before_counts b on b.cik = u.cik and b.concept = u.concept and b.q_end = u.q_end
                                     and b.public_at = u.public_at
            left join beside_counts o on o.cik = u.cik and o.concept = u.concept and o.q_end = u.q_end
                                     and o.public_at = u.public_at
            -- rule: Empties a count the quarter before or its other count shows in thousands or millions
            where coalesce({_scale("b.val / u.val", step)}, {_scale("o.val / u.val", step)}) is not null
              -- rule: Unless the quarter before or its other count comes near the count itself
              and not coalesce(b.val / u.val between {1 / step} and {step}, false)
              and not coalesce(o.val / u.val between {1 / step} and {step}, false)
        ),
        too_small as (select * from by_eps union all select * from by_counts),
        worked_eps as (
            select v.cik, v.concept, v.q_end, v.public_at, v.val
            from clean.quarter_values v
            -- rule: Takes each EPS worked out over a count: no filing gave it then
            anti join filed_eps r on r.cik = v.cik and r.concept = v.concept and r.q_end = v.q_end
                                 and r.public_at = v.public_at and r.val = v.val
            where v.concept in {_listed(EPS)} and v.val is not null
        ),
        count_versions as (
            select v.cik, v.concept, v.q_end, v.public_at, s.found_by, s.factor
            from clean.quarter_values v
            left join too_small s on s.cik = v.cik and s.concept = v.concept and s.q_end = v.q_end
                                 and s.public_at = v.public_at
            where v.concept in {_listed(clean.SHARES_EPS)}
        ),
        followed as (
            select e.cik, e.concept, e.q_end, e.public_at, e.val, k.found_by, 1 / k.factor as factor
            from worked_eps e
            -- rule: Corrects or empties an EPS with the count it was worked out over, as it stood then
            asof join count_versions k on k.cik = e.cik and k.q_end = e.q_end and k.public_at <= e.public_at
                                      and k.concept = {worked_over}
            where k.found_by is not null
        ),
        eps_beside as (   -- each EPS a filing gave, beside its quarter's count and net income as known then
            select e.cik, e.concept, e.q_end, e.public_at, e.val, k.val as count, n.val / k.val as worked,
                   e.val * k.val / nullif(n.val, 0) as ratio
            from clean.quarter_values e
            -- rule: Reads an EPS as a filing gave it, never one worked out
            semi join filed_eps r on r.cik = e.cik and r.concept = e.concept and r.q_end = e.q_end
                                 and r.public_at = e.public_at and r.val = e.val
            -- rule: Beside the quarter's average count as known then, as its own check corrects it
            asof left join leveled k on k.cik = e.cik and k.q_end = e.q_end and k.public_at <= e.public_at
                                    and k.concept = {worked_over}
            asof left join incomes n on n.cik = e.cik and n.q_end = e.q_end and n.public_at <= e.public_at
            where e.concept in {_listed(EPS)} and e.val <> 0
        ),
        newest_shares as (
            select e.cik, e.concept, e.q_end, e.public_at, k.val as shares
            from eps_beside e
            -- rule: Reads the company's newest shares outstanding known when the EPS went public
            join leveled k on k.cik = e.cik and k.concept = 'shares' and k.public_at <= e.public_at
            qualify row_number() over (partition by e.cik, e.concept, e.q_end, e.public_at
                                       order by k.q_end desc, k.public_at desc) = 1
        ),
        eps_scaled as (
            select e.*,
                   -- rule: Finds an EPS that is the share count itself
                   abs(val) > {EPS_COUNT_FLOOR}
                   and case when count is not null then abs(val / count - 1) < {EPS_COUNT_SAME}
                            -- rule: Or, where no filing gave the count yet, near its shares outstanding
                            else coalesce(val / shares between {1 / SCALE_SPAN} and {SCALE_SPAN}, false) end as is_count,
                   -- rule: And one about a thousand or a million times net income over the count
                   case when abs(val) >= {EPS_BIG} then {_scale("ratio", SCALE_SPAN)} end as scale,
                   -- rule: And one in cents, a whole number about a hundred times it
                   case -- rule: But none where its newest shares outstanding show a split since, ten times either way
                        when shares / count not between {1 / SPLIT_SINCE} and {SPLIT_SINCE} then null
                        when val = round(val) and ratio between {CENTS / SCALE_SPAN} and {CENTS * SCALE_SPAN}
                            then {CENTS}
                        -- rule: And one about a hundredth of it, finer than a cent and in cents once corrected
                        when abs(val * 100 - round(val * 100)) > {EXACT}
                             and abs(val * 1e4 - round(val * 1e4)) < {EXACT}
                             and ratio between {1 / CENTS / SCALE_SPAN} and {SCALE_SPAN / CENTS}
                            then {1 / CENTS} end as cents
            from eps_beside e
            left join newest_shares using (cik, concept, q_end, public_at)
        ),
        eps_shown as (
            select s.cik, s.concept, s.q_end, s.public_at, s.val, s.is_count, s.scale, s.cents, s.worked,
                   -- rule: Reads whether an earlier filing's EPS meets net income over the count
                   coalesce(bool_or({_meets("r.val", "s.worked")}), false) as met,
                   -- rule: And whether it is exactly a thousandth or a millionth of this one
                   coalesce(bool_or({_meets("r.val", "s.worked")}
                                    and {_times("s.val", "r.val", SCALES)} is not null), false) as met_exactly,
                   max(case when s.scale is not null then {_times("s.val", "r.val", SCALES)}
                            else {_times("s.val", "r.val", big_or_small)} end) as shown,
                   -- rule: Or both it and this one corrected meet net income over the count, above a cent
                   coalesce(bool_or(abs(r.val) > {EPS_CENT} and {_meets("r.val", "s.worked")}
                                    and {_meets("s.val / s.scale", "s.worked")}), false) as met_corrected,
                   -- rule: Notes one a quarterly report gave for an earlier quarter of its own year
                   q.cik is not null as unprinted
            from eps_scaled s
            left join filed_eps r on r.cik = s.cik and r.concept = s.concept and r.q_end = s.q_end
                                 and r.public_at < s.public_at
            left join (select distinct cik, concept, q_end, public_at, val
                       from filed_eps
                       where form = '{QUARTERLY}' and years_later = 0) q
                   on q.cik = s.cik and q.concept = s.concept and q.q_end = s.q_end and q.public_at = s.public_at
                  and q.val = s.val
            where s.is_count or s.scale is not null or s.cents is not null
            group by all
        ),
        eps_off as (
            select cik, concept, q_end, public_at, val, 'EPS off scale' as found_by,
                   -- rule: Corrects an EPS by the factor that leads to the figure an earlier filing gave
                   case when is_count then null
                        -- rule: But empties one a quarterly report gave for an earlier quarter of its own year: its
                        -- page prints only its own quarter and the one a year before, so none shows the figure
                        when unprinted then null
                        when shown is not null then 1 / shown
                        when met_corrected then 1 / scale end as factor
            from eps_shown
            where case
                      -- rule: Leaves an EPS an earlier filing's right one can take the place of (#297)
                      when is_count then not met
                      when scale is not null then not met_exactly
                           -- rule: Empties one no earlier filing shows only when a whole number, printed cents
                           and (shown is not null or met_corrected or val = round(val))
                      -- rule: Empties one in cents only where corrected it meets net income over the count
                      else shown is not null or {_meets("val / cents", "worked")}
                  end
        )
        select *, null::double as factor from too_big
        union all
        select *, null::double from turned
        union all
        select *, null::double from not_above_zero
        union all
        select * from too_small
        union all
        select * from followed
        union all
        select * from eps_off"""


def wrong(found_by: str, figure: str) -> str:
    """SQL for a fix's problem in defects.py: the rows of clean.fundamentals that hold a figure the check finds wrong,
    in the version it went public in. None once it is emptied."""
    return f"""{figure} is not null and exists (
            select 1
            from ({_wrong_figures()}) w
            where w.found_by = '{found_by}' and w.concept = '{figure}' and w.cik = fundamentals.cik
              and w.q_end = fundamentals.quarter_end and w.public_at = fundamentals.public_at)"""


def still_wrong(found_by: str, figures: tuple[str, ...]) -> str:
    """SQL for a fix's problem in defects.py: the rows of clean.fundamentals that hold one of these figures as the check
    found it wrong, in the version it went public in. None once it is emptied or corrected."""
    held = " or ".join(f"(w.concept = '{figure}' and fundamentals.{figure} = w.val)" for figure in figures)
    return f"""exists (
            select 1
            from ({_wrong_figures()}) w
            where w.found_by = '{found_by}' and w.cik = fundamentals.cik and w.q_end = fundamentals.quarter_end
              and w.public_at = fundamentals.public_at and ({held}))"""


def still_stands(found_by: str, figures: tuple[str, ...]) -> str:
    """SQL for a fix's problem in defects.py: the rows of clean.fundamentals that hold one of these figures as the check
    found it wrong, in the version it went public in or a later one. None once it is emptied or corrected."""
    held = " or ".join(f"(w.concept = '{figure}' and fundamentals.{figure} = w.val)" for figure in figures)
    return f"""exists (
            select 1
            from ({_wrong_figures()}) w
            where w.found_by = '{found_by}' and w.cik = fundamentals.cik and w.q_end = fundamentals.quarter_end
              and w.public_at <= fundamentals.public_at and ({held}))"""


def leave_out_wrong(con: duckdb.DuckDBPyConnection) -> None:
    """Before clean.fundamentals: the temp table wrong_figures, each figure of clean.quarter_values a check finds wrong,
    and kept_values, clean.quarter_values with them emptied or corrected, which clean.fundamentals reads."""
    con.execute(f"create or replace temp table wrong_figures as {_wrong_figures()}")
    _keep(con)


def leave_out_wrong_of(con: duckdb.DuckDBPyConnection, versions: str) -> None:
    """After the old report pages filled clean.quarter_values (clean._fill_from_pages): judges the versions they added,
    the table versions, beside every figure known then, and adds what it finds to wrong_figures. The filings' versions
    keep the judgement they had without the pages, and take one more: a share count, or an EPS worked out over one, too
    small only beside the pages' figures (the temp table shown_by_pages). Provectus's report for its first quarter of
    2011 printed an EPS of -0.05 beside a loss of 5.0 million dollars, 100 million shares, and an annual report two
    years on gave that quarter's average count as 97,991. clean._fill_fundamentals corrects or empties such a figure
    where the filings' build kept it. Then kept_values again."""
    con.execute(f"create or replace temp table judged as {_wrong_figures()}")
    con.execute(f"""
        create or replace temp table shown_by_pages as
        select w.*
        from judged w
        -- rule: Takes a filing's version, never one the pages added
        anti join {versions} v on v.cik = w.cik and v.concept = w.concept and v.q_end = w.q_end
                              and v.public_at = w.public_at
        -- rule: Not judged without the pages: the filings keep each judgement they had
        anti join wrong_figures o on o.cik = w.cik and o.concept = w.concept and o.q_end = w.q_end
                                 and o.public_at = w.public_at
        -- rule: Takes a share count, or EPS over one, the pages' figures show too small
        where w.found_by = 'too small'""")
    con.execute(f"""
        insert into wrong_figures
        select w.* from judged w
        -- rule: Judges the versions the pages added beside every figure known then
        semi join {versions} v on v.cik = w.cik and v.concept = w.concept and v.q_end = w.q_end
                              and v.public_at = w.public_at
        union all
        -- rule: And a filing's count, or EPS over one, only the pages show too small
        select * from shown_by_pages""")
    con.execute("drop table judged")
    _keep(con)


def shown_figures(filed: str) -> str:
    """SQL: the table filed, clean.fundamentals as the filings' build made it, with each figure of shown_by_pages
    corrected or emptied in each version it stands in (clean._fill_fundamentals)."""
    figures = (*CHECKS["too small"].figures, *EPS)
    joins = "\n            ".join(
        f"left join shown s_{f} on s_{f}.concept = '{f}' and s_{f}.cik = f.cik and s_{f}.q_end = f.quarter_end\n"
        f"                 and f.public_at >= s_{f}.since and (s_{f}.until is null or f.public_at < s_{f}.until)\n"
        f"                 and f.{f} = s_{f}.val"
        for f in figures
    )
    cells = ",\n                ".join(
        f"case when s_{f}.cik is null then f.{f} else s_{f}.mended end as {f}" for f in figures
    )
    return f"""
        with shown as (   -- each figure the pages show wrong, until the next version of it
            select s.cik, s.concept, s.q_end, s.public_at as since, s.val,
                   -- rule: Corrects it where its check gives a factor, else empties it
                   s.val * s.factor as mended,
                   (select min(v.public_at) from clean.quarter_values v where v.cik = s.cik and v.concept = s.concept
                    and v.q_end = s.q_end and v.public_at > s.public_at) as until
            from shown_by_pages s
        )
        select f.* replace (
                -- rule: Corrects or empties a filing's count, or EPS over one, the pages show too small
                {cells})
        from {filed} f
        -- rule: In each version where that figure is the one that stands
        {joins}"""


def _keep(con: duckdb.DuckDBPyConnection) -> None:
    """The temp table kept_values: clean.quarter_values with each figure in wrong_figures emptied or corrected."""
    con.execute("""
        create or replace temp table kept_values as
        select v.* replace (case when w.cik is null then v.val else v.val * w.factor end as val)
        from clean.quarter_values v
        -- rule: Empties each figure found wrong from the version it went public in, or corrects it
        left join (select cik, concept, q_end, public_at,
                          -- rule: Corrects a figure only where each check that found it gives one factor
                          case when count(factor) = count(*) and min(factor) = max(factor) then min(factor) end
                              as factor
                   from wrong_figures
                   group by all) w
               on w.cik = v.cik and w.concept = v.concept and w.q_end = v.q_end and w.public_at = v.public_at""")


def _fourth_quarters(con: duckdb.DuckDBPyConnection) -> None:
    """The temp table fourth_quarters: each sum's fourth quarter whose year is filed, and its three quarters or its six
    months and third quarter, with no nine months, as the problem of the fourth quarters (#111) names them."""
    from . import clean

    con.execute(f"""
        create or replace temp table fourth_quarters as
        select distinct y.cik, y.period_end as quarter_end, y.concept as figure
        from clean.reported y
        -- rule: Finds the year's first quarter or six months, and its third quarter
        join clean.reported a on a.cik = y.cik and a.concept = y.concept and a.nq in (1, 2)
                             and a.period_start = y.period_start
        join clean.reported c on c.cik = y.cik and c.concept = y.concept and c.nq = 1
                             and abs(date_diff('day', c.period_end, y.period_end) - {clean.QUARTER_DAYS}) <= 30
        left join clean.reported b on a.nq = 1 and b.cik = y.cik and b.concept = y.concept and b.nq = 1
                                  and b.period_start = a.period_end + 1 and c.period_start = b.period_end + 1
        where y.kind = 'flow' and y.nq = 4 and y.concept in {_listed(SUMS)}
          -- rule: Takes a year whose quarters before the fourth are filed, with no gap
          and (b.cik is not null or (a.nq = 2 and c.period_start = a.period_end + 1))
          -- rule: And no nine months is filed for it
          and not exists (select 1 from clean.reported n where n.cik = y.cik and n.concept = y.concept
                          and n.kind = 'flow' and n.nq = 3 and n.period_start = y.period_start)""")


def _worked_out(con: duckdb.DuckDBPyConnection) -> None:
    """What the blanks' causes read of what the clean layer works out: the temp tables year_so_far, each sum's quarter
    that its year so far would give were the quarters before that left it out counted as nothing, with whether each
    such quarter's own report filed its statement (clean.OWN_REPORT_DAYS); and cost_agrees, the companies whose cost of
    revenue the clean layer works out as revenue less gross profit. Reads report_dates, the clean build's dates of each
    report."""
    from . import clean

    days = clean.QUARTER_DAYS
    # each sum with its statement's anchor, the line that shows its quarter's statement was filed
    anchors = ", ".join(f"('{f}', '{_given(f)}')" for f in SUMS if f not in ("net_income", "operating_cash_flow"))
    own = clean.OWN_REPORT_DAYS
    con.execute(f"""
        create or replace temp table own_statements as   -- each statement's anchor as each report gave it, with the
                                                         -- report's own date
        select r.cik, r.concept, r.period_end, s.report_date
        from clean.reported r
        join report_dates s on s.cik = r.cik and s.accession_number = r.accn
        where r.kind = 'flow' and r.concept in ('net_income', 'operating_cash_flow')
          -- rule: Counts no printed page as a filed statement, as the clean build does
          and {clean.not_a_page(con, "r")}""")
    con.execute(f"""
        create or replace temp table year_so_far as   -- each sum's second or third quarter with no figure of its own,
                                                      -- whose six or nine months is filed and no filing gives the
                                                      -- months before, whether it comes out below zero, and whether
                                                      -- each quarter before gave the line or its own report filed
                                                      -- the statement
        select d.cik, d.period_end as quarter_end, d.concept as figure,
               -- rule: Finds where the quarter comes out below zero, a quarter left out counting as nothing
               d.concept in {clean.NEVER_NEGATIVE}
               and d.val < coalesce(max(p.val) filter (where p.period_start = d.period_start), 0)
                           + coalesce(max(p.val) filter (where p.period_start <> d.period_start), 0) as below_zero,
               -- rule: Finds whether each quarter before gave the line or its own report filed the statement
               coalesce(bool_or(p.period_start = d.period_start) or bool_or(o1.cik is not null), false)
               and coalesce(bool_and(b.cik is null) or bool_or(p.period_start <> d.period_start)
                            or bool_or(o2.cik is not null), false) as own_filed
        from clean.reported d
        join (values {anchors}) x (concept, anchor) on x.concept = d.concept
        -- rule: Finds the quarters before a six or nine months by its statement's anchor
        join clean.reported a on a.cik = d.cik and a.concept = x.anchor and a.kind = 'flow' and a.nq = 1
                             and a.period_start = d.period_start
        left join clean.reported b on d.nq = 3 and b.cik = d.cik and b.concept = x.anchor and b.kind = 'flow'
                                  and b.nq = 2 and b.period_start = d.period_start and b.period_end > a.period_end
        left join clean.reported p on p.cik = d.cik and p.concept = d.concept and p.kind = 'flow' and p.nq = 1
                                  and ((p.period_start = d.period_start and p.period_end = a.period_end)
                                       or (p.period_start = a.period_end + 1 and p.period_end = b.period_end))
        left join own_statements o1 on o1.cik = d.cik and o1.concept = x.anchor
                                   and abs(date_diff('day', o1.report_date, a.period_end)) <= {own}
                                   and abs(date_diff('day', o1.period_end, a.period_end)) <= {own}
        left join own_statements o2 on o2.cik = d.cik and o2.concept = x.anchor
                                   and abs(date_diff('day', o2.report_date, b.period_end)) <= {own}
                                   and abs(date_diff('day', o2.period_end, b.period_end)) <= {own}
        where d.kind = 'flow' and d.nq in (2, 3) and (d.nq = 2 or b.cik is not null)
          and abs(date_diff('day', coalesce(b.period_end, a.period_end), d.period_end) - {days}) <= 30
          -- rule: Only for a year so far no filing gives the months before for
          and not exists (select 1 from clean.reported n where n.cik = d.cik and n.concept = d.concept
                          and n.kind = 'flow' and n.nq = d.nq - 1 and n.period_start = d.period_start)
          -- rule: Never where a filing gives the line for another period ending with a quarter before
          and not exists (select 1 from clean.reported z where z.cik = d.cik and z.concept = d.concept
                          and z.kind = 'flow' and ((z.period_end = a.period_end and z.period_start <> d.period_start)
                               or (z.period_end = b.period_end and z.period_start <> a.period_end + 1)))
          -- rule: Only for a quarter with no figure of its own
          and not exists (select 1 from clean.quarter_values v where v.cik = d.cik and v.concept = d.concept
                          and v.q_end = d.period_end)
        group by d.cik, d.period_end, d.concept, d.val""")
    con.execute(f"create or replace temp table cost_agrees as {clean.cost_agrees()}")


def build(con: duckdb.DuckDBPyConnection) -> None:
    """After clean.fundamentals: finds each faulty figure and keeps it in clean.faulty_records."""
    from . import clean  # clean runs this step, so it is read once it is loaded

    facts, forms = clean.FACTS, clean.forms(amended=True)
    con.execute("""
        create or replace temp table newest as
        select * from clean.fundamentals
        -- rule: Checks each quarter's newest version
        qualify version = max(version) over (partition by cik, quarter_end)""")
    rows = "\n            union all\n            ".join(
        f"select cik, quarter_end, version, public_at, fiscal_year, fiscal_quarter, '{f}' as figure, {f} as val, "
        f"{_given(f)} is not null as given from newest"
        for f in FIGURES
    )
    con.execute(f"""
        create or replace temp table figure_places as
        with figure_rows as (
            -- rule: Puts each figure on a row of its own, with whether its statement was filed
            {rows}
        )
        select *,
               -- rule: Finds the company's first quarter that gives the figure
               min(case when val is not null then quarter_end end) over (partition by cik, figure) as first_given,
               -- rule: Reads the figure in the quarters before and after
               lag(val) over w as val_before, lead(val) over w as val_after
        from figure_rows
        window w as (partition by cik, figure order by quarter_end)""")
    con.execute("""
        create or replace temp table companies as
        select cik, count(*) as quarters,
               -- rule: Marks a company with net income and never revenue, cost or gross profit: no sales yet
               count(revenue) = 0 and count(cost_of_revenue) = 0 and count(gross_profit) = 0
               and count(net_income) > 0 as no_sales
        from newest
        group by cik""")
    quarters = (
        "semi join (select distinct cik, quarter_end from newest) q on q.cik = f.cik and q.quarter_end = f.period_end"
    )
    con.execute(f"""
        create or replace temp table filed_lengths as
        select f.cik, f.period_end, c.concept as figure,
               -- rule: Marks each length of period filed for the figure: about a quarter, a year so far, a year
               bool_or({_days(QUARTER)}) as quarter,
               bool_or({_days(YEAR_TO_DATE)}) as year_to_date,
               bool_or({_days(YEAR)}) as year
        from {facts} f
        -- rule: Reads the names the clean layer reads for each sum and average, from the reports
        join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit and c.kind <> 'stock'
        {quarters}
        where f.form in {forms} and f.period_start is not null
        group by all""")
    con.execute(f"""
        create or replace temp table other_names as
        select distinct f.cik, f.period_end, n.figure
        from {facts} f
        -- rule: Reads a partnership's per unit names, for any period ending with the quarter
        join (values {_rows(list(OTHER_NAMES.items()))}) n(figure, tag) on n.tag = f.tag
        {quarters}
        where f.taxonomy = 'us-gaap' and f.form in {forms}""")
    con.execute(f"""
        create or replace temp table stand_ins_filed as
        select distinct f.cik, f.period_end, c.concept as figure
        from {facts} f
        -- rule: Reads the names the clean layer reads only where they agree, its stand-ins
        join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit and c.stand_in
        {quarters}
        where f.form in {forms}
          -- rule: For the quarter's last day, or a quarter, a year so far or a year ending then
          and case when c.kind = 'stock' then f.period_start is null
                   else f.period_start is not null and date_diff('day', f.period_start, f.period_end)
                                                       between {QUARTER[0]} and {YEAR[1]} end
          -- rule: Above zero, or below for a per share figure, as the clean layer reads such a name
          and (f.val > 0 or (c.concept in {_listed(clean.FILLS_BELOW_ZERO)} and f.val <> 0))
          -- rule: Leaves a like name the clean layer reads to the like names: elsewhere it is another line
          and c.concept || ':' || c.taxonomy || ':' || c.tag not in {_listed(_like_names())}
          -- rule: Only for a date or period the clean layer read no figure for, under any name
          and not exists (select 1 from clean.reported r where r.cik = f.cik and r.concept = c.concept
                          and r.period_end = f.period_end and r.period_start is not distinct from f.period_start)""")
    patterns = _rows([(figure, pattern) for figure, names in SIMILAR_NAMES.items() for pattern in names])
    looked_at = _rows([(figure, name) for figure, names in ANOTHER_LINE.items() for name in names])
    con.execute(f"""
        create or replace temp table similar_names as
        with names as (
            select distinct taxonomy, tag, taxonomy || ':' || tag as name, unit, period_start is null as instant
            from {facts}
            where form in {forms}
        ),
        kinds as (select concept as figure, any_value(kind) as kind, any_value(unit) as unit
                  from clean.concepts group by all),
        alike as (
            select distinct n.taxonomy, n.tag, n.name, k.figure, k.kind
            from names n
            -- rule: Finds the names like each figure's, in its unit, for a date or a period as the figure is
            join (values {patterns}) p(figure, pattern) on n.name ilike p.pattern
            join kinds k on k.figure = p.figure and k.unit = n.unit and (k.kind = 'stock') = n.instant
            -- rule: Takes only the names the clean layer never reads, or reads only where they agree
            anti join clean.concepts c on c.taxonomy = n.taxonomy and c.tag = n.tag
                                      and k.figure || ':' || n.name not in {_listed(_like_names())}
            -- rule: Leaves out a name looked at and found to be another line, or a part of one
            anti join (values {looked_at}) x(figure, name) on x.figure = k.figure and x.name = n.name
            -- rule: Leaves out a name for a change, a payment, a gain or a total of two figures
            where not (regexp_matches(n.name, '(?i)({NOT_SIMILAR})')
                       or (n.name ilike '%Payments%' and k.figure not in {_listed(PAID)}))
               or (k.figure = 'total_assets' and n.name ilike '%LiabilitiesAnd%')
        ),
        filed as (
            select distinct f.cik, f.taxonomy, f.tag, f.period_start, f.period_end, f.val
            from {facts} f
            semi join alike a on a.taxonomy = f.taxonomy and a.tag = f.tag
            where f.form in {forms}
        ),
        at_company as (
            select f.cik, a.taxonomy, a.tag, a.figure, count(*) as pairs,
                   count(*) filter (where abs(f.val - p.val) <= {SIMILAR_SAME} * abs(p.val)) as agreed
            from alike a
            join filed f on f.taxonomy = a.taxonomy and f.tag = a.tag
            -- rule: Holds each like name against the figure filed beside it, for a date or a quarter
            join figure_places p on p.cik = f.cik and p.quarter_end = f.period_end and p.figure = a.figure
                                and p.val is not null
            where (a.kind = 'stock') = (f.period_start is null) and (f.period_start is null or {_days(QUARTER)})
            group by all
        ),
        dropped as (
            select taxonomy, tag, figure
            from at_company
            group by all
            -- rule: Drops a name that often disagreed with the figure beside it: it is another thing
            having sum(pairs) >= {SIMILAR_PAIRS} and sum(agreed) < {SIMILAR_AGREES} * sum(pairs)
        )
        -- rule: Keeps every other name for every company
        select null as cik, a.*
        from alike a
        anti join dropped d on d.taxonomy = a.taxonomy and d.tag = a.tag and d.figure = a.figure
        union all
        -- rule: Keeps a dropped name where its company's own figure nearly always agreed, twice at least
        select c.cik, a.*
        from alike a
        join dropped d on d.taxonomy = a.taxonomy and d.tag = a.tag and d.figure = a.figure
        join at_company c on c.taxonomy = a.taxonomy and c.tag = a.tag and c.figure = a.figure
                         and c.agreed >= {SIMILAR_AT_COMPANY} and c.agreed >= {SIMILAR_AGREES} * c.pairs""")
    con.execute(f"""
        create or replace temp table similar_filed as
        select f.cik, f.period_end, s.figure, min(s.name) as name
        from {facts} f
        -- rule: Finds a name like the figure's filed for the quarter's date, or a period ending then
        join similar_names s on s.taxonomy = f.taxonomy and s.tag = f.tag and (s.kind = 'stock') = (f.period_start is null)
                            and (s.cik is null or s.cik = f.cik)
        {quarters}
        where f.form in {forms}
        group by all""")
    con.execute("""
        create or replace temp table emptied as
        select cik, concept as figure, q_end as quarter_end
        from clean.quarter_values
        -- rule: Finds a figure the checks on the filings emptied, as it stands
        qualify row_number() over (partition by cik, concept, q_end order by public_at desc) = 1 and val is null""")
    _fourth_quarters(con)
    _worked_out(con)
    con.execute(f"""
        create or replace temp table only_yearly as
        select distinct p.cik, p.fiscal_year, p.figure
        from figure_places p
        -- rule: Finds a year whose annual report gives a sum and no quarterly report gives it
        join filed_lengths l on l.cik = p.cik and l.period_end = p.quarter_end and l.figure = p.figure
        anti join (select distinct cik, fiscal_year, figure from figure_places
                   where fiscal_quarter in ('Q1', 'Q2', 'Q3') and val is not null) g
               on g.cik = p.cik and g.fiscal_year = p.fiscal_year and g.figure = p.figure
        where p.figure in {_listed(SUMS)} and p.fiscal_quarter = 'Q4' and p.val is null and l.year and not l.quarter""")
    con.execute("""
        create or replace temp table cost_blanks as
        select n.cik, n.quarter_end,
               case
                   -- rule: Gross profit equal to revenue leaves no cost
                   when n.gross_profit = n.revenue then 'gross profit equals revenue'
                   -- rule: Gross profit above revenue cannot give a cost
                   when n.gross_profit > n.revenue then 'gross profit tops revenue'
                   -- rule: Else the company's own cost disagreed with revenue less gross profit
                   else 'cost disagreed'
               end as found_by
        from newest n
        -- rule: Finds cost of revenue blank beside revenue and gross profit
        where n.cost_of_revenue is null and n.revenue is not null and n.gross_profit is not null
          -- rule: Leaves a quarter whose cost clean works out as revenue less gross profit (cost_agrees)
          and not (n.revenue > n.gross_profit and n.cik in (select cik from cost_agrees))""")
    con.execute("""
        create or replace temp table wrong_records as
        with emptied_blanks as (   -- each blank of a newest version whose figure a check emptied in some version
            select p.*
            from figure_places p
            semi join wrong_figures w on w.cik = p.cik and w.q_end = p.quarter_end and w.concept = p.figure
                                     and w.factor is null
            where p.val is null
        ),
        placed as (
            select f.cik, f.quarter_end, w.concept as figure, f.version, w.public_at, w.found_by, w.val
            from wrong_figures w
            -- where the pages fill the version before until it is the same, the wrong figure's version is dropped
            -- (clean._fill_fundamentals): its blank stands in the version before, and so does its record
            -- rule: Keeps a wrong figure in its version, or in the one before where its own was dropped
            asof join clean.fundamentals f on f.cik = w.cik and f.quarter_end = w.q_end and f.public_at <= w.public_at
            -- rule: Keeps none a check corrected: it is no longer wrong
            where w.factor is null
            union all
            -- a later version of the quarter, made when another of its figures changed, still holds the blank
            select b.cik, b.quarter_end, b.figure, b.version, w.public_at, w.found_by, w.val
            from emptied_blanks b
            -- rule: And in the quarter's newest version, while the emptied figure stands there
            asof join clean.quarter_values v on v.cik = b.cik and v.concept = b.figure and v.q_end = b.quarter_end
                                            and v.public_at <= b.public_at
            join wrong_figures w on w.cik = v.cik and w.concept = v.concept and w.q_end = v.q_end
                                and w.public_at = v.public_at and w.factor is null
        )
        select * from placed
        -- rule: Keeps one per version and check: the first found
        qualify row_number() over (partition by cik, quarter_end, figure, version, found_by order by public_at) = 1""")
    con.execute(f"""
        create or replace temp table blank_figures as
        with causes as (
            select p.*,
                   case
                       -- rule: A figure the checks on the filings emptied
                       when e.cik is not null then 'emptied'
                       -- rule: A partnership's EPS or average units, filed per unit
                       when p.figure in {_listed(PER_UNIT)} and o.figure is not null then 'per unit'
                       -- rule: EPS or average shares whose year or year so far is filed, not its quarter
                       when p.figure in {_listed(AVERAGES)} and p.given and (l.year or l.year_to_date)
                            and not l.quarter then 'per share'
                       -- rule: Total assets blank beside a balance sheet
                       when p.figure = 'total_assets' and p.given then 'liabilities and equity'
                       -- rule: Cost of revenue blank beside revenue and gross profit, by what the two show
                       when b.cik is not null then b.found_by
                       -- rule: A figure filed for the quarter only under another name the clean layer did not read
                       when s.cik is not null then 'other name'
                       -- rule: A sum's six or nine months filed with no months before, whatever its year shows
                       when ys.cik is not null then 'year to date'
                       -- rule: A sum's fourth quarter blank though its year and three quarters are filed
                       when q.cik is not null then 'fourth quarter'
                       -- rule: A sum only the year's annual report gives
                       when y.cik is not null then 'only yearly'
                       -- rule: A sum whose year so far is filed, not its quarter
                       when p.figure in {_listed(SUMS)} and p.given and p.fiscal_quarter is distinct from 'Q4'
                            and (l.year_to_date or l.year) and not l.quarter then 'year to date'
                       -- rule: A figure the company never gives
                       when p.first_given is null then 'never filed'
                       -- rule: A figure blank before the company first gives it
                       when p.quarter_end < p.first_given then 'before first filed'
                       -- rule: Net income or cash from operations blank between two quarters that have it
                       when p.figure in {_listed(CHECKS["missing between"].figures)} and p.val_before is not null
                            and p.val_after is not null then 'missing between'
                       -- rule: A line a filed statement leaves out
                       when p.given then 'left out'
                       -- rule: A quarter with no statement for the figure
                       else 'no statement'
                   end as found_by
            from figure_places p
            left join emptied e on e.cik = p.cik and e.quarter_end = p.quarter_end and e.figure = p.figure
            left join filed_lengths l on l.cik = p.cik and l.period_end = p.quarter_end and l.figure = p.figure
            left join other_names o on o.cik = p.cik and o.period_end = p.quarter_end and o.figure = p.figure
            left join stand_ins_filed s on s.cik = p.cik and s.period_end = p.quarter_end and s.figure = p.figure
            left join only_yearly y on y.cik = p.cik and y.fiscal_year = p.fiscal_year and y.figure = p.figure
            left join (select distinct cik, quarter_end, figure from year_so_far) ys
                   on ys.cik = p.cik and ys.quarter_end = p.quarter_end and ys.figure = p.figure
            left join fourth_quarters q on q.cik = p.cik and q.quarter_end = p.quarter_end and q.figure = p.figure
            left join cost_blanks b on p.figure = 'cost_of_revenue' and b.cik = p.cik and b.quarter_end = p.quarter_end
            -- rule: Checks each blank, but one a wrong figure's record stands for in its version
            anti join wrong_records w on w.cik = p.cik and w.quarter_end = p.quarter_end and w.figure = p.figure
                                     and w.version = p.version
            where p.val is null
        ),
        mended as (
            select c.*, k.no_sales,
                   -- rule: Fixable only where the rule of an approved fix not yet in fills it: none waits (FIXES)
                   null::varchar as fix
            from causes c
            join companies k on k.cik = c.cik
        )
        select m.cik, m.quarter_end, m.version, m.public_at, m.figure, m.found_by, m.fix, s.name as similar_name,
               case
                   -- rule: A fix can fill it
                   when m.fix is not null then 'fixable'
                   -- rule: A name like the figure's is filed for the quarter: faulty until looked at
                   when s.name is not null and (m.found_by in {_listed(LOOKED_AT)}
                                                or (m.found_by = 'missing between' and m.given)) then 'look'
                   -- rule: A sum only the annual report gives, or no cost beside equal gross profit: expected
                   when m.found_by in {_listed(EXPECTED)} then 'expected'
                   -- rule: So is revenue a company with no sales yet never gives
                   when m.figure = 'revenue' and m.found_by = 'never filed' and m.no_sales then 'expected'
                   -- rule: Beyond the core figures: never given, left out, or before the first beside its statement
                   when m.figure not in {_listed(CORE)} and (m.found_by in {_listed(EXPECTED_BEYOND_CORE)}
                                                            or (m.found_by = 'before first filed' and m.given))
                        then 'expected'
                   -- rule: Else its quarter is left out of anything that needs the figure
                   else 'remove record'
               end as action
        from mended m
        left join similar_filed s on s.cik = m.cik and s.period_end = m.quarter_end and s.figure = m.figure""")
    lookup = [
        (*key, n) if isinstance(key, tuple) else (key, None, n) if key in CHECKS else (None, key, n)
        for key, n in TICKETS.items()
    ]
    con.execute(f"""
        create or replace temp table tickets as
        select found_by::varchar as found_by, figure::varchar as figure, ticket::integer as ticket
        -- rule: Lists the ticket each check and figure, check or figure counts under
        from (values {_rows(lookup)}) t(found_by, figure, ticket)""")
    con.execute(f"""
        create or replace temp table fixes as
        select fix::varchar as fix, ticket::integer as ticket
        -- rule: Lists the ticket of each fix that can fill a blank
        from (values {_rows(list(FIXES.items())) or "(null, null)"}) f(fix, ticket)
        where fix is not null""")
    con.execute(f"""
        create or replace table {TABLE} as
        with found as (
            select cik, quarter_end, figure, version, public_at, found_by, action, fix, similar_name, null::double as val
            from blank_figures
            -- rule: Keeps the faulty blanks, never an expected one
            where action <> 'expected'
            union all
            -- rule: Keeps each wrong figure's record, emptied in the numbers
            select cik, quarter_end, figure, version, public_at, found_by, 'remove record', null, null, val
            from wrong_records
        ),
        core as (
            select f.cik, f.figure
            from found f
            join companies k on k.cik = f.cik
            where f.figure in {_listed(CORE)} and f.action = 'remove record'
            group by f.cik, f.figure, k.quarters
            -- rule: Finds the core figures faulty with no fix in at least half the company's quarters
            having count(distinct f.quarter_end) >= {TICKER_SHARE} * k.quarters
        ),
        proposed as (
            select cik from core
            group by cik
            -- rule: Proposes taking out a company faulty so in at least half its core figures
            having count(*) >= {TICKER_FIGURES}
        )
        select f.cik, f.quarter_end, f.figure, f.version, f.public_at, f.found_by,
               -- rule: Counts it under the ticket of its check and figure, else of its check, else of its figure
               coalesce(t1.ticket, t2.ticket, t3.ticket) as ticket,
               f.action,
               x.ticket as fix_ticket,
               f.similar_name,
               -- rule: Proposes taking the company out on each of its records removed
               f.action = 'remove record' and p.cik is not null as remove_ticker,
               f.val
        from found f
        left join proposed p on p.cik = f.cik
        left join fixes x on x.fix = f.fix
        left join tickets t1 on t1.found_by = f.found_by and t1.figure = f.figure
        left join tickets t2 on t2.found_by = f.found_by and t2.figure is null
        left join tickets t3 on t3.found_by is null and t3.figure = f.figure""")
    con.execute(f"create unique index faulty_records_key on {TABLE} (cik, quarter_end, figure, version, found_by)")
    n = con.execute(f"select count(*), count(distinct cik) from {TABLE}").fetchall()[0]
    print(f"{TABLE}  {n[0]:,} faulty figures at {n[1]:,} companies", flush=True)
