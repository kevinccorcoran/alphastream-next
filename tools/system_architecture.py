from diagrams import Diagram, Cluster, Edge
from diagrams.onprem.database import Duckdb
from diagrams.programming.flowchart import MultipleDocuments
from diagrams.programming.language import Python
from datetime import date
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# The system as it stands. Only what exists is drawn: the engine package
# (config only so far) and its data folder, with the DuckDB warehouse and the
# raw files. No data source is connected yet.
# When a part is built, add it here in the same branch and redraw.
# The title takes the project name from pyproject.toml, so after tools/rename.sh
# a redraw carries the new name.
# Run from the repo root: .venv/bin/python tools/system_architecture.py
# ---------------------------------------------------------------------

graph_attr = {
    "fontsize": "26",
    "bgcolor": "white",
    "splines": "spline",
    "nodesep": "0.8",
    "ranksep": "1.6",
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
    "built": {"color": "#1565C0"},
}

name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/system_architecture")

with Diagram(f"{name} · System Architecture · as of {date.today()}", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("This Mac  ·  Python 3.11 in .venv", graph_attr={"bgcolor": "#E1F5FE", "pencolor": "#0288D1", "penwidth": "2.0"}):
        engine = Python("engine\nconfig only")

        with Cluster("DATA_DIR  ·  ./data  ·  no data yet", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0"}):
            warehouse = Duckdb("warehouse\n(DuckDB)")
            raw = MultipleDocuments("raw files\n(Parquet)")

    engine >> Edge(**edge_cfg["built"]) >> warehouse
    engine >> Edge(**edge_cfg["built"]) >> raw
