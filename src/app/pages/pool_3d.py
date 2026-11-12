"""Pool in 3D: each company placed by three of its ratios. Also the example to copy for a new page."""

import dash
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, dcc, html

from app import parts, warehouse

dash.register_page(__name__, path="/pool-3d", name="Pool in 3D", order=1, title=f"Pool in 3D | {parts.TITLE}")

RATIOS = {  # column in features.ratios: its name on the page
    "gross_margin": "Gross margin",
    "operating_margin": "Operating margin",
    "net_margin": "Net margin",
    "free_cash_flow_margin": "Free cash flow margin",
    "return_on_equity": "Return on equity",
    "return_on_assets": "Return on assets",
    "asset_turnover": "Asset turnover",
    "interest_coverage": "Interest coverage",
    "current_ratio": "Current ratio",
    "debt_to_equity": "Debt to equity",
    "revenue_growth": "Revenue growth",
}
TRIM = 0.02  # with many companies, each axis leaves out its most extreme 2% at either end
TRIM_FROM = 100  # below this many companies, nothing is left out
COLORS = {"Listed": "#0288d1", "Delisted": "#90a4ae", "Other": "#ef6c00", "Company": "#0288d1"}


def companies(x: str, y: str, z: str):
    """Each company at its latest quarter that has all three ratios, in that quarter's newest version.
    Without trimming, a few extreme values squash everyone else into one dot."""
    for column in (x, y, z):
        if column not in RATIOS:
            raise ValueError(f"Not a ratio: {column!r}")
    if not warehouse.has_table("features.ratios_latest"):
        return None
    with_pool = warehouse.has_table("clean.pool")
    status = (
        "case p.reason when 'trades on Nasdaq or NYSE' then 'Listed' "
        "when 'delisted, once on an exchange' then 'Delisted' else 'Other' end"
        if with_pool
        else "'Company'"
    )
    return warehouse.query(f"""
        with latest as (
            select cik, name, ticker, quarter_end, {x} as x, {y} as y, {z} as z
            from features.ratios_latest
            where {x} is not null and {y} is not null and {z} is not null
            qualify row_number() over (partition by cik order by quarter_end desc) = 1
        ),
        bounds as (
            select count(*) as total,
                   quantile_cont(x, {TRIM}) as x0, quantile_cont(x, {1 - TRIM}) as x1,
                   quantile_cont(y, {TRIM}) as y0, quantile_cont(y, {1 - TRIM}) as y1,
                   quantile_cont(z, {TRIM}) as z0, quantile_cont(z, {1 - TRIM}) as z1
            from latest
        )
        select l.name, l.ticker, l.quarter_end, l.x, l.y, l.z, {status} as status, b.total
        from latest l
        cross join bounds b
        {"left join clean.pool p on p.cik = l.cik" if with_pool else ""}
        where b.total < {TRIM_FROM}
           or (l.x between b.x0 and b.x1 and l.y between b.y0 and b.y1 and l.z between b.z0 and b.z1)
        order by status, l.name""")


def figure(found, x: str, y: str, z: str) -> go.Figure:
    fig = px.scatter_3d(
        found,
        x="x",
        y="y",
        z="z",
        color="status",
        color_discrete_map=COLORS,
        hover_name="name",
        hover_data={"ticker": True, "quarter_end": True, "x": ":.2f", "y": ":.2f", "z": ":.2f", "status": False},
        labels={"x": RATIOS[x], "y": RATIOS[y], "z": RATIOS[z], "status": "", "quarter_end": "Quarter"},
    )
    fig.update_traces(marker={"size": 3, "opacity": 0.8})
    fig.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend={"orientation": "h"}, paper_bgcolor="rgba(0,0,0,0)"
    )
    return fig


def layout(**_):
    options = [{"label": label, "value": column} for column, label in RATIOS.items()]

    def pick(axis: str, value: str):
        return html.Label([axis, dcc.Dropdown(options, value, id=f"pool-3d-{axis.lower()}", clearable=False)])

    return html.Div(
        [
            html.H1("Pool in 3D"),
            html.P(
                "Each dot is a company at its latest quarter. Pick three ratios, then drag to turn the picture. "
                "Click a name in the legend to hide it.",
                className="intro",
            ),
            html.Div(
                [pick("X", "operating_margin"), pick("Y", "revenue_growth"), pick("Z", "return_on_equity")],
                className="controls",
            ),
            dcc.Graph(id="pool-3d-graph", style={"height": "72vh"}),
            html.P(id="pool-3d-note", className="note"),
        ],
        className="page",
    )


@dash.callback(
    Output("pool-3d-graph", "figure"),
    Output("pool-3d-note", "children"),
    Input("pool-3d-x", "value"),
    Input("pool-3d-y", "value"),
    Input("pool-3d-z", "value"),
)
def draw(x: str, y: str, z: str):
    found = companies(x, y, z)
    if found is None or found.empty:
        return go.Figure(), "No companies with all three ratios yet."
    left_out = int(found["total"].iloc[0]) - len(found)
    note = f"{len(found):,} companies shown." + (f" {left_out:,} with extreme values left out." if left_out else "")
    return figure(found, x, y, z), note
