"""Each data problem's rows are kept once, as they were before its fix, and its ticket gets the before and after."""

import re
from datetime import date
from pathlib import Path

import duckdb
import pytest
import test_clean
from test_clean import _page_figures, _sheet, _us_gaap, _warehouse, _year_before

from engine import catalog, clean, config, defects, features, jobs, sec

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


def test_a_ticket_s_later_fix_adds_its_rows_once_beside_those_kept_first(toy, monkeypatch):
    defects.save(toy)
    toy.execute("update clean.figures set val = 9 where cik = 2")  # the first fix leaves 3 as it was
    later = defects.Problem("And one above four.", "clean.figures", ("cik",), "val > 4 or cik = 3", ("clean.more",))
    monkeypatch.setattr(defects, "LATER", {7: later})
    assert defects.save(toy) == [7]
    assert kept(toy, 7) == [(1, 5), (2, -3), (3, -8)]  # the rows kept first stay as they were
    listed = "select about, where_sql, reads, rows_kept from defects.problems"
    where = "(val < 0) or (val > 4 or cik = 3)"
    assert toy.execute(listed).fetchall() == [("A figure below zero. And one above four.", where, ["clean.more"], 3)]
    toy.execute("insert into clean.figures values (4, 12)")
    assert defects.save(toy) == []  # joined already
    # and still joined once the code its where is built from changes: a later deploy must add no row
    again = defects.Problem(later.about, later.table, later.key, "val > 3 or cik = 3", later.reads)
    monkeypatch.setattr(defects, "LATER", {7: again})
    assert defects.save(toy) == []
    assert kept(toy, 7) == [(1, 5), (2, -3), (3, -8)]
    monkeypatch.setattr(defects, "LATER", {7: later})
    assert "3 rows of `clean.figures` had it" in defects.report(toy, 7)
    assert "Now 4 rows have it" in defects.report(toy, 7)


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


def test_a_ticket_s_later_problem_is_found_in_the_table_its_first_was():
    for ticket, later in defects.LATER.items():
        first = defects.PROBLEMS[ticket]
        assert (later.table, later.key) == (first.table, first.key)
        assert later.about[:1].isupper() and later.about.endswith(".")


def test_each_problem_is_written_the_way_the_merge_and_deploy_looks_for_it():
    source = Path(defects.__file__).read_text()
    for ticket in defects.PROBLEMS:
        assert re.search(rf"^    {ticket}: Problem\(", source, re.M), f"#{ticket}: tools/merge_deploy.sh greps for it"


def test_a_line_left_out_before_its_year_so_far_is_its_problem_until_the_build_works_the_quarter_out(tmp_path):
    # #198: the first quarter's report gave net income and no income tax, the second gave its six months' tax. Built
    # with the fix, no quarter has the problem. Without the quarter the fix works out, the second quarter has it
    income = [("A1", "2024-01-01", "2024-03-31", 40), ("A2", "2024-04-01", "2024-06-30", 50)]
    tax = [("A2", "2024-01-01", "2024-06-30", 12)]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income, IncomeTaxExpenseBenefit=tax))
    con.execute("create table clean.pool as select 1 as cik, true as in_pool")  # the company is in the pool
    con.execute(f"create table raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")  # and no data file read
    found = f"select distinct quarter_end from clean.fundamentals where {defects.PROBLEMS[198].where}"
    assert con.execute(found).fetchall() == []
    con.execute("delete from clean.quarter_values where concept = 'income_tax'")
    assert con.execute(found).fetchall() == [(date(2024, 6, 30),)]


def test_a_printed_page_files_no_statement_for_a_problem_either(tmp_path, pages_of_2024):
    # #198 as the clean build counts it: the first quarter's net income came from its printed page alone, so whether
    # its statement left income tax out cannot be told, and the second quarter's blank tax is no problem
    income = [("A2", "2024-04-01", "2024-06-30", 50)]
    tax = [("A2", "2024-01-01", "2024-06-30", 12)]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income, IncomeTaxExpenseBenefit=tax))
    _page_figures(con, "A1", [("net_income", "2024-03-31", 91, 40)])
    clean.build(con)
    con.execute("create table clean.pool as select 1 as cik, true as in_pool")  # the company is in the pool
    con.execute(f"create table raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")  # and no data file read
    assert con.execute("select income_tax from clean.fundamentals where quarter_end = '2024-06-30'").fetchall() == [
        (None,)
    ]
    found = f"select distinct quarter_end from clean.fundamentals where {defects.PROBLEMS[198].where}"
    assert con.execute(found).fetchall() == []


def test_325_finds_a_version_with_no_total_liabilities_whose_own_page_printed_it(tmp_path, pages_of_2024):
    # the build now fills each total a page printed, so the problem finds a version only while the total is blank, as
    # the build left it before the fix: here emptied by hand. A total worked out from a page's bottom line is no problem
    con = _warehouse(tmp_path, _us_gaap(Revenues=[r for r in test_clean.REVENUE if r[0] in ("A4", "A5")]))
    _page_figures(con, "A1", [("total_assets", "2024-03-31", 0, 1000), ("total_liabilities", "2024-03-31", 0, 600)])
    _page_figures(
        con,
        "A2",
        [("total_assets", "2024-06-30", 0, 1100), ("total_liabilities", "2024-06-30", 0, 650, "worked out")],
    )
    # nor one printed for a balance sheet a month and a half before the date its report is filed under (#335)
    _page_figures(con, "A3", [("total_assets", "2024-08-15", 0, 1150), ("total_liabilities", "2024-08-15", 0, 640)])
    clean.build(con)
    found = f"select distinct quarter_end from clean.fundamentals where {defects.PROBLEMS[325].where}"
    assert con.execute(found).fetchall() == []
    con.execute("update clean.fundamentals set total_liabilities = null")
    assert con.execute(found).fetchall() == [(date(2024, 3, 31),)]


def _read_again(con, accn, factor):
    """#283's rows before the rebuild, and the versions the rebuild changes or takes away, once sec-load-old-page-units
    has read Acme's page accn again in another unit: its rows kept as they were, its figures now factor times theirs."""
    rows = "select quarter_end, public_at, columns(* exclude (cik, quarter_end, version, public_at))"
    clean.build(con)
    before = {(q, at): rest for q, at, *rest in con.execute(f"{rows} from clean.fundamentals").fetchall()}
    con.execute(f"create table raw.sec_old_page_replaced ({sec.TABLES['sec_old_page_replaced']})")
    con.execute(
        f"insert into raw.sec_old_page_replaced select *, now() from raw.sec_old_page_figures where accession_number = '{accn}'"
    )
    con.execute(
        f"update raw.sec_old_page_figures set val = val * {factor}, unit = unit * {factor} "
        f"where accession_number = '{accn}' and val is not null"
    )
    found = f"select quarter_end, public_at from clean.fundamentals where {defects.PROBLEMS[283].where}"
    found = set(con.execute(found).fetchall())
    clean.build(con)
    after = {(q, at): rest for q, at, *rest in con.execute(f"{rows} from clean.fundamentals").fetchall()}
    return found, {key for key, rest in before.items() if after.get(key) != rest}


def test_283_finds_each_version_a_page_read_again_in_another_unit_changes_and_no_other(tmp_path, pages_of_2024):
    # Acme's page for its second quarter was read in whole dollars, though it prints thousands. sec-load-old-page-units
    # read it again and kept its rows as they were. Before the rebuild, #283 finds the versions its figures stand in:
    # its own quarter's, and the third quarter's, whose cash from operations is its nine months less the page's six
    k = 1000
    revenue = [("A3", "2024-07-01", "2024-09-30", 120 * k), ("A3", "2024-01-01", "2024-09-30", 330 * k)]
    cash = [("A3", "2024-01-01", "2024-09-30", 45 * k), ("A4", "2024-01-01", "2024-12-31", 70 * k)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=revenue, NetCashProvidedByUsedInOperatingActivities=cash))
    con.execute("""insert into raw.sec_filings select * replace ('A0' as accession_number, date '2023-12-31' as
                   report_date, date '2024-02-15' as filing_date) from raw.sec_filings where accession_number = 'A4'""")
    first = [("revenue", 91, 100), ("operating_cash_flow", 91, 10), ("total_assets", 0, 1000)]
    _page_figures(con, "A1", [(figure, "2024-03-31", days, val * k) for figure, days, val in first])
    second = [("revenue", 91, 110), ("revenue", 182, 210), ("operating_cash_flow", 182, 25), ("total_assets", 0, 1100)]
    _page_figures(con, "A2", [(figure, "2024-06-30", days, val) for figure, days, val in second])
    found, changed = _read_again(con, "A2", 1000)
    assert found == changed
    assert {q for q, _ in found} == {date(2024, 6, 30), date(2024, 9, 30)}


def test_283_finds_a_version_that_goes_into_the_one_before_once_its_page_is_read_again(tmp_path, pages_of_2024):
    # Acme's amended second quarter, A5, files its revenue as its page prints it: 110 thousand. Read a thousand times
    # too big, the page left A5's figures a version of their own. Read again, the page's version holds the same, so
    # A5's goes, though it holds none of the page's figures
    k = 1000
    revenue = [("A5", "2024-04-01", "2024-06-30", 110 * k), ("A5", "2024-01-01", "2024-06-30", 210 * k)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=revenue))
    _page_figures(con, "A2", [("revenue", "2024-06-30", 91, 110 * k * k), ("revenue", "2024-06-30", 182, 210 * k * k)])
    found, changed = _read_again(con, "A2", 1 / k)
    assert found == changed
    assert sorted(at.date() for _, at in found) == [date(2024, 8, 1), date(2025, 3, 1)]


def test_283_takes_a_page_s_figure_until_a_later_report_gives_its_period_again(tmp_path, pages_of_2024, monkeypatch):
    # Acme's page for its second quarter was read in whole dollars, though it prints thousands. A5, the amended second
    # quarter, gives its six months of cash from operations again: from then the third quarter's is its nine months
    # less A5's, not the page's, and A5's version of it goes once the page is read again. A6, a year on, gives the
    # third quarter again with its revenue restated: its version holds the same either way, so #283 leaves it
    k = 1000
    a6 = ("A6", "10-Q", "2025-09-30", "2025-11-03T20:00:00.000Z", "Q3")
    monkeypatch.setattr(test_clean, "FILINGS", [*test_clean.FILINGS, a6])
    revenue = [("A3", "2024-07-01", "2024-09-30", 120 * k), ("A3", "2024-01-01", "2024-09-30", 330 * k)]
    revenue += [("A6", "2024-07-01", "2024-09-30", 125 * k), ("A6", "2024-01-01", "2024-09-30", 335 * k)]
    cash = [("A3", "2024-01-01", "2024-09-30", 45 * k), ("A5", "2024-01-01", "2024-06-30", 25 * k)]
    cash += [("A6", "2024-01-01", "2024-09-30", 45 * k)]
    con = _warehouse(tmp_path, _us_gaap(Revenues=revenue, NetCashProvidedByUsedInOperatingActivities=cash))
    _year_before(con)
    second = [("revenue", 91, 110), ("revenue", 182, 210), ("operating_cash_flow", 182, 25), ("total_assets", 0, 1100)]
    _page_figures(con, "A2", [(figure, "2024-06-30", days, val) for figure, days, val in second])
    found, changed = _read_again(con, "A2", 1000)
    assert found == changed
    q2, q3 = date(2024, 6, 30), date(2024, 9, 30)
    assert sorted((q, at.date()) for q, at in found) == [
        (q2, date(2024, 8, 1)),
        (q3, date(2024, 11, 1)),
        (q3, date(2025, 3, 1)),
    ]
    a6_versions = con.execute("select count(*) from clean.fundamentals where public_at::date = '2025-11-03'").fetchone()
    assert a6_versions == (1,)  # A6's version stands, unfound


def test_283_s_later_problem_finds_each_version_a_balance_sheet_put_right_changes_and_no_other(
    tmp_path, pages_of_2024, monkeypatch
):
    # Acme's balance sheet for its second quarter was read a thousand times too big. A5 gives its total assets again:
    # that version still holds the page's cash and equity
    k = 1000
    con = _warehouse(tmp_path, _us_gaap(Assets=[("A5", None, "2024-06-30", 1050)]))
    con.execute(f"create table raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")  # no data file read
    _sheet(con, "A1", "2024-03-31")
    _sheet(con, "A2", "2024-06-30", k)
    _sheet(con, "A3", "2024-09-30")
    rows = "select quarter_end, version, columns(* exclude (cik, quarter_end, version)) from clean.fundamentals"
    # the problem's where is written once, for pages filed before 2012, so the test's year goes in here
    where = defects.LATER[283].where.replace("2012-01-01", clean.PAGES_BEFORE)
    found = f"select quarter_end, version from clean.fundamentals where {where}"
    with monkeypatch.context() as before:
        before.setattr(clean, "SHEET_LINES", 100)  # as before the fix: no balance sheet is put right
        clean.build(con)
    was = {(q, v): rest for q, v, *rest in con.execute(rows).fetchall()}
    shown = set(con.execute(found).fetchall())
    clean.build(con)
    now = {(q, v): rest for q, v, *rest in con.execute(rows).fetchall()}
    assert shown == {key for key, rest in was.items() if now.get(key) != rest}
    assert shown == {(date(2024, 6, 30), 1), (date(2024, 6, 30), 2)}
    assert con.execute(found).fetchall() == []  # once put right, none


def test_308_finds_each_quarter_that_reads_a_small_line_and_none_once_it_is_read_whole(tmp_path, monkeypatch):
    # Acme's reports give the sales between its segments under Revenues, beside its net sales. Its second quarter's own
    # report gives no line that shows which is the whole, so it stays as it was, unfound
    def rows(q1, q2, nine, year):
        q3, q4 = ("2024-01-01", "2024-09-30"), ("2024-01-01", "2024-12-31")
        first, second = ("2024-01-01", "2024-03-31"), ("2024-04-01", "2024-06-30")
        given = (("A1", first, q1), ("A2", second, q2), ("A3", q3, nine), ("A4", q4, year))
        return [(accn, *period, val) for accn, period, val in given if val is not None]

    lines = {
        "Revenues": rows(5, 6, 20, 30),
        "SalesRevenueNet": rows(100, 110, 330, 460),
        "CostOfRevenue": rows(60, None, 200, 280),
        "GrossProfit": rows(40, None, 130, 180),
    }
    found = f"select quarter_end, version from clean.fundamentals where {defects.PROBLEMS[308].where} order by 1, 2"
    with monkeypatch.context() as before:
        before.setattr(clean, "whole_revenue", lambda *_: "null::double")  # as before the fix
        con = _warehouse(tmp_path, _us_gaap(**lines))
    revenue = "select quarter_end, revenue from clean.fundamentals order by 1"
    assert con.execute(revenue).fetchall() == [
        (date(2024, 3, 31), 5),
        (date(2024, 6, 30), 6),
        (date(2024, 12, 31), 10),
    ]
    assert con.execute(found).fetchall() == [(date(2024, 3, 31), 1), (date(2024, 12, 31), 1)]
    clean.build(con)
    assert con.execute(revenue).fetchall() == [
        (date(2024, 3, 31), 100),
        (date(2024, 6, 30), 6),
        (date(2024, 12, 31), 130),
    ]
    assert con.execute(found).fetchall() == []


def test_323_finds_a_version_with_no_eps_whose_report_gives_it_from_continuing_operations(tmp_path):
    # the build now reads EPS from continuing operations where no business was sold, so the problem finds a version
    # only while EPS is blank, as the build left it before the fix: here emptied by hand. A report that shows a business
    # sold is no problem
    q1, q2 = ("2024-01-01", "2024-03-31"), ("2024-04-01", "2024-06-30")
    names = {
        "Revenues": ("USD", [("A1", *q1, 100), ("A2", *q2, 110)]),
        "IncomeLossFromContinuingOperationsPerBasicShare": ("USD/shares", [("A1", *q1, 1.32), ("A2", *q2, 0.50)]),
        "IncomeLossFromDiscontinuedOperationsNetOfTaxPerBasicShare": ("USD/shares", [("A2", *q2, 0.10)]),
        "NetIncomeLoss": ("USD", [("A1", *q1, 132)]),  # its income over its count agrees
        "WeightedAverageNumberOfSharesOutstandingBasic": ("shares", [("A1", *q1, 100)]),
    }
    facts = {"us-gaap": {tag: {"units": {unit: test_clean._entries(rows)}} for tag, (unit, rows) in names.items()}}
    con = _warehouse(tmp_path, {"cik": 1, "facts": facts})
    found = f"select distinct quarter_end from clean.fundamentals where {defects.PROBLEMS[323].where}"
    assert con.execute(found).fetchall() == []
    con.execute("update clean.fundamentals set eps_basic = null")
    assert con.execute(found).fetchall() == [(date(2024, 3, 31),)]


def test_77_finds_a_quarter_only_other_reports_give_until_it_has_its_row(tmp_path, monkeypatch):
    # no report is dated on the second quarter, and the one of a year later gives its net income. The build gives it a
    # row now, so the problem finds its figure only once that row is taken out by hand, as it was before the fix
    test_clean._no_second_quarter(monkeypatch)
    income = [
        ("A1", "2024-01-01", "2024-03-31", 10),
        ("A3", "2024-07-01", "2024-09-30", 30),
        ("B2", "2024-04-01", "2024-06-30", 20),
        ("B2", "2024-05-20", "2024-08-19", 7),  # a period that ends off the company's quarters: never the problem's
    ]
    con = _warehouse(tmp_path, _us_gaap(NetIncomeLoss=income))
    found = f"select distinct concept, q_end from clean.quarter_values where {defects.PROBLEMS[77].where}"
    assert con.execute(found).fetchall() == []
    con.execute("delete from clean.fundamentals where quarter_end = '2024-06-30'")
    assert con.execute(found).fetchall() == [("net_income", date(2024, 6, 30))]


def _like_filled(tmp_path, monkeypatch, facts):
    """#315's rows before the rebuild, and the versions the rebuild changes or takes away, once the clean layer reads
    the like names (clean.LIKE_NAMES): before, it read none of them."""
    like = {name for names in clean.LIKE_NAMES.values() for name in names}
    rows = "select quarter_end, public_at, columns(* exclude (cik, quarter_end, version, public_at))"
    with monkeypatch.context() as before:
        before.setattr(
            clean, "STAND_INS", {c: [n for n in names if n not in like] for c, names in clean.STAND_INS.items()}
        )
        before.setattr(clean, "SHOWN", {c: names for c, names in clean.SHOWN.items() if c not in clean.LIKE_NAMES})
        con = _warehouse(tmp_path, facts)
    was = {(q, at): rest for q, at, *rest in con.execute(f"{rows} from clean.fundamentals").fetchall()}
    con.execute("create table clean.pool as select 1 as cik, true as in_pool")  # the company is in the pool
    con.execute(f"create table raw.sec_file_facts ({sec.TABLES['sec_file_facts']})")  # and no data file read
    con.execute(f"create table raw.sec_old_page_figures ({sec.TABLES['sec_old_page_figures']})")  # nor any page
    found = f"select quarter_end, public_at from clean.fundamentals where {defects.PROBLEMS[315].where}"
    found = set(con.execute(found).fetchall())
    for table in ("clean.pool", "raw.sec_file_facts", "raw.sec_old_page_figures"):
        con.execute(f"drop table {table}")
    clean.build(con)
    now = {(q, at): rest for q, at, *rest in con.execute(f"{rows} from clean.fundamentals").fetchall()}
    return found, {key for key, rest in was.items() if now.get(key) != rest}


def test_315_finds_each_version_a_like_name_fills_and_no_other(tmp_path, monkeypatch):
    # NiSource gives its net equipment only under a utility's name for it in its 10-Q for September 2011. Before the
    # rebuild, #315 finds the versions that name fills once it has agreed twice with the company's own figure: the
    # third quarter's. Interest and debt expense beside it, a flow's like name, fills nothing
    ends = [("A1", "2024-03-31"), ("A2", "2024-06-30"), ("A3", "2024-09-30")]
    beside = [(accn, None, end, 11_200.0) for accn, end in ends[:2]]
    facts = _us_gaap(
        Assets=[(accn, None, end, 20_000.0) for accn, end in ends],
        PropertyPlantAndEquipmentNet=beside,
        PublicUtilitiesPropertyPlantAndEquipmentNet=[*beside, ("A3", None, "2024-09-30", 11_548.7)],
        InterestExpense=[("A1", "2024-01-01", "2024-03-31", 30.0)],
        InterestAndDebtExpense=[("A1", "2024-01-01", "2024-03-31", 30.0), ("A3", "2024-07-01", "2024-09-30", 38.0)],
    )
    found, changed = _like_filled(tmp_path, monkeypatch, facts)
    assert found == changed
    assert {q for q, _ in found} == {date(2024, 9, 30)}
