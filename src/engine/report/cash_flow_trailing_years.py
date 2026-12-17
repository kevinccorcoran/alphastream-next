"""report.cash_flow_trailing_years: the cash flow statement's numbers of each company's trailing years."""

import duckdb

from .fundamentals_trailing_years import split

# The cash flow statement's numbers, in the order the view shows them
NUMBERS = [
    "operating_cash_flow",
    "depreciation_amortization",
    "stock_compensation",
    "capex",
    "investing_cash_flow",
    "financing_cash_flow",
    "dividends_paid",
    "buybacks",
    "free_cash_flow",
]


def build(con: duckdb.DuckDBPyConnection) -> None:
    split(con, "cash_flow", NUMBERS)
