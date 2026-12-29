"""report.income_statement_trailing_years: the income statement's numbers of each company's trailing years."""

import duckdb

from .fundamentals_trailing_years import split

# The income statement's numbers, in the order the view shows them
NUMBERS = [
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
]


def build(con: duckdb.DuckDBPyConnection) -> None:
    split(con, "income_statement", NUMBERS)
