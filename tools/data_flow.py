from diagrams import Diagram, Cluster, Edge, Node
from diagrams.aws.general import InternetAlt1
from diagrams.programming.flowchart import MultipleDocuments
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# How the data moves, from the SEC to the ratios, with every table drawn as in an ERD:
# its name, then its key columns. Bold columns name a row; public_at is when a number went public.
#   Data folder   each kind of file the SEC sends, kept as received
#   Warehouse     raw (the files loaded as received), clean (single quarters, every version),
#                 features (ratios from only what was public at each moment)
# Each arrow is a step, labeled with what it does and the key it joins on.
# Only tables that exist. A layer goes in once it is built.
# Same conventions as tools/system_architecture.py: the cluster colors and the edge kinds.
# Its lines curve, because this many crossing lines cannot keep their labels when drawn square.
# Run from the repo root: .venv/bin/python tools/data_flow.py
# ---------------------------------------------------------------------

graph_attr = {
    "fontsize": "26",
    "bgcolor": "white",
    "splines": "spline",   # many lines cross here, and square ones cannot keep their labels on them
    "nodesep": "0.5",
    "ranksep": "1.1",
    "pad": "0.4",
    "pencolor": "#263238",
    "fontname": "Sans-Serif",
    "newrank": "true",
    "dpi": "200",   # sharp when shown full screen
    "forcelabels": "true",
}

node_attr = {
    "fontsize": "15",
    "fontname": "Sans-Serif",
    "width": "1.4",
    "height": "1.4",
    "fixedsize": "true",
}

edge_cfg = {
    "ingest": {"color": "#2E7D32"},
    "transform": {"color": "#1565C0"},
    "serve": {"color": "#7B1FA2", "penwidth": "2.5"},
}
# one header color per layer, matching its box
LAYER = {"raw": ("#E3F2FD", "#1E88E5"), "clean": ("#E8F5E9", "#2E7D32"), "features": ("#FFF3E0", "#EF6C00")}


def table(name: str, layer: str, columns: list[str], keys: tuple = (), view: bool = False) -> Node:
    """A table as in an ERD. Columns in keys are bold. A view gets a dashed note under its name."""
    rows = "".join(
        f'<tr><td align="left">{"<b>" + c + "</b>" if c in keys else c}</td></tr>' for c in columns)
    note = '<br/><font point-size="11">view</font>' if view else ""
    label = (f'<<table border="0" cellborder="1" cellspacing="0" cellpadding="5" bgcolor="white" color="#90A4AE">'
             f'<tr><td bgcolor="{LAYER[layer][1]}"><font color="white"><b>{name}</b>{note}</font></td></tr>'
             f'{rows}</table>>')
    return Node(label=label, shape="plain", fixedsize="false", width="0", height="0", fontsize="13")


name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/data_flow")

with Diagram(f"{name} Data Flow", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("External APIs", graph_attr={"bgcolor": "white", "pencolor": "#BDBDBD", "style": "dashed"}):
        sec = InternetAlt1("SEC (EDGAR)")

    # Each kind of file the SEC sends, as received: the history once, then one file per company each day
    with Cluster("Data folder", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0",
                                            "labelloc": "b"}):   # clear of the lines leaving its top
        facts_files = MultipleDocuments("Company facts")
        submissions = MultipleDocuments("Submissions")
        day_lists = MultipleDocuments("Daily lists")
        ticker_lists = MultipleDocuments("Ticker lists")

    with Cluster("Warehouse", graph_attr={"bgcolor": "#FFFFFF", "style": "dashed", "pencolor": "#455A64"}):

        with Cluster("raw", graph_attr={"bgcolor": LAYER["raw"][0], "pencolor": LAYER["raw"][1], "penwidth": "2.0"}):
            tags = table("sec_tags", "raw", ["taxonomy, tag", "label", "description"], keys=("taxonomy, tag",))
            facts = table("sec_facts", "raw", ["cik", "accn", "taxonomy, tag, unit", "period_start, period_end",
                                               "val", "fetched_at"], keys=("cik", "accn", "taxonomy, tag, unit",
                                                                           "period_start, period_end"))
            filings = table("sec_filings", "raw", ["cik", "accession_number", "form", "report_date",
                                                   "acceptance_datetime", "fetched_at"],
                            keys=("cik", "accession_number"))
            companies = table("sec_companies", "raw", ["cik", "name", "tickers, exchanges", "sic_description",
                                                       "fetched_at"], keys=("cik",))
            daily = table("sec_daily", "raw", ["day", "companies", "fetched_at"], keys=("day",))
            tickers = table("sec_tickers", "raw", ["cik", "ticker, exchange", "fetched_at"],
                            keys=("cik", "fetched_at"))

        with Cluster("clean", graph_attr={"bgcolor": LAYER["clean"][0], "pencolor": LAYER["clean"][1],
                                          "penwidth": "2.0"}):
            concepts = table("concepts", "clean", ["concept", "kind, unit", "taxonomy, tag", "priority"],
                             keys=("concept", "taxonomy, tag"))
            reported = table("reported", "clean", ["cik", "concept", "period_start, period_end", "val",
                                                   "accn, form", "public_at"],
                             keys=("cik", "concept", "period_start, period_end", "public_at"))
            quarter_values = table("quarter_values", "clean", ["cik", "concept", "q_end", "val", "public_at"],
                                   keys=("cik", "concept", "q_end", "public_at"))
            fundamentals = table("fundamentals", "clean", [
                "cik", "quarter_end", "version", "public_at", "name, ticker, industry", "fiscal_year, fiscal_quarter",
                "39 numbers: income statement,", "cash flow and balance sheet"],
                keys=("cik", "quarter_end", "version"))
            fundamentals_latest = table("fundamentals_latest", "clean", ["the newest version", "of each quarter"],
                                        view=True)

        with Cluster("features", graph_attr={"bgcolor": LAYER["features"][0], "pencolor": LAYER["features"][1],
                                             "penwidth": "2.0"}):
            ratios = table("ratios", "features", [
                "cik", "quarter_end", "version", "public_at", "twelve month revenue, net income",
                "margins, ROE, ROA", "debt, liquidity, growth"], keys=("cik", "quarter_end", "version"))
            ratios_latest = table("ratios_latest", "features", ["the newest version", "of each quarter"], view=True)

    # Ingest: the history came once, then each day adds new filings. Every file lands as received.
    # The weight keeps every raw table in one column, next to the files it comes from
    sec >> Edge(**edge_cfg["ingest"], label="History once, then daily") >> facts_files
    for f in (submissions, day_lists, ticker_lists):
        sec >> Edge(**edge_cfg["ingest"]) >> f
    load = {**edge_cfg["ingest"], "weight": "10"}
    facts_files >> Edge(**load, label="Load") >> facts
    facts_files >> Edge(**load) >> tags
    submissions >> Edge(**load) >> [filings, companies]
    day_lists >> Edge(**load) >> daily
    ticker_lists >> Edge(**load) >> tickers

    # Transform: each step reads only the layer before it.
    # Edges inside a column are written target << source: dot stacks such an edge's head above its tail
    reported << Edge(**edge_cfg["transform"], minlen="0", label="tag: which line") << concepts
    facts >> Edge(**edge_cfg["transform"], label="numbers") >> reported
    filings >> Edge(**edge_cfg["transform"], label="accn: public_at") >> reported
    reported >> Edge(**edge_cfg["transform"], label="single quarters") >> quarter_values
    quarter_values >> Edge(**edge_cfg["transform"], label="one row per version") >> fundamentals
    filings >> Edge(**edge_cfg["transform"], label="quarter ends") >> fundamentals
    companies >> Edge(**edge_cfg["transform"], label="cik: name, ticker") >> fundamentals
    fundamentals >> Edge(**edge_cfg["transform"], label="twelve months") >> ratios

    # Serve: the newest versions, for looking, under the table they come from
    fundamentals_latest << Edge(**edge_cfg["serve"], minlen="0") << fundamentals
    ratios_latest << Edge(**edge_cfg["serve"], minlen="0") << ratios
