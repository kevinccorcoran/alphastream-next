"""clean.returns: each stock's return for each session it traded, with its splits and dividends, tied to its company.

A session's return runs from the stock's last bar before it, however many sessions back, to its own close. A split
between the two puts the earlier close in today's shares. A dividend whose ex-dividend day falls between them is added
to the close. A session with no bar has no row: nothing is filled in.

A split the price does not show is not applied, and its row says so: a large split with a price that barely moved is a
wrong listing, and applying it would make a gain or a loss that never happened. A jump with no split is kept as it is,
and its row says so too, to look at.

The company is the pool's member that held the ticker that day: by the pool's own ticker while listed, or else by the
old system's list of tickers, with the days each was listed. A stock that is no member has none. Each return is known
once Massive publishes the session's bars, at 8:15 PM in New York."""

import duckdb

COLUMNS = (
    "ticker varchar, day date, cik integer, prev_day date, close double, prev_close double, split double, "
    "dividend double, total_return double, public_at timestamptz, look varchar"
)
SHOWN = 1.5  # a split this large or more, either way, must move the price by this much, or it is not applied
JUMP = 3.0  # a price that moves this much or more, either way, with no split, is marked to look at
PUBLISHED = "20:15"  # when Massive publishes a session's bars, in New York
NO_SPLIT = "split the price does not show"
NO_SPLIT_JUMP = "jump with no split"


def _held(con: duckdb.DuckDBPyConnection) -> set[str]:
    return {
        f"{schema}.{name}"
        for schema, name in con.execute(
            "select schema_name, table_name from duckdb_tables() where database_name = current_database()"
        ).fetchall()
    }


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Build clean.returns from clean.bars, empty while the warehouse lacks the bars or Massive's lists."""
    held = _held(con)
    if not {"clean.bars", "clean.pool", "raw.massive_splits", "raw.massive_dividends"} <= held:
        con.execute(f"create or replace table clean.returns ({COLUMNS})")
        return
    old_splits = (
        "union all select ticker, execution_date, split_from, split_to, processed_at from raw.old_splits"
        if "raw.old_splits" in held
        else ""
    )
    old_dividends = (
        "union all select id, ticker, ex_dividend_date, cash_amount, currency, processed_at from raw.old_dividends"
        if "raw.old_dividends" in held
        else ""
    )
    old_tickers = (
        """union all
            select ticker, cik, coalesce(list_date, date '1900-01-01'),
                coalesce(timezone('America/New_York', delisted_utc)::date, date '9999-12-31'), 2
            from raw.old_tickers
            -- rule: Ties a ticker to a member by the old system's list when the pool's own ticker does not
            where cik in (select cik from clean.pool where in_pool)"""
        if "raw.old_tickers" in held
        else ""
    )
    con.execute(f"""
        create or replace table clean.returns as
        with splits as (
            select ticker, execution_date as day, arg_max(split_to / split_from, fetched_at) as ratio
            from (
                select ticker, execution_date, split_from, split_to, fetched_at from raw.massive_splits
                {old_splits}
            )
            -- rule: Takes each split's newest ratio, from Massive's list or the old system's
            where split_from > 0 and split_to > 0
            group by ticker, execution_date
        ),
        dividends as (
            select ticker, day, sum(cash_amount) as cash
            from (
                select distinct ticker, ex_dividend_date as day, cash_amount
                from (
                    select * from (
                        select id, ticker, ex_dividend_date, cash_amount, currency, fetched_at
                        from raw.massive_dividends
                        {old_dividends}
                    )
                    -- rule: Takes each dividend's newest version
                    qualify row_number() over (partition by id order by fetched_at desc) = 1
                )
                -- rule: Counts dividends paid in dollars only, and one listed twice on a day once
                where currency = 'USD' and cash_amount > 0
            )
            group by ticker, day
        ),
        pairs as (
            select ticker, day, close,
                -- rule: Runs each return from the stock's last bar before, however many sessions back
                lag(day) over (partition by ticker order by day) as prev_day,
                lag(close) over (partition by ticker order by day) as prev_close
            from clean.bars
        ),
        between_bars as (
            select p.ticker, p.day, product(s.ratio) as ratio
            from pairs p
            -- rule: Applies each split after the last bar, up to the session's own day
            join splits s on s.ticker = p.ticker and s.day > p.prev_day and s.day <= p.day
            group by p.ticker, p.day
        ),
        paid as (
            select p.ticker, p.day, sum(d.cash) as cash
            from pairs p
            -- rule: Adds each dividend going ex after the last bar, up to the session's own day
            join dividends d on d.ticker = p.ticker and d.day > p.prev_day and d.day <= p.day
            group by p.ticker, p.day
        ),
        moved as (
            select p.*, b.ratio, coalesce(c.cash, 0) as dividend,
                -- rule: Leaves out a large split the price does not show
                coalesce(
                    b.ratio is not null
                    and abs(ln(b.ratio)) >= ln({SHOWN})
                    and p.prev_close > 0 and p.close > 0
                    and abs(ln(p.prev_close / p.close)) < ln({SHOWN}),
                    false
                ) as not_shown
            from pairs p
            left join between_bars b on b.ticker = p.ticker and b.day = p.day
            left join paid c on c.ticker = p.ticker and c.day = p.day
        ),
        members as (
            select ticker, cik, coalesce(listed_from, date '1900-01-01') as listed_from,
                coalesce(listed_until, date '9999-12-31') as listed_until, 1 as source
            from clean.pool
            -- rule: Ties a ticker to the pool's member that holds it, on the days it was listed
            where in_pool and ticker is not null
            {old_tickers}
        ),
        tied as (
            select m.ticker, m.day, arg_min(k.cik, k.source) as cik
            from moved m
            join members k on k.ticker = m.ticker and m.day between k.listed_from and k.listed_until
            group by m.ticker, m.day
        )
        select m.ticker, m.day, t.cik, m.prev_day, m.close, m.prev_close,
            case when m.not_shown then 1 else coalesce(m.ratio, 1) end as split,
            m.dividend,
            -- rule: Works out the return: the close and its dividend, over the last close in today's shares
            case when m.prev_close > 0
                then (m.close + m.dividend) * (case when m.not_shown then 1 else coalesce(m.ratio, 1) end)
                    / m.prev_close - 1
            end as total_return,
            -- rule: Counts each return known once Massive publishes the session's bars in New York
            timezone('America/New_York', m.day + time '{PUBLISHED}') as public_at,
            -- rule: Marks a split the price does not show, and a jump with no split, to look at
            case
                when m.not_shown then '{NO_SPLIT}'
                when m.ratio is null and m.prev_close > 0 and m.close > 0
                    and abs(ln(m.close / m.prev_close)) >= ln({JUMP}) then '{NO_SPLIT_JUMP}'
            end as look
        from moved m
        left join tied t on t.ticker = m.ticker and t.day = m.day""")
