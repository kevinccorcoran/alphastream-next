"""Status: what the warehouse holds and how fresh it is."""

from datetime import UTC, datetime

import dash
from dash import html

from app import parts, warehouse

dash.register_page(__name__, path="/", name="Status", order=0, title=parts.TITLE)

LATE_HOURS = 26  # the daily fetch refreshes the copy every day at 13:00 Amsterdam
LOW_DISK_GB = 20  # the SEC history pull refuses to start below this


def layout(**_):
    copy, found, pulls, free = warehouse.copy(), warehouse.tables(), warehouse.raw_pulls(), warehouse.free_gb()
    late = copy is None or (datetime.now(UTC) - copy["refreshed"]).total_seconds() > LATE_HOURS * 3600
    tiles = html.Div(
        [
            parts.tile(
                "Copy refreshed",
                parts.ago(copy and copy["refreshed"]),
                parts.when(copy["refreshed"]) if copy else "No job has run yet",
                warn=late,
            ),
            parts.tile("Rows", f"{sum(t['rows'] for t in found):,}", f"{len(found)} tables"),
            parts.tile(
                "Raw on disk", f"{sum(p['gb'] for p in pulls):.1f} GB", f"{sum(p['pulls'] for p in pulls)} pulls"
            ),
            parts.tile(
                "Free disk",
                f"{free:.0f} GB",
                "Low: a large pull will refuse to start" if free < LOW_DISK_GB else "",
                warn=free < LOW_DISK_GB,
            ),
        ],
        className="tiles",
    )
    layer_rows = [
        [layer["layer"], layer["tables"] or "", f"{layer['rows']:,}" if layer["tables"] else "not built yet"]
        for layer in warehouse.layers(found)
    ]
    table_rows = [
        [
            t["table"],
            f"{t['rows']:,}",
            t["columns"],
            parts.when(t.get("newest_fetched_at")),
            parts.when(t.get("newest_public_at")),
        ]
        for t in found
    ]
    pull_rows = [
        [f"{p['source']} {p['kind']}", p["pulls"], f"{p['gb']:.2f} GB", p["newest"] or "", parts.ago(p["newest_at"])]
        for p in pulls
    ]
    return html.Div(
        [
            html.H1("Status"),
            html.P("What the warehouse holds and how fresh it is.", className="intro"),
            tiles,
            html.H2("Layers"),
            parts.table(["Layer", "Tables", "Rows"], layer_rows, {1, 2}),
            html.H2("Tables"),
            parts.table(["Table", "Rows", "Columns", "Newest arrival", "Newest public"], table_rows, {1, 2})
            if found
            else html.P("No tables yet.", className="empty"),
            html.H2("Raw pulls"),
            parts.table(["Pull", "Pulls", "Size", "Newest", "Arrived"], pull_rows, {1, 2})
            if pulls
            else html.P("Nothing pulled yet.", className="empty"),
        ],
        className="page",
    )
