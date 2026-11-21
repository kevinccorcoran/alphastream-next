"""The clean layer: one row per company, per quarter, per version, built from the raw SEC tables.

Each version is what was known about that quarter at the moment it went public (public_at, the SEC's
acceptance time). A later filing that changes any number adds a version, so the model can use the
version that was public on its decision date. Rules built in:
  - each number uses the highest priority name its filing reported (CONCEPTS). A name joined by +
    is the sum of its parts, for a filing that reports every part
  - flows are single quarters: Q4 is the full year minus nine months, and year to date figures,
    as cash flow is reported, become single quarters by subtracting the period before
  - per share figures and average share counts do not add up across quarters, so they come only
    from a filing's own three month figure. Q4 has none, because the annual report gives the year
  - a re-reported number that did not change is not a new version"""

import duckdb

from . import pool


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
            # the names before 2018 for sales of goods and of services, added up when a filing has both and
            # no total. Handy & Harman filed only sales of goods from 2010 to 2017
            "SalesRevenueGoodsNet+SalesRevenueServicesNet",
            "SalesRevenueGoodsNet",
            "SalesRevenueServicesNet",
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
    "capex": ("flow", "USD", _gaap("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")),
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
# Worked out when a filing leaves them out
DERIVED = {"gross_profit": "coalesce(gross_profit.val, revenue.val - cost_of_revenue.val)"}
# Years back from each company's newest quarter, for the latest views: 0 for the twelve months to it, 1 for the twelve
# months before, and so on. Counted by dates, give or take six weeks, so a missing quarter never shifts the older years.
# A delisted company counts back from its last quarter
YEARS_AGO = "floor((date_diff('day', quarter_end, max(quarter_end) over (partition by cik)) + 45) / 365.25)::integer"
# The three statements of a report, each with a view of its own numbers. Every number is in exactly one
STATEMENTS = {
    "income_statement": [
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
    ],
    "balance_sheet": [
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
    ],
    "cash_flow": [
        "operating_cash_flow",
        "depreciation_amortization",
        "stock_compensation",
        "capex",
        "investing_cash_flow",
        "financing_cash_flow",
        "dividends_paid",
        "buybacks",
        "free_cash_flow",
    ],
}
FORMS = "('10-K', '10-Q', '10-K/A', '10-Q/A')"
QUARTER_DAYS = 91.31


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists clean")
    con.execute(
        "create or replace table clean.concepts (concept varchar, kind varchar, unit varchar, "
        "taxonomy varchar, tag varchar, priority integer)"
    )
    con.executemany(
        "insert into clean.concepts values (?, ?, ?, ?, ?, ?)",
        [
            (concept, kind, unit, *name.split(":"), priority)
            for concept, (kind, unit, names) in CONCEPTS.items()
            for priority, name in enumerate(names)
        ],
    )
    _reported(con)
    _quarter_values(con)
    _fundamentals(con)


def _reported(con) -> None:
    """Every reported number we use, one row per change. A flow is kept only when it spans whole quarters,
    an average only when it spans one."""
    con.execute(f"""
        create or replace table clean.reported as
        with named as (   -- each number filed under one of a concept's names
            select f.cik, c.concept, c.kind, c.priority, c.taxonomy, f.period_start, f.period_end, f.val, f.accn
            from raw.sec_facts f
            join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit
        ),
        parts as (   -- each name joined by +, once per part
            select concept, kind, priority, taxonomy, unit, tag as name, unnest(string_split(tag, '+')) as part
            from clean.concepts
            where tag like '%+%'
        ),
        summed as (   -- the parts added up, where a filing reports every one of them for the same period
            select cik, concept, kind, priority, taxonomy, period_start, period_end, sum(val) as val, accn
            from (select f.cik, p.concept, p.kind, p.priority, p.taxonomy, p.name, f.tag,
                         f.period_start, f.period_end, f.accn, min(f.val) as val
                  from raw.sec_facts f
                  join parts p on p.taxonomy = f.taxonomy and p.part = f.tag and p.unit = f.unit
                  group by all)
            group by cik, concept, kind, priority, taxonomy, name, period_start, period_end, accn
            having count(*) = len(string_split(name, '+'))
        ),
        picked as (
            select n.cik, n.concept, n.kind, n.priority,
                   case when n.kind <> 'stock' then n.period_start end as period_start,
                   case when n.taxonomy = 'dei' then s.report_date else n.period_end end as period_end,
                   n.val, n.accn, s.form, s.acceptance_datetime::timestamptz as public_at
            from (select * from named union all select * from summed) n
            join raw.sec_filings s on s.cik = n.cik and s.accession_number = n.accn
            where s.form in {FORMS} and (n.kind = 'stock' or n.period_start is not null)
        ),
        best as (
            select * exclude (priority),
                   case when kind <> 'stock' then round(date_diff('day', period_start, period_end) / {QUARTER_DAYS})::integer end as nq
            from picked
            where period_end is not null
            qualify row_number() over (partition by cik, concept, period_start, period_end, accn order by priority, val) = 1
        )
        select * from best
        where kind = 'stock' or ((kind = 'flow' or nq = 1) and nq between 1 and 4
                                 and abs(date_diff('day', period_start, period_end) - nq * {QUARTER_DAYS}) <= 20)
        qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end order by public_at, accn)""")


def _quarter_values(con) -> None:
    """Every version of every single quarter number: cik, concept, quarter end, value, public_at."""
    con.execute("""
        create or replace temp table durations as
        select distinct cik, concept, period_start as s, period_end as e, nq from clean.reported where kind = 'flow'""")
    con.execute("""
        create or replace temp table quarters as
        with pairs as (   -- a year to date figure and the one a quarter shorter from the same start
            select d.cik, d.concept, d.e as q_end, d.s, p.e as prev_e
            from durations d
            join durations p on p.cik = d.cik and p.concept = d.concept and p.s = d.s and p.nq = d.nq - 1
            where d.nq >= 2
            qualify row_number() over (partition by d.cik, d.concept, d.e order by d.s desc, p.e desc) = 1
        )
        select cik, concept, q_end, max(s) as s, max(prev_e) as prev_e
        from (select cik, concept, e as q_end, null::date as s, null::date as prev_e from durations where nq = 1
              union all by name
              select * from pairs)
        group by all""")
    con.execute("""
        create or replace temp table flow_events as   -- each moment a number behind a quarter changed
        select distinct q.*, r.public_at as t
        from quarters q
        join clean.reported r on r.cik = q.cik and r.concept = q.concept and r.kind = 'flow'
         and ((r.period_end = q.q_end and (r.nq = 1 or r.period_start = q.s))
              or (r.period_start = q.s and r.period_end = q.prev_e))""")
    con.execute("""
        create or replace table clean.quarter_values as
        with direct as (select cik, concept, period_end, val, public_at from clean.reported where kind = 'flow' and nq = 1),
        ytd as (select cik, concept, period_start, period_end, val, public_at from clean.reported where kind = 'flow'),
        flows as (
            select ev.cik, ev.concept, ev.q_end, ev.t as public_at, coalesce(d.val, y.val - p.val) as val
            from flow_events ev
            asof left join direct d on d.cik = ev.cik and d.concept = ev.concept and d.period_end = ev.q_end
                                   and d.public_at <= ev.t
            asof left join ytd y on y.cik = ev.cik and y.concept = ev.concept and y.period_start = ev.s
                                and y.period_end = ev.q_end and y.public_at <= ev.t
            asof left join ytd p on p.cik = ev.cik and p.concept = ev.concept and p.period_start = ev.s
                                and p.period_end = ev.prev_e and p.public_at <= ev.t
        ),
        changes as (
            select * from flows where val is not null
            qualify val is distinct from lag(val) over (partition by cik, concept, q_end order by public_at)
        ),
        everything as (
            select cik, concept, q_end, val, public_at from changes
            union all
            select cik, concept, period_end as q_end, val, public_at from clean.reported where kind <> 'flow'
        )
        -- two filings public at the same moment keep one value, the same one on every rebuild
        select * from everything
        qualify row_number() over (partition by cik, concept, q_end, public_at order by val) = 1""")


def _fundamentals(con) -> None:
    """One row per company, per quarter, per version, with every number as known at that version's public_at."""
    con.execute("""
        create or replace temp table quarter_ends as   -- the quarters each company reports, with their fiscal names
        with firsts as (
            select cik, report_date as q_end, arg_min(accession_number, acceptance_datetime || accession_number) as accn
            from raw.sec_filings
            where form in ('10-K', '10-Q') and report_date is not null
            group by all
        )
        select q.cik, q.q_end, max(f.fy) as fiscal_year,
               case max(f.fp) when 'FY' then 'Q4' else max(f.fp) end as fiscal_quarter
        from firsts q
        left join raw.sec_facts f on f.cik = q.cik and f.accn = q.accn
        group by all""")
    joins = "\n".join(
        f"asof left join (select * from clean.quarter_values where concept = '{c}') {c} "
        f"on {c}.cik = v.cik and {c}.q_end = v.q_end and {c}.public_at <= v.public_at"
        for c in CONCEPTS
    )
    columns = ",\n".join(f"{DERIVED.get(c, f'{c}.val')} as {c}" for c in CONCEPTS)
    with_pool = pool.exists(con)
    con.execute(f"""
        create or replace table clean.fundamentals as
        with versions as (
            select distinct v.cik, v.q_end, v.public_at
            from clean.quarter_values v
            join quarter_ends q on q.cik = v.cik and q.q_end = v.q_end
        )
        -- ticker, exchange, industry and type are today's, for finding a company. A delisted one has no ticker.
        -- The type is the pool's (ordinary, reit, spac...), empty while the warehouse has no pool
        select v.cik, c.name, c.tickers[1] as ticker, c.exchanges[1] as exchange, c.sic_description as industry,
               {"p.type" if with_pool else "null::varchar"} as type,
               v.q_end as quarter_end, q.fiscal_year, q.fiscal_quarter,
               row_number() over (partition by v.cik, v.q_end order by v.public_at)::integer as version,
               v.public_at,
               {columns},
               operating_cash_flow.val - capex.val as free_cash_flow
        from versions v
        join quarter_ends q on q.cik = v.cik and q.q_end = v.q_end
        left join raw.sec_companies c on c.cik = v.cik
        {"left join clean.pool p on p.cik = v.cik" if with_pool else ""}
        {joins}""")
    # one row per company, quarter and version: a build that would double one stops here
    con.execute("create unique index fundamentals_key on clean.fundamentals (cik, quarter_end, version)")
    latest_views(con)
    for table in ("reported", "quarter_values", "fundamentals"):
        print(f"clean.{table}  {con.execute(f'select count(*) from clean.{table}').fetchone()[0]:,} rows", flush=True)


def latest_views(con) -> None:
    """Each quarter's newest version with its years back, then one view per statement on top. For looking only."""
    con.execute(f"""
        create or replace view clean.fundamentals_latest as   -- for looking only. The model uses the version public on its date
        with newest as (
            select * from clean.fundamentals
            qualify version = max(version) over (partition by cik, quarter_end)
        )
        select cik, name, ticker, exchange, industry, type, {YEARS_AGO} as years_ago,
               * exclude (cik, name, ticker, exchange, industry, type)
        from newest""")
    # one view per statement, each quarter's newest version, for reading a company the way its report does
    keys = "cik, name, ticker, type, industry, years_ago, quarter_end, fiscal_year, fiscal_quarter, version, public_at"
    for statement, numbers in STATEMENTS.items():
        con.execute(f"""
            create or replace view clean.{statement}_latest as   -- for looking only
            select {keys}, {", ".join(numbers)} from clean.fundamentals_latest""")
