"""report.balance_sheet_trailing_years: the balance sheet's numbers of each company's trailing years."""

import duckdb

from .fundamentals_trailing_years import split

# The balance sheet's numbers, in the order the view shows them
NUMBERS = [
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
]


def build(con: duckdb.DuckDBPyConnection) -> None:
    split(con, "balance_sheet", NUMBERS)
