"""Each data problem's rows are kept once, as they were before its fix, and its ticket gets the before and after."""

import re
from datetime import date
from pathlib import Path

import duckdb
import pytest
from test_clean import _us_gaap, _warehouse

from engine import catalog, clean, config, defects, features, jobs

SQL = re.compile(r"```sql\n(.*?)\n```", re.S)  # each query a ticket's comment gives


@pytest.fixture
def toy(monkeypatch):
    """A warehouse with one table, and one problem in it: figures below zero."""
    con = duckdb.connect()
    con.execute("create schema clean")
    con.execute("create table clean.figures as select * from (values (1, 5), (2, -3), (3, -8)) t(cik, val)")
    problem = defects.Problem("A figure below zero.", "clean.figures", ("cik",), "val < 0")
    monkeypatch.setattr(defects, "PROBLEMS", {7: problem})
    return con


def kept(con, ticket):
    return con.execute(f"select cik, val from defects.before where ticket = {ticket} order by cik").fetchall()


def test_a_problem_s_rows_are_kept_as_they_were_before_its_fix(toy):
    assert defects.save(toy) == [7]
    assert kept(toy, 7) == [(2, -3), (3, -8)]
    assert toy.execute("select ticket, about, table_name, key_columns, rows_kept from defects.problems").fetchall() == [
        (7, "A figure below zero.", "clean.figures", ["cik"], 2)
    ]


def test_rows_once_kept_are_never_replaced(toy):
    defects.save(toy)
    toy.execute("update clean.figures set val = abs(val)")  # the fix
    assert defects.save(toy) == []  # kept already, so the before stays as it was
    assert kept(toy, 7) == [(2, -3), (3, -8)]


def test_a_problem_no_row_had_is_listed_so_later_rows_are_never_taken_for_its_before(toy):
    toy.execute("update clean.figures set val = abs(val)")  # gone before its fix went live
    assert defects.save(toy) == [7]
    toy.execute("insert into clean.figures values (4, -1)")  # a row that shows it after the fix
    assert defects.save(toy) == []
    assert kept(toy, 7) == []


def test_every_problem_s_rows_share_one_table_so_a_fix_adds_rows_and_never_a_table(toy, monkeypatch):
    toy.execute("create table clean.others as select * from (values (5, 'x', -2)) t(cik, label, amount)")
    monkeypatch.setitem(
        defects.PROBLEMS, 9, defects.Problem("An amount below zero.", "clean.others", ("cik",), "amount < 0")
    )
    assert defects.save(toy) == [7, 9]
    tables = toy.execute("select table_name from duckdb_tables() where schema_name = 'defects' order by 1").fetchall()
    assert tables == [("before",), ("problems",)]
    rows = "select ticket, cik, val, label, amount from defects.before order by ticket, cik"
    assert toy.execute(rows).fetchall() == [(7, 2, -3, None, None), (7, 3, -8, None, None), (9, 5, None, "x", -2)]


def test_a_table_a_fix_kept_its_rows_in_moves_in_unchanged_and_goes(toy):
    toy.execute("create schema defects")
    toy.execute("create table defects.t7_before as select * from clean.figures where val < 0")  # the way it was kept
    toy.execute("update clean.figures set val = abs(val)")  # its fix, live since
    assert defects.save(toy) == []  # moved, not kept anew
    assert kept(toy, 7) == [(2, -3), (3, -8)]
    assert toy.execute("select rows_kept from defects.problems where ticket = 7").fetchall() == [(2,)]
    assert not toy.execute("select * from duckdb_tables() where table_name = 't7_before'").fetchall()


def test_a_move_that_fails_leaves_the_old_table_as_it_was(toy, monkeypatch):
    toy.execute("create schema defects")
    toy.execute("create table defects.t7_before as select * from clean.figures where val < 0")
    monkeypatch.setitem(
        defects.PROBLEMS, 7, defects.Problem("A figure below zero.", "clean.figures", ("cik",), "val < 0")
    )
    real = toy.execute

    class Broken:  # the list refuses the problem, after its rows went in
        def execute(self, sql, *args):
            if sql.startswith("insert into defects.problems"):
                raise duckdb.Error("refused")
            return real(sql, *args)

    with pytest.raises(duckdb.Error):
        defects.save(Broken())
    assert toy.execute("select cik, val from defects.t7_before order by cik").fetchall() == [(2, -3), (3, -8)]
    assert toy.execute("select count(*) from defects.before").fetchone() == (0,)


def test_the_ticket_gets_both_counts_and_the_queries_for_before_and_after(toy):
    assert defects.report(toy, 7) is None  # nothing kept yet
    defects.save(toy)
    toy.execute("update clean.figures set val = abs(val)")
    text = defects.report(toy, 7)
    assert "**The problem:** A figure below zero." in text
    assert "2 rows of `clean.figures` had it" in text and "Now 0 rows have it" in text
    before, after, now = SQL.findall(text)
    assert sorted(toy.execute(before).fetchall()) == [(7, 2, -3), (7, 3, -8)]  # the problem as it was, marked
    assert sorted(toy.execute(after).fetchall()) == [(2, 3), (3, 8)]  # the same rows, fixed
    assert toy.execute(now).fetchall() == []


def test_the_report_job_prints_each_kept_problem_between_markers_for_the_merge_and_deploy(toy, monkeypatch, capsys):
    defects.save(toy)
    capsys.readouterr()  # what the save said
    monkeypatch.setattr(config, "connect_copy", lambda: toy)
    jobs.defects_report()
    out = capsys.readouterr().out
    assert out.startswith("<<<defect 7>>>\n## Before and after\n") and out.endswith("\n<<<end>>>\n")


def test_every_problem_reads_today_s_tables_and_names_its_rows_by_the_map_s_key(empty_warehouse):
    con = empty_warehouse
    clean.build(con)
    features.build(con)
    assert defects.save(con) == list(defects.PROBLEMS)
    for ticket, problem in defects.PROBLEMS.items():
        assert problem.key == tuple(catalog.KEYS[problem.table]), f"#{ticket}: its rows are named by the map's key"
        assert problem.about[:1].isupper() and problem.about.endswith("."), f"#{ticket}: one plain sentence"
        for query in SQL.findall(defects.report(con, ticket)):
            con.execute(query)  # each query the ticket gets runs


def test_retained_earnings_blank_beside_their_other_lines_is_a_problem_until_the_build_works_them_out(tmp_path):
    # #226: the second quarter's report gave equity and paid-in capital, no retained earnings; the first gave all three
    equity = [("A1", None, "2024-03-31", 1000), ("A2", None, "2024-06-30", 1100)]
    paid_in = [("A1", None, "2024-03-31", 600), ("A2", None, "2024-06-30", 610)]
    facts = _us_gaap(
        StockholdersEquity=equity,
        CommonStockIncludingAdditionalPaidInCapital=paid_in,
        RetainedEarningsAccumulatedDeficit=[("A1", None, "2024-03-31", 400)],
    )
    con = _warehouse(tmp_path, facts)
    found = f"select distinct quarter_end from clean.fundamentals where {defects.PROBLEMS[226].where}"
    assert con.execute(found).fetchall() == []
    con.execute("update clean.fundamentals set retained_earnings = null where quarter_end = '2024-06-30'")
    assert con.execute(found).fetchall() == [(date(2024, 6, 30),)]


def test_each_problem_is_written_the_way_the_merge_and_deploy_looks_for_it():
    source = Path(defects.__file__).read_text()
    for ticket in defects.PROBLEMS:
        assert re.search(rf"^    {ticket}: Problem\(", source, re.M), f"#{ticket}: tools/merge_deploy.sh greps for it"
