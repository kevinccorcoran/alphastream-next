"""A fix tried on staging: every difference between the warehouse before and after it lands in the ticket, in what is
built from it, or outside, and a sample of the changed figures links each to its filing."""

import json
import os
from pathlib import Path

import duckdb

from engine import clean, trailing, trial

BEFORE = """
    create schema clean; create schema features;
    create table clean.pool as select * from (values (1, 'Turned Co'), (2, 'Copy Co'), (3, 'Other Co'), (4, 'Tie Co'))
        t(cik, name);
    create table clean.concepts as select * from (values ('net_income', 1), ('revenue', 1)) t(concept, priority);
    create table clean.reported as select cik, concept, period_start::date as period_start, period_end::date as period_end,
        val::double as val, accn, form, public_at::timestamptz as public_at, 1 as nq from (values
        (1, 'net_income', '2020-01-01', '2020-03-31', -5e6, '0000000001-20-000001', '10-Q', '2020-05-01 12:00'),
        (1, 'revenue', '2020-01-01', '2020-03-31', 50e6, '0000000001-20-000001', '10-Q', '2020-05-01 12:00'),
        (2, 'net_income', '2020-01-01', '2020-03-31', 7e9, '0000000002-20-000001', '10-Q', '2020-05-02 12:00'),
        (2, 'net_income', '2020-01-01', '2020-03-31', 7e6, '0000000002-21-000001', '10-Q', '2021-05-02 12:00'),
        (3, 'revenue', '2020-01-01', '2020-03-31', 9e6, '0000000003-20-000001', '10-Q', '2020-05-03 12:00'),
        (3, 'net_income', '2020-01-01', '2020-03-31', 1e6, '0000000003-20-000001', '10-Q', '2020-05-03 12:00'),
        -- one filing gives two three month figures for the same quarter: the build may take either
        (4, 'revenue', '2020-04-01', '2020-06-30', 4e6, '0000000004-20-000001', '10-Q', '2020-08-04 12:00'),
        (4, 'revenue', '2020-03-17', '2020-06-30', 4.1e6, '0000000004-20-000001', '10-Q', '2020-08-04 12:00')
    ) t(cik, concept, period_start, period_end, val, accn, form, public_at);
    create table clean.quarter_values as select cik, concept, period_end as q_end, val, public_at from clean.reported
        where period_start <> date '2020-03-17';
    create table clean.fundamentals as select cik, name, quarter_end::date as quarter_end, version,
        public_at::timestamptz as public_at, revenue::double as revenue, net_income::double as net_income,
        operating_cash_flow::double as operating_cash_flow, (operating_cash_flow - 0.5e6)::double as free_cash_flow,
        (revenue - 1e6)::double as gross_profit
        from (values
        (1, 'Turned Co', '2020-03-31', 1, '2020-05-01 12:00', 50e6, -5e6, 1e6),
        (2, 'Copy Co', '2020-03-31', 1, '2020-05-02 12:00', null, 7e9, null),
        (2, 'Copy Co', '2020-03-31', 2, '2021-05-02 12:00', null, 7e6, null),
        (3, 'Other Co', '2020-03-31', 1, '2020-05-03 12:00', 9e6, 1e6, 0.1),
        (4, 'Tie Co', '2020-06-30', 1, '2020-08-04 12:00', 4e6, null, null)
    ) t(cik, name, quarter_end, version, public_at, revenue, net_income, operating_cash_flow);
    create table features.ratios_as_known as select cik, quarter_end::date as quarter_end, version,
        public_at::timestamptz as public_at, ttm_net_income::double as ttm_net_income, net_margin::double as net_margin
        from (values
        (1, '2020-06-30', 1, '2020-08-01 12:00', 10e6, 0.1),
        (1, '2023-06-30', 1, '2023-08-01 12:00', 10e6, 0.1),
        (3, '2020-06-30', 1, '2020-08-03 12:00', 5e6, 0.2),
        (4, '2020-09-30', 1, '2020-11-04 12:00', 1e6, 0.3)
    ) t(cik, quarter_end, version, public_at, ttm_net_income, net_margin)"""

# the fix: Turned Co's net income turned back, Copy Co's wrong copy left out, and two things it should not do:
# Other Co's revenue moved, and a ratio of Turned Co three years on. Plus a list of what its checks found
AFTER = """;
    update clean.reported set val = 5e6 where cik = 1 and concept = 'net_income';
    delete from clean.reported where accn = '0000000002-20-000001';
    update clean.reported set val = 9.5e6 where cik = 3 and concept = 'revenue';
    update clean.quarter_values set val = 5e6 where cik = 1 and concept = 'net_income';
    delete from clean.quarter_values where val = 7e9;
    update clean.quarter_values set val = 9.5e6 where cik = 3 and concept = 'revenue';
    update clean.fundamentals set net_income = 5e6 where cik = 1;
    delete from clean.fundamentals where net_income = 7e9;
    update clean.fundamentals set version = 1 where cik = 2;
    update clean.fundamentals set revenue = 9.5e6, operating_cash_flow = 0.1 + 1e-12 where cik = 3;
    update features.ratios_as_known set ttm_net_income = 20e6 where cik = 1 and quarter_end = '2020-06-30';
    update features.ratios_as_known set ttm_net_income = 11e6 where cik = 1 and quarter_end = '2023-06-30';
    update features.ratios_as_known set net_margin = 0.21 where cik = 3;
    -- this rebuild took Tie Co's other figure: no fix did that
    update clean.quarter_values set val = 4.1e6 where cik = 4;
    update clean.fundamentals set revenue = 4.1e6, gross_profit = 3.1e6 where cik = 4;
    update features.ratios_as_known set net_margin = 0.31 where cik = 4;
    create table clean.bad_figures as select * from (values (1, 'net_income', 'wrong sign', 'turned back'),
        (2, 'net_income', 'wrong scale', 'left out')) t(cik, concept, kind, fix)"""


def make(path: Path, sql: str) -> Path:
    with duckdb.connect(str(path)) as con:
        con.execute(sql)
    return path


def copies(tmp_path: Path) -> tuple[Path, Path]:
    return make(tmp_path / "before.duckdb", BEFORE), make(tmp_path / "after.duckdb", BEFORE + AFTER)


def grouped(report: dict) -> set[tuple]:
    return {(c["table"], c["column"], c["what"], c["group"], c["n"]) for c in report["changes"]}


def test_each_difference_lands_in_the_ticket_in_what_is_built_from_it_or_outside(tmp_path):
    before, after = copies(tmp_path)
    report = trial.compare(before, after, ["net_income"], seed="abc")
    assert grouped(report) == {
        ("clean.reported", "net_income", "changed", "ticket", 1),  # Turned Co's sign turned back
        ("clean.reported", "net_income", "removed", "ticket", 1),  # Copy Co's wrong copy left out
        ("clean.reported", "revenue", "changed", "outside", 1),  # a number no ticket names
        ("clean.quarter_values", "net_income", "changed", "ticket", 1),
        ("clean.quarter_values", "net_income", "removed", "ticket", 1),
        ("clean.quarter_values", "revenue", "changed", "outside", 1),
        ("clean.fundamentals", "net_income", "changed", "ticket", 1),
        # the version that held only the wrong copy goes; the next one's number moves up and is not a change
        ("clean.fundamentals", "(whole version)", "removed", "ticket", 1),
        ("clean.fundamentals", "revenue", "changed", "outside", 1),  # cash flow off by rounding is no change
        ("features.ratios_as_known", "ttm_net_income", "changed", "built", 1),  # a quarter after the one turned back
        (
            "features.ratios_as_known",
            "ttm_net_income",
            "changed",
            "outside",
            1,
        ),  # three years on: out of a ratio's reach
        ("features.ratios_as_known", "net_margin", "changed", "outside", 1),  # a company the ticket never touched
        ("clean.quarter_values", "revenue", "changed", "tie", 1),  # Tie Co: the other of two figures, no fix
        ("clean.fundamentals", "revenue", "changed", "tie", 1),
        ("clean.fundamentals", "gross_profit", "changed", "tie", 1),  # worked out from the tied revenue
        ("features.ratios_as_known", "net_margin", "changed", "tie", 1),
    }
    assert report["totals"] == {"ticket": 6, "built": 1, "tie": 4, "outside": 5}
    assert report["tables_new"] == [{"table": "clean.bad_figures", "rows": 2}]
    assert report["tables_gone"] == [] and report["columns_new"] == [] and report["columns_gone"] == []


def test_a_twelve_month_figure_follows_the_quarters_it_adds_up(tmp_path):
    years = """;
        create table clean.fundamentals_trailing as select cik, quarter_end::date as quarter_end, version,
            public_at::timestamptz as public_at, net_income::double as net_income from (values
            (1, '2020-06-30', 1, '2020-08-01 12:00', 10e6),
            (1, '2023-06-30', 1, '2023-08-01 12:00', 10e6)
        ) t(cik, quarter_end, version, public_at, net_income)"""
    moved = """;
        update clean.fundamentals_trailing set net_income = 20e6 where quarter_end = '2020-06-30';
        update clean.fundamentals_trailing set net_income = 11e6 where quarter_end = '2023-06-30'"""
    before = make(tmp_path / "before.duckdb", BEFORE + years)
    after = make(tmp_path / "after.duckdb", BEFORE + years + AFTER + moved)
    found = {c[1:] for c in grouped(trial.compare(before, after, ["net_income"])) if c[0] == trailing.NAME}
    # the year that adds up the quarter turned back is built from it. One three years on is out of its reach
    assert found == {("net_income", "changed", "built", 1), ("net_income", "changed", "outside", 1)}


def test_the_sample_is_the_tickets_figures_as_filed_each_with_its_filing(tmp_path):
    before, after = copies(tmp_path)
    sample = trial.compare(before, after, ["net_income"], seed="abc")["sample"]
    assert {(s["company"], s["column"], s["before"], s["after"], s["what"]) for s in sample} == {
        ("Turned Co", "net_income", -5e6, 5e6, "changed"),
        ("Copy Co", "net_income", 7e9, None, "removed"),
    }
    copy = next(s for s in sample if s["cik"] == 2)
    assert copy["url"] == "https://www.sec.gov/Archives/edgar/data/2/000000000220000001/0000000002-20-000001-index.htm"
    assert (copy["from"], copy["to"], copy["form"]) == ("2020-01-01", "2020-03-31", "10-Q")
    assert trial.compare(before, after, ["net_income"], seed="abc")["sample"] == sample  # the same fix, the same pick


def test_a_fix_whose_tickets_name_every_column_it_moves_has_nothing_outside(tmp_path):
    before, after = copies(tmp_path)
    report = trial.compare(before, after, ["net_income", "revenue"])
    outside = {(c["table"], c["column"]) for c in report["changes"] if c["group"] == "outside"}
    # revenue is the ticket's now; what is left outside is the ratios the ticket's numbers cannot reach
    assert outside == {("features.ratios_as_known", "ttm_net_income")}
    assert report["totals"]["outside"] == 1


def test_a_number_worked_out_from_the_tickets_is_built_from_them(tmp_path):
    before = make(tmp_path / "before.duckdb", BEFORE)
    after = make(
        tmp_path / "after.duckdb",
        BEFORE
        + AFTER
        + "; update clean.fundamentals set operating_cash_flow = 2e6, free_cash_flow = 1.5e6 where cik = 1",
    )
    found = grouped(trial.compare(before, after, ["net_income", "operating_cash_flow"]))
    assert ("clean.fundamentals", "operating_cash_flow", "changed", "ticket", 1) in found
    assert ("clean.fundamentals", "free_cash_flow", "changed", "built", 1) in found  # cash from operations less capex
    found = grouped(trial.compare(before, after, ["net_income"]))
    assert ("clean.fundamentals", "free_cash_flow", "changed", "outside", 1) in found  # not worked out from net income


def test_a_twin_in_2012_dollars_lands_where_its_figure_does(tmp_path):
    twins = ["net_income", "revenue", "gross_profit"]
    add = "".join(f"; alter table clean.fundamentals add column {c}_real double" for c in twins)
    priced = "; update clean.fundamentals set " + ", ".join(f"{c}_real = {c} * 1.4" for c in twins)
    before = make(tmp_path / "before.duckdb", BEFORE + add + priced)
    # the fix's figures, each twin priced again, and one twin that moved without its figure, as when its prices change
    after = make(
        tmp_path / "after.duckdb",
        BEFORE
        + add
        + priced
        + AFTER
        + priced
        + "; update clean.fundamentals set net_income_real = 1.5e6 where cik = 3",
    )
    found = grouped(trial.compare(before, after, ["net_income"]))
    assert {(c, g, n) for t, c, w, g, n in found if t == "clean.fundamentals" and w == "changed"} == {
        ("net_income", "ticket", 1),  # Turned Co's sign turned back
        ("net_income_real", "ticket", 1),
        ("revenue", "outside", 1),  # Other Co's revenue, which no ticket names
        ("revenue_real", "outside", 1),
        ("revenue", "tie", 1),  # Tie Co's other figure
        ("revenue_real", "tie", 1),
        ("gross_profit", "tie", 1),
        ("gross_profit_real", "tie", 1),
        ("net_income_real", "outside", 1),  # Other Co's twin moved alone
    }
    found = grouped(trial.compare(before, after, ["net_income", "revenue"]))
    assert ("clean.fundamentals", "revenue_real", "changed", "ticket", 2) in found
    assert ("clean.fundamentals", "gross_profit_real", "changed", "built", 1) in found  # from the ticket's revenue


def test_a_new_name_for_a_ticket_s_number_is_the_ticket_s_own_change(tmp_path):
    before = make(tmp_path / "before.duckdb", BEFORE)
    after = make(
        tmp_path / "after.duckdb", BEFORE + "; insert into clean.concepts values ('net_income', 2), ('revenue', 2)"
    )
    found = grouped(trial.compare(before, after, ["net_income"]))
    assert ("clean.concepts", "net_income", "added", "ticket", 1) in found  # a name for the ticket's number
    assert ("clean.concepts", "revenue", "added", "outside", 1) in found  # a name for a number no ticket names


def test_a_quarter_s_fiscal_name_moves_with_its_version_and_its_ratio_row_follows(tmp_path):
    # Noble's quarters to 2009: the joint report a fix gave back to Noble named them, though no number moved
    tables = """
        create schema clean; create schema features;
        create table clean.quarter_values as select * from (values
            (1, 'net_income', date '2009-06-30', 5e6, timestamptz '2009-08-01 12:00')) t(cik, concept, q_end, val, public_at);
        create table clean.fundamentals as select * from (values
            (1, date '2009-06-30', 1, timestamptz '2009-08-01 12:00', null::integer, null::varchar, 5e6))
            t(cik, quarter_end, version, public_at, fiscal_year, fiscal_quarter, net_income);
        create table features.ratios_as_known as select * from (values
            (1, date '2009-06-30', 1, timestamptz '2009-08-01 12:00', null::integer, null::varchar, 0.1))
            t(cik, quarter_end, version, public_at, fiscal_year, fiscal_quarter, net_margin)"""
    named = """;
        update clean.fundamentals set fiscal_year = 2009, fiscal_quarter = 'Q2';
        update features.ratios_as_known set fiscal_year = 2009, fiscal_quarter = 'Q2'"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + named)
    assert grouped(trial.compare(before, after, ["net_income", "fiscal_year", "fiscal_quarter"])) == {
        ("clean.fundamentals", "fiscal_year", "changed", "ticket", 1),
        ("clean.fundamentals", "fiscal_quarter", "changed", "ticket", 1),
        ("features.ratios_as_known", "fiscal_year", "changed", "built", 1),  # copied from its version
        ("features.ratios_as_known", "fiscal_quarter", "changed", "built", 1),
    }
    # names no ticket gives are outside, and so is a ratio row that copies them
    assert {group for *_, group, _ in grouped(trial.compare(before, after, ["net_income"]))} == {"outside"}


def test_each_version_of_a_quarter_the_fix_adds_whole_comes_with_it(tmp_path):
    # Anywhere's quarter to 2011-12-31: a later report gave its figure all along, but the quarter had no report of
    # its own until the fix gave it the joint report that names it. Each of its versions comes, the later one too
    tables = """
        create schema clean;
        create table clean.quarter_values as select * from (values
            (1, 'net_income', date '2011-12-31', 5e6, timestamptz '2014-02-27 12:00'),
            (2, 'net_income', date '2011-12-31', 7e6, timestamptz '2012-03-01 12:00')) t(cik, concept, q_end, val, public_at);
        create table clean.fundamentals as select * from (values
            (2, date '2011-12-31', 1, timestamptz '2012-03-01 12:00', 7e6)) t(cik, quarter_end, version, public_at, net_income)"""
    fixed = """;
        insert into clean.quarter_values values (1, 'net_income', date '2011-12-31', 4e6, timestamptz '2012-03-02 12:00');
        insert into clean.fundamentals values (1, date '2011-12-31', 1, timestamptz '2012-03-02 12:00', 4e6),
            (1, date '2011-12-31', 2, timestamptz '2014-02-27 12:00', 5e6),
            -- a version of a quarter that was there already, at a moment no number changed: no fix did that
            (2, date '2011-12-31', 2, timestamptz '2013-03-01 12:00', 7e6)"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + fixed)
    assert grouped(trial.compare(before, after, ["net_income"])) == {
        ("clean.quarter_values", "net_income", "added", "ticket", 1),
        ("clean.fundamentals", "(whole version)", "added", "ticket", 2),
        ("clean.fundamentals", "(whole version)", "added", "outside", 1),
    }


def test_a_quarter_the_fix_adds_from_figures_already_there_is_the_ticket_s_when_it_names_quarter_end(tmp_path):
    # the reports' figures for a quarter with no row stood in clean.quarter_values all along: only the row is new
    sql = """create schema clean; create schema features;
        create table clean.quarter_values as select * from (values
            (1, 'net_income', date '2017-09-30', timestamptz '2019-12-19 12:00', 6e6),
            (1, 'net_income', date '2018-09-30', timestamptz '2019-12-19 12:00', 20e6)) t(cik, concept, q_end, public_at, val);
        create table clean.fundamentals as select * from (values
            (1, date '2018-09-30', 1, timestamptz '2019-12-19 12:00', 20e6)) t(cik, quarter_end, version, public_at, net_income);
        create table features.ratios_as_known as select * from (values
            (1, date '2018-09-30', 1, timestamptz '2019-12-19 12:00', null::double)) t(cik, quarter_end, version, public_at, ttm_net_income)"""
    before = make(tmp_path / "before.duckdb", sql)
    after = make(
        tmp_path / "after.duckdb",
        sql
        + """;
        insert into clean.fundamentals values (1, '2017-09-30', 1, '2019-12-19 12:00', 6e6);
        insert into features.ratios_as_known values (1, '2017-09-30', 1, '2019-12-19 12:00', null);
        update features.ratios_as_known set ttm_net_income = 46e6 where quarter_end = '2018-09-30'""",
    )
    assert grouped(trial.compare(before, after, ["net_income", "quarter_end"])) == {
        ("clean.fundamentals", "(whole version)", "added", "ticket", 1),
        ("features.ratios_as_known", "(whole row)", "added", "built", 1),
        ("features.ratios_as_known", "ttm_net_income", "changed", "built", 1),
    }
    # a ticket that names only the figure adds no quarter
    assert ("clean.fundamentals", "(whole version)", "added", "outside", 1) in grouped(
        trial.compare(before, after, ["net_income"])
    )
    # and a quarter that goes while its figures stay is a loss, whatever the ticket names
    assert ("clean.fundamentals", "(whole version)", "removed", "outside", 1) in grouped(
        trial.compare(after, before, ["net_income", "quarter_end"])
    )


def test_a_version_whose_figures_the_fix_gives_the_one_before_it_goes_with_the_fix(tmp_path):
    # The quarter to 2008-06-30 of three companies: each first version, of a 10-Q of 2008, had no net income, and the
    # version of 2009 came with a later report's. The fix reads each 10-Q's own net income from 2008:
    # - Early Co's is the same: its version of 2009 now changes no cell, so it goes
    # - Fill Co's is the same too, and its 10-Q gave EPS as well, which no version had: at the moment of the version
    #   that goes, the after copy keeps each of its cells and fills one of the ticket's numbers more
    # - Late Co's is another: at its moment the after copy reads 6 million where the version that goes held 7 million.
    #   A figure lost, which no ticket accounts for
    tables = """
        create schema clean;
        create table clean.quarter_values as select * from (values
            (1, 'net_income', date '2008-06-30', 5e6, timestamptz '2009-07-28 12:00'),
            (2, 'net_income', date '2008-06-30', 2e6, timestamptz '2009-07-29 12:00'),
            (3, 'net_income', date '2008-06-30', 7e6, timestamptz '2009-07-30 12:00')) t(cik, concept, q_end, val, public_at);
        create table clean.fundamentals as select cik, quarter_end, version, public_at, revenue::double as revenue,
            net_income::double as net_income, eps_basic::double as eps_basic from (values
            (1, date '2008-06-30', 1, timestamptz '2008-07-29 12:00', 9e6, null, null),
            (1, date '2008-06-30', 2, timestamptz '2009-07-28 12:00', 9e6, 5e6, null),
            (2, date '2008-06-30', 1, timestamptz '2008-07-30 12:00', 3e6, null, null),
            (2, date '2008-06-30', 2, timestamptz '2009-07-29 12:00', 3e6, 2e6, null),
            (3, date '2008-06-30', 1, timestamptz '2008-07-31 12:00', 8e6, null, null),
            (3, date '2008-06-30', 2, timestamptz '2009-07-30 12:00', 8e6, 7e6, null)
        ) t(cik, quarter_end, version, public_at, revenue, net_income, eps_basic)"""
    fixed = """;
        insert into clean.quarter_values values
            (1, 'net_income', date '2008-06-30', 5e6, timestamptz '2008-07-29 12:00'),
            (2, 'net_income', date '2008-06-30', 2e6, timestamptz '2008-07-30 12:00'),
            (2, 'eps_basic', date '2008-06-30', 0.2, timestamptz '2008-07-30 12:00'),
            (3, 'net_income', date '2008-06-30', 6e6, timestamptz '2008-07-31 12:00');
        update clean.fundamentals set net_income = 5e6 where cik = 1 and version = 1;
        update clean.fundamentals set net_income = 2e6, eps_basic = 0.2 where cik = 2 and version = 1;
        update clean.fundamentals set net_income = 6e6 where cik = 3 and version = 1;
        delete from clean.fundamentals where version = 2"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + fixed)
    assert grouped(trial.compare(before, after, ["net_income", "eps_basic"])) == {
        ("clean.quarter_values", "net_income", "added", "ticket", 3),
        ("clean.quarter_values", "eps_basic", "added", "ticket", 1),
        ("clean.fundamentals", "net_income", "changed", "ticket", 3),  # each first version filled
        ("clean.fundamentals", "eps_basic", "changed", "ticket", 1),
        ("clean.fundamentals", "(whole version)", "removed", "ticket", 2),  # Early Co's and Fill Co's
        ("clean.fundamentals", "(whole version)", "removed", "outside", 1),  # Late Co's 7 million, lost
    }
    # Fill Co's EPS is no number of these tickets, so the version that goes is not theirs either
    found = grouped(trial.compare(before, after, ["net_income"]))
    assert ("clean.fundamentals", "(whole version)", "removed", "ticket", 1) in found  # Early Co's alone
    assert ("clean.fundamentals", "(whole version)", "removed", "outside", 2) in found
    # in quarters the tickets' numbers never touched, no fix of theirs did that
    assert ("clean.fundamentals", "(whole version)", "removed", "outside", 3) in grouped(
        trial.compare(before, after, ["revenue"])
    )


def test_a_version_that_repeats_the_one_before_it_is_the_ticket_s_and_its_quarter_s_name_may_move_with_it(tmp_path):
    # Two quarters a later report gave first. The fix reads each one's own report, filed before it:
    # - Moved Co's own report gives the same net income, so the later version repeats it and goes. It also closes the
    #   company's year, so the quarter's name moves from Q3 to Q4, at every version it has
    # - Repeat Co's comes with two versions more. One repeats the version before it: a wrong share count was filed then,
    #   and the build leaves it out. The other changes revenue, a figure no ticket names
    tables = """
        create schema clean;
        create table clean.quarter_values as select * from (values
            (1, 'net_income', date '2010-12-31', 5e6, timestamptz '2011-08-09 12:00'),
            (2, 'net_income', date '2017-03-31', 2e6, timestamptz '2017-08-09 12:00')) t(cik, concept, q_end, val, public_at);
        create table clean.fundamentals as select cik, quarter_end, version, public_at, fiscal_quarter,
            revenue::double as revenue, net_income::double as net_income from (values
            (1, date '2010-12-31', 1, timestamptz '2011-08-09 12:00', 'Q3', 9e6, 5e6),
            (2, date '2017-03-31', 1, timestamptz '2017-08-09 12:00', 'Q4', 3e6, 2e6)
        ) t(cik, quarter_end, version, public_at, fiscal_quarter, revenue, net_income)"""
    fixed = """;
        insert into clean.quarter_values values
            (1, 'net_income', date '2010-12-31', 5e6, timestamptz '2011-03-03 12:00'),
            (2, 'net_income', date '2017-03-31', 1e6, timestamptz '2017-05-09 12:00');
        update clean.fundamentals set public_at = timestamptz '2011-03-03 12:00', fiscal_quarter = 'Q4' where cik = 1;
        update clean.fundamentals set version = 2 where cik = 2;
        insert into clean.fundamentals values
            (2, date '2017-03-31', 1, timestamptz '2017-05-09 12:00', 'Q4', 3e6, 1e6),
            (2, date '2017-03-31', 3, timestamptz '2019-12-10 12:00', 'Q4', 3e6, 2e6),
            (2, date '2017-03-31', 4, timestamptz '2020-12-10 12:00', 'Q4', 4e6, 2e6)"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + fixed)
    figures = ("clean.quarter_values", "net_income", "added", "ticket", 2)
    assert grouped(trial.compare(before, after, ["net_income", "fiscal_quarter"])) == {
        figures,
        ("clean.fundamentals", "(whole version)", "added", "ticket", 3),  # each own report's, and the repeat
        ("clean.fundamentals", "(whole version)", "added", "outside", 1),  # the one that changes revenue
        ("clean.fundamentals", "(whole version)", "removed", "ticket", 1),  # Moved Co's, its name moved
    }
    # a name no ticket names is no part of the fix, so the version that goes with it is not either
    assert grouped(trial.compare(before, after, ["net_income"])) == {
        figures,
        ("clean.fundamentals", "(whole version)", "added", "ticket", 3),
        ("clean.fundamentals", "(whole version)", "added", "outside", 1),
        ("clean.fundamentals", "(whole version)", "removed", "outside", 1),
    }
    # and a repeat in a quarter the tickets' numbers never touched stays outside
    assert ("clean.fundamentals", "(whole version)", "added", "outside", 4) in grouped(
        trial.compare(before, after, ["revenue"])
    )


def test_every_number_the_clean_step_works_out_names_its_inputs_here():
    assert set(clean.DERIVED) | {"free_cash_flow"} <= set(trial.DERIVED)


def test_the_same_warehouse_twice_has_no_difference(tmp_path):
    before = make(tmp_path / "before.duckdb", BEFORE)
    same = make(tmp_path / "same.duckdb", BEFORE)
    report = trial.compare(before, same, ["net_income"])
    assert report["changes"] == [] and report["sample"] == []
    assert report["totals"] == {"ticket": 0, "built": 0, "tie": 0, "outside": 0}


def test_the_report_is_saved_whole_with_the_after_copy_it_read(tmp_path):
    before, after = copies(tmp_path)
    out = tmp_path / "trial" / "pr-68.json"
    assert (
        trial.main(
            [str(before), str(after), "--columns", "net_income", "--pr", "68", "--sha", "abc", "--out", str(out)]
        )
        == 0
    )
    saved = json.loads(out.read_text())
    assert (saved["pr"], saved["sha"], saved["columns"], saved["totals"]["ticket"]) == (68, "abc", ["net_income"], 6)
    assert saved["after_file"]["inode"] == after.stat().st_ino
    assert not list(out.parent.glob("*.tmp"))


def tried(tmp_path: Path) -> tuple[Path, Path]:
    """A trial's report of pull request 68 at code abc, with nothing outside, and the staging copy it compared."""
    before, after = copies(tmp_path)
    out = tmp_path / "trial" / "pr-68.json"
    trial.main([str(before), str(after), "--columns", "net_income", "--pr", "68", "--sha", "abc", "--out", str(out)])
    saved = json.loads(out.read_text())
    out.write_text(json.dumps({**saved, "totals": {**saved["totals"], "outside": 0}}))
    return out, after


def test_a_tried_fix_may_go_to_production_only_as_tried_whatever_the_hour(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIET_HOURS", "0-24")  # all day
    out, after = tried(tmp_path)
    report = json.loads(out.read_text())
    assert trial.ready(report, "abc", after) is None
    assert trial.ready(None, "abc", after) == "it has not been tried"
    assert trial.ready(report, "abd", after) == "its pull request has new code since the try"
    moved = {**report, "totals": {**report["totals"], "outside": 2}}
    assert trial.ready(moved, "abc", after) == "the try changed figures outside the tickets' columns"
    then = after.stat()
    os.utime(after, ns=(then.st_atime_ns, then.st_mtime_ns + 10**9))  # a job on staging since swapped in a copy
    assert trial.ready(report, "abc", after) == "staging has changed since the try"


def test_ready_on_the_command_line_says_why_not(tmp_path, capsys):
    out, after = tried(tmp_path)
    capsys.readouterr()  # the trial's own line
    assert trial.ready_main([str(out), "abd", str(after)]) == 1
    assert capsys.readouterr().out.strip() == "its pull request has new code since the try"
    assert trial.ready_main([str(tmp_path / "none.json"), "abc", str(after)]) == 1
    assert capsys.readouterr().out.strip() == "it has not been tried"


def test_a_rank_moves_with_the_ratios_public_by_its_date_and_otherwise_is_outside(tmp_path):
    tables = """
        create schema features;
        create table features.ratios_as_known as select * from (values
            (1, date '2021-03-31', timestamptz '2021-05-02 12:00', 0.1),
            (2, date '2021-03-31', timestamptz '2021-05-03 12:00', 0.2)) t(cik, quarter_end, public_at, net_margin);
        create table features.ranks as select * from (values
            (1, date '2020-12-31', 0.0), (2, date '2020-12-31', 1.0),
            (1, date '2021-05-31', 0.0), (2, date '2021-05-31', 1.0)) t(cik, decision_date, net_margin_rank);"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(
        tmp_path / "after.duckdb",
        tables
        + """
        update features.ratios_as_known set net_margin = 0.3 where cik = 1;
        update features.ranks set net_margin_rank = 1 - net_margin_rank;  -- both dates move""",
    )
    changes = grouped(trial.compare(before, after, ["net_income"]))
    assert ("features.ranks", "net_margin_rank", "changed", "built", 2) in changes  # after the ratio went public
    assert ("features.ranks", "net_margin_rank", "changed", "outside", 2) in changes  # before it: nothing moved them


def test_a_rank_moves_from_the_day_a_subsidiary_leaves_the_ranks_and_before_it_is_outside(tmp_path):
    # Entergy Arkansas files its reports with Entergy: from its first such report it is never ranked, so each later
    # date's pool is one company smaller and the others' ranks shift
    tables = """
        create schema clean; create schema features;
        create table features.ranks as select * from (values
            (1, date '2020-12-31', 0.0), (2, date '2020-12-31', 1 / 3), (3, date '2020-12-31', 2 / 3),
            (4, date '2020-12-31', 1.0), (1, date '2021-05-31', 0.0), (2, date '2021-05-31', 1 / 3),
            (3, date '2021-05-31', 2 / 3), (4, date '2021-05-31', 1.0)) t(cik, decision_date, net_margin_rank)"""
    listed = """;
        create table clean.subsidiaries as select * from (values
            (2, 4, date '2021-03-31', 'files its reports with its parent')) t(cik, parent_cik, since, reason);
        delete from features.ranks where cik = 2 and decision_date >= date '2021-03-31';
        update features.ranks set net_margin_rank = 0.5 where cik = 3 and decision_date >= date '2021-03-31';
        -- a rank before that day moves too, which the list cannot explain
        update features.ranks set net_margin_rank = 0.1 where cik = 1 and decision_date = date '2020-12-31'"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + listed)
    report = trial.compare(before, after, ["net_income"])
    assert grouped(report) == {
        ("features.ranks", "(whole row)", "removed", "built", 1),  # the subsidiary, from its day
        ("features.ranks", "net_margin_rank", "changed", "built", 1),  # another company, in the smaller pool
        ("features.ranks", "net_margin_rank", "changed", "outside", 1),  # before the day: nothing moved it
    }
    assert report["tables_new"] == [{"table": "clean.subsidiaries", "rows": 1}]
    # a list both copies have: a day moved earlier reaches back to the earlier day
    earlier = make(
        tmp_path / "earlier.duckdb",
        tables
        + listed
        + "; update clean.subsidiaries set since = date '2020-12-01'; delete from features.ranks where cik = 2",
    )
    assert ("features.ranks", "(whole row)", "removed", "built", 1) in grouped(
        trial.compare(after, earlier, ["net_income"])
    )


def test_a_row_of_a_list_the_tickets_name_is_the_ticket_s_own_change(tmp_path):
    # a company taken out of the ranks joins the members never ranked: that row is the fix's own change when its
    # tickets name the list, and outside when they do not. The ranks from its day on follow, as for a subsidiary
    tables = """
        create schema clean; create schema features;
        create table clean.subsidiaries as select * from (values
            (2, 4, date '2021-03-31', 'files its reports with its parent')) t(cik, parent_cik, since, reason);
        create table features.ranks as select * from (values
            (1, date '2020-12-31', 0.0), (3, date '2020-12-31', 0.5), (5, date '2020-12-31', 1.0))
            t(cik, decision_date, net_margin_rank)"""
    taken = """;
        insert into clean.subsidiaries values (5, null, date '2020-01-01', 'taken out of the ranks');
        delete from features.ranks where cik = 5;
        update features.ranks set net_margin_rank = 1.0 where cik = 3"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + taken)
    assert grouped(trial.compare(before, after, ["clean.subsidiaries"])) == {
        ("clean.subsidiaries", "(whole row)", "added", "ticket", 1),
        ("features.ranks", "(whole row)", "removed", "built", 1),  # the company taken out, from its day
        ("features.ranks", "net_margin_rank", "changed", "built", 1),  # another company, in the smaller pool
    }
    assert ("clean.subsidiaries", "(whole row)", "added", "outside", 1) in grouped(
        trial.compare(before, after, ["net_income"])
    )


def test_a_rank_whose_quarter_the_ticket_empties_is_the_ticket_s_and_the_rest_of_its_day_is_built(tmp_path):
    # Daxor's last report covers 2011: a fix that ranks no company on a quarter too old empties its row in 2026, and
    # the others' ranks that day move in the smaller pool
    tables = """
        create schema features;
        create table features.ranks as select * from (values
            (1, date '2026-09-30', date '2026-06-30', 0.0), (2, date '2026-09-30', date '2026-06-30', 1.0),
            (1, date '2026-10-31', date '2026-06-30', 0.0), (2, date '2026-10-31', date '2026-06-30', 0.5),
            (3, date '2026-10-31', date '2011-12-31', 1.0)) t(cik, decision_date, quarter_end, net_margin_rank)"""
    emptied = """;
        update features.ranks set quarter_end = null, net_margin_rank = null where cik = 3;
        update features.ranks set net_margin_rank = 1.0 where cik = 2 and decision_date = date '2026-10-31';
        -- a rank on a day no quarter moved, which the fix cannot explain
        update features.ranks set net_margin_rank = 0.5 where cik = 2 and decision_date = date '2026-09-30'"""
    before = make(tmp_path / "before.duckdb", tables)
    after = make(tmp_path / "after.duckdb", tables + emptied)
    assert grouped(trial.compare(before, after, ["quarter_end"])) == {
        ("features.ranks", "quarter_end", "changed", "ticket", 1),  # the old quarter, emptied
        ("features.ranks", "net_margin_rank", "changed", "ticket", 1),  # with the rank it gave
        ("features.ranks", "net_margin_rank", "changed", "built", 1),  # another company, that day
        ("features.ranks", "net_margin_rank", "changed", "outside", 1),  # a day no quarter moved
    }
    # a ticket that does not name quarter_end does not explain it
    assert ("features.ranks", "quarter_end", "changed", "outside", 1) in grouped(
        trial.compare(before, after, ["net_income"])
    )


# A check on the numbers empties a wrong figure in clean.fundamentals alone, from the version it went public in: Slip
# Co's cash from operations, a slip of a thousand. clean.quarter_values keeps it as filed, so only clean.fundamentals
# shows the ticket's number move
EMPTIED = """
    create schema clean; create schema features;
    create table clean.quarter_values as select * from (values
        (1, 'operating_cash_flow', date '2020-06-30', 9e9, timestamptz '2020-08-01 12:00'),
        (1, 'revenue', date '2020-06-30', 50e6, timestamptz '2020-08-01 12:00'),
        (2, 'operating_cash_flow', date '2020-06-30', 3e6, timestamptz '2020-08-02 12:00'))
        t(cik, concept, q_end, val, public_at);
    create table clean.fundamentals as select cik, quarter_end::date as quarter_end, version,
        public_at::timestamptz as public_at, revenue::double as revenue, gross_profit::double as gross_profit,
        operating_cash_flow::double as operating_cash_flow, free_cash_flow::double as free_cash_flow
        from (values
        (1, '2020-06-30', 1, '2020-08-01 12:00', 50e6, 20e6, 9e9, 9e9 - 1e6),
        (2, '2020-06-30', 1, '2020-08-02 12:00', 30e6, 10e6, 3e6, 2e6)
    ) t(cik, quarter_end, version, public_at, revenue, gross_profit, operating_cash_flow, free_cash_flow);
    create table features.ratios_as_known as select cik, quarter_end::date as quarter_end, version,
        public_at::timestamptz as public_at, ttm_operating_cash_flow::double as ttm_operating_cash_flow
        from (values
        (1, '2020-09-30', 1, '2020-11-01 12:00', 9.1e9),
        (1, '2023-09-30', 1, '2023-11-01 12:00', 12e6),
        (2, '2020-09-30', 1, '2020-11-02 12:00', 12e6)
    ) t(cik, quarter_end, version, public_at, ttm_operating_cash_flow)"""
# the check empties it, with free cash flow worked out from it, and the ratio that read it a quarter on. And what no
# emptied figure explains: a ratio of Slip Co's three years on, and another company's ratio
CHECKED = """;
    update clean.fundamentals set operating_cash_flow = null, free_cash_flow = null where cik = 1;
    update features.ratios_as_known set ttm_operating_cash_flow = null where cik = 1 and quarter_end = '2020-09-30';
    update features.ratios_as_known set ttm_operating_cash_flow = 13e6 where quarter_end = '2023-09-30' or cik = 2"""


def test_a_number_the_checks_empty_in_the_fundamentals_alone_carries_what_is_built_from_it(tmp_path):
    before = make(tmp_path / "before.duckdb", EMPTIED)
    after = make(tmp_path / "after.duckdb", EMPTIED + CHECKED)
    assert grouped(trial.compare(before, after, ["operating_cash_flow"])) == {
        ("clean.fundamentals", "operating_cash_flow", "changed", "ticket", 1),  # the wrong figure, emptied
        ("clean.fundamentals", "free_cash_flow", "changed", "built", 1),  # worked out from it
        ("features.ratios_as_known", "ttm_operating_cash_flow", "changed", "built", 1),  # a quarter on
        ("features.ratios_as_known", "ttm_operating_cash_flow", "changed", "outside", 2),  # out of reach, or another
    }


def test_a_number_emptied_in_the_fundamentals_that_no_ticket_names_touches_nothing(tmp_path):
    # the same change tried for a ticket of revenue: the emptied figure is outside, and so is all that follows it
    before = make(tmp_path / "before.duckdb", EMPTIED)
    after = make(tmp_path / "after.duckdb", EMPTIED + CHECKED)
    assert {group for *_, group, _ in grouped(trial.compare(before, after, ["revenue"]))} == {"outside"}
    # a twin in 2012 dollars that moved alone, as when its prices change, touches nothing either
    add = "; alter table clean.fundamentals add column operating_cash_flow_real double"
    priced = "; update clean.fundamentals set operating_cash_flow_real = operating_cash_flow * 1.4"
    moved = (
        "; update clean.fundamentals set operating_cash_flow_real = 1 where cik = 2"
        "; update features.ratios_as_known set ttm_operating_cash_flow = 13e6 where cik = 2"
    )
    before = make(tmp_path / "twin_before.duckdb", EMPTIED + add + priced)
    after = make(tmp_path / "twin_after.duckdb", EMPTIED + add + priced + moved)
    assert grouped(trial.compare(before, after, ["operating_cash_flow"])) == {
        ("clean.fundamentals", "operating_cash_flow_real", "changed", "outside", 1),
        ("features.ratios_as_known", "ttm_operating_cash_flow", "changed", "outside", 1),
    }
