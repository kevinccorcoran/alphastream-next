"""The scale check: a money figure a thousand or a million times off is put right only where the company's own figures
show the exact step."""

from datetime import date

import pytest

from engine import scale

Q = [date(2017, 3, 31), date(2017, 6, 30), date(2017, 9, 30), date(2017, 12, 31), date(2018, 3, 31)]


def _own(times=1.0, quarters=Q[:4], **lines):
    """Quarterly reports of a company, each giving its own figures alone: revenue of about 670 million and assets of 4
    billion, all this many times off."""
    lines = lines or {"revenue": 670e6, "net_income": 88e6, "operating_income": 120e6, "cash": 230e6}
    lines = {**lines, "total_assets": lines.get("total_assets", 4e9)}
    return [
        (f"q{i}", {_key(line, end): (val * times * (1 + i / 100), 1) for line, val in lines.items()})
        for i, end in enumerate(quarters)
    ]


def _key(line, end):
    stock = line in ("cash", "total_assets", "total_liabilities")
    return (line, None if stock else date(end.year, end.month - 2, 1), end)


def _off(judged, accn):
    """What a filing's figures found off became."""
    return {key[0]: now for (a, key), (verdict, now, _) in judged.items() if a == accn and verdict == scale.OFF}


def test_a_table_printed_in_millions_is_put_right_by_the_exact_step():
    # Hill-Rom's annual report for 2019 gave its quarter to December 2017 in millions
    own = _own()
    later = ("k", {_key("revenue", Q[3]): (690.1, 1), _key("total_assets", date(2019, 9, 30)): (4.4e9, 1)})
    assert _off(scale.judge([*own, later], {}), "k") == {"revenue": 690.1e6}  # own: 690,100,000


def test_a_figure_that_rounds_the_earlier_filing_s_gives_way_to_it():
    own = _own(revenue=45_111_478.0, total_assets=2e8)
    first = own[0][1][_key("revenue", Q[0])][0]
    judged = scale.judge([*own, ("k", {_key("revenue", Q[0]): (45_111.0, 1)})], {})
    assert _off(judged, "k") == {"revenue": first}


def test_a_figure_printed_coarser_than_its_step_gives_way_to_the_earlier_filing_s_it_rounds():
    # Hologic's annual report for 2018 gave a quarter's revenue as 800,000, for the 806.1 million its own report gave
    own = _own(revenue=806.1e6, total_assets=8e9)
    first = own[0][1][_key("revenue", Q[0])][0]
    judged = scale.judge([*own, ("k", {_key("revenue", Q[0]): (800_000.0, 1)})], {})
    assert _off(judged, "k") == {"revenue": first}


def test_a_figure_cut_short_instead_of_rounded_gives_way_to_the_earlier_filing_s_too():
    # Palatin's annual report gave a quarter's loss as 3,564 in thousands, for the 3,564,662 its own report had given
    own = _own(net_income=-3_564_662.0, total_assets=2e8)
    first = own[0][1][_key("net_income", Q[0])][0]
    judged = scale.judge([*own, ("k", {_key("net_income", Q[0]): (-3_564.0, 1)})], {})
    assert _off(judged, "k") == {"net_income": first}


def test_a_figure_a_whole_unit_from_the_earlier_filing_s_keeps_its_own():
    # Flexion's later report gave a quarter's loss as 12,437 in thousands, where its own report had given 12,436,000
    own = _own(net_income=-12_436_000.0, total_assets=2e8)
    judged = scale.judge([*own, ("k", {_key("net_income", Q[0]): (-12_437.0, 1)})], {})
    assert _off(judged, "k") == {"net_income": -12_437_000.0}


def test_a_figure_printed_to_its_step_that_does_not_round_the_earlier_one_keeps_its_own():
    # a later table gives 549,150 in thousands where the company's own report gave 554,150,000: no rounding makes one the other
    own = _own(revenue=554_150e3, total_assets=4e9)
    judged = scale.judge([*own, ("k", {_key("revenue", Q[0]): (549_150.0, 1)})], {})
    assert _off(judged, "k") == {"revenue": 549_150e3}


def test_a_figure_too_big_that_rounds_the_earlier_filing_s_gives_way_to_it_too():
    # Uni-Pixel's report for March 2014 gave the depreciation of a year before as 219 billion: its note says $219,000,
    # and its cash flow statement 218,871, as the report before had
    own = _own(depreciation_amortization=218_871.0, total_assets=80e6)
    first = own[0][1][_key("depreciation_amortization", Q[0])][0]
    k = {_key("depreciation_amortization", Q[0]): (219e9, 1), _key("total_assets", Q[4]): (80e6, 1)}
    assert _off(scale.judge([*own, ("k", k)], {}), "k") == {"depreciation_amortization": first}


def test_a_figure_too_big_printed_finer_than_the_earlier_one_s_difference_keeps_its_own():
    # Tyme's report for June 2018 gave the stock compensation of a year before as $1,296,000 in a table in thousands:
    # the report before had given 1,297,000, which no rounding to the thousand makes 1,296,000
    own = _own(stock_compensation=1_297_000.0, total_assets=30e6)
    k = {_key("stock_compensation", Q[0]): (1_296e6, 1), _key("total_assets", Q[4]): (30e6, 1)}
    assert _off(scale.judge([*own, ("k", k)], {}), "k") == {"stock_compensation": 1_296_000.0}


@pytest.mark.parametrize("val, unit", [(300_000.0, 100_000), (301_756.0, 1), (219_000.0, 1_000), (0.5, 1), (0.0, 1)])
def test_a_figure_is_printed_to_the_zeros_it_ends_in(val, unit):
    assert scale._printed_to(val) == unit


@pytest.mark.parametrize("times", [1.02, 0.5, 100, 1 / 100, 1 / 970, 1 / 3000])
def test_a_restated_figure_no_exact_step_away_stands(times):
    own = _own()
    val = own[1][1][_key("revenue", Q[1])][0] * times
    assert scale.judge([*own, ("k", {_key("revenue", Q[1]): (val, 1)})], {}) == {}


def test_a_figure_with_its_sign_turned_too_is_left_to_the_other_checks():
    own = _own()
    val = -own[1][1][_key("net_income", Q[1])][0] / 1000
    assert scale.judge([*own, ("k", {_key("net_income", Q[1]): (val, 1)})], {}) == {}


def test_a_step_apart_from_one_filing_alone_settles_nothing():
    # LiveWire's first figures were a thousand times too big, and its next report gave them right
    first = _own(1000, quarters=Q[:1])
    right = ("k", {_key("cash", Q[1]): (230e6, 1), _key("cash", Q[0]): (230e6, 1)})
    assert _off(scale.judge([*first, right], {}), "k") == {}


def test_the_first_right_figure_after_a_run_in_thousands_is_never_made_too_small():
    # New Concept Energy's filings gave thousands as dollars for a year, then gave dollars
    run = _own(1 / 1000)
    right = {key: (val * 1000, n) for key, (val, n) in run[3][1].items()}
    assert _off(scale.judge([*run, ("k", right)], {}), "k") == {}


def test_a_filing_too_big_throughout_is_put_right_where_its_eps_shows_it():
    own = _own()
    period = _key("net_income", Q[4])[1:]
    k = {_key(line, Q[4]): (val * 1000, 1) for line, val in (("net_income", 88e6), ("cash", 230e6))}
    k |= {key: (val * 1000, n) for key, (val, n) in own[3][1].items()}
    k[_key("total_assets", Q[4])] = (4e12, 1)
    judged = scale.judge([*own, ("k", k)], {"k": {period: 1 / 1000}})
    assert {key for _, key in judged} == set(k)
    for line, val in (("cash", 230e6), ("total_assets", 4e9)):  # which no other filing repeats
        assert judged[("k", _key(line, Q[4]))][:2] == (scale.OFF, pytest.approx(val))
    assert _off(scale.judge([*own, ("k", k)], {}), "k") == {}  # with no EPS to show it, nothing settles it


def test_a_single_figure_too_big_is_put_right_only_above_the_company_s_assets():
    own = _own(stock_compensation=26e3, depreciation_amortization=341e3, total_assets=80e6)
    k = {key: (val * 1000, n) for key, (val, n) in own[3][1].items() if key[0] != "total_assets"}
    k[_key("total_assets", Q[4])] = (80e6, 1)
    off = _off(scale.judge([*own, ("k", k)], {}), "k")
    assert off == {"depreciation_amortization": pytest.approx(341e3 * 1.03)}  # 341 million, beside assets of 80


def test_a_single_figure_that_ends_in_six_zeros_was_multiplied_twice():
    # Perma-Fix's report for September 2014 gave its stock compensation of a year before, 26,000, as 26 million
    own = [(a, {k: (round(v, -3), n) for k, (v, n) in f.items()}) for a, f in _own(stock_compensation=26e3, cash=9e6)]
    k = {_key("stock_compensation", Q[1]): (26e6, 1), _key("total_assets", Q[4]): (4e9, 1)}
    assert _off(scale.judge([*own, ("k", k)], {}), "k") == {"stock_compensation": 26e3}


def test_a_single_small_figure_that_ends_in_000_is_in_dollars_already():
    # Rubicon's reports gave its stock compensation as millions for two years, then rightly as 2,000
    run = _own(stock_compensation=2_000_000, total_assets=40e6)
    k = {_key("stock_compensation", Q[0]): (2_000.0, 1), _key("total_assets", Q[4]): (40e6, 1)}
    assert _off(scale.judge([*run, ("k", k)], {}), "k") == {}


def test_a_filing_in_dollars_stays_though_all_before_it_was_a_thousand_times_too_big():
    # Xenonics' old report pages were read a thousand times too big, and its first report in the tables was right
    past = [(a, {k: (round(v, -3) * 1000, n) for k, (v, n) in f.items()}) for a, f in _own()]
    k = {key: (val / 1000, n) for key, (val, n) in past[3][1].items()}
    assert _off(scale.judge([*past, ("k", k)], {}), "k") == {}


def test_a_table_of_quarters_in_thousands_says_nothing_of_the_year():
    own = _own()
    k = {key: (val / 1000 + 0.5, n) for key, (val, n) in own[3][1].items() if key[0] != "total_assets"}
    year = ("pretax_income", date(2017, 1, 1), Q[3])
    pretax = [(a, f | {("pretax_income", key[1], key[2]): (88e6, 1) for key in f if key[1]}) for a, f in own]
    k |= {year: (363_123.0, 4), _key("total_assets", Q[4]): (4e9, 1)}
    judged = scale.judge([*pretax, ("k", k)], {})
    assert ("k", year) not in judged and len(judged) == 4


def test_the_rest_of_a_filing_in_millions_is_put_right_with_the_figures_that_show_it():
    # no other filing gave Southwest's balance sheet of June 2011, which its report gave in millions
    own = _own()
    k = {_key(line, end): (val / 1e6, 1) for end in Q[3:] for line, val in (("cash", 230e6), ("total_assets", 4e9))}
    k |= {key: (val / 1e6, n) for key, (val, n) in own[3][1].items()}
    judged = scale.judge([*own, ("k", k)], {})
    assert {key for _, key in judged} == set(k)
    assert judged[("k", _key("cash", Q[4]))][:2] == (scale.OFF, 230e6)
    assert judged[("k", _key("total_assets", Q[4]))][:2] == (scale.OFF, 4e9)


def test_a_wrong_figure_never_becomes_the_yardstick_for_the_next():
    # six reports in a row give thousands as dollars, more than the company's right ones before them
    lines = {"revenue": 670_123e3, "net_income": 88_123e3, "cash": 230_123e3, "total_assets": 4_000_123e3}
    own, filings = _own(**lines), []
    for i in range(6):
        filings.append((f"k{i}", {key: (val / 1000, n) for key, (val, n) in own[i % 4][1].items()}))
    judged = scale.judge([*own, *filings], {})
    for i, (accn, figures) in enumerate(filings):
        for key in figures:
            assert judged[(accn, key)][:2] == (scale.OFF, pytest.approx(own[i % 4][1][key][0]))


def test_nothing_uses_a_filing_that_came_later():
    own = _own()
    wrong = ("k", {_key("revenue", Q[1]): (670e3, 1)})
    assert scale.judge([wrong, *own], {}).get(("k", _key("revenue", Q[1]))) is None


def test_a_company_s_eps_shows_its_net_income_s_scale():
    assert scale._fit(88e6, 1.33, 66e6) == 1
    assert scale._fit(88e3, 1.33, 66e6) == 1000
    assert scale._fit(88e9, 1.33, 66e6) == 1 / 1000
    assert scale._fit(88e3, 1.33, 66e3) is None  # a count in thousands too shows nothing
    assert scale._fit(8.8e6, 1.33, 66e6) is None
    # Future FinTech's 20,440 for 2022 was one of its companies' loss, in dollars, beside its own EPS
    assert scale._fit(20_440, -0.95, 14_323_422) is None
    assert scale._fit(20_440, 0.95, 14_323_422) is None  # with one sign, still 1.5 times off a thousand
    assert scale._fit(50e6, 1.33, 66e6) == 1  # its preferred shares' part may leave it further off
