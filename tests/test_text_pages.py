"""Old report pages set as plain text: their statements read by where each number stands."""

from datetime import date

from engine import old_pages, text_pages

SHEET = """
                          ACME CORPORATION AND SUBSIDIARIES
                        CONDENSED CONSOLIDATED BALANCE SHEETS
                                   (In thousands)
<TABLE>
<CAPTION>
                                                    June 30,      December 31,
                                                      2008            2007
                                                  ------------    ------------
<S>                                               <C>             <C>
ASSETS
Current assets:
  Cash and cash equivalents ....................  $     10,039    $     13,399
  Accounts receivable, net of allowances of $73            303           1,885
                                                  ------------    ------------
    Total current assets .......................        10,342          15,284
Property and equipment, net ....................         3,759           4,047
                                                  ------------    ------------
Total assets ...................................  $     14,101    $     19,331
                                                  ============    ============
LIABILITIES AND SHAREHOLDERS' EQUITY
Current liabilities:
  Accounts payable .............................  $      1,848    $      2,146
                                                  ------------    ------------
Total liabilities ..............................         1,848           2,146
Shareholders' equity:
  Common stock .................................        94,307          92,374
  Accumulated deficit ..........................       (82,054)        (75,189)
                                                  ------------    ------------
Total shareholders' equity .....................        12,253          17,185
                                                  ------------    ------------
Total liabilities and shareholders' equity .....  $     14,101    $     19,331
                                                  ============    ============
</TABLE>
                 See accompanying notes to financial statements.
                                       3
<PAGE>
"""
INCOME = """
                   CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS
                                             Three Months Ended    Six Months Ended
                                                  June 30,             June 30,
                                             ------------------   ------------------
                                               2008      2007       2008      2007
                                             --------  --------   --------  --------
                                             (In thousands, except per share amounts)
Net sales                                    $  1,622  $  2,662   $  4,192  $  4,897
Cost of sales                                     903     1,663      2,004     2,957
                                             --------  --------   --------  --------
Net loss                                     $ (4,266) $ (2,155)  $ (6,865) $ (9,047)
                                             ========  ========   ========  ========
Net loss per share - basic and diluted       $  (0.16) $  (0.05)  $  (0.25) $  (0.21)
"""


def _read(page, form="10-Q", day=date(2008, 6, 30)):
    return {(f.figure, f.days): f.val for f in old_pages.read([page], form, day)}


def test_a_plain_text_report_gives_its_figures_by_their_columns():
    got = _read(SHEET + INCOME)
    assert got["total_assets", 0] == 14_101_000
    assert got["cash", 0] == 10_039_000
    assert got["equity", 0] == 12_253_000
    assert got["retained_earnings", 0] == -82_054_000
    assert got["revenue", 91] == 1_622_000 and got["revenue", 183] == 4_192_000
    assert got["net_income", 91] == -4_266_000 and got["net_income", 183] == -6_865_000
    assert got["eps_basic", 91] == -0.16


def test_text_set_as_printed_within_a_web_page_is_read_the_same_way():
    page = f"<html><p>Item 1.</p><pre>{SHEET.replace('<TABLE>', '').replace('</TABLE>', '')}</pre><p>More</p></html>"
    assert _read(page)["total_assets", 0] == 14_101_000


def test_text_set_as_printed_within_a_frame_is_read_too():
    page = f"<table><tr><td><pre>{INCOME}</pre></td></tr></table>"
    assert _read(page)["net_income", 91] == -4_266_000


def test_a_name_one_space_from_its_number_still_gives_it():
    line = "Accounts receivable, net of allowances of $73            303           1,885"
    long = "Accounts receivable, net of the allowances of $73 now    303           1,885"
    tight = "Accounts receivable, net of allowances of $73 and more 6,303         1,885"
    assert len(line) == len(long)
    sheet = SHEET.replace(line, tight).replace("10,342          15,284", "16,342          15,284")
    table = next(b for b in text_pages.blocks(sheet) if not isinstance(b, str))
    row = next(r for r in table.rows if r[0].text.startswith("Accounts receivable"))
    assert [c.text for c in row[1:]] == ["6,303", "1,885"]


def test_a_number_that_fits_no_column_gives_the_line_none():
    sheet = SHEET.replace(
        "Total assets ...................................  $     14,101    $     19,331",
        "Total assets ..........................  $     14,101    $     19,331",
    )
    assert ("total_assets", 0) not in _read(sheet)


def test_ruled_lines_and_page_numbers_are_no_figures():
    blocks = text_pages.blocks(
        "Name of the line            1,234     5,678\n- ----------------------  --------  --------\n     - 3 -\n"
        "Other line                  2,345     6,789\n"
    )
    (table,) = [b for b in blocks if not isinstance(b, str)]
    assert [[c.text for c in row] for row in table.rows] == [
        ["Name of the line", "1,234", "5,678"],
        ["Other line", "2,345", "6,789"],
    ]


def test_dates_one_space_apart_each_head_their_own_column():
    text = SHEET.replace("June 30,      December 31,", " June 30, 2008 December 31, 2007").replace(
        "                                                      2008            2007\n", ""
    )
    assert _read(text)["total_assets", 0] == 14_101_000


def test_a_page_of_web_tables_is_no_plain_text():
    assert text_pages.is_text(SHEET) and not text_pages.is_text("<p>Item 1</p><table><tr><td>1</td></tr></table>")


def test_a_sentence_over_two_lines_is_no_title():
    text = """
      Condensed unaudited balance sheets for the years ended September 30,
2006 and 2005, converted into U.S. dollars at the then-current rate of
exchange, are as follows:
(DOLLARS IN THOUSANDS)                          2006       2005
- ----------------------                         -------    -------
Current assets . . . . . . . . . . . . . . .   $12,844    $14,754
Other assets . . . . . . . . . . . . . . . .     1,757      1,514
Total assets . . . . . . . . . . . . . . . .   $14,601    $16,268
Liabilities. . . . . . . . . . . . . . . . .   $ 6,638    $ 7,334
Shareholders' equity . . . . . . . . . . . .     7,963      8,934
Total liabilities and equity . . . . . . . .   $14,601    $16,268
"""
    assert _read(text, "10-K", date(2006, 9, 30)) == {}


def test_a_unit_of_000s_with_more_in_its_brackets_is_thousands():
    text = SHEET.replace("(In thousands)", "(000's, except share amounts)")
    assert _read(text)["total_assets", 0] == 14_101_000


def test_a_table_of_percentages_of_sales_is_no_statement():
    text = """
Consolidated Statements of Income:

                                             Three Months Ended
                                                  June 30,
                                             2006         2005
Net sales                                   100.0 %      100.0 %
Cost of sales                                60.7         60.4
Gross profit                                 39.3         39.6
Net income                                    8.8          6.1
"""
    assert _read(text) == {}
