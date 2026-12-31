"""Try a fix before it reaches production: compare the warehouse before and after it, cell by cell.

tools/try_fix.sh copies production into staging, keeps that copy as the before, rebuilds staging with a pull
request's code and calls this on the two copies. Both start from the same raw files, so every difference comes from
the fix, or from a tie. Each difference lands in one of four groups:
  ticket   a number in the columns the fix's tickets name, or a version of a quarter that held only such numbers,
           or any version of a quarter the fix added or removed whole with such numbers, or of one it added from
           figures that already stood in clean.quarter_values when a ticket names quarter_end, or a version that goes,
           in a quarter such numbers changed, because the version before it now holds what it brought: at its moment
           the after copy keeps every cell it had and fills only such numbers. The quarter's fiscal name may move with
           it when a ticket names it: every version of a quarter shares its name. Or a version that comes in such a
           quarter with every cell of the one before it, which changes nothing anyone reads. Or one of the SEC's names
           the build reads for such a number. Or, when a ticket names quarter_end, a rank whose quarter the fix moved
           or emptied, with all it read from that quarter. Or a row the fix adds, drops or changes in a list its
           tickets name, such as clean.subsidiaries, the members never ranked from a day on
  built    a ratio of a company the fix changed, from the quarter it changed to two years on: a ratio reads up to
           seven quarters back. Or a number the clean step works out from the ticket's, such as free cash flow. A
           quarter the fix changed is one whose ticket numbers changed in clean.quarter_values, or in
           clean.fundamentals alone, as when a check empties a wrong figure there. Or
           what a ratio row copies from its own version, such as its fiscal year, when that changed in the ticket.
           Or a rank from the first day one of the fix's subsidiaries leaves the ranks: the pool is smaller from then.
           Or a rank on a day the fix moved or emptied another company's quarter: that day's pool ranks differently
  tie      a quarter a rebuild may take either way, fix or no fix: one filing gives two single quarter figures for
           it, with different starts and values, and the build takes either. 336 in production on 2026-11-24
  outside  everything else. A fix that changes anything outside does more than its tickets say
A figure's twin in 2012 dollars, such as revenue_real, lands with its figure when both moved. One that moved alone is
outside: the prices it reads changed, which no ticket names.
Tables or columns only one side has are listed apart: a fix may add one, such as the list of bad figures it found.
And 20 changed figures, picked at random, each with a link to its filing, to check by eye against the statement as
printed. The fix reads the filing's tagged numbers, never the page as printed, so that is a fair test.

Run: python -m engine.trial <before> <after> --columns net_income,operating_cash_flow --out report.json"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import duckdb

# the tables the clean and features builds make, each named by columns that stay put when a version comes or goes
KEYS = {
    "clean.reported": ["cik", "concept", "accn", "period_start", "period_end", "public_at"],
    "clean.quarter_values": ["cik", "concept", "q_end", "public_at"],
    "clean.fundamentals": ["cik", "quarter_end", "public_at"],
    "clean.fundamentals_trailing": ["cik", "quarter_end", "public_at"],
    "features.ratios_as_known": ["cik", "quarter_end", "public_at"],
    "features.ranks": ["cik", "decision_date"],
    "clean.pool": ["cik"],
    "clean.subsidiaries": ["cik"],
    "clean.concepts": ["concept", "priority"],
    "clean.bars": ["ticker", "day"],
    "clean.prices": ["ticker", "day"],
}
LONG = {"clean.reported", "clean.quarter_values"}  # one number a row, named in its concept column
WIDE = "clean.fundamentals"  # one column per number
# built from clean.fundamentals: each follows the numbers it reads
BUILT = {"clean.fundamentals_trailing", "features.ratios_as_known"}
# each company's place in the pool on a date: one company's change moves every rank that day, so a change follows
# from any change in the ratios public by then, or in the pool, or in the subsidiaries the ranks leave out from a day on
RANKS = "features.ranks"
SUBSIDIARIES = "clean.subsidiaries"  # each one never ranked from its day on (since)
NUMBERED = {"version"}  # each version's number in turn: one taken away renumbers the rest, so it is not compared
QUARTER_NAME = {"fiscal_year", "fiscal_quarter"}  # a quarter's own name, the same at each of its versions
FOUND = {"clean.bad_figures", "clean.faulty_records"}  # what the checks found: listed, never outside
# the SEC's names the build reads for each number: a name for one of the ticket's numbers is the ticket's own change
NAMES = "clean.concepts"
# the numbers clean.fundamentals works out from others (clean.py): a change in one follows its inputs
DERIVED = {
    "free_cash_flow": ["operating_cash_flow", "capex"],
    "gross_profit": ["revenue", "cost_of_revenue"],
    "cost_of_revenue": ["revenue", "gross_profit"],
    "operating_expenses": ["revenue", "cost_of_revenue", "gross_profit", "operating_income"],
    # the balance sheet's bottom line, which is its total assets, less its equity
    "total_liabilities": ["total_assets", "equity"],
}
# each money figure's twin in 2012 dollars beside it in clean.fundamentals (clean.py): it moves with its figure, and
# on its own only when the prices it reads change
TWIN = "_real"
LAYERS = ("clean", "features", "predictions", "backtest")  # what a build makes. Raw stays as received
REACH_DAYS = 2 * 366 + 45  # a ratio reads up to seven quarters back
SAME = 1e-9  # two numbers this close, for their size, are one: a sum may round differently from one run to the next
SAMPLE = 20
GROUPS = ("ticket", "built", "tie", "outside")
TIE_DAYS = (80, 100)  # a single quarter's length in days, for a copy whose figures do not count their quarters


def filing_url(cik: int, accn: str) -> str:
    """The filing's page on the SEC's site, which links its documents."""
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/{accn}-index.htm"


def _figure(column: str, columns: list[str]) -> str:
    """The figure a twin in 2012 dollars belongs to, or the column itself when it is no twin."""
    figure = column.removesuffix(TWIN)
    return figure if figure != column and figure in columns else column


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _tables(con: duckdb.DuckDBPyConnection, db: str) -> dict[str, dict[str, str]]:
    """Each table of the layers a build makes, with its columns and their types."""
    out: dict[str, dict[str, str]] = {}
    for table, column, kind in con.execute(
        """select c.schema_name || '.' || c.table_name, c.column_name, c.data_type
           from duckdb_columns() c join duckdb_tables() t using (database_name, schema_name, table_name)
           where c.database_name = ? and c.schema_name in (select unnest(?::varchar[]))
           order by c.schema_name, c.table_name, c.column_index""",
        [db, list(LAYERS)],
    ).fetchall():
        out.setdefault(table, {})[column] = kind
    return out


def _differs(column: str, kind: str, b: str | None = None, a: str | None = None) -> str:
    """True when the before and after of a column differ: numbers by more than rounding, the rest at all. Each side is
    the paired table's column unless given."""
    b, a = b or _q(column + "__b"), a or _q(column + "__a")
    if kind in ("DOUBLE", "FLOAT", "REAL") or kind.startswith("DECIMAL"):
        return f"({b} is distinct from {a} and not coalesce(abs({b} - {a}) <= {SAME} * greatest(abs({b}), abs({a})), false))"
    return f"({b} is distinct from {a})"


def _pair(con: duckdb.DuckDBPyConnection, table: str, key: list[str], types: dict[str, str]) -> tuple[str, list[str]]:
    """The rows only one side has, paired by key: temp table d_<table> with each column's before and after, and
    whether the row was there before (had) and after (has). Rows the same both sides are left
    out, and so are rows that differ only by rounding."""
    name = "d_" + table.replace(".", "_")
    columns = [c for c in types if c not in NUMBERED]
    rest = [c for c in columns if c not in key]
    pick = ", ".join(_q(c) for c in columns)
    for side, first, second in (("o", "b", "a"), ("n", "a", "b")):
        con.execute(
            f"create or replace temp table {name}_{side} as "
            f"select {pick} from {first}.{table} except all select {pick} from {second}.{table}"
        )
    keys = ", ".join(f"coalesce(o.{_q(k)}, n.{_q(k)}) as {_q(k)}" for k in key)
    sides = ", ".join(f"o.{_q(c)} as {_q(c + '__b')}, n.{_q(c)} as {_q(c + '__a')}" for c in rest)
    on = " and ".join(f"o.{_q(k)} is not distinct from n.{_q(k)}" for k in key)
    any_differs = " or ".join(_differs(c, types[c]) for c in rest) or "false"
    con.execute(f"""
        create or replace temp table {name} as
        select * from (
            select {keys}{", " + sides if sides else ""}, o.had is not null as had, n.has is not null as has
            from (select *, true as had from {name}_o) o full join (select *, true as has from {name}_n) n on {on})
        where not (had and has) or {any_differs}""")
    return name, rest


def _what(name: str) -> str:
    return f"case when {name}.had and {name}.has then 'changed' when {name}.had then 'removed' else 'added' end"


def compare(
    before: Path, after: Path, columns: list[str], seed: str = "", memory: str = "2GB", spill: Path | None = None
) -> dict:
    """Every difference between the two copies, grouped, and a sample of changed figures to check by eye."""
    # a share of the Mac, which runs Docker beside it. Past its memory DuckDB writes to disk instead of failing
    con = duckdb.connect(
        config={"threads": 2, "memory_limit": memory, **({"temp_directory": str(spill)} if spill else {})}
    )
    con.execute(f"attach '{before}' as b (read_only)")
    con.execute(f"attach '{after}' as a (read_only)")
    con.execute("create temp table ticket as select unnest(?::varchar[]) as c", [columns])
    was, now = _tables(con, "b"), _tables(con, "a")
    both = [t for t in now if t in was]
    report: dict = {
        "columns": columns,
        "changes": [],
        "tables_new": [{"table": t, "rows": _count(con, "a", t)} for t in now if t not in was],
        "tables_gone": [{"table": t, "rows": _count(con, "b", t)} for t in was if t not in now],
        "columns_new": [{"table": t, "column": c} for t in both for c in now[t] if c not in was[t]],
        "columns_gone": [{"table": t, "column": c} for t in both for c in was[t] if c not in now[t]],
        "sample": [],
    }
    common = {t: {c: k for c, k in now[t].items() if c in was[t]} for t in both}
    paired: dict[str, tuple[str, list[str]]] = {}
    for table in [t for t in KEYS if t in common]:
        paired[table] = _pair(con, table, KEYS[table], common[table])
    changes = report["changes"]

    # the quarters a rebuild may take either way: two single quarter figures for one quarter in one filing
    ties = "create temp table ties (cik integer, concept varchar, q_end date)"
    if "clean.reported" in common:
        single = (
            "nq = 1"
            if "nq" in common["clean.reported"]
            else f"date_diff('day', period_start, period_end) between {TIE_DAYS[0]} and {TIE_DAYS[1]}"
        )
        ties = f"""create temp table ties as select distinct cik, concept, period_end as q_end from b.clean.reported
                   where {single}
                   group by cik, concept, period_end, accn
                   having count(distinct period_start) > 1 and count(distinct val) > 1"""
    con.execute(ties)

    def tied(d: str, concepts: str, end: str) -> str:
        return (
            f"exists (select 1 from ties t where t.cik = {d}.cik and t.concept in ({concepts}) and t.q_end = {d}.{end})"
        )

    # numbers one a row: in the ticket when their concept is one of its columns
    for table in [t for t in LONG if t in paired]:
        d, _ = paired[table]
        end = "q_end" if table == "clean.quarter_values" else "period_end"
        changes += _rows(
            con,
            f"""select case when concept in (select c from ticket) then 'ticket'
                            when {tied(d, f"{d}.concept", end)} then 'tie' else 'outside' end,
                       concept, {_what(d)}, count(*) from {d} group by all""",
            table,
        )
    if NAMES in paired:
        d, _ = paired[NAMES]
        changes += _rows(
            con,
            f"""select case when concept in (select c from ticket) then 'ticket' else 'outside' end,
                       concept, {_what(d)}, count(*) from {d} group by all""",
            NAMES,
        )
    if "clean.quarter_values" not in paired:  # nothing to place the ticket's numbers by: every version is outside
        con.execute(
            "create temp table d_clean_quarter_values (cik integer, concept varchar, q_end date, public_at timestamptz)"
        )
    # what the ticket's numbers touched: each company and quarter, for the versions and the ratios built from them
    con.execute(
        "create temp table touched as select distinct cik, q_end from d_clean_quarter_values where concept in (select c from ticket)"
    )
    # the versions whose own columns the ticket names changed: a ratio row copies some of them, such as its fiscal year
    con.execute("create temp table ticket_versions (cik integer, quarter_end date, public_at timestamptz)")

    if WIDE in paired:
        d, rest = paired[WIDE]
        # a number of the ticket's that changed in clean.fundamentals alone, such as a wrong figure a check emptied
        # there (faulty.py), touches its quarter too: what is worked out from it and the ratios that read it follow
        named = [c for c in rest if c in columns]
        if named:
            con.execute(
                f"insert into touched select distinct cik, quarter_end from {d} "
                f"where had and has and ({' or '.join(_differs(c, common[WIDE][c]) for c in named)}) "
                "except select cik, q_end from touched"
            )
        same_quarter = f"exists (select 1 from touched t where t.cik = {d}.cik and t.q_end = {d}.quarter_end)"
        for column in rest:
            figure = _figure(column, rest)
            from_ticket = set(DERIVED.get(figure, [])) & set(columns)
            group = (
                "'ticket'"
                if figure in columns
                else f"case {f'when {same_quarter} then ' + repr('built') if from_ticket else ''} "
                f"when {tied(d, ', '.join(map(repr, [figure, *DERIVED.get(figure, [])])), 'quarter_end')} "
                "then 'tie' else 'outside' end"
            )
            if figure != column and column not in columns:
                group = f"case when {_differs(figure, common[WIDE][figure])} then {group} else 'outside' end"
            changes += _rows(
                con,
                f"""select {group}, '{column}', 'changed', count(*) from {d}
                    where had and has and {_differs(column, common[WIDE][column])} group by all""",
                WIDE,
            )
        mine = [c for c in rest if c in columns or _figure(c, rest) in columns]
        if mine:
            con.execute(
                f"insert into ticket_versions select cik, quarter_end, public_at from {d} "
                f"where had and has and ({' or '.join(_differs(c, common[WIDE][c]) for c in mine)})"
            )
        # the quarters only one side has: the fix added or removed them whole
        con.execute(
            f"""create temp table whole as
                (select distinct cik, quarter_end from a.{WIDE} except select distinct cik, quarter_end from b.{WIDE})
                union all
                (select distinct cik, quarter_end from b.{WIDE} except select distinct cik, quarter_end from a.{WIDE})"""
        )

        # a quarter the fix adds is the ticket's when it names quarter_end, though no number under it changed: its
        # figures stood in clean.quarter_values with no row to show them. A quarter that goes that way stays outside
        if "quarter_end" in columns:
            con.execute(
                f"""insert into touched
                    select distinct cik, quarter_end from a.{WIDE}
                    except select distinct cik, quarter_end from b.{WIDE}
                    except select cik, q_end from touched"""
            )

        # the versions that go while the after copy, at their moment, keeps every cell they had and fills only the
        # ticket's numbers: the version before each now holds what it brought, as when the fix fills that earlier
        # version from an earlier report. A version that changes no cell is dropped, so it goes. The quarter's name is
        # no cell of the version's: when a ticket names it, it moves at every version at once
        def same(c: str, side: str) -> str:
            return "not " + _differs(c, common[WIDE][c], b=f"{d}.{_q(c + side)}", a=f"av.{_q(c)}")

        def kept(c: str) -> str:
            if c in QUARTER_NAME and c in columns:
                return "true"
            figure = _figure(c, rest)
            fills = figure in columns or bool(set(DERIVED.get(figure, [])) & set(columns))
            return f"({d}.{_q(c + '__b')} is null or {same(c, '__b')})" if fills else same(c, "__b")

        # and the versions that come with every cell of the version before them, as when the build keeps the moment a
        # wrong figure was filed and leaves the figure out
        con.execute(
            f"""create temp table repeats as select {d}.cik, {d}.quarter_end, {d}.public_at from {d}
                asof join a.{WIDE} av on {d}.cik = av.cik and {d}.quarter_end = av.quarter_end
                    and {d}.public_at >= av.public_at
                where {d}.had and not {d}.has and {" and ".join(kept(c) for c in rest) or "true"}
                union all
                select {d}.cik, {d}.quarter_end, {d}.public_at from {d}
                asof join a.{WIDE} av on {d}.cik = av.cik and {d}.quarter_end = av.quarter_end
                    and {d}.public_at > av.public_at
                where {d}.has and not {d}.had and {" and ".join(same(c, "__a") for c in rest) or "true"}"""
        )
        # a version that comes or goes: in the ticket when only the ticket's numbers changed at that moment, or when
        # its whole quarter came or went with the ticket's numbers, a later report's version of it too. Or when it
        # goes or comes as a repeat of the version before it, in a quarter the ticket's numbers touched
        changes += _rows(
            con,
            f"""with qv as (select cik, q_end, public_at, bool_and(concept in (select c from ticket)) as only_ticket
                           from d_clean_quarter_values group by all)
                select case when qv.only_ticket then 'ticket'
                            when exists (select 1 from whole w where w.cik = {d}.cik and w.quarter_end = {d}.quarter_end)
                                 and exists (select 1 from touched t where t.cik = {d}.cik and t.q_end = {d}.quarter_end)
                            then 'ticket'
                            when exists (select 1 from repeats r where r.cik = {d}.cik and r.quarter_end = {d}.quarter_end
                                                                   and r.public_at = {d}.public_at)
                                 and exists (select 1 from touched t where t.cik = {d}.cik and t.q_end = {d}.quarter_end)
                            then 'ticket'
                            when exists (select 1 from ties t where t.cik = {d}.cik and t.q_end = {d}.quarter_end)
                            then 'tie' else 'outside' end,
                       '(whole version)', {_what(d)}, count(*)
                from {d} left join qv on {d}.cik = qv.cik and {d}.quarter_end = qv.q_end and {d}.public_at = qv.public_at
                where not ({d}.had and {d}.has) group by all""",
            WIDE,
        )
    for table in [t for t in sorted(BUILT) if t in paired]:
        d, rest = paired[table]
        near = """exists (select 1 from {t} t where t.cik = {d}.cik
                  and {d}.quarter_end between t.q_end and t.q_end + interval {days} day)"""
        group = (
            f"case when {near.format(t='touched', d=d, days=REACH_DAYS)} then 'built' "
            f"when exists (select 1 from ticket_versions v where v.cik = {d}.cik and v.quarter_end = {d}.quarter_end "
            f"and v.public_at = {d}.public_at) then 'built' "
            f"when {near.format(t='ties', d=d, days=REACH_DAYS)} then 'tie' else 'outside' end"
        )
        for column in rest:
            changes += _rows(
                con,
                f"""select {group}, '{column}', 'changed', count(*)
                    from {d} where had and has and {_differs(column, common[table][column])} group by all""",
                table,
            )
        changes += _rows(
            con,
            f"select {group}, '(whole row)', {_what(d)}, count(*) from {d} where not (had and has) group by all",
            table,
        )
    if RANKS in paired:
        d, rest = paired[RANKS]
        pool_moved = (
            "clean.pool" in paired and con.execute(f"select count(*) from {paired['clean.pool'][0]}").fetchone()[0]
        )
        first = None
        if "features.ratios_as_known" in paired:
            first = con.execute(
                f"select min(timezone('America/New_York', public_at))::date from {paired['features.ratios_as_known'][0]}"
            ).fetchone()[0]
        # the first day a subsidiary the fix listed, dropped or moved leaves the ranks or comes back: from then on
        # each date's pool differs by that company, so every rank that day may move
        left = None
        if SUBSIDIARIES in paired:
            s = paired[SUBSIDIARIES][0]
            left = con.execute(f"select least(min(since__b), min(since__a)) from {s}").fetchone()[0]
        elif SUBSIDIARIES in now or SUBSIDIARIES in was:  # a list only one side has: each one in it counts
            side = "a" if SUBSIDIARIES in now else "b"
            left = con.execute(f"select min(since) from {side}.{SUBSIDIARIES}").fetchone()[0]
        days = [f"{d}.decision_date >= date '{day}'" for day in (first, left) if day]
        reach = "true" if pool_moved else (" or ".join(days) or "false")
        # a ticket that names quarter_end changes which quarter a rank reads: a rank whose quarter moved or emptied is
        # the ticket's own change, with all it read from that quarter, and every rank that day may move with it
        moved = "false"
        if "quarter_end" in columns and "quarter_end" in rest:
            moved = f"({d}.had and {d}.has and {d}.quarter_end__b is distinct from {d}.quarter_end__a)"
            con.execute(
                f"create or replace temp table moved_days as select distinct decision_date from {d} where {moved}"
            )
            reach = f"({reach}) or {d}.decision_date in (select decision_date from moved_days)"
        group = f"case when {moved} then 'ticket' when {reach} then 'built' else 'outside' end"
        for column in rest:
            changes += _rows(
                con,
                f"""select {group}, '{column}', 'changed', count(*)
                    from {d} where had and has and {_differs(column, common[RANKS][column])} group by all""",
                RANKS,
            )
        changes += _rows(
            con,
            f"select {group}, '(whole row)', {_what(d)}, count(*) from {d} where not (had and has) group by all",
            RANKS,
        )
    for table in [t for t in paired if t not in LONG and t not in (WIDE, RANKS, NAMES) and t not in BUILT]:
        d, _ = paired[table]
        # a list the tickets name, such as the members never ranked: each row the fix adds, drops or changes is its own
        group = "ticket" if table in columns else "outside"
        changes += _rows(con, f"select '{group}', '(whole row)', {_what(d)}, count(*) from {d} group by all", table)
    # tables with no key written down: whole rows, counted both ways
    for table in [t for t in common if t not in KEYS]:
        pick = ", ".join(_q(c) for c in common[table] if c not in NUMBERED)
        gone, came = (
            con.execute(
                f"select count(*) from (select {pick} from {x}.{table} except all select {pick} from {y}.{table})"
            ).fetchone()[0]
            for x, y in (("b", "a"), ("a", "b"))
        )
        group = "found" if table in FOUND else "outside"
        for what, n in (("removed", gone), ("added", came)):
            if n:
                changes.append({"table": table, "column": "(whole row)", "what": what, "group": group, "n": n})

    report["totals"] = {g: sum(c["n"] for c in changes if c["group"] == g) for g in GROUPS}
    report["sample"] = _sample(con, paired, seed, pool="clean.pool" in now)
    return report


def _count(con: duckdb.DuckDBPyConnection, db: str, table: str) -> int:
    return con.execute(f"select count(*) from {db}.{table}").fetchone()[0]


def _rows(con: duckdb.DuckDBPyConnection, sql: str, table: str) -> list[dict]:
    return [
        {"table": table, "column": column, "what": what, "group": group, "n": n}
        for group, column, what, n in con.execute(sql).fetchall()
        if n
    ]


def _sample(con: duckdb.DuckDBPyConnection, paired: dict, seed: str, pool: bool = True) -> list[dict]:
    """Up to 20 of the ticket's changed figures as each report gave them, picked at random but the same for the same
    fix, each with its filing. clean.reported holds each figure as filed, with the filing it came from."""
    if "clean.reported" not in paired:
        return []
    d, _ = paired["clean.reported"]
    rows = con.execute(
        f"""select {d}.cik, coalesce({"p.name" if pool else "null"}, {d}.cik::varchar), concept, period_start,
                   period_end, accn, coalesce(form__a, form__b), val__b, val__a, {_what(d)}
            from {d} {"left join a.clean.pool p on p.cik = " + d + ".cik" if pool else ""}
            where concept in (select c from ticket)
            order by hash({d}.cik, concept, accn, period_start, period_end, ?::varchar), accn
            limit {SAMPLE}""",
        [seed],
    ).fetchall()
    return [
        {
            "cik": cik,
            "company": company,
            "column": concept,
            "from": str(start) if start else None,
            "to": str(end),
            "accn": accn,
            "form": form,
            "before": before,
            "after": after,
            "what": what,
            "url": filing_url(cik, accn),
        }
        for cik, company, concept, start, end, accn, form, before, after, what in rows
    ]


def write(report: dict, out: Path) -> None:
    """Save the report whole: the dashboard never reads half a file."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(report, indent=1, default=str))
    os.replace(tmp, out)


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(prog="python -m engine.trial", description=__doc__.splitlines()[0])
    ask.add_argument("before", type=Path)
    ask.add_argument("after", type=Path)
    ask.add_argument(
        "--columns",
        default="",
        help="the columns the fix's tickets name, or a list such as clean.subsidiaries, by commas",
    )
    ask.add_argument("--pr", type=int)
    ask.add_argument("--sha", default="")
    ask.add_argument("--out", type=Path, required=True)
    args = ask.parse_args(argv)
    columns = [c.strip() for c in args.columns.split(",") if c.strip()]
    started = datetime.now(UTC)
    report = compare(args.before, args.after, columns, seed=args.sha, spill=args.out.parent / ".spill")
    after = args.after.stat()
    report.update(
        pr=args.pr,
        sha=args.sha,
        started_at=started.isoformat(timespec="seconds"),
        finished_at=datetime.now(UTC).isoformat(timespec="seconds"),
        after_file={"inode": after.st_ino, "mtime_ns": after.st_mtime_ns},  # staging changed since, if these differ
    )
    write(report, args.out)
    print(f"trial: {report['totals']} -> {args.out}", flush=True)
    return 0


def ready(report: dict | None, sha: str, after: Path) -> str | None:
    """Why a tried fix may not go to production, in words, or None when it may. Its trial must have tried exactly
    this code, on the staging copy still there, and changed nothing outside the tickets' columns. The hour does not
    matter: a fix that is ready goes by day too (tools/merge_deploy.sh)."""
    if not report:
        return "it has not been tried"
    if report.get("sha") != sha:
        return "its pull request has new code since the try"
    try:
        copy = after.stat()
    except OSError:
        return "staging's copy is gone"
    tried = report.get("after_file") or {}
    if (tried.get("inode"), tried.get("mtime_ns")) != (copy.st_ino, copy.st_mtime_ns):
        return "staging has changed since the try"
    if int((report.get("totals") or {}).get("outside", 0)):
        return "the try changed figures outside the tickets' columns"
    return None


def ready_main(argv: list[str]) -> int:
    """python -m engine.trial ready <report> <sha> <staging copy>: says why not and fails, or passes in silence."""
    report_file, sha, after = argv
    try:
        report = json.loads(Path(report_file).read_text())
    except (OSError, ValueError):
        report = None
    why = ready(report, sha, Path(after))
    if why:
        print(why, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(ready_main(sys.argv[2:]) if sys.argv[1:2] == ["ready"] else main())
