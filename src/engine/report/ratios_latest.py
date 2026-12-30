"""report.ratios_latest: the ratios worked out from each quarter's newest numbers, with their years back.

A later correction of an earlier quarter shows here, where features.ratios_as_known keeps it out of every row that went
public before it. Size and growth are in August 2012 dollars only, as in the other report views. The other ratios
divide two figures as filed, which report.fundamentals_latest does not show, so this reads the quarters themselves."""

import duckdb

from ..features import RATIOS, twelve_months
from .fundamentals_latest import newest

# Size and growth in the dollars of their day, each beside its twin in 2012 dollars in features.ratios_as_known
AS_FILED = ["ttm_revenue", "ttm_net_income", "revenue_growth", "ttm_revenue_growth"]


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        create or replace view report.ratios_latest as
        with twelve_months as ({twelve_months(f"({newest(leave_out=[])})", as_known=False, extra="v.years_ago,")}),
        ratios as (
            select cik, name, ticker, type, industry, years_ago, quarter_end, fiscal_year, fiscal_quarter, version,
                   public_at,
                   {RATIOS}
            from twelve_months
        )
        -- rule: Shows size and growth in 2012 dollars only
        select * exclude ({", ".join(AS_FILED)})
        from ratios""")
