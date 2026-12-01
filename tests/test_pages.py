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
    assert _sign(page, -400_000) == -1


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
    assert pages.printed_sign(found, 200_000, "2020-07-01", "2020-09-30") == -1  # the row still prints it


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


def test_a_page_that_never_prints_the_figure_settles_nothing():
    assert _sign(_page(["Net loss", "(5", ")"], text="Revenue was $3.1 million."), 8_257_510) is None
    assert _sign(_page(["Net loss", "(8,257,510", ")"]), 0) is None
