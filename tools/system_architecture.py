from diagrams import Diagram, Cluster, Edge
from diagrams.onprem.database import Duckdb, Postgresql
from diagrams.programming.flowchart import MultipleDocuments
from diagrams.programming.language import Python
from datetime import date
from pathlib import Path
import os
import tomllib

# ---------------------------------------------------------------------
# The system as it stands. Only what exists is drawn: the engine package
# (config only so far), its empty data folder, and the two old AlphaStream
# databases it is meant to draw from. Dashed links are not built yet.
#   staging:  daily prices with volume, delisted companies included
#             (raw and cdm api_data_ingestion_* tables).
#   dev:      SEC filings in the edgar schema (filings, facts, statements).
# When a part is built, add it here in the same branch and redraw.
# Drawn in the colors of AlphaStream's tools/project_diagram.py in elt-canonical-data.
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
    "not_built": {"color": "#9E9E9E", "style": "dashed"},
    "built": {"color": "#1565C0"},
}

name = tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]
out_name = os.environ.get("DIAGRAM_OUTPUT", "tools/system_architecture")

with Diagram(f"{name} · System Architecture · as of {date.today()}", filename=out_name, show=False,
             direction="LR", graph_attr=graph_attr, node_attr=node_attr):

    with Cluster("Old AlphaStream Postgres  ·  Docker on this Mac  ·  read only",
                 graph_attr={"bgcolor": "white", "pencolor": "#9E9E9E", "style": "dashed"}):
        staging = Postgresql("staging\nprices + volume")
        edgar = Postgresql("dev · edgar\nSEC filings")

    with Cluster("This Mac  ·  Python 3.11 in .venv", graph_attr={"bgcolor": "#E1F5FE", "pencolor": "#0288D1", "penwidth": "2.0"}):
        engine = Python("engine\nconfig only")

        with Cluster("DATA_DIR  ·  ./data  ·  empty", graph_attr={"bgcolor": "#E8EAF6", "pencolor": "#3F51B5", "penwidth": "2.0"}):
            raw = MultipleDocuments("raw files\n(Parquet)")
            warehouse = Duckdb("warehouse\n(DuckDB)")

    staging >> Edge(**edge_cfg["not_built"], label="OLD_DB_URL\nnot read yet") >> engine
    edgar >> Edge(**edge_cfg["not_built"], label="no link yet") >> engine
    engine >> Edge(**edge_cfg["built"]) >> raw
    engine >> Edge(**edge_cfg["built"]) >> warehouse
