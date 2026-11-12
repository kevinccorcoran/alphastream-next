"""Pieces every page can use: the site's name, the menu's links, and small building blocks for tiles and tables."""

import tomllib
from datetime import UTC, datetime

from dash import html

from engine import config

NAME = tomllib.loads((config.ROOT / "pyproject.toml").read_text())["project"]["name"]
ENV = config.environment()
TITLE = NAME if ENV == "prod" else f"{NAME} ({ENV})"  # so dev or staging is never mistaken for production
RUNS_PAGE = f"http://localhost:{config.setting('WEB_PORT', '3000')}"


def other_apps() -> list[tuple[str, str]]:
    """Other apps the menu links to, from APP_LINKS in .env: "Name=address, Name=address". Unset means none."""
    links = []
    for item in (config.setting("APP_LINKS") or "").split(","):
        name, _, address = item.partition("=")
        if name.strip() and address.strip():
            links.append((name.strip(), address.strip()))
    return links


def ago(t: datetime | None) -> str:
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


def when(t) -> str:
    """A UTC time as the page shows it. Table times arrive from DuckDB as UTC text already."""
    if t is None:
        return ""
    return f"{t.astimezone(UTC):%Y-%m-%d %H:%M} UTC" if isinstance(t, datetime) else f"{t} UTC"


def tile(label: str, value: str, note: str = "", warn: bool = False):
    return html.Div(
        [html.Div(label, className="label"), html.Div(value, className="value"), html.Div(note, className="note")],
        className="tile warn" if warn else "tile",
    )


def table(head: list[str], rows: list[list], numeric: set[int] = frozenset()):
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
