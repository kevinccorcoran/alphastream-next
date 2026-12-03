"""The models list: every model the predictions layer will build, each as its own table, under the cohort it is
studied with. It comes from Kevin's Great Stock Pickers page as of 2 December 2026: 66 model tables in 12 cohorts.

A model is an idea to test, not a requirement. Each one is judged against the plain pool it picks from, by a test
written down before it runs: what it must beat, its pass mark, its sealed years and its readout date. Those are
Kevin's to set, so TESTS stays empty until he writes one. A table's name never changes, and a new model takes the
next number wherever its row sits.

Nothing here runs a model. The list is plain data: the dashboard's Models tab reads it from git and parses it, never
importing it. Each model names what it reads: the columns of clean.fundamentals it needs, or one of OTHER_READS. The
tab matches those with the columns each requirement guards, to show which requirements a model relies on."""

# When a cohort can be studied: on the filings today, or once daily prices arrive
WHEN = {
    "now": ("Study now", "Run on your filings today."),
    "prices": ("Study once prices arrive", "Need daily prices and volume."),
}

# cohort: (name, the question it asks, when it can be studied), in study order
COHORTS = {
    1: ("Profit record", "Does it make money year after year?", "now"),
    2: ("Returns and margins", "Does it earn a lot on the money it uses?", "now"),
    3: ("Earnings quality", "Is the profit real cash?", "now"),
    4: ("Growth record", "Has it grown for years?", "now"),
    5: ("Debt and safety", "Can it survive bad times?", "now"),
    6: ("Shares and payout", "Does it hand cash back instead of selling new shares?", "now"),
    7: ("Earnings trend", "Is profit speeding up right now?", "now"),
    8: ("Spinoffs", "Is it newly spun off?", "now"),
    9: ("Price against value", "Is the price low for what it earns?", "prices"),
    10: ("Price winners", "Has the price been rising?", "prices"),
    11: ("Price fallers", "Has a sound company's price crashed?", "prices"),
    12: ("Trading volume", "Is heavy buying behind the move?", "prices"),
}

# What a model can read besides the columns of clean.fundamentals
OTHER_READS = {
    "price": "daily share prices, with dividends and splits",
    "volume": "daily trading volume",
    "industry": "each company's industry",
    "filings": "the SEC's index of filings and their forms",
}

# (table, cohort, what it computes, what it reads), in each cohort's study order as the page lists them
MODELS = [
    # 1 Profit record
    ("m01_no_cash_burn", 1, "Cash from operations above zero over the last twelve months.", ("operating_cash_flow",)),
    ("m02_ten_years_of_profit", 1, "Net profit above zero in each of the last ten years.", ("net_income",)),
    ("m03_steady_profit", 1, "Profit every year for ten years with no deep drop.", ("net_income",)),
    (
        "m04_steady_sales_and_free_cash",
        1,
        "Sales and free cash flow above zero every year. Small swings.",
        ("revenue", "operating_cash_flow", "capex"),
    ),
    # 2 Returns and margins
    (
        "m05_return_on_capital",
        2,
        "Operating profit against working capital plus equipment. Rank every stock.",
        ("operating_income", "current_assets", "current_liabilities", "property_plant_equipment"),
    ),
    (
        "m06_gross_profit_to_assets",
        2,
        "Gross profit over total assets. Rank high to low.",
        ("gross_profit", "total_assets"),
    ),
    (
        "m07_return_above_20_for_ten_years",
        2,
        "Profit against equity plus debt. The same bars. An average above 20 and no year below 15.",
        ("net_income", "equity", "current_debt", "long_term_debt"),
    ),
    (
        "m08_return_on_kept_profit",
        2,
        "Rise in yearly profit against all profit kept over ten years.",
        ("net_income", "dividends_paid"),
    ),
    (
        "m09_light_capital_needs",
        2,
        "Low return on capital with high equipment spending. Airlines out by industry.",
        ("operating_income", "current_assets", "current_liabilities", "property_plant_equipment", "capex", "industry"),
    ),
    (
        "m10_lasting_return_on_capital",
        2,
        "Return on capital high in every one of the last ten years.",
        ("operating_income", "current_assets", "current_liabilities", "property_plant_equipment"),
    ),
    ("m11_steady_gross_margin", 2, "Gross margin steady or rising for ten years.", ("gross_profit", "revenue")),
    (
        "m12_return_on_capital_employed",
        2,
        "Operating profit against the capital put in. Rank the pool. His fund averages about 30 percent.",
        ("operating_income", "total_assets", "current_liabilities"),
    ),
    (
        "m13_gross_margin_in_its_industry",
        2,
        "Gross profit against sales. Rank within each industry. His fund averages about 60 percent.",
        ("gross_profit", "revenue", "industry"),
    ),
    # 3 Earnings quality
    (
        "m14_cash_conversion",
        3,
        "Free cash flow against net profit over a year.",
        ("operating_cash_flow", "capex", "net_income"),
    ),
    (
        "m54_flattering_accounts",
        3,
        "Beneish's score of eight warning signs in the accounts. One is receivables growing faster than sales. "
        "Out above minus 1.78.",
        (
            "receivables",
            "revenue",
            "gross_profit",
            "current_assets",
            "property_plant_equipment",
            "total_assets",
            "depreciation_amortization",
            "selling_general_admin",
            "current_liabilities",
            "long_term_debt",
            "net_income",
            "operating_cash_flow",
        ),
    ),
    (
        "m15_owner_earnings",
        3,
        "Profit plus depreciation minus spending on equipment.",
        ("net_income", "depreciation_amortization", "capex"),
    ),
    (
        "m16_free_cash_flow",
        3,
        "Judge cash after equipment spending. Never profit before depreciation.",
        ("operating_cash_flow", "capex"),
    ),
    (
        "m17_inventory_against_sales",
        3,
        "Yearly growth of inventory against yearly growth of sales.",
        ("inventory", "revenue"),
    ),
    (
        "m53_profit_without_cash",
        3,
        "Net profit minus cash from operations as a share of assets. Out in the highest tenth of the pool.",
        ("net_income", "operating_cash_flow", "total_assets"),
    ),
    (
        "m55_growth_bought_with_deals",
        3,
        "Goodwill and other bought assets growing faster than sales over three years.",
        ("goodwill", "intangibles", "revenue"),
    ),
    (
        "m65_profit_outside_the_business",
        3,
        "Pretax profit minus operating profit after interest. As a share of pretax profit. "
        "Out when most profit comes from outside the business.",
        ("pretax_income", "operating_income", "interest_expense"),
    ),
    (
        "m66_restated_numbers",
        3,
        "Count past quarters a later filing changed by more than 5 percent. Net profit, sales and total assets against "
        "their first public version. More changes rank worse.",
        ("net_income", "revenue", "total_assets"),
    ),
    # 4 Growth record
    (
        "m18_ten_year_earnings_growth",
        4,
        "Three year average now against the three year average ten years ago.",
        ("net_income",),
    ),
    ("m19_earnings_growth_20_to_25", 4, "Yearly earnings growth in that range. Be wary above it.", ("net_income",)),
    (
        "m20_profitability_growth",
        4,
        "Change in gross profit against assets over five years.",
        ("gross_profit", "total_assets"),
    ),
    (
        "m57_three_years_of_fast_growth",
        4,
        "Earnings per share up at least 25 percent in each of the last three years.",
        ("eps_diluted",),
    ),
    # 5 Debt and safety
    (
        "m21_interest_covered_seven_times",
        5,
        "Seven year average of profit before interest and tax against interest. His own test for bonds.",
        ("operating_income", "interest_expense"),
    ),
    (
        "m22_net_debt_to_profit",
        5,
        "Debt minus cash against a year of operating profit. Ranked across the pool on each date.",
        ("current_debt", "long_term_debt", "cash", "operating_income"),
    ),
    (
        "m63_debt_outgrowing_income",
        5,
        "Growth of debt against growth of sales and operating profit over the same three years. Out when debt grows "
        "faster. Best when debt falls while sales still grow.",
        ("current_debt", "long_term_debt", "revenue", "operating_income"),
    ),
    (
        "m23_little_debt_and_high_cover",
        5,
        "Debt small next to yearly operating profit. Interest covered many times.",
        ("current_debt", "long_term_debt", "operating_income", "interest_expense"),
    ),
    (
        "m24_debt_to_profit",
        5,
        "Debt small next to yearly operating profit.",
        ("current_debt", "long_term_debt", "operating_income"),
    ),
    (
        "m25_downside_check",
        5,
        "Assets above all debts. Interest covered by operating profit.",
        ("total_assets", "total_liabilities", "operating_income", "interest_expense"),
    ),
    (
        "m26_low_debt_and_steady_profit",
        5,
        "Debt against assets low. Small profit swings over five years.",
        ("current_debt", "long_term_debt", "total_assets", "net_income"),
    ),
    ("m27_interest_cover", 5, "Operating profit against interest paid.", ("operating_income", "interest_expense")),
    (
        "m28_current_ratio_in_its_industry",
        5,
        "Current assets against current liabilities. Ranked within the industry on each date.",
        ("current_assets", "current_liabilities", "industry"),
    ),
    (
        "m29_tangible_net_worth",
        5,
        "Total assets minus goodwill and intangibles minus all debts. Shows what a failure would leave.",
        ("total_assets", "goodwill", "intangibles", "total_liabilities"),
    ),
    (
        "m64_debt_due_against_cash",
        5,
        "Interest plus debt due within a year against cash from operations. Out above 1. A warning when it rises "
        "faster than the cash.",
        ("interest_expense", "current_debt", "operating_cash_flow"),
    ),
    # 6 Shares and payout
    (
        "m30_few_new_shares_or_debt",
        6,
        "Net new shares and new debt low over the year.",
        ("shares", "current_debt", "long_term_debt"),
    ),
    (
        "m31_cash_returned_every_year",
        6,
        "Dividends plus buybacks above zero in each year since 2009. Share count not rising.",
        ("dividends_paid", "buybacks", "shares"),
    ),
    (
        "m32_falling_share_count",
        6,
        "Shares outstanding lower than a year ago. Judge the count and not the cash spent.",
        ("shares",),
    ),
    (
        "m33_never_raises_money",
        6,
        "No new shares and no rise in debt to fund the business.",
        ("shares", "current_debt", "long_term_debt"),
    ),
    ("m34_buybacks_below_worth", 6, "Buybacks only while the price is below value.", ("buybacks", "price")),
    # 7 Earnings trend
    (
        "m56_quarterly_earnings_jump",
        7,
        "Earnings per share at least 25 percent above the same quarter last year.",
        ("eps_diluted",),
    ),
    (
        "m58_growth_speeding_up",
        7,
        "Sales growth and earnings growth both above the quarter before. Each is growth over the same quarter last year.",
        ("revenue", "net_income"),
    ),
    (
        "m59_earnings_surprise",
        7,
        "Earnings per share against the same quarter last year. Scaled by its usual swing over two years. "
        "Top fifth of the pool.",
        ("eps_diluted",),
    ),
    # 8 Spinoffs
    ("m35_new_spinoffs", 8, "Companies newly spun off. Dated by their registration filing.", ("filings",)),
    # 9 Price against value
    (
        "m36_earnings_yield",
        9,
        "Operating profit against the price of the whole company with its debt.",
        ("operating_income", "cash", "current_debt", "long_term_debt", "shares", "price"),
    ),
    (
        "m37_cheap_first_then_quality",
        9,
        "Rank on earnings yield. Within the cheapest tenth keep the half with the best return on capital. "
        "The order Quantitative Value found.",
        (
            "operating_income",
            "cash",
            "current_debt",
            "long_term_debt",
            "shares",
            "current_assets",
            "current_liabilities",
            "property_plant_equipment",
            "price",
        ),
    ),
    (
        "m38_price_to_average_profit",
        9,
        "Price against several years of average profit.",
        ("net_income", "shares", "price"),
    ),
    (
        "m39_cheaper_half_on_profit",
        9,
        "Price of the whole company against operating profit. Ranked on each date. "
        "His 15 times was the Dow's own level then.",
        ("operating_income", "cash", "current_debt", "long_term_debt", "shares", "price"),
    ),
    (
        "m40_net_net_with_profit",
        9,
        "Add his own guard. No loss in the last year. Expect very few names.",
        ("current_assets", "total_liabilities", "net_income", "shares", "price"),
    ),
    (
        "m41_cheap_against_its_own_past",
        9,
        "Price against five years of average profit. Cheapest against its own past.",
        ("net_income", "shares", "price"),
    ),
    (
        "m42_value_added_per_kept_dollar",
        9,
        "Rise in market value against profit kept over five years.",
        ("net_income", "dividends_paid", "shares", "price"),
    ),
    (
        "m43_price_to_earnings_over_growth",
        9,
        "Price to earnings divided by past earnings growth at 1 or lower. Half is very good.",
        ("eps_diluted", "price"),
    ),
    (
        "m44_net_cash_floor",
        9,
        "Cash minus long-term debt per share against the price.",
        ("cash", "long_term_debt", "shares", "price"),
    ),
    (
        "m45_net_net_with_cash",
        9,
        "Add his own guard. Cash from operations above zero. Expect very few names.",
        ("current_assets", "total_liabilities", "operating_cash_flow", "shares", "price"),
    ),
    ("m46_margin_of_safety", 9, "Price well below what the business earns.", ("operating_income", "shares", "price")),
    (
        "m47_cheap_on_three_measures",
        9,
        "Rank on price against operating profit, free cash flow and book value. Average the three ranks.",
        (
            "operating_income",
            "operating_cash_flow",
            "capex",
            "equity",
            "cash",
            "current_debt",
            "long_term_debt",
            "shares",
            "price",
        ),
    ),
    (
        "m48_free_cash_flow_yield",
        9,
        "Free cash flow against the price of the whole company.",
        ("operating_cash_flow", "capex", "cash", "current_debt", "long_term_debt", "shares", "price"),
    ),
    # 10 Price winners
    ("m49_price_momentum", 10, "Return over the past year skipping the last month.", ("price",)),
    (
        "m60_near_a_new_high",
        10,
        "Price against its highest close of the past year. Rank every stock and buy the nearest.",
        ("price",),
    ),
    ("m52_strength_against_its_industry", 10, "Return against its industry's return.", ("price", "industry")),
    # 11 Price fallers
    ("m50_sound_biggest_fallers", 11, "Sound companies whose price fell most over the year.", ("price",)),
    ("m51_bought_after_a_crash", 11, "Sound companies whose price fell most in a crash.", ("price",)),
    # 12 Trading volume
    (
        "m61_heavy_volume_at_a_new_high",
        12,
        "The price sets a new high for the year. That day's volume is at least 50 percent above its 50 day average.",
        ("price", "volume"),
    ),
    (
        "m62_up_against_down_volume",
        12,
        "Volume on rising days against volume on falling days over the last 50 days. Above one passes.",
        ("price", "volume"),
    ),
]

# When to build each model: 1 Now, 2 Next, 3 With prices, 4 Later. Our reading from Kevin's Great Stock Pickers page,
# where each model's rows carried it until 2 December 2026 (version 26), and his to change. Priorities 1 and 2 run on
# the filings he holds today, 3 and 4 need daily prices. Inside a cohort the list runs by priority, then by number
PRIORITIES = {
    1: ("Now", "Build first: the lead model of its idea, on the filings you hold today."),
    2: ("Next", "Build after the first, on the filings you hold today."),
    3: ("With prices", "Build first once daily prices arrive."),
    4: ("Later", "Build last, once prices arrive."),
}

# Each model's priority, by table
PRIORITY = {
    "m01_no_cash_burn": 1,
    "m02_ten_years_of_profit": 1,
    "m03_steady_profit": 2,
    "m04_steady_sales_and_free_cash": 2,
    "m05_return_on_capital": 1,
    "m06_gross_profit_to_assets": 1,
    "m07_return_above_20_for_ten_years": 2,
    "m08_return_on_kept_profit": 2,
    "m09_light_capital_needs": 2,
    "m10_lasting_return_on_capital": 2,
    "m11_steady_gross_margin": 2,
    "m12_return_on_capital_employed": 2,
    "m13_gross_margin_in_its_industry": 2,
    "m14_cash_conversion": 1,
    "m54_flattering_accounts": 1,
    "m15_owner_earnings": 2,
    "m16_free_cash_flow": 2,
    "m17_inventory_against_sales": 2,
    "m53_profit_without_cash": 2,
    "m55_growth_bought_with_deals": 2,
    "m65_profit_outside_the_business": 2,
    "m66_restated_numbers": 2,
    "m18_ten_year_earnings_growth": 2,
    "m19_earnings_growth_20_to_25": 2,
    "m20_profitability_growth": 2,
    "m57_three_years_of_fast_growth": 2,
    "m21_interest_covered_seven_times": 1,
    "m22_net_debt_to_profit": 1,
    "m63_debt_outgrowing_income": 1,
    "m23_little_debt_and_high_cover": 2,
    "m24_debt_to_profit": 2,
    "m25_downside_check": 2,
    "m26_low_debt_and_steady_profit": 2,
    "m27_interest_cover": 2,
    "m28_current_ratio_in_its_industry": 2,
    "m29_tangible_net_worth": 2,
    "m64_debt_due_against_cash": 2,
    "m30_few_new_shares_or_debt": 1,
    "m31_cash_returned_every_year": 2,
    "m32_falling_share_count": 2,
    "m33_never_raises_money": 2,
    "m34_buybacks_below_worth": 4,
    "m56_quarterly_earnings_jump": 1,
    "m58_growth_speeding_up": 2,
    "m59_earnings_surprise": 2,
    "m35_new_spinoffs": 2,
    "m36_earnings_yield": 3,
    "m37_cheap_first_then_quality": 3,
    "m38_price_to_average_profit": 4,
    "m39_cheaper_half_on_profit": 4,
    "m40_net_net_with_profit": 4,
    "m41_cheap_against_its_own_past": 4,
    "m42_value_added_per_kept_dollar": 4,
    "m43_price_to_earnings_over_growth": 4,
    "m44_net_cash_floor": 4,
    "m45_net_net_with_cash": 4,
    "m46_margin_of_safety": 4,
    "m47_cheap_on_three_measures": 4,
    "m48_free_cash_flow_yield": 4,
    "m49_price_momentum": 3,
    "m60_near_a_new_high": 3,
    "m52_strength_against_its_industry": 4,
    "m50_sound_biggest_fallers": 4,
    "m51_bought_after_a_crash": 4,
    "m61_heavy_volume_at_a_new_high": 3,
    "m62_up_against_down_volume": 4,
}

# Who came up with each model: (investor, type of investing, their rule in plain words, not a quote), by table. From Kevin's
# Great Stock Pickers page, where each rule carried them until 2 December 2026 (version 26). Where the model measures
# the rule another way, what it computes says how. Six models come from two investors whose rules compute the same thing
WHO = {
    "m01_no_cash_burn": (("Klarman", "Deep value", "The business must not burn cash."),),
    "m02_ten_years_of_profit": (("Graham", "Deep value", "Profit in every one of the last ten years."),),
    "m03_steady_profit": (("Buffett", "Quality value", "Steady profit. No turnarounds."),),
    "m04_steady_sales_and_free_cash": (("Ackman", "Activist", "Steady sales and free cash every year."),),
    "m05_return_on_capital": (("Greenblatt", "Quant value", "High return on capital."),),
    "m06_gross_profit_to_assets": (("Asness", "Factor investing", "High gross profit against total assets."),),
    "m07_return_above_20_for_ten_years": (
        ("Buffett", "Quality value", "Return on equity above 20 percent for ten years."),
    ),
    "m08_return_on_kept_profit": (("Buffett", "Quality value", "Kept profit must earn its keep."),),
    "m09_light_capital_needs": (("Buffett", "Quality value", "Avoid heavy capital businesses like airlines."),),
    "m10_lasting_return_on_capital": (
        ("Ackman", "Activist", "High returns on capital that last."),
        ("Hohn", "Quality growth", "Barriers to entry show as high returns for years."),
    ),
    "m11_steady_gross_margin": (("Hohn", "Quality growth", "Raises prices above inflation."),),
    "m12_return_on_capital_employed": (("Smith", "Quality growth", "High return on capital employed."),),
    "m13_gross_margin_in_its_industry": (("Smith", "Quality growth", "High gross margin."),),
    "m14_cash_conversion": (("Smith", "Quality growth", "Cash conversion near 100 percent."),),
    "m54_flattering_accounts": (
        ("Chanos", "Accounting red flags", "Stay away when the accounts flatter the business."),
    ),
    "m15_owner_earnings": (("Buffett", "Quality value", "Judge owner earnings. Not reported profit."),),
    "m16_free_cash_flow": (("Klarman", "Deep value", "Spending on equipment is a real cost."),),
    "m17_inventory_against_sales": (
        ("Lynch", "Growth at a reasonable price", "Inventory must not grow faster than sales."),
    ),
    "m53_profit_without_cash": (("Chanos", "Accounting red flags", "Profit must show up as cash."),),
    "m55_growth_bought_with_deals": (("Chanos", "Accounting red flags", "Distrust growth bought with deals."),),
    "m65_profit_outside_the_business": (
        (
            "Dalio",
            "Global macro",
            "Separate the profit from the core business from speculative gains and losses on price changes.",
        ),
    ),
    "m66_restated_numbers": (
        ("Dalio", "Global macro", "He walked away from Chinese companies with shaky accounting and weak controls."),
    ),
    "m18_ten_year_earnings_growth": (("Graham", "Deep value", "Earnings per share up a third in ten years."),),
    "m19_earnings_growth_20_to_25": (
        ("Lynch", "Growth at a reasonable price", "Earnings growth of 20 to 25 percent."),
    ),
    "m20_profitability_growth": (("Asness", "Factor investing", "Profits growing over five years."),),
    "m57_three_years_of_fast_growth": (("O’Neil", "Growth momentum", "Three years of fast earnings growth."),),
    "m21_interest_covered_seven_times": (("Graham", "Deep value", "Long-term debt below working capital."),),
    "m22_net_debt_to_profit": (("Lynch", "Growth at a reasonable price", "Debt a quarter of capital or less."),),
    "m63_debt_outgrowing_income": (
        ("Dalio", "Global macro", "Debts rose much faster than the incomes borrowers needed to repay them."),
    ),
    "m23_little_debt_and_high_cover": (("Buffett", "Quality value", "Little or no debt."),),
    "m24_debt_to_profit": (("Ackman", "Activist", "Little debt."),),
    "m25_downside_check": (("Tepper", "Distressed", "Check the downside first."),),
    "m26_low_debt_and_steady_profit": (("Asness", "Factor investing", "Low debt and steady profits."),),
    "m27_interest_cover": (("Smith", "Quality growth", "Interest covered many times."),),
    "m28_current_ratio_in_its_industry": (
        ("Graham", "Deep value", "Current assets at least twice current liabilities."),
    ),
    "m29_tangible_net_worth": (("Klarman", "Deep value", "Tangible assets over goodwill."),),
    "m64_debt_due_against_cash": (
        ("Dalio", "Global macro", "His depression gauge: the cost of servicing debt outpacing cash flows."),
    ),
    "m30_few_new_shares_or_debt": (("Asness", "Factor investing", "Few new shares or new debt."),),
    "m31_cash_returned_every_year": (("Graham", "Deep value", "A dividend every year for twenty years."),),
    "m32_falling_share_count": (("Lynch", "Growth at a reasonable price", "Buybacks are a good sign."),),
    "m33_never_raises_money": (("Ackman", "Activist", "Never needs to raise money."),),
    "m34_buybacks_below_worth": (("Abel", "Quality value", "Buy back shares only below their worth."),),
    "m56_quarterly_earnings_jump": (("O’Neil", "Growth momentum", "Quarterly earnings up at least a quarter."),),
    "m58_growth_speeding_up": (("Driehaus", "Growth momentum", "Growth that is speeding up."),),
    "m59_earnings_surprise": (
        ("Driehaus", "Growth momentum", "Earnings above what analysts forecast."),
        ("Dalio", "Global macro", "Prices move on results against what people expected."),
    ),
    "m35_new_spinoffs": (
        ("Klarman", "Deep value", "Look at spinoffs in their first months."),
        ("Greenblatt", "Quant value", "Spinoffs and special events."),
    ),
    "m36_earnings_yield": (("Greenblatt", "Quant value", "High earnings yield."),),
    "m37_cheap_first_then_quality": (("Greenblatt", "Quant value", "Buy the best 20 to 30 on both ranks."),),
    "m38_price_to_average_profit": (("Keynes", "Concentrated value", "Buy what is cheap for its likely worth."),),
    "m39_cheaper_half_on_profit": (("Graham", "Deep value", "Price under 15 times profit and 1.5 times book."),),
    "m40_net_net_with_profit": (("Graham", "Deep value", "Bargains sell below current assets minus all debts."),),
    "m41_cheap_against_its_own_past": (("Templeton", "Contrarian value", "Pay the least for each dollar of profit."),),
    "m42_value_added_per_kept_dollar": (("Buffett", "Quality value", "Each dollar kept must add a dollar of value."),),
    "m43_price_to_earnings_over_growth": (
        ("Lynch", "Growth at a reasonable price", "Price to earnings at or below the growth rate."),
        ("Dalio", "Global macro", "What everyone believes is already in the price."),
    ),
    "m44_net_cash_floor": (("Lynch", "Growth at a reasonable price", "Net cash per share sets a floor."),),
    "m45_net_net_with_cash": (("Klarman", "Deep value", "Buy below current assets minus all debts."),),
    "m46_margin_of_safety": (("Li Lu", "Concentrated value", "Buy with a margin of safety."),),
    "m47_cheap_on_three_measures": (("Asness", "Factor investing", "Cheap against book value."),),
    "m48_free_cash_flow_yield": (("Smith", "Quality growth", "Don’t overpay."),),
    "m49_price_momentum": (
        ("Asness", "Factor investing", "Last year’s winners keep winning a while."),
        ("O’Neil", "Growth momentum", "A relative strength rating of 80 or more."),
    ),
    "m60_near_a_new_high": (
        ("O’Neil", "Growth momentum", "Buy as the price reaches a new high."),
        ("Driehaus", "Growth momentum", "Buy high and sell higher."),
    ),
    "m52_strength_against_its_industry": (("Cohen", "Short-term trading", "Judge a stock against its sector."),),
    "m50_sound_biggest_fallers": (("Templeton", "Contrarian value", "Buy at the point of greatest fear."),),
    "m51_bought_after_a_crash": (("Tepper", "Distressed", "Buy after the biggest falls."),),
    "m61_heavy_volume_at_a_new_high": (("O’Neil", "Growth momentum", "Heavy trading as the price breaks out."),),
    "m62_up_against_down_volume": (("O’Neil", "Growth momentum", "More trading on up days than on down days."),),
}

# The years of figures a model needs before it can score a company, where its rule names a span: a number of years,
# or the first year when the rule runs from a fixed year. m07's ten years are in its name; m18 compares a three year
# average with the one ten years earlier, so it needs thirteen. A rule of a year or less, or one that names no span,
# is not here
HISTORY = {
    "m02_ten_years_of_profit": 10,
    "m03_steady_profit": 10,
    "m07_return_above_20_for_ten_years": 10,
    "m08_return_on_kept_profit": 10,
    "m10_lasting_return_on_capital": 10,
    "m11_steady_gross_margin": 10,
    "m55_growth_bought_with_deals": 3,
    "m18_ten_year_earnings_growth": 13,
    "m20_profitability_growth": 5,
    "m57_three_years_of_fast_growth": 3,
    "m21_interest_covered_seven_times": 7,
    "m63_debt_outgrowing_income": 3,
    "m26_low_debt_and_steady_profit": 5,
    "m31_cash_returned_every_year": 2009,
    "m59_earnings_surprise": 2,
    "m41_cheap_against_its_own_past": 5,
    "m42_value_added_per_kept_dollar": 5,
}

# Each model's test, by table, written before it runs: what it must beat, its pass mark, its sealed years and its
# readout date. Kevin writes each one; none is written yet
TESTS = {}
