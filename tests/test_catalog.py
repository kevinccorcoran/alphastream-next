import re

import duckdb
import pytest

from engine import (
    catalog,
    checks,
    clean,
    config,
    defects,
    features,
    jobs,
    massive,
    old_prices,
    pool,
    price_index,
    report,
    sec,
    targets,
)

RULE = re.compile(r"^(?P<indent> *)-- rule: (?P<rule>.+?)\s*$")  # a rule in plain words, on a line of its own


@pytest.fixture
def con():
    """Every raw table and an empty pool: what the clean and features builds read."""
    con = duckdb.connect()
    con.execute("create schema raw")
    for table, columns in sec.TABLES.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute(f"create table raw.price_index ({price_index.TABLE})")
    for table, columns in {**massive.TABLES, **old_prices.TABLES}.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    return con


def _ran(con, build) -> list[str]:
    """The statements the build runs, in order, as a job logs them."""
    con.execute("call enable_logging('QueryLog')")
    build()
    ran = [
        m
        for (m,) in con.execute(
            "select message from duckdb_logs() where type = 'QueryLog' order by timestamp, context_id"
        ).fetchall()
    ]
    con.execute("call disable_logging()")
    con.execute("call truncate_duckdb_logs()")
    return ran


def _read_by(con, build) -> dict[str, set[str]]:
    """What each table the build makes reads, from the statements it runs. A temp table stands for what it was made
    from."""
    return catalog.made(con, _ran(con, build))[0]


def _steps(con) -> dict[str, list[str]]:
    """What each saved statement behind each table made, in order."""
    found = con.execute("select name, list(made order by step) from main.steps group by name").fetchall()
    return dict(found)


def _rules(sql: str) -> list[tuple[str, list[str]]]:
    """Each rule a statement states, with the code under it: the lines up to a blank line, the next rule, or the end of
    its block, where a line starts further left than the rule. The Map tab's Details view reads them the same way."""
    lines = sql.splitlines()
    found = []
    for i, line in enumerate(lines):
        rule = RULE.match(line)
        if rule:
            code = []
            for below in lines[i + 1 :]:
                if not below.strip() or RULE.match(below) or len(below) - len(below.lstrip()) < len(rule["indent"]):
                    break
                code.append(below.strip())
            found.append((rule["rule"], code))
    return found


def _held(con) -> tuple[set[str], set[str]]:
    """The tables and the views the warehouse holds, outside the map's own schema."""
    tables = con.execute(
        "select schema_name || '.' || table_name from duckdb_tables() where schema_name <> 'main'"
    ).fetchall()
    views = con.execute(
        "select schema_name || '.' || view_name from duckdb_views() where not internal and schema_name <> 'main'"
    ).fetchall()
    return {n for (n,) in tables}, {n for (n,) in views}


def test_each_table_is_built_from_what_the_map_says(con):
    made = _read_by(con, lambda: (clean.build(con), features.build(con), defects.save(con)))
    _, views = _held(con)
    tables = {name: read for name, read in made.items() if name not in views}
    # the defects box is built from the tables whose rows it keeps: the other tables a problem's where reads only pick
    # them (Problem.reads)
    kept = {p.table for p in defects.PROBLEMS.values()}
    picked = {name for p in defects.PROBLEMS.values() for name in p.reads}
    assert tables[defects.BEFORE] == kept | picked  # what the wheres read is named on the Map tab's Details view
    tables[defects.BEFORE] = kept
    assert tables == {name: set(catalog.BUILT_FROM[name]) for name in tables}
    # every table the builds make, and no other: the raw tables and the pool are made elsewhere
    assert set(tables) == {n for n in catalog.BUILT_FROM if not n.startswith("raw.")} - {"clean.pool"}


# The clean layer's first boxes, the only ones built from the SEC's raw tables (clean._first_boxes), with the pool and
# its subsidiaries, which are decided from the SEC's lists. And the one raw table each later box may read besides
FIRST = {"clean.pool", "clean.subsidiaries", "clean.filings", "clean.added_figures", "clean.eps_as_filed"}
LATER_RAW = {
    "clean.bad_figures": {"raw.sec_page_lines"},  # the printed pages' lines, which settle a sign
    "clean.fundamentals": {"raw.price_index", "raw.sec_companies"},  # old dollars, and today's names
    "defects.before": {"raw.sec_filings"},  # a problem's rows kept as they were
}


def test_only_the_first_boxes_read_the_sec_s_raw_tables():
    """So a fix can never again make a later box read the SEC's files itself, as the fixes up to 2026-12-28 did:
    the map drew an arrow from each raw table to each box that read it, across the whole map."""
    for name, read in catalog.BUILT_FROM.items():
        if name.startswith("raw.") or name in FIRST:
            continue
        raw = {s for s in read if s.startswith("raw.")}
        assert raw <= LATER_RAW.get(name, set()), f"{name} reads {sorted(raw)}: read them in a first box"


def test_the_pool_is_decided_from_what_the_map_says(con):
    made = _read_by(
        con, lambda: pool.save(con, pool.decide(con, "raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"))
    )
    assert made["clean.pool"] == set(catalog.BUILT_FROM["clean.pool"])


def test_every_table_and_view_has_its_entries_and_none_is_left_over(con):
    clean.build(con)
    features.build(con)
    report.build(con)
    defects.save(con)
    tables, views = _held(con)
    assert set(catalog.BUILT_FROM) == tables  # a new table needs its sources written down, an empty list if none
    assert set(catalog.ABOUT) == tables | views  # and everything says what it holds
    assert set(catalog.LAYERS) == {name.split(".")[0] for name in tables | views}
    assert set(catalog.KEYS) <= tables and {link[0] for link in catalog.LINKS} <= tables


def test_the_map_is_saved_into_the_warehouse(con):
    clean.build(con)
    features.build(con)
    report.build(con)
    defects.save(con)
    catalog.save(con)
    keys = {name: (key, n) for name, key, n in con.execute("select * from main.keys").fetchall()}
    assert keys == {name: (key, 0) for name, key in catalog.KEYS.items()}  # every key is there, and holds
    links = con.execute("select name, columns, refers_to, refers_columns from main.links").fetchall()
    assert links == [tuple(link) for link in catalog.LINKS]
    assert dict(con.execute("select * from main.layers").fetchall()) == catalog.LAYERS
    lineage = dict(con.execute("select name, list(source order by source) from main.lineage group by name").fetchall())
    assert lineage["features.ratios_as_known"] == ["clean.fundamentals"]
    assert lineage["raw.sec_facts"] == [None]  # on the map, and nothing in the warehouse feeds it
    # a view's sources come from its own SQL
    assert lineage["report.income_statement_trailing_years"] == ["report.fundamentals_trailing_years"]
    assert lineage["raw.price_index"] == [None]
    assert "raw.price_index" in lineage["clean.fundamentals"]  # each figure's twin in today's dollars
    assert lineage["report.fundamentals_trailing_years"] == ["raw.price_index", "report.fundamentals_latest"]
    assert lineage["report.ratios_latest"] == ["report.fundamentals_latest"]  # the newest numbers
    tables, views = _held(con)
    assert set(lineage) == tables | views
    # each description is the table's or view's own comment, so every tool that opens the copy shows it
    said = dict(con.execute("select schema_name || '.' || table_name, comment from duckdb_tables()").fetchall())
    said |= dict(con.execute("select schema_name || '.' || view_name, comment from duckdb_views()").fetchall())
    assert {name: said[name] for name in catalog.ABOUT} == catalog.ABOUT


def test_every_save_counts_the_rows_that_repeat_each_key(con):
    con.execute("insert into raw.sec_daily values ('2026-11-02', 5, now()), ('2026-11-03', 7, now())")
    catalog.save(con)
    assert con.execute("select repeated from main.keys where name = 'raw.sec_daily'").fetchone() == (0,)
    con.execute("insert into raw.sec_daily values ('2026-11-03', 7, now()), ('2026-11-03', 7, now())")
    catalog.save(con)
    assert con.execute("select repeated from main.keys where name = 'raw.sec_daily'").fetchone() == (2,)


def test_a_table_not_built_yet_is_left_off_the_map(con):
    con.execute("drop table clean.pool")
    clean.build(con)
    catalog.save(con)
    names = {n for (n,) in con.execute("select name from main.lineage union all select name from main.keys").fetchall()}
    assert "clean.pool" not in names and "features.ratios_as_known" not in names
    assert "clean.fundamentals" in names
    assert not con.execute("select * from main.links where 'clean.pool' in (name, refers_to)").fetchall()


def test_a_table_with_no_entry_gets_no_row_so_the_map_tab_can_flag_it(con, capsys):
    con.execute("create table clean.surprise as select 1 as cik")
    catalog.save(con)
    assert not con.execute("select * from main.lineage where name = 'clean.surprise'").fetchall()
    assert "no entry for clean.surprise" in capsys.readouterr().out


def test_a_job_still_ends_with_its_copy_when_the_map_cannot_be_saved(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))

    def broken(con):
        raise ValueError("a view the parser cannot read")

    monkeypatch.setattr(catalog, "save", broken)
    jobs.run(lambda con: con.execute("create table t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select x from t").fetchone() == (42,)
    assert "map: not saved" in capsys.readouterr().out


def test_a_save_that_fails_halfway_leaves_the_old_map(con, monkeypatch):
    catalog.save(con)
    before = con.execute("select count(*) from main.keys").fetchone()
    monkeypatch.setitem(catalog.TABLES, "links", "not a column list (")
    with pytest.raises(duckdb.Error):
        catalog.save(con)
    assert con.execute("select count(*) from main.keys").fetchone() == before


def test_each_table_keeps_the_statements_that_made_it_with_the_temp_tables_behind_it(con):
    ran = _ran(con, lambda: (clean.build(con), features.build(con), report.build(con)))
    catalog.save(con, ran)
    steps = _steps(con)
    assert steps["clean.quarter_values"] == [
        # the first boxes as the later steps read them, under their old names: whether a report was a printed page,
        # which files no statement whole, and each report's own date, which says whether a quarter's own report filed
        # its cash flow
        "page_figures",
        "report_dates",
        # each average share count as its own year's reports gave it, read from each filing's readings (#120)
        "accepted",
        "facts",
        "read_candidates",
        "read_parts",
        "read_beside",
        "read_trust",
        "read_nearby",
        "read_apart",
        "read_candidates",  # a later pass's: each pass reads a share of the companies
        "eps_unread",
        "read_states",
        "reported_all",
        "turned",
        "own_year_counts",
        "flows",
        "durations",
        "quarters",
        "flow_events",
        "flow_pairs",
        "revenue_below_zero",
        "clean.quarter_values",
        # then the old report pages fill its blanks: their counts beside the filings', the quarters worked out again
        # with them, and the versions taken from them. Their own checks are saved in clean.bad_figures first
        "filed_counts",
        "own_year_counts",
        "page_counts",
        "own_year_counts",
        "page_quarters",
        "filed_firsts",  # when a filing first gives each figure: a page's figure, or one it is worked out from, ends
        "page_values",
        "clean.quarter_values",
    ]
    assert steps["features.ratios_as_known"] == ["twelve_months", "features.ratios_as_known"]
    assert steps["clean.concepts"] == ["clean.concepts", "clean.concepts"]  # made, then its names put in
    # a view's own statement too: the SQL the warehouse keeps for it has lost the comments that hold its rules
    assert steps["report.fundamentals_latest"] == ["report.fundamentals_latest"]
    sql = con.execute(
        "select sql from main.steps where name = 'features.ratios_as_known' order by step desc limit 1"
    ).fetchone()
    assert "as gross_margin" in sql[0]  # the statement itself, as it ran


def test_every_table_and_view_the_builds_make_says_its_rules_in_plain_words_beside_their_code(con):
    def build():
        pool.save(con, pool.decide(con, "raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"))
        clean.build(con)
        features.build(con)
        report.build(con)
        defects.save(con)

    catalog.save(con, _ran(con, build))
    rules: dict[str, list[tuple[str, list[str]]]] = {}
    for name, sql in con.execute("select name, sql from main.steps order by name, step").fetchall():
        rules.setdefault(name, []).extend(_rules(sql))
    tables, views = _held(con)
    assert set(rules) == {name for name in tables | views if not name.startswith("raw.")}  # views too
    for name, said in rules.items():
        assert said, f"{name} states no rule"
        for rule, code in said:
            assert code, f"{name}: no code under '{rule}'"
            assert rule[0].isupper() and len(rule) <= 90, f"{name}: '{rule}' is not one short sentence"
    assert ("Keeps annual and quarterly reports, with when each went public") in dict(rules["clean.reported"])
    assert dict(rules["clean.reported"])["Keeps a number only when it changed"] == [
        "qualify val is distinct from lag(val) over (partition by cik, concept, period_start, period_end "
        "order by public_at, accn)"
    ]  # the lines under the rule, up to the end of its block
    worked_out = dict(rules["clean.fundamentals"])[
        "Works out gross profit when not filed: revenue minus cost of revenue"
    ]
    assert worked_out == ["coalesce(gross_profit.val, revenue.val - cost_of_revenue.val) as gross_profit,"]


def test_a_job_that_only_adds_rows_keeps_the_steps_that_made_the_table(con):
    make = "create or replace table raw.sec_daily (day date, companies integer, fetched_at timestamptz)"
    add = "insert into raw.sec_daily select current_date, 1, now()"
    catalog.save(con, [make, add])
    catalog.save(con, ["create table if not exists raw.sec_daily (day date)", add, add])
    assert _steps(con)["raw.sec_daily"] == ["raw.sec_daily", "raw.sec_daily"]  # each statement once
    catalog.save(con, [make])  # made anew: what came before no longer counts
    assert _steps(con)["raw.sec_daily"] == ["raw.sec_daily"]


def test_a_table_no_job_touched_keeps_its_steps_and_when_they_were_written(con):
    clean.build(con)
    catalog.save(con, ["create or replace table clean.pool as select * from raw.sec_companies"])
    before = con.execute("select * from main.steps").fetchall()
    catalog.save(con, ["insert into raw.sec_daily select current_date, 1, now()"])
    assert [row for row in con.execute("select * from main.steps").fetchall() if row[0] == "clean.pool"] == before
    con.execute("drop table clean.pool")
    catalog.save(con)
    assert "clean.pool" not in _steps(con)  # a table the warehouse no longer holds loses its steps


def test_a_job_saves_the_statements_it_ran(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))
    jobs.run(lambda con: con.execute("create schema raw; create table raw.t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select name, made from main.steps").fetchall() == [("raw.t", "raw.t")]


def test_a_query_s_own_steps_are_not_sources():
    con = duckdb.connect()
    query = "with a as (select * from raw.x) select * from a join clean.y using (cik) where cik in (select cik from t)"
    assert catalog.sources(con, query) == {"raw.x", "clean.y", "t"}


def _filters(con) -> dict[str, list[tuple]]:
    """Each table's filters on the saved map, in order: the where in words, the value behind it, its file and the
    rows that break it."""
    found: dict[str, list[tuple]] = {}
    for name, *said in con.execute(
        "select name, condition, variable, value, set_in, broken from main.filters order by place"
    ).fetchall():
        found.setdefault(name, []).append(tuple(said))
    return found


def test_the_map_says_each_filter_as_a_where_on_its_table_with_the_value_behind_it(con):
    clean.build(con)
    catalog.save(con)
    said = _filters(con)
    assert set(said) == {*catalog.LOADED, "clean.pool", "clean.reported", "clean.fundamentals"}
    for name in catalog.LOADED:  # production holds the pool's companies only, from its first tables on
        assert said[name] == [
            ("where company in pool, or files a report with one", "TICKERS_FULL", "POOL", "src/engine/targets.py", 0)
        ]
    assert said["clean.pool"] == [
        ("where type = ordinary", "POOL_TYPES", '("ordinary",)', "src/engine/targets.py", 0),
        ("where exchange = Nasdaq or NYSE, or delisted", "POOL_EXCHANGES", '("Nasdaq", "NYSE")', catalog.TARGETS, 0),
        (
            "where company is not one of the 17 that report in another currency",
            "POOL_OTHER_CURRENCY",
            "17 companies",
            catalog.TARGETS,
            0,
        ),
    ]
    assert [(where, variable) for where, variable, *_ in said["clean.reported"]] == [
        ("where number in our list", "CONCEPTS"),
        ("where form = 10-K, 10-Q, 10-K/A or 10-Q/A", "REPORT_FORMS"),
    ]
    assert said["clean.fundamentals"][0][:3] == ("where form = 10-K or 10-Q", "REPORT_FORMS", '("10-K", "10-Q")')
    applies = dict(con.execute("select variable, applies from main.filters").fetchall())
    assert "history is loaded again" in applies["POOL_TYPES"] and "next daily run" in applies["REPORT_FORMS"]


def test_the_ranks_say_their_first_month_as_a_filter_and_count_the_rows_before_it(con, monkeypatch):
    clean.build(con)
    features.build(con)
    catalog.save(con)
    said = _filters(con)
    assert said["features.ranks"][0] == (
        "where decision date is 2012-09-30 or later",
        "RANKS_FROM",
        '"2012-09-30"',
        catalog.TARGETS,
        0,
    )
    monkeypatch.setattr(targets, "RANKS_FROM", "2020-01-31")  # moved on in the code, not yet applied to the data
    con.execute("insert into features.ranks (cik, decision_date) values (1, '2015-01-31')")
    catalog.save(con)
    assert _filters(con)["features.ranks"][0][0] == "where decision date is 2020-01-31 or later"
    assert _filters(con)["features.ranks"][0][-1] == 1


def test_the_ranks_say_who_they_leave_out_and_count_a_rank_that_should_be_gone(con, monkeypatch):
    clean.build(con)
    features.build(con)
    catalog.save(con)
    said = _filters(con)["features.ranks"]
    assert said[1:] == [
        (
            "where company is not yet a subsidiary filing 50% of its reports with its parent",
            "SUBSIDIARY_SHARE",
            "0.5",
            catalog.TARGETS,
            0,
        ),
        (
            "where company is not 1125259, which reports another member's figures",
            "POOL_DUPLICATES",
            "{1125259: 815097}",
            catalog.TARGETS,
            0,
        ),
        (
            "where company is not one Kevin took out of the ranks: none listed",
            "RANKS_TAKEN_OUT",
            "0 companies",
            catalog.TARGETS,
            0,
        ),
    ]
    # a subsidiary from 2014-03-05: its rank of February 2014 is fine, the one a year on should be gone. And a member
    # listed as a duplicate in the code, not yet applied to the data
    con.execute("insert into clean.subsidiaries values (7, 8, '2014-03-05', ?)", [pool.SUBSIDIARY])
    con.execute(
        "insert into features.ranks (cik, decision_date) values (7, '2014-02-28'), (7, '2015-03-31'), (5, '2016-01-31')"
    )
    monkeypatch.setattr(targets, "POOL_DUPLICATES", {1125259: 815097, 5: 6})
    catalog.save(con)
    assert [broken for *_, broken in _filters(con)["features.ranks"]] == [0, 1, 1, 0]
    # a company Kevin took out of the ranks, listed in the code: any rank of it should be gone
    monkeypatch.setattr(targets, "RANKS_TAKEN_OUT", {5: "Faulty Co"})
    catalog.save(con)
    assert _filters(con)["features.ranks"][3][0] == (
        "where company is not one of the 1 Kevin took out, most of whose core figures are faulty"
    )
    assert _filters(con)["features.ranks"][3][-1] == 1
    monkeypatch.setattr(targets, "RANKS_TAKEN_OUT", {})
    catalog.save(con)
    assert _filters(con)["features.ranks"][3][0] == "where company is not one Kevin took out of the ranks: none listed"
    monkeypatch.setattr(targets, "POOL_DUPLICATES", {})  # none listed: the map still says the filter
    catalog.save(con)
    assert (
        _filters(con)["features.ranks"][2][0]
        == "where company is not one that reports another member's figures: none listed"
    )


def test_the_code_that_applies_a_filter_reads_its_value_from_targets(con, monkeypatch):
    monkeypatch.setattr(targets, "POOL_TYPES", ("ordinary", "reit"))
    monkeypatch.setattr(targets, "REPORT_FORMS", ("10-K",))
    decide = lambda: pool.decide(con, "raw.sec_companies", "raw.sec_filings", "raw.sec_tickers")  # noqa: E731
    code = "\n".join(_ran(con, lambda: (decide(), clean.build(con))))
    assert "type not in ('ordinary', 'reit')" in code  # the pool's rule
    assert "s.form in ('10-K', '10-K/A')" in code and "where form in ('10-K')" in code  # the clean layer's
    catalog.save(con)
    said = _filters(con)
    assert said["clean.pool"][0][:3] == ("where type = ordinary or reit", "POOL_TYPES", '("ordinary", "reit")')
    assert said["clean.reported"][1][0] == "where form = 10-K or 10-K/A"
    assert said["clean.fundamentals"][0][0] == "where form = 10-K"


def test_every_job_counts_the_rows_that_break_each_filter_and_says_so(con, capsys, monkeypatch):
    con.execute(
        """insert into clean.pool (cik, type, exchange, in_pool, reason) values
           (1, 'ordinary', 'NYSE', true, 'trades on Nasdaq or NYSE'),
           (2, 'reit', 'NYSE', true, 'trades on Nasdaq or NYSE'),
           (3, 'ordinary', 'OTC', true, 'trades on Nasdaq or NYSE'),
           (4, 'ordinary', null, true, 'delisted, once on an exchange'),
           (5, 'bank', 'NYSE', false, 'a bank, insurer or broker')"""
    )
    con.execute("insert into raw.sec_filings (cik, accession_number, form) values (1, 'a', '10-K'), (5, 'b', '10-K')")
    catalog.save(con)
    said = _filters(con)
    assert [broken for *_, broken in said["clean.pool"]] == [1, 1, 0]  # a REIT is in, and a member trades elsewhere
    assert said["raw.sec_filings"][0][-1] == 1  # a company outside the pool has a filing here
    assert said["raw.sec_companies"][0][-1] == 0
    out = capsys.readouterr().out
    assert "clean.pool (1 rows break 'where type = ordinary')" in out
    assert "raw.sec_filings (1 rows break 'where company in pool, or files a report with one')" in out
    # a member the code says reports in another currency: it should be out of the pool
    monkeypatch.setattr(targets, "POOL_OTHER_CURRENCY", {1: "Listed Co"})
    catalog.save(con)
    assert _filters(con)["clean.pool"][2][-1] == 1


def test_dev_s_filter_names_its_own_companies(con, monkeypatch):
    monkeypatch.setenv("ENGINE_ENV", "dev")
    monkeypatch.setattr(targets, "TICKERS_SUB", ["AAPL", 5])
    con.execute("insert into raw.sec_companies (cik, name, tickers) values (1, 'Apple', ['AAPL']), (5, 'Gone', [])")
    con.execute("insert into raw.sec_filings (cik, accession_number) values (1, 'a'), (9, 'b')")
    con.execute("insert into raw.massive_daily (ticker, day) values ('AAPL', '2026-12-18'), ('XYZ', '2026-12-18')")
    catalog.save(con)
    said = _filters(con)
    assert said["raw.sec_companies"] == [("where ticker = AAPL or 5", "TICKERS_SUB", '("AAPL", 5)', catalog.TARGETS, 0)]
    assert said["raw.sec_filings"][0][-1] == 1  # one company here is not on dev's list
    assert said["raw.massive_daily"] == [("where ticker = AAPL or 5", "TICKERS_SUB", '("AAPL", 5)', catalog.TARGETS, 1)]
    assert said["clean.pool"][0][0] == "where type = ordinary"  # the pool's own filters read the same everywhere


def test_a_list_too_long_for_a_line_names_its_first_three(con, monkeypatch, capsys):
    assert catalog._said(["A", "B", "C", "D", "E"]) == "A, B, C or 2 more"
    monkeypatch.setenv("ENGINE_ENV", "dev")
    monkeypatch.setattr(targets, "TICKERS_SUB", ["NOPE"])  # matches no company
    catalog.save(con)
    assert con.execute("select count(*) from main.filters").fetchone() == (0,)  # left out, and the map still saved
    assert con.execute("select count(*) from main.keys").fetchone()[0] > 0
    assert "the filters are left out" in capsys.readouterr().out


def test_each_job_saves_how_many_bad_figures_each_check_found_beside_the_build_before(con):
    def checks_saved():
        rows = con.execute("select kind, figures, companies, figures_before from main.checks").fetchall()
        return {kind: rest for kind, *rest in rows}

    catalog.save(con, _ran(con, lambda: clean.build(con)))
    assert checks_saved() == {kind: [0, 0, None] for kind in checks.KINDS}  # every kind, even with none found
    con.execute("insert into clean.bad_figures (cik, concept, kind) values (1, 'net_income', 'wrong sign')")
    catalog.save(con, [])  # a job that did not build them again
    assert checks_saved()["wrong sign"] == [1, 1, None]
    catalog.save(con, _ran(con, lambda: clean.build(con)))  # built again, and the figure is gone: a jump shows
    assert checks_saved()["wrong sign"] == [0, 0, 1]
    catalog.save(con, [])
    assert checks_saved()["wrong sign"] == [0, 0, 1]
