"""The status page: what the warehouse holds and how fresh it is, at http://localhost:8060.
In Docker: docker compose up -d. On the Mac: .venv/bin/python -m status_page
It reads only the copy in the data folder, so it can stay open while the engine runs. Reload the page after a run."""

import tomllib
from datetime import UTC, datetime

from dash import Dash, html

from engine import config
from status_page import warehouse

NAME = tomllib.loads((config.ROOT / "pyproject.toml").read_text())["project"]["name"]
ENV = config.environment()
TITLE = NAME if ENV == "prod" else f"{NAME} ({ENV})"  # so dev or staging is never mistaken for production
RUNS_PAGE = f"http://localhost:{config.setting('WEB_PORT', '3000')}"
LATE_HOURS = 26  # the daily fetch refreshes the copy every day at 13:00 Amsterdam
LOW_DISK_GB = 20  # the SEC history pull refuses to start below this

dash_app = Dash(__name__, title=TITLE, update_title=None)
server = dash_app.server


@server.route("/healthz")
def healthz():
    """Healthy means the copy opens, so the page can show data."""
    try:
        warehouse.tables()
    except Exception as e:
        return f"the copy does not open: {type(e).__name__}", 503
    return ("ok", 200) if warehouse.copy() else ("no copy yet", 503)


def _ago(t: datetime | None) -> str:
    if t is None:
        return "never"
    hours = (datetime.now(UTC) - t).total_seconds() / 3600
    return (
        f"{hours * 60:.0f} min ago"
        if hours < 1
        else f"{hours:.0f} h ago"
        if hours < 48
        else f"{hours / 24:.0f} days ago"
    )


def _when(t) -> str:
    """A UTC time as the page shows it. Table times arrive from DuckDB as UTC text already."""
    if t is None:
        return ""
    return f"{t.astimezone(UTC):%Y-%m-%d %H:%M} UTC" if isinstance(t, datetime) else f"{t} UTC"


def _tile(label: str, value: str, note: str = "", warn: bool = False):
    return html.Div(
        [html.Div(label, className="label"), html.Div(value, className="value"), html.Div(note, className="note")],
        className="tile warn" if warn else "tile",
    )


def _table(head: list[str], rows: list[list], numeric: set[int] = frozenset()):
    return html.Div(
        html.Table(
            [
                html.Thead(
                    html.Tr([html.Th(h, className="num" if i in numeric else None) for i, h in enumerate(head)])
                ),
                html.Tbody(
                    [
                        html.Tr([html.Td(v, className="num" if i in numeric else None) for i, v in enumerate(r)])
                        for r in rows
                    ]
                ),
            ]
        ),
        className="scroll",
    )


def layout():
    copy, found, pulls, free = warehouse.copy(), warehouse.tables(), warehouse.raw_pulls(), warehouse.free_gb()
    late = copy is None or (datetime.now(UTC) - copy["refreshed"]).total_seconds() > LATE_HOURS * 3600
    tiles = html.Div(
        [
            _tile(
                "Copy refreshed",
                _ago(copy and copy["refreshed"]),
                _when(copy["refreshed"]) if copy else "No job has run yet",
                warn=late,
            ),
            _tile("Rows", f"{sum(t['rows'] for t in found):,}", f"{len(found)} tables"),
            _tile("Raw on disk", f"{sum(p['gb'] for p in pulls):.1f} GB", f"{sum(p['pulls'] for p in pulls)} pulls"),
            _tile(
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
            _when(t.get("newest_fetched_at")),
            _when(t.get("newest_public_at")),
        ]
        for t in found
    ]
    pull_rows = [
        [f"{p['source']} {p['kind']}", p["pulls"], f"{p['gb']:.2f} GB", p["newest"] or "", _ago(p["newest_at"])]
        for p in pulls
    ]
    return html.Div(
        [
            html.Header(
                [
                    html.Div([html.H1(TITLE), html.P("What the warehouse holds and how fresh it is.")]),
                    html.A("Runs in Dagster", href=RUNS_PAGE, target="_blank"),
                ]
            ),
            tiles,
            html.H2("Layers"),
            _table(["Layer", "Tables", "Rows"], layer_rows, {1, 2}),
            html.H2("Tables"),
            _table(["Table", "Rows", "Columns", "Newest arrival", "Newest public"], table_rows, {1, 2})
            if found
            else html.P("No tables yet.", className="empty"),
            html.H2("Raw pulls"),
            _table(["Pull", "Pulls", "Size", "Newest", "Arrived"], pull_rows, {1, 2})
            if pulls
            else html.P("Nothing pulled yet.", className="empty"),
        ],
        className="page",
    )


dash_app.layout = layout  # a function, so every page load reads the data again
