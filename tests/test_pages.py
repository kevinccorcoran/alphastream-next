"""Reading a figure's sign from a report's printed page."""

from engine import pages

# Small pages shaped like the reports read by hand on 2026-12-01


def _page(*rows, text="", facts=""):
    """A report page: a statement with these rows, each a list of cells, then some text and inline figures."""
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<html><body><table>{body}</table><p>{text}</p>{facts}</body></html>"


def _sign(page, val, start=None, end=None):
    return pages.printed_sign(pages.lines(page), val, start, end)


def test_a_figure_in_brackets_is_a_loss():
    # Durata's annual report gave its first quarter of 2012 as 8,257,510 above zero, and printed (8,257,510)
    page = _page(["Net loss", "$", "(8,257,510", ")", "$", "(19,187,753", ")"])
    assert _sign(page, 8_257_510) == -1


def test_a_bracket_the_page_never_closes_still_counts():
    page = _page(["Net income (loss)", "$", "( 132,253", ")", "$", "( 1,857,430", "$", "3,139,918"])
    assert _sign(page, 1_857_430) == -1


def test_a_figure_with_no_brackets_under_a_line_named_for_a_loss_is_a_loss():
    # Bionano's annual report printed its quarters under "Net Loss" with no brackets, and tagged them above zero
    page = _page(["Net Loss", "$", "3,847,362", "$", "3,311,476"])
    assert _sign(page, 3_847_362) == -1


def test_a_figure_with_no_brackets_under_a_line_for_income_and_loss_is_a_profit():
    # Fresh Del Monte's annual report printed its second quarter of 2014 as 64.3 and tagged it below zero
    page = _page(
        ["Net income (loss) attributable to Fresh Del Monte Produce Inc.", "58.6", "64.3", "19.9", "(0.4", ")"]
    )
    assert _sign(page, -64_300_000) == 1
    assert _sign(page, -19_900_000) == 1
    assert _sign(page, -400_000) is None  # 0.4 is too short a number to find a line by


def test_a_line_named_for_a_loss_with_its_profit_in_brackets_reads_the_other_way():
    # a company whose statement says "Net loss (income)": 9,575 is a loss, (154) a profit
    page = _page(["Net loss (income)", "6,530", "(154", ")", "9,575", "2,890"])
    assert _sign(page, 9_575_000) == -1
    assert _sign(page, -154_000) == 1
    assert _sign(_page(["Net (income) loss for the period", "(6,794,232", ")", "427,825"]), 6_794_232) == 1


def test_a_sentence_settles_a_figure_no_table_prints():
    # Riley Exploration Permian's quarterly report gave 2016 as 4,200,000 above zero, from its notes
    page = _page(text="During 2016, the Company incurred a net loss of approximately $4.2 million. In addition")
    assert _sign(page, 4_200_000) == -1


def test_a_sentence_reads_brackets_as_its_words_say():
    # a report's notes: "recorded net income (loss) of $8,127,313, $(3,753,268) and $(6,610,119), respectively"
    page = _page(text="the Company recorded net income (loss) of $ 8,127,313 , $( 3,753,268 ) and $( 6,610,119 ) .")
    assert _sign(page, 3_753_268) == -1
    assert _sign(page, -8_127_313) == 1


def test_per_share_and_comprehensive_lines_have_no_vote():
    page = _page(["Net loss per share, basic", "(0.20", ")"], ["Comprehensive loss", "(1,234", ")"])
    assert _sign(page, 1_234) is None


def test_a_row_that_prints_the_figure_both_ways_has_no_vote():
    # a statement of equity can move the figure between two columns
    page = _page(["Net income", "1,399,670", "(1,399,670", ")"], ["NET INCOME (LOSS)", "$", "1,399,670"])
    assert _sign(page, -1_399_670) == 1


def test_a_tagged_figure_counts_as_printed_not_as_tagged():
    # Manitowoc's report tagged its third quarter of 2021 above zero, inside brackets: a loss of 0.2 million
    fact = (
        '<table><tr><td>Net income (loss)</td><td>$</td><td>(<ix:nonFraction name="us-gaap:NetIncomeLoss" '
        'contextRef="c1" unitRef="usd" scale="6" decimals="-5">0.2</ix:nonFraction></td><td>)</td></tr></table>'
        '<xbrli:context id="c1"><xbrli:entity/><xbrli:period><xbrli:startDate>2021-07-01</xbrli:startDate>'
        "<xbrli:endDate>2021-09-30</xbrli:endDate></xbrli:period></xbrli:context>"
    )
    found = pages.lines(f"<html><body>{fact}</body></html>")
    tagged = [line for line in found if line["kind"] == "fact"]
    assert tagged[0]["sign"] == "" and tagged[0]["period_end"] == "2021-09-30"
    assert pages.printed_sign(found, 200_000, "2021-07-01", "2021-09-30") == -1
    # for a period the page does not tag there, 0.2 is too short a number to find the line by
    assert pages.printed_sign(found, 200_000, "2020-07-01", "2020-09-30") is None


def test_a_tagged_figure_in_a_sentence_takes_the_words_before_it():
    # Nuvve's quarterly report tagged 2020's net income as 4.9 million above zero, in its notes
    fact = (
        "<p>Nuvve incurred net losses of approximately $62.4 million as of June 30, 2022, and $27.2 million and $"
        '<ix:nonFraction name="us-gaap:ProfitLoss" contextRef="y" scale="6">4.9</ix:nonFraction> million for '
        'the years ended December 31, 2021, and 2020</p><xbrli:context id="y"><xbrli:period>'
        "<xbrli:startDate>2020-01-01</xbrli:startDate><xbrli:endDate>2020-12-31</xbrli:endDate></xbrli:period>"
        "</xbrli:context>"
    )
    assert pages.printed_sign(pages.lines(fact), 4_900_000, "2020-01-01", "2020-12-31") == -1


def test_a_large_company_prints_whole_millions():
    # Avaya's annual report for 2020 prints its net income in millions, with no decimals
    page = _page(["Net (loss) income", "$", "( 680 )", "$", "( 671 )", "$", "287", "$", "2,977"])
    assert _sign(page, 2_977_000_000) == 1
    assert _sign(page, 671_000_000) == -1
    assert _sign(page, 680_000_000) is None  # 680 counts as two digits: too round a number to find a line by


def test_a_short_number_does_not_find_another_figures_line():
    # Kennedy-Wilson's annual report for 2013 tagged its third quarter of 2012 as -4.2 million, rightly: the loss of
    # its common shareholders. Other lines print another 4.2 as a profit
    page = _page(
        ["Net (loss) income attributable to Kennedy-Wilson Holdings, Inc.", "(6.4", ")", "4.2", "6.3"],
        ["Net income", "4.2", "2.5", "6.7"],
        [
            "Net (loss) income attributable to Kennedy-Wilson Holdings, Inc. common shareholders",
            "(1.3",
            ")",
            "(4.2",
            ")",
        ],
    )
    assert _sign(page, -4_200_000) is None


def test_places_that_print_the_figure_with_different_signs_settle_nothing():
    # Avaya's annual report for 2020 prints 2,977 as a profit on its statements, and once under "Net loss"
    page = _page(
        ["NET (LOSS) INCOME", "$", "( 680 )", "$", "( 671 )", "$", "287", "$", "2,977"],
        ["Net (loss) income", "$", "( 680 )", "$", "( 671 )", "$", "287", "$", "2,977"],
        ["Net loss", "2,977", "2,977"],
    )
    assert _sign(page, 2_977_000_000) is None


def test_a_line_named_for_a_loss_that_mixes_brackets_says_nothing():
    # Kopin's annual report for 2014 prints its quarters of 2013 on a line named for a loss: a profit of 21,634 with no
    # brackets, then three losses in brackets
    page = _page(
        ["Net loss attributable to the controlling interest", "$", "21,634", "$", "(7,910", ")", "$", "(8,771", ")"]
    )
    assert _sign(page, 21_634_000) is None
    assert _sign(page, 7_910_000) is None


def test_lines_about_another_figure_have_no_vote():
    # what a sold business earned, one class of shares' part, and a pension plan's loss are not net income
    page = _page(
        ["Net loss (income) from discontinued operations, net of tax", "( 6,721", ")", "952"],
        ["Less: Net income (loss) allocable to Class B Ordinary Shares", "( 734,886", ")", "26,641"],
        ["Net loss (gain)", "( 5,710 )", "1,787"],
    )
    assert _sign(page, 6_721_000) is None
    assert _sign(page, 26_641) is None
    assert _sign(page, 1_787_000_000) is None


def test_sentences_that_disagree_settle_nothing():
    page = _page(text="The Company had a net loss of $ 8,127,313 in 2023. Net income of $ 8,127,313 was reported.")
    assert _sign(page, 8_127_313) is None


def test_a_page_that_never_prints_the_figure_settles_nothing():
    assert _sign(_page(["Net loss", "(5", ")"], text="Revenue was $3.1 million."), 8_257_510) is None
    assert _sign(_page(["Net loss", "(8,257,510", ")"]), 0) is None
