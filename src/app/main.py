"""The dashboard, at http://localhost:8060 (staging 8061, dev 8062). One page per view, with a menu.
Each page is one file in src/app/pages/ and joins the menu on its own: see the README there.
In Docker: docker compose up -d. While building a page: make viz, which reloads on every save.
It reads only the copy in the data folder, so it can stay open while the engine runs."""

import dash
from dash import Dash, dcc, html

from app import parts, warehouse

# Named after the package, so each page loads as app.pages.<file> and tests can import it
dash_app = Dash("app", title=parts.TITLE, update_title=None, use_pages=True, suppress_callback_exceptions=True)
server = dash_app.server


@server.route("/healthz")
def healthz():
    """Healthy means the copy opens, so the pages can show data."""
    try:
        warehouse.tables()
    except Exception as e:
        return f"the copy does not open: {type(e).__name__}", 503
    return ("ok", 200) if warehouse.copy() else ("no copy yet", 503)


def menu():
    """Every page in order, then the links out: other apps (APP_LINKS in .env) and Dagster's runs."""
    pages = sorted(dash.page_registry.values(), key=lambda p: (p.get("order") is None, p.get("order") or 0, p["name"]))
    return html.Nav(
        [html.Span(parts.TITLE, className="brand")]
        + [dcc.Link(p["name"], href=p["relative_path"]) for p in pages]
        + [html.Span(className="grow")]
        + [html.A(name, href=address, target="_blank") for name, address in parts.other_apps()]
        + [html.A("Runs in Dagster", href=parts.RUNS_PAGE, target="_blank")],
        className="menu",
    )


dash_app.layout = lambda: html.Div([menu(), dash.page_container])  # a function: every load reads again
