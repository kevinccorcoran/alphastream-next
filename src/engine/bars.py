"""clean.bars: each stock's bar for each session, as traded. Massive's daily bars from their first session on, and before
them the old system's copy, put back as traded.

The old system's bars were adjusted for every split up to the day it fetched them. Each is put back as traded: its
prices multiplied, and its volume divided, by each split after its day up to that day. Where both hold a session, they
are compared: the share of closes that agree to the cent and of volumes that agree to within half a percent proves the
putting back. The build stops when too few closes agree: a split put back wrong moves every price. The volumes' share is
only said: a big stock's volume differs by trades reported late, so it would stop a build that holds only big stocks,
such as dev's. On 2026-12-22, 99.88% of closes and 99.55% of volumes agreed.
What is left is Massive's own: a split its list gives that its adjusted bars never applied, and trades reported after
the old system fetched the session.

The tickers are as each source gives them. clean.returns ties each one to its company, by day."""

from datetime import date

import duckdb

COLUMNS = (
    "ticker varchar, day date, open double, high double, low double, close double, volume double, source varchar, "
    "fetched_at timestamptz"
)
OLD = {"old_bars", "old_delisted_bars", "old_splits"}  # the old system's copy, and the splits to put it back with
CENT = 0.01  # a close this close to Massive's agrees
VOLUME_SHARE = 0.005  # a volume this close to Massive's, as a share of it, agrees
CLOSES_AGREE = 0.995  # the share of the sessions both hold whose closes must agree, or the build stops
OVERNIGHT_FROM = date(2026, 12, 7)  # Massive's volume counts the overnight session from this session on
SMALLEST_NORMAL = 2.2250738585072014e-308  # below this, a positive double is an integer's raw bits read as one


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Build clean.bars, empty while the warehouse lacks Massive's bars, and Massive's alone while it lacks the old
    system's copy."""
    held = {
        name
        for (name,) in con.execute(
            "select table_name from duckdb_tables() where database_name = current_database() and schema_name = 'raw'"
        ).fetchall()
    }
    if not {"massive_daily", "massive_splits"} <= held:
        con.execute(f"create or replace table clean.bars ({COLUMNS})")
        return
    if not OLD <= held:
        con.execute(
            "create or replace temp table old_traded (ticker varchar, day date, open double, high double, "
            "low double, close double, volume double, fetched_at timestamptz)"
        )
    else:
        _old_traded(con)
    _bars(con)
    _compare(con)


def _old_traded(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        create or replace temp table old_traded as   -- the old system's bars, put back as traded
        with splits as (
            select ticker, execution_date, arg_max(split_to / split_from, fetched_at) as ratio
            from (
                select ticker, execution_date, split_from, split_to, fetched_at from raw.massive_splits
                union all
                select ticker, execution_date, split_from, split_to, processed_at from raw.old_splits
            )
            -- rule: Takes each split's newest ratio, from Massive's list or the old system's
            where split_from > 0 and split_to > 0
            group by ticker, execution_date
        ),
        old as (
            select ticker, date as day, open, high, low, close, volume,
                -- rule: Reads the old system's fetch time on Amsterdam's clock, the one it ran on
                timezone('Europe/Amsterdam', processed_at) as fetched_at,
                1 as list
            from raw.old_bars
            union all
            select ticker, date, open, high, low, close, volume, timezone('Europe/Amsterdam', processed_at), 2
            from raw.old_delisted_bars
        ),
        kept as (
            select * from old
            -- rule: Keeps stocks on trading days only: never crypto, never a weekend
            where ticker not like 'X:%' and isodow(day) <= 5
                -- rule: Leaves out a bar fetched before the next day in New York: it may predate the close
                and timezone('America/New_York', fetched_at)::date > day
            -- rule: Takes a session in both of the old system's lists from its list of listed stocks
            qualify row_number() over (partition by ticker, day order by list) = 1
        ),
        factors as (
            select k.ticker, k.day, product(s.ratio) as factor
            from kept k
            join splits s on s.ticker = k.ticker
                -- rule: Each split after a bar's day, up to its fetch day in New York, was applied to it
                and s.execution_date > k.day
                and s.execution_date <= timezone('America/New_York', k.fetched_at)::date
            group by k.ticker, k.day
        )
        select k.ticker, k.day,
            -- rule: Puts each price back as traded: multiplied by those splits
            k.open * coalesce(f.factor, 1) as open,
            k.high * coalesce(f.factor, 1) as high,
            k.low * coalesce(f.factor, 1) as low,
            k.close * coalesce(f.factor, 1) as close,
            -- rule: Reads a volume stored as raw bits as its integer, then divides it by those splits
            case when k.volume > 0 and k.volume < {SMALLEST_NORMAL!r} then k.volume * 2 ^ 537 * 2 ^ 537 else k.volume end
                / coalesce(f.factor, 1) as volume,
            k.fetched_at
        from kept k
        left join factors f on f.ticker = k.ticker and f.day = k.day""")


def _bars(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
        create or replace table clean.bars as
        with feed as (
            -- rule: Takes each bar's newest version from Massive's daily bars
            select ticker, day,
                arg_max({'open': open, 'high': high, 'low': low, 'close': close, 'volume': volume}, fetched_at) as bar,
                max(fetched_at) as fetched_at
            from raw.massive_daily
            group by ticker, day
        )
        select ticker, day, bar.open, bar.high, bar.low, bar.close, bar.volume, 'massive' as source, fetched_at
        from feed
        union all
        select ticker, day, open, high, low, close, volume, 'old system', fetched_at
        from old_traded o
        -- rule: Takes a session from the old system's copy only when Massive's daily bars lack it
        where not exists (select 1 from feed f where f.ticker = o.ticker and f.day = o.day)""")


def _compare(con: duckdb.DuckDBPyConnection) -> None:
    """Compare the old system's bars, put back as traded, with Massive's on each session both hold. Stops the build
    when too few closes agree: the putting back is then wrong. The volumes' share is only said."""
    shared, closes, counted, volumes = con.execute(
        """
        select count(*),
            count(*) filter (where abs(o.close - b.close) <= $cent),
            count(*) filter (where b.day < $overnight),
            count(*) filter (where b.day < $overnight and abs(o.volume - b.volume) <= $share * b.volume)
        from old_traded o
        join clean.bars b on b.ticker = o.ticker and b.day = o.day and b.source = 'massive'""",
        {"cent": CENT, "overnight": OVERNIGHT_FROM, "share": VOLUME_SHARE},
    ).fetchone()
    if not shared:
        return
    print(
        f"bars: of {shared:,} sessions both hold, {closes / shared:.2%} of the closes agree"
        + (f" and {volumes / counted:.2%} of the volumes" if counted else ""),
        flush=True,
    )
    if closes < CLOSES_AGREE * shared:
        raise RuntimeError(
            f"The old system's bars, put back as traded, agree with Massive's on too few sessions: "
            f"{closes:,} of {shared:,} closes (at least {CLOSES_AGREE:.1%}). The splits the old bars are put back "
            "with may be wrong"
        )
