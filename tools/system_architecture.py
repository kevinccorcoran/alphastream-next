from diagrams import Diagram, Cluster, Edge
from diagrams.aws.general import InternetAlt1
from diagrams.custom import Custom
from diagrams.onprem.client import User
from diagrams.onprem.database import Duckdb
from diagrams.programming.flowchart import MultipleDocuments
from diagrams.programming.language import Python
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# Only what runs today (Kevin, 2026-11-03). A part goes in once it is built.
#   Source           the SEC: its history loaded once from bulk files,
#                    then a daily fetch adds new filings to the same warehouse
#   This Mac
#     Docker         Dagster, which starts the daily fetch at 13:00, the engine,
#                    and the live warehouse. Only the engine opens it.
#     Data folder    raw files kept as received, and the copy each job swaps in
#     How you see it DBeaver, opening the copy, and Allure, checking it every day at 14:00
# Every edge runs straight. The engine's column holds Dagster above it and the raw files
# below it. The live warehouse's column holds the copy below it, so data flows down to Kevin.
# Same conventions as elt-canonical-data/tools/project_diagram.py:
# the icons, the cluster colors and the four edge kinds.
# The title takes the project name from pyproject.toml, so after tools/rename.sh
# a redraw carries the new name.
# Run from the repo root: .venv/bin/python tools/system_architecture.py
# ---------------------------------------------------------------------

graph_attr = {
    "fontsize": "26",
    "bgcolor": "white",
    "splines": "ortho",
    "nodesep": "0.9",   # room for the labels between Docker and the data folder
    "ranksep": "0.8",
    "pad": "0.4",
    "pencolor": "#263238",
    "fontname": "Sans-Serif",
    "newrank": "true",
    "dpi": "200",   # sharp when shown full screen in a demo
}

node_attr = {
    "fontsize": "15",
    "fontname": "Sans-Serif",
    "width": "1.4",
    "height": "1.4",
    "fixedsize": "true",
}

edge_cfg = {
    "orchestrate": {"style": "dashed", "color": "#D32F2F"},
    "ingest": {"color": "#2E7D32"},
    "transform": {"color": "#1565C0"},
    "serve": {"color": "#7B1FA2", "penwidth": "2.5"},
}
# An arrow inside a column runs down. dot stacks such an edge's head above its tail, so these
# are written target << source. The label hangs off the top end, right of the line
column = {"minlen": "0", "labelfontsize": "13"}
icons = Path("tools/icons").resolve()

name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/system_architecture")

with Diagram(f"{name} System Architecture", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("External APIs", graph_attr={"bgcolor": "white", "pencolor": "#BDBDBD", "style": "dashed"}):
        sec = InternetAlt1("SEC (EDGAR)")

    with Cluster("This Mac", graph_attr={"bgcolor": "#E1F5FE", "pencolor": "#0288D1", "penwidth": "2.0"}):

        # Left to right, dot stacks what comes first at the bottom: the data folder goes below Docker.
        # Its title sits at its bottom, clear of the arrows coming in from above
        with Cluster("Data folder", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0", "labelloc": "b"}):
            raw = MultipleDocuments("Raw files")
            copy = Duckdb("Warehouse copy")

        with Cluster("Docker", graph_attr={"bgcolor": "#FFFFFF", "style": "dashed", "pencolor": "#455A64"}):
            dagster = Custom("Dagster", str(icons / "dagster.png"))
            engine = Python("engine")
            live = Duckdb("Live warehouse")

        with Cluster("How you see it", graph_attr={"bgcolor": "#F3E5F5", "pencolor": "#7B1FA2", "penwidth": "2.0"}):
            dbeaver = Custom("DBeaver", str(icons / "dbeaver.png"))
            allure = Custom("Allure", str(icons / "allure.png"))

    kevin = User("Kevin")

    # Orchestrate: Dagster starts the daily fetch, one job at a time. Its label is wide, so it sits further out
    engine << Edge(**edge_cfg["orchestrate"], headlabel="Daily 13:00", labelangle="70", labeldistance="5", **column) << dagster

    # Ingest: the history came once from the bulk files, then each day adds new filings. Every pull lands as received
    sec >> Edge(**edge_cfg["ingest"], label="History once, then daily") >> engine
    raw << Edge(**edge_cfg["ingest"], headlabel="Save", labelangle="45", labeldistance="4", **column) << engine

    # Transform: only the engine opens the live warehouse
    engine >> Edge(**edge_cfg["transform"], label="Load") >> live

    # Serve: each job ends by swapping in the copy, which DBeaver opens and Allure checks
    copy << Edge(**edge_cfg["serve"], headlabel="Copy", labelangle="45", labeldistance="4", **column) << live
    copy >> Edge(**edge_cfg["serve"]) >> dbeaver
    # This one bends up to Allure. A full-width label makes dot route it as a clean L but leaves the text off
    # the line, so that label is invisible and the text rides above the line's long flat stretch instead
    copy >> Edge(**edge_cfg["serve"], label="Check 14:00", fontcolor="#00000000", taillabel="Check 14:00",
                 labelfontcolor="#2D3436", labelangle="13", labeldistance="6.8", labelfontsize="13") >> allure
    dbeaver >> Edge(**edge_cfg["serve"]) >> kevin
    allure >> Edge(**edge_cfg["serve"]) >> kevin
