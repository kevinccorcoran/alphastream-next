from diagrams import Diagram, Cluster, Edge
from diagrams.custom import Custom
from diagrams.gcp.devtools import Scheduler
from diagrams.onprem.client import User
from diagrams.onprem.database import Duckdb
from diagrams.programming.flowchart import Document, MultipleDocuments
from diagrams.programming.language import Python
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# The local setup, drawn to the sketch Kevin approved on 2026-11-02:
#   This Mac
#     Daily timer      starts the engine each day
#     Docker           the engine and the live warehouse. Only the engine opens it.
#     Data folder      raw files kept as received, and the copy each job swaps in
#     How you see it   reports, and DBeaver opening the copy
# Only parts that exist or are decided. Data sources go in once chosen,
# the warehouse's stages once built.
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
    "nodesep": "0.35",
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
    "ingest": {"color": "#2E7D32"},
    "transform": {"color": "#1565C0"},
    "serve": {"color": "#7B1FA2", "penwidth": "2.5"},
}
# Ortho edges that bend drop their label far from the line, so bent edges carry it at their tail
tail = {"labeldistance": "4.5", "labelangle": "18", "labelfontsize": "13"}

name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/system_architecture")

with Diagram(f"{name} System Architecture", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("This Mac", graph_attr={"bgcolor": "#E1F5FE", "pencolor": "#0288D1", "penwidth": "2.0"}):
        timer = Scheduler("Daily timer")

        with Cluster("Docker", graph_attr={"bgcolor": "#FFFFFF", "style": "dashed", "pencolor": "#455A64"}):
            engine = Python("engine")
            live = Duckdb("Live warehouse")

        with Cluster("Data folder", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0"}):
            raw = MultipleDocuments("Raw files")
            copy = Duckdb("Warehouse copy")

        with Cluster("How you see it", graph_attr={"bgcolor": "#F3E5F5", "pencolor": "#7B1FA2", "penwidth": "2.0"}):
            reports = Document("Reports")
            dbeaver = Custom("DBeaver", str(Path("tools/icons/dbeaver.png").resolve()))

    kevin = User("Kevin")

    # Orchestrate
    timer >> Edge(**edge_cfg["orchestrate"], label="Start") >> engine

    # Ingest: every pull lands as received
    engine >> Edge(**edge_cfg["ingest"], taillabel="Save", **tail) >> raw

    # Transform: only the engine opens the live warehouse
    raw >> Edge(**edge_cfg["transform"], taillabel="Load", **tail) >> live

    # Serve: each job ends by swapping in the copy, which DBeaver opens
    live >> Edge(**edge_cfg["serve"], taillabel="Copy", **tail) >> copy
    live >> Edge(**edge_cfg["serve"], label="Report") >> reports
    copy >> Edge(**edge_cfg["serve"]) >> dbeaver
    reports >> Edge(**edge_cfg["serve"], label="Read") >> kevin
    dbeaver >> Edge(**edge_cfg["serve"]) >> kevin
