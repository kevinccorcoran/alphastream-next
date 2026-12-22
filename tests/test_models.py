"""The models list is plain data that the dashboard parses from git: every model once, under a cohort, with a priority
and who came up with it, reading only what the clean layer holds or what OTHER_READS names."""

import ast
import re
from pathlib import Path

from engine import clean, models

SOURCE = Path(models.__file__)
NAME = re.compile(r"m(\d{2})_[a-z0-9_]+")


def test_the_dashboard_can_read_it_without_running_it():
    tree = ast.parse(SOURCE.read_text())
    found = {
        t.id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        for t in node.targets
        if isinstance(t, ast.Name)
    }
    assert set(found) == {
        "WHEN",
        "COHORTS",
        "OTHER_READS",
        "MODELS",
        "PRIORITIES",
        "PRIORITY",
        "WHO",
        "HISTORY",
        "TESTS",
    }
    assert found["MODELS"] == [tuple(m) for m in models.MODELS]


def test_every_model_once_with_its_number_in_its_table_name():
    tables = [m[0] for m in models.MODELS]
    assert len(tables) == len(set(tables)) == 66
    numbers = sorted(int(NAME.fullmatch(t).group(1)) for t in tables)
    assert numbers == list(range(1, 67))


def test_each_model_sits_in_a_cohort_and_each_cohort_has_models():
    assert {m[1] for m in models.MODELS} == set(models.COHORTS)
    assert all(when in models.WHEN for _, _, when in models.COHORTS.values())
    cohorts = [m[1] for m in models.MODELS]
    assert cohorts == sorted(cohorts), "the list keeps the cohorts' study order"


def test_a_model_reads_only_what_the_clean_layer_holds_or_the_other_reads():
    known = set(clean.CONCEPTS) | {"free_cash_flow"} | set(models.OTHER_READS)
    for table, _, computes, reads in models.MODELS:
        assert computes.endswith("."), table
        assert reads and set(reads) <= known, (table, set(reads) - known)


def test_a_cohort_studied_once_prices_arrive_reads_prices():
    for table, cohort, _, reads in models.MODELS:
        if models.COHORTS[cohort][2] == "prices":
            assert "price" in reads, table


def test_each_model_has_a_priority_and_the_list_runs_by_it_in_each_cohort():
    assert set(models.PRIORITY) == {m[0] for m in models.MODELS}
    assert set(models.PRIORITY.values()) <= set(models.PRIORITIES)
    for cohort in models.COHORTS:
        order = [models.PRIORITY[m[0]] for m in models.MODELS if m[1] == cohort]
        assert order == sorted(order), cohort


def test_priorities_1_and_2_run_on_filings_and_3_and_4_need_prices():
    for table, _, _, reads in models.MODELS:
        needs_prices = bool({"price", "volume"} & set(reads))
        assert needs_prices == (models.PRIORITY[table] >= 3), table


def test_each_model_says_who_came_up_with_it_their_type_and_their_rule():
    assert set(models.WHO) == {m[0] for m in models.MODELS}
    for table, people in models.WHO.items():
        assert 1 <= len(people) <= 2, table
        for investor, kind, rule in people:
            assert investor and kind and rule.endswith("."), table
    assert sum(len(p) == 2 for p in models.WHO.values()) == 6


def test_history_is_a_span_of_years_or_a_first_year_and_matches_the_rule():
    computes = {m[0]: m[2] for m in models.MODELS}
    assert set(models.HISTORY) <= set(computes)
    for table, need in models.HISTORY.items():
        assert 2 <= need <= 20 or 2000 <= need <= 2026, table
        if 2000 <= need:
            assert f"since {need}" in computes[table], table
    assert models.HISTORY["m02_ten_years_of_profit"] == 10 and models.HISTORY["m18_ten_year_earnings_growth"] == 13


def test_no_test_is_written_for_kevin():
    assert models.TESTS == {}
