"""A report's own data file: the figures the SEC's tables would hold, read safely."""

import pytest

from engine import data_files

CONTEXTS = """
  <xbrli:context id="q3"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:startDate>2024-07-01</xbrli:startDate><xbrli:endDate>2024-09-30</xbrli:endDate>
    </xbrli:period></xbrli:context>
  <xbrli:context id="now"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:instant>2024-09-30</xbrli:instant></xbrli:period></xbrli:context>
  <xbrli:context id="segment"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    <xbrli:segment><xbrldi:explicitMember dimension="us-gaap:StatementBusinessSegmentsAxis">acme:WidgetsMember
    </xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2024-07-01</xbrli:startDate>
    <xbrli:endDate>2024-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="parent"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000002</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:startDate>2024-07-01</xbrli:startDate><xbrli:endDate>2024-09-30</xbrli:endDate>
    </xbrli:period></xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <xbrli:unit id="eur"><xbrli:measure>iso4217:EUR</xbrli:measure></xbrli:unit>
  <xbrli:unit id="shares"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>
  <xbrli:unit id="usdPerShare"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure>
    </xbrli:unitNumerator><xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator>
    </xbrli:divide></xbrli:unit>
  <dei:DocumentFiscalYearFocus contextRef="q3">2024</dei:DocumentFiscalYearFocus>
  <dei:DocumentFiscalPeriodFocus contextRef="q3">Q3</dei:DocumentFiscalPeriodFocus>"""


def instance(facts: str) -> bytes:
    """A data file of Acme's, company 1, for its third quarter of 2024, with these figures."""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
  xmlns:us-gaap="http://fasb.org/us-gaap/2024" xmlns:dei="http://xbrl.sec.gov/dei/2024"
  xmlns:xbrldi="http://xbrl.org/2006/xbrldi" xmlns:acme="http://acme.example/20240930"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">{CONTEXTS}
  {facts}
</xbrli:xbrl>""".encode()


def test_the_data_file_is_the_one_made_from_an_inline_page_or_else_the_only_other_xml_file():
    inline = ["acme-20240930.htm", "acme-20240930_htm.xml", "acme-20240930.xsd", "acme-20240930_cal.xml",
              "acme-20240930_def.xml", "acme-20240930_lab.xml", "acme-20240930_pre.xml", "FilingSummary.xml"]  # fmt: skip
    assert data_files.data_file(inline) == "acme-20240930_htm.xml"
    older = ["acme10q.htm", "acme-20120930.xml", "acme-20120930.xsd", "acme-20120930_lab.xml", "FilingSummary.xml"]
    assert data_files.data_file(older) == "acme-20120930.xml"
    viewer = ["acme10q.htm", "acme-20100630.xml", "acme-20100630_pre.xml", "R1.xml", "R2.xml", "defnref.xml"]
    assert data_files.data_file(viewer) == "acme-20100630.xml"  # the old viewer's pages sit beside it until 2013
    assert data_files.data_file(["acme10q.htm", "FilingSummary.xml"]) is None  # filed with none
    assert data_files.data_file(["one.xml", "two.xml"]) is None  # which one cannot be told


def test_only_the_company_s_own_figures_with_no_dimension_in_dollars_or_shares_under_standard_names_are_read():
    read = data_files.read(
        instance("""
  <us-gaap:Revenues contextRef="q3" unitRef="usd" decimals="-3">120000</us-gaap:Revenues>
  <us-gaap:Revenues contextRef="segment" unitRef="usd" decimals="-3">80000</us-gaap:Revenues>
  <us-gaap:Revenues contextRef="q3" unitRef="eur" decimals="-3">110000</us-gaap:Revenues>
  <acme:WidgetSales contextRef="q3" unitRef="usd" decimals="-3">80000</acme:WidgetSales>
  <us-gaap:Assets contextRef="now" unitRef="usd" decimals="-3">1000000</us-gaap:Assets>
  <us-gaap:EarningsPerShareBasic contextRef="q3" unitRef="usdPerShare" decimals="2">1.20</us-gaap:EarningsPerShareBasic>
  <dei:EntityCommonStockSharesOutstanding contextRef="now" unitRef="shares" decimals="INF">50
  </dei:EntityCommonStockSharesOutstanding>
  <us-gaap:NetIncomeLoss contextRef="q3" unitRef="usd" xsi:nil="true"/>
  <us-gaap:NetIncomeLoss contextRef="parent" unitRef="usd" decimals="-3">5000</us-gaap:NetIncomeLoss>"""),
        cik=1,
    )
    assert read.figures == [
        ("dei", "EntityCommonStockSharesOutstanding", "shares", None, "2024-09-30", 50.0, "INF"),
        ("us-gaap", "Assets", "USD", None, "2024-09-30", 1_000_000.0, "-3"),
        ("us-gaap", "EarningsPerShareBasic", "USD/shares", "2024-07-01", "2024-09-30", 1.2, "2"),
        ("us-gaap", "Revenues", "USD", "2024-07-01", "2024-09-30", 120_000.0, "-3"),
    ]  # not a segment's, nor in euros, nor under the company's own name, nor one filed empty
    assert (read.fy, read.fp) == (2024, "Q3")
    assert read.other_company == 1  # a parent's figure in a file it filed with the company


def test_a_figure_given_twice_keeps_its_most_exact_value_and_two_just_as_exact_that_disagree_keep_neither():
    read = data_files.read(
        instance("""
  <us-gaap:Revenues contextRef="q3" unitRef="usd" decimals="-3">120000</us-gaap:Revenues>
  <us-gaap:Revenues contextRef="q3" unitRef="usd" decimals="0">120400</us-gaap:Revenues>
  <us-gaap:CostOfRevenue contextRef="q3" unitRef="usd" decimals="-3">60000</us-gaap:CostOfRevenue>
  <us-gaap:CostOfRevenue contextRef="q3" unitRef="usd" decimals="-3">70000</us-gaap:CostOfRevenue>
  <us-gaap:Assets contextRef="now" unitRef="usd" decimals="-3">1000000</us-gaap:Assets>
  <us-gaap:Assets contextRef="now" unitRef="usd" decimals="-3">1000000</us-gaap:Assets>"""),
        cik=1,
    )
    assert [(f[1], f[5]) for f in read.figures] == [("Assets", 1_000_000.0), ("Revenues", 120_400.0)]
    assert read.disagree == 1


def test_a_report_the_sec_s_tables_hold_is_read_for_its_retained_earnings_under_a_name_of_the_company_s_own_alone():
    line = "acme:RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax"
    read = data_files.read(
        instance(f"""
  <us-gaap:StockholdersEquity contextRef="now" unitRef="usd" decimals="-6">59391000000</us-gaap:StockholdersEquity>
  <us-gaap:RetainedEarningsAccumulatedDeficit contextRef="now" unitRef="usd" decimals="-6">1000000
  </us-gaap:RetainedEarningsAccumulatedDeficit>
  <{line} contextRef="now" unitRef="usd" decimals="-6">-4101000000</{line}>
  <{line} contextRef="segment" unitRef="usd" decimals="-6">-1000000</{line}>
  <{line} contextRef="parent" unitRef="usd" decimals="-6">-2000000</{line}>
  <{line} contextRef="now" unitRef="eur" decimals="-6">-3000000</{line}>
  <acme:AccumulatedOtherComprehensiveIncome contextRef="now" unitRef="usd" decimals="-6">1364000000
  </acme:AccumulatedOtherComprehensiveIncome>"""),
        cik=1,
        own=data_files.RETAINED,
    )
    assert read.figures == [
        ("acme", line.split(":")[1], "USD", None, "2024-09-30", -4_101_000_000.0, "-6"),
    ]  # not under a standard name, nor a segment's, nor another company's, nor in euros, nor another line of its own
    assert (read.fy, read.fp) == (2024, "Q3")
    assert read.other_company == 1


def test_a_report_the_sec_s_tables_hold_is_read_for_its_average_share_counts_under_names_of_the_company_s_own_alone():
    spelled, short = "WeightedAverageNumberSharesOutstandingBasicAndDiluted", "WeightedAvgSharesDiluted"
    read = data_files.read(
        instance(f"""
  <us-gaap:EarningsPerShareBasicAndDiluted contextRef="q3" unitRef="usdPerShare" decimals="2">0.42
  </us-gaap:EarningsPerShareBasicAndDiluted>
  <us-gaap:WeightedAverageNumberOfSharesOutstandingBasic contextRef="q3" unitRef="shares" decimals="-3">1000
  </us-gaap:WeightedAverageNumberOfSharesOutstandingBasic>
  <acme:{spelled} contextRef="q3" unitRef="shares" decimals="0">56075747</acme:{spelled}>
  <acme:{spelled} contextRef="segment" unitRef="shares" decimals="0">1</acme:{spelled}>
  <acme:{spelled} contextRef="parent" unitRef="shares" decimals="0">2</acme:{spelled}>
  <acme:{short} contextRef="q3" unitRef="shares" decimals="-3">56100000</acme:{short}>
  <acme:SharesUsedInComputingNetIncomePerShare contextRef="q3" unitRef="shares" decimals="0">3
  </acme:SharesUsedInComputingNetIncomePerShare>"""),
        cik=1,
        own=data_files.AVERAGE_SHARES,
    )
    assert read.figures == [
        ("acme", spelled, "shares", "2024-07-01", "2024-09-30", 56_075_747.0, "0"),
        ("acme", short, "shares", "2024-07-01", "2024-09-30", 56_100_000.0, "-3"),
    ]  # not under a standard name, nor a segment's, nor another company's, nor another line of its own
    assert (read.fy, read.fp) == (2024, "Q3")


def test_a_file_of_another_company_gives_none_of_its_figures():
    read = data_files.read(instance('<us-gaap:Revenues contextRef="q3" unitRef="usd">1</us-gaap:Revenues>'), cik=9)
    assert read.figures == [] and read.other_company == 1 and read.fy is None


@pytest.mark.parametrize(
    "data",
    [
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa">]><x>&a;&a;</x>',
        b'<?xml version="1.0"?><!DOCTYPE x SYSTEM "http://example.com/x.dtd"><x/>',
        b"<xbrli:xbrl",
    ],
)
def test_a_file_that_declares_a_document_type_or_cannot_be_read_is_refused(data):
    with pytest.raises(ValueError):
        data_files.read(data, cik=1)
