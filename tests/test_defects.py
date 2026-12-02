import re
from pathlib import Path

import duckdb
import pytest

from engine import catalog, clean, config, defects, features, jobs, pool, price_index, sec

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


def test_a_problem_s_rows_are_kept_as_they_were_before_its_fix(toy):
    assert defects.save(toy) == [7]
    assert toy.execute("select cik, val from defects.t7_before order by cik").fetchall() == [(2, -3), (3, -8)]


def test_rows_once_kept_are_never_replaced(toy):
    defects.save(toy)
    toy.execute("update clean.figures set val = abs(val)")  # the fix
    assert defects.save(toy) == []  # kept already, so the before stays as it was
    assert toy.execute("select cik, val from defects.t7_before order by cik").fetchall() == [(2, -3), (3, -8)]


def test_the_ticket_gets_both_counts_and_the_queries_for_before_and_after(toy):
    assert defects.report(toy, 7) is None  # nothing kept yet
    defects.save(toy)
    toy.execute("update clean.figures set val = abs(val)")
    text = defects.report(toy, 7)
    assert "**The problem:** A figure below zero." in text
    assert "2 rows of `clean.figures` had it" in text and "Now 0 rows have it" in text
    before, after, now = SQL.findall(text)
    assert sorted(toy.execute(before).fetchall()) == [(2, -3), (3, -8)]  # the problem as it was
    assert sorted(toy.execute(after).fetchall()) == [(2, 3), (3, 8)]  # the same rows, fixed
    assert toy.execute(now).fetchall() == []


def test_the_report_job_prints_each_kept_problem_between_markers_for_the_merge_and_deploy(toy, monkeypatch, capsys):
    defects.save(toy)
    capsys.readouterr()  # what the save said
    monkeypatch.setattr(config, "connect_copy", lambda: toy)
    jobs.defects_report()
    out = capsys.readouterr().out
    assert out.startswith("<<<defect 7>>>\n## Before and after\n") and out.endswith("\n<<<end>>>\n")


def test_every_problem_reads_today_s_tables_and_names_its_rows_by_the_map_s_key():
    con = duckdb.connect()  # every raw table and an empty pool, as the builds read them
    con.execute("create schema raw")
    for table, columns in sec.TABLES.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute(f"create table raw.price_index ({price_index.TABLE})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    clean.build(con)
    features.build(con)
    assert defects.save(con) == list(defects.PROBLEMS)
    for ticket, problem in defects.PROBLEMS.items():
        assert problem.key == tuple(catalog.KEYS[problem.table]), f"#{ticket}: its rows are named by the map's key"
        assert problem.about[:1].isupper() and problem.about.endswith("."), f"#{ticket}: one plain sentence"
        for query in SQL.findall(defects.report(con, ticket)):
            con.execute(query)  # each query the ticket gets runs


def test_each_problem_is_written_the_way_the_merge_and_deploy_looks_for_it():
    source = Path(defects.__file__).read_text()
    for ticket in defects.PROBLEMS:
        assert re.search(rf"^    {ticket}: Problem\(", source, re.M), f"#{ticket}: tools/merge_deploy.sh greps for it"
