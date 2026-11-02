from diagrams import Diagram, Cluster, Edge
from diagrams.aws.general import InternetAlt1
from diagrams.custom import Custom
from diagrams.gcp.devtools import Scheduler
from diagrams.generic.network import Firewall
from diagrams.onprem.client import User
from diagrams.onprem.database import Duckdb
from diagrams.onprem.vcs import Github
from diagrams.programming.flowchart import Document, MultipleDocuments
from diagrams.programming.language import Python
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# The local setup: everything runs on this Mac, with no Docker.
#   Sources:  SEC filings from EDGAR, and prices with volume (source to choose).
#   Engine:   the Python package in .venv. Each job is one command:
#             pull, load, build, train, judge, report. launchd starts it daily.
#   Data:     the data folder. Raw Parquet files, never overwritten, and one
#             DuckDB file. Only the engine writes it.
#   Looking:  reports, and DBeaver opening the DuckDB file read only, between runs.
# No Docker here: DuckDB is a library, not a server, and its file lock does not
# cross between macOS and a container (tested 2026-11-02). On a server later the
# same engine runs in Docker, with everything inside one machine.
# Nodes are where data rests. Edges are the engine's jobs.
# The title takes the project name from pyproject.toml, so after tools/rename.sh
# a redraw carries the new name.
# Run from the repo root: .venv/bin/python tools/system_architecture.py
# ---------------------------------------------------------------------

graph_attr = {
    "fontsize": "26",
    "bgcolor": "white",
    "splines": "ortho",
    "nodesep": "0.5",
    "ranksep": "0.8",
    "pad": "0.4",
    "pencolor": "#263238",
    "fontname": "Sans-Serif",
    "newrank": "true",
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
    "code": {"color": "#455A64"},
    "ingest": {"color": "#2E7D32"},
    "transform": {"color": "#1565C0"},
    "serve": {"color": "#7B1FA2", "penwidth": "2.5"},
    "read_only": {"color": "#7B1FA2", "style": "dashed"},
}
spine = {"weight": "8"}
tail = {"labeldistance": "4.5", "labelangle": "18", "labelfontsize": "13"}

name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/system_architecture")

with Diagram(f"{name} · Local Setup · everything on this Mac", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("Data sources", graph_attr={"bgcolor": "white", "pencolor": "#BDBDBD", "style": "dashed"}):
        sec = InternetAlt1("SEC filings\n(EDGAR)")
        prices = InternetAlt1("Prices + volume\n(source to choose)")

    repo = Github("GitHub repo\n(the code)")

    with Cluster("This Mac  ·  no Docker", graph_attr={"bgcolor": "#E1F5FE", "pencolor": "#0288D1", "penwidth": "2.0"}):
        timer = Scheduler("Daily timer\n(launchd)")

        with Cluster("Python 3.11  ·  .venv", graph_attr={"bgcolor": "#FFFFFF", "style": "dashed", "pencolor": "#455A64"}):
            engine = Python("engine\none command\nper job")

        with Cluster("Data folder  ·  ./data", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0"}):
            raw = MultipleDocuments("Raw files\n(Parquet)")

            with Cluster("Warehouse  ·  one DuckDB file", graph_attr={"bgcolor": "#E8F5E9", "pencolor": "#2E7D32"}):
                clean = Duckdb("Clean data\npoint in time")
                features = Duckdb("Features")
                check = Firewall("Look-ahead\ncheck")
                predictions = Duckdb("Predictions")
                backtest = Duckdb("Backtest\nvs the pool")

        with Cluster("How you see it", graph_attr={"bgcolor": "#F3E5F5", "pencolor": "#7B1FA2", "penwidth": "2.0"}):
            reports = Document("Reports")
            dbeaver = Custom("DBeaver\nread only,\nbetween runs", str(Path("tools/icons/dbeaver.png").resolve()))

    kevin = User("Kevin")

    # Code and clock. The timer sits beside the engine, so the sources and the repo form one column on the left
    repo >> Edge(**edge_cfg["code"]) >> engine
    sec >> Edge(style="invis") >> timer
    timer >> Edge(**edge_cfg["orchestrate"], constraint="false") >> engine

    # Ingest: everything lands as received, stamped with when it arrived
    sec >> Edge(**edge_cfg["ingest"], taillabel="Fetch", **tail) >> engine
    prices >> Edge(**edge_cfg["ingest"], taillabel="Fetch", **tail) >> engine
    engine >> Edge(**edge_cfg["ingest"], **spine, label="Save") >> raw

    # Warehouse: point in time first, then features, the check, the model and the judge
    raw >> Edge(**edge_cfg["transform"], **spine, label="Load") >> clean
    clean >> Edge(**edge_cfg["transform"], **spine, label="Build") >> features
    features >> Edge(**edge_cfg["transform"], **spine) >> check
    check >> Edge(**edge_cfg["transform"], **spine, label="Train") >> predictions
    predictions >> Edge(**edge_cfg["transform"], **spine, label="Judge") >> backtest

    # How you see it: reports, and DBeaver reading the file only when no job runs
    backtest >> Edge(**edge_cfg["serve"], **spine, label="Report") >> reports
    reports >> Edge(**edge_cfg["serve"], **spine, label="Read") >> kevin
    backtest >> Edge(**edge_cfg["read_only"]) >> dbeaver
    dbeaver >> Edge(**edge_cfg["read_only"]) >> kevin
