"""report.ratios_latest: the ratios worked out from each quarter's newest numbers, with their years back.

A later correction of an earlier quarter shows here, where features.ratios_as_known keeps it out of every row that went
public before it."""

import duckdb

from ..features import RATIOS, twelve_months


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        create or replace view report.ratios_latest as
        with twelve_months as ({twelve_months("report.fundamentals_latest", as_known=False, extra="v.years_ago,")})
        select cik, name, ticker, type, industry, years_ago, quarter_end, fiscal_year, fiscal_quarter, version,
               public_at,
               {RATIOS}
        from twelve_months""")
