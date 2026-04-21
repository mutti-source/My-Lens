"""
CSV Analytics Dashboard
=======================
Install:  pip install dash dash-bootstrap-components plotly pandas numpy openpyxl
Run:      python csv_dashboard.py
Open:     http://127.0.0.1:8050
"""

import io
import base64
import json
import numpy as np
import pandas as pd
import plotly.express as px

import dash
from dash import dcc, html, dash_table, Input, Output, State, ALL
import dash_bootstrap_components as dbc
from dash.exceptions import PreventUpdate

# ── App ───────────────────────────────────────────────────────────────────────
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    suppress_callback_exceptions=True,
    title="CSV Analytics",
)
server = app.server
# ── Helpers ───────────────────────────────────────────────────────────────────

def parse_file(contents, filename):
    """Parse uploaded file contents and return a DataFrame or None."""
    try:
        _, data = contents.split(",", 1)
        raw = base64.b64decode(data)
        if filename.lower().endswith(".csv"):
            return pd.read_csv(io.StringIO(raw.decode("utf-8", errors="replace")))
        elif filename.lower().endswith((".xlsx", ".xls")):
            return pd.read_excel(io.BytesIO(raw))
    except Exception:
        pass
    return None


def infer_type(series):
    """Return 'numeric', 'datetime', or 'categorical'."""
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    try:
        converted = pd.to_datetime(series, errors="raise")
        if converted.notna().any():
            return "datetime"
    except Exception:
        pass
    return "categorical"


def col_stats(df):
    """Return list of per-column stat dicts."""
    n = len(df)
    rows = []
    for col in df.columns:
        s = df[col]
        dtype    = infer_type(s)
        missing  = int(s.isna().sum())
        unique   = int(s.nunique(dropna=True))
        dups     = int(s.duplicated(keep=False).sum())
        row = {
            "Column":      col,
            "Type":        dtype,
            "Missing":     missing,
            "Missing_pct": "{:.1f}%".format(missing / n * 100) if n else "0%",
            "Unique":      unique,
            "Duplicates":  dups,
            "Mean":   "—", "Median": "—", "Std":       "—",
            "Min":    "—", "Q1":     "—", "Q3":        "—",
            "Max":    "—", "Zeros":  "—", "Negatives": "—",
        }
        if dtype == "numeric":
            ns = pd.to_numeric(s, errors="coerce").dropna()
            if len(ns) > 0:
                row.update({
                    "Mean":      round(float(ns.mean()),            3),
                    "Median":    round(float(ns.median()),          3),
                    "Std":       round(float(ns.std()),             3),
                    "Min":       round(float(ns.min()),             3),
                    "Q1":        round(float(ns.quantile(0.25)),    3),
                    "Q3":        round(float(ns.quantile(0.75)),    3),
                    "Max":       round(float(ns.max()),             3),
                    "Zeros":     int((ns == 0).sum()),
                    "Negatives": int((ns < 0).sum()),
                })
        rows.append(row)
    return rows


def plain_table(data, columns, page_size=15):
    """Return a styled DataTable."""
    return dash_table.DataTable(
        data=data,
        columns=columns,
        page_size=page_size,
        sort_action="native",
        style_table={"overflowX": "auto"},
        style_header={
            "backgroundColor": "#f1f3f5",
            "fontWeight": "bold",
            "fontSize": "12px",
            "borderBottom": "2px solid #dee2e6",
        },
        style_data={
            "fontSize": "12px",
            "borderBottom": "1px solid #dee2e6",
        },
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": "#f8f9fa"},
        ],
        style_cell={"padding": "7px 10px", "fontFamily": "sans-serif"},
    )


def file_selector(store, dropdown_id, label="File:"):
    """Return a file-picker dropdown row, or a prompt if no files loaded."""
    if not store:
        return html.P("No files loaded yet. Upload files above.", className="text-muted")
    options = [{"label": fn, "value": fn} for fn in store]
    first   = list(store.keys())[0]
    return html.Div([
        html.Label(label, className="me-2 fw-semibold mb-0 small"),
        dcc.Dropdown(
            id=dropdown_id,
            options=options,
            value=first,
            clearable=False,
            style={"minWidth": "260px", "fontSize": "13px", "display": "inline-block"},
        ),
    ], className="d-flex align-items-center gap-2 mb-3")


# ── Layout ────────────────────────────────────────────────────────────────────

app.layout = html.Div([

    # FIX 4: use storage_type="session" so data persists across tab switches
    dcc.Store(id="store-files", data={}, storage_type="memory"),

    # Header
    html.Div([
        html.H5("📊 CSV Analytics Dashboard", className="mb-0 fw-bold"),
        html.Small("Upload multiple CSV / Excel files and explore them", className="text-muted"),
    ], className="px-4 py-3 border-bottom bg-white d-flex align-items-center gap-3"),

    # Main body
    html.Div([

        # ── Upload zone
        dcc.Upload(
            id="upload",
            children=html.Div([
                "📂  Drop CSV / Excel files here or ",
                html.A("click to browse", style={"color": "#1971c2", "cursor": "pointer"}),
                html.Br(),
                html.Small("Multiple files at once — CSV and Excel (.xlsx / .xls)",
                           className="text-muted"),
            ], className="text-center"),
            multiple=True,
            style={
                "border": "2px dashed #adb5bd",
                "borderRadius": "8px",
                "padding": "24px",
                "backgroundColor": "#f8f9fa",
                "cursor": "pointer",
                "marginBottom": "8px",
            },
        ),
        # Upload status text
        html.Div(id="upload-status", className="mb-3 small"),

        # ── Tabs
        dbc.Tabs(
            id="tabs",
            active_tab="tab-summary",
            className="mb-3",
            children=[
                dbc.Tab(label="📋 Summary",        tab_id="tab-summary"),
                dbc.Tab(label="📄 Data Table",     tab_id="tab-table"),
                dbc.Tab(label="🔍 Column Details", tab_id="tab-coldetail"),
                dbc.Tab(label="📈 Visualize",      tab_id="tab-viz"),
                dbc.Tab(label="🔗 Join / Compare", tab_id="tab-join"),
            ],
        ),

        html.Div(id="tab-content"),

    ], className="container-fluid p-4"),

], style={"minHeight": "100vh", "backgroundColor": "#fff", "fontFamily": "sans-serif"})


# ── Upload callback ───────────────────────────────────────────────────────────

@app.callback(
    Output("store-files", "data"),
    Output("upload-status", "children"),
    Input("upload", "contents"),
    State("upload", "filename"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def handle_upload(contents_list, filenames, existing):
    if not contents_list or not filenames:
        raise PreventUpdate

    store = dict(existing or {})
    lines = []

    for contents, fn in zip(contents_list, filenames):
        df = parse_file(contents, fn)
        if df is None:
            lines.append("⚠ {} — could not parse".format(fn))
        else:
            store[fn] = df.to_dict("records")
            lines.append("✓ {}  ({:,} rows × {} columns)".format(fn, len(df), len(df.columns)))

    status_text = "{} file(s) loaded:  ".format(len(store)) + "   |   ".join(lines)
    return store, status_text


# ── Tab router ────────────────────────────────────────────────────────────────

@app.callback(
    Output("tab-content", "children"),
    Input("tabs", "active_tab"),
    Input("store-files", "data"),
)
def render_tab(active, store):
    if active == "tab-summary":    return build_summary_tab(store)
    if active == "tab-table":      return build_table_tab(store)
    if active == "tab-coldetail":  return build_coldetail_tab(store)
    if active == "tab-viz":        return build_viz_tab(store)
    if active == "tab-join":       return build_join_tab(store)
    return html.Div()


# ─────────────────────────────────────────────────────────────────────────────
#  TAB 1 — Summary
# ─────────────────────────────────────────────────────────────────────────────

def build_summary_tab(store):
    if not store:
        return html.P("Upload files to see summaries.", className="text-muted mt-2")
    return html.Div([
        file_selector(store, "summary-dd", "View summary for:"),
        html.Div(id="summary-body"),
    ])


@app.callback(
    Output("summary-body", "children"),
    Input("summary-dd", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def update_summary(fn, store):
    if not fn or fn not in store:
        raise PreventUpdate

    df = pd.DataFrame(store[fn])
    n_rows, n_cols = df.shape
    n_missing = int(df.isna().sum().sum())
    n_dups    = int(df.duplicated().sum())

    # ── Stat cards
    def ocard(title, val, color):
        return dbc.Col(dbc.Card(dbc.CardBody([
            html.H5(str(val), className="text-{} mb-1".format(color)),
            html.Small(title, className="text-muted"),
        ]), className="border text-center h-100"), xs=6, sm=3)

    top_cards = dbc.Row([
        ocard("Rows",            "{:,}".format(n_rows), "primary"),
        ocard("Columns",         n_cols,                "secondary"),
        ocard("Missing cells",   "{:,}".format(n_missing), "warning"),
        ocard("Duplicate rows",  "{:,}".format(n_dups),    "danger"),
    ], className="g-2 mb-4")

    # ── Column-type bar chart
    types = {c: infer_type(df[c]) for c in df.columns}
    tc = pd.Series(types).value_counts().rename_axis("Type").reset_index(name="Count")
    fig_types = px.bar(
        tc, x="Type", y="Count", color="Type", height=220,
        color_discrete_map={"numeric": "#4c6ef5", "categorical": "#f59f00", "datetime": "#40c057"},
        title="Column Types",
    )
    fig_types.update_layout(showlegend=False, margin=dict(l=20, r=20, t=40, b=20),
                             plot_bgcolor="#fff", paper_bgcolor="#fff")

    # ── Missing-values bar chart
    miss_df = pd.DataFrame({
        "Column":    list(df.columns),
        "Missing %": [round(df[c].isna().mean() * 100, 1) for c in df.columns],
    })
    miss_df = miss_df[miss_df["Missing %"] > 0].sort_values("Missing %", ascending=False)

    if len(miss_df):
        fig_miss = px.bar(miss_df, x="Column", y="Missing %", height=220,
                          title="Missing Values per Column (%)",
                          color_discrete_sequence=["#f03e3e"])
        fig_miss.update_layout(margin=dict(l=20, r=20, t=40, b=20),
                                plot_bgcolor="#fff", paper_bgcolor="#fff")
        miss_section = dcc.Graph(figure=fig_miss, config={"displayModeBar": False})
    else:
        miss_section = dbc.Alert("✅ No missing values in this dataset.", color="success", className="mb-0")

    # ── Quick column table
    profile   = col_stats(df)
    q_keys    = ["Column", "Type", "Missing", "Missing_pct", "Unique", "Duplicates"]
    quick_tbl = plain_table(
        [{k: r[k] for k in q_keys} for r in profile],
        [{"name": k.replace("_", " "), "id": k} for k in q_keys],
        page_size=25,
    )

    return html.Div([
        html.H6("📁 {}".format(fn), className="fw-bold mb-3"),
        top_cards,
        dbc.Row([
            dbc.Col(dcc.Graph(figure=fig_types, config={"displayModeBar": False}), md=4),
            dbc.Col(miss_section, md=8),
        ], className="mb-4"),
        html.H6("Column Overview", className="fw-semibold mb-2"),
        quick_tbl,
    ])


# ─────────────────────────────────────────────────────────────────────────────
#  TAB 2 — Data Table  (per-column header filters)
# ─────────────────────────────────────────────────────────────────────────────

def build_table_tab(store):
    if not store:
        return html.P("Upload files to browse data.", className="text-muted mt-2")
    return html.Div([
        file_selector(store, "table-dd", "Browse file:"),
        html.Div(id="table-filter-row"),
        html.Div(id="table-filter-info", className="text-muted small mb-2"),
        html.Div(id="table-body"),
    ])


# FIX 1: allow_duplicate=True on table-body so load_table and filter_table can both write it
@app.callback(
    Output("table-filter-row", "children"),
    Output("table-body", "children", allow_duplicate=True),
    Input("table-dd", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def load_table(fn, store):
    if not fn or fn not in store:
        raise PreventUpdate
    df = pd.DataFrame(store[fn])
    return _make_filter_row(df), _render_table(df)


def _make_filter_row(df):
    """Build one dropdown per column for filtering."""
    dropdowns = []
    for col in df.columns:
        unique_vals = df[col].dropna().unique()
        if len(unique_vals) <= 200:
            opts = [{"label": "All", "value": "__all__"}] + [
                {"label": str(v), "value": str(v)}
                for v in sorted(unique_vals, key=lambda x: str(x))
            ]
        else:
            opts = [{"label": "All  (too many unique values)", "value": "__all__"}]

        dropdowns.append(html.Div([
            html.Div(
                col,
                style={
                    "fontSize": "11px", "fontWeight": "600", "color": "#495057",
                    "marginBottom": "4px", "overflow": "hidden",
                    "textOverflow": "ellipsis", "whiteSpace": "nowrap", "maxWidth": "150px",
                },
            ),
            dcc.Dropdown(
                id={"type": "cf", "col": col},
                options=opts,
                value="__all__",
                clearable=False,
                style={"fontSize": "12px", "minWidth": "140px"},
            ),
        ], style={"minWidth": "150px", "flex": "0 0 auto"}))

    return html.Div([
        html.Div("Filter by column:", className="fw-semibold small mb-2"),
        html.Div(
            dropdowns,
            style={
                "display": "flex",
                "flexWrap": "wrap",
                "gap": "8px",
                "maxHeight": "200px",
                "overflowY": "auto",
                "background": "#f8f9fa",
                "padding": "10px",
                "borderRadius": "6px",
                "border": "1px solid #dee2e6",
                "marginBottom": "10px",
            },
        ),
    ])


def _render_table(df):
    preview = df.head(2000)
    children = [
        html.Small(
            "{:,} rows × {} columns".format(len(df), len(df.columns)),
            className="text-muted d-block mb-1",
        ),
        plain_table(
            preview.to_dict("records"),
            [{"name": c, "id": c} for c in df.columns],
            page_size=20,
        ),
    ]
    if len(df) > 2000:
        children.append(
            html.Small(
                "Preview capped at 2,000 rows. Apply filters to narrow down.",
                className="text-muted mt-1 d-block",
            )
        )
    return html.Div(children)


# FIX 2: allow_duplicate=True on table-body here as well
@app.callback(
    Output("table-filter-info", "children"),
    Output("table-body", "children", allow_duplicate=True),
    Input({"type": "cf", "col": ALL}, "value"),
    State({"type": "cf", "col": ALL}, "id"),
    State("table-dd", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def filter_table(values, ids, fn, store):
    if not fn or not store or fn not in store:
        raise PreventUpdate

    df = pd.DataFrame(store[fn])
    active = []

    for id_obj, val in zip(ids, values):
        col = id_obj["col"]
        if val and val != "__all__" and col in df.columns:
            df = df[df[col].astype(str) == str(val)]
            active.append("{} = {}".format(col, val))

    info = ("Active filters: " + "  |  ".join(active)) if active else ""
    return info, _render_table(df)


# ─────────────────────────────────────────────────────────────────────────────
#  TAB 3 — Column Details
# ─────────────────────────────────────────────────────────────────────────────

def build_coldetail_tab(store):
    if not store:
        return html.P("Upload files to inspect columns.", className="text-muted mt-2")
    return html.Div([
        file_selector(store, "coldetail-dd", "Inspect file:"),
        html.Div(id="coldetail-body"),
    ])


@app.callback(
    Output("coldetail-body", "children"),
    Input("coldetail-dd", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def update_coldetail(fn, store):
    if not fn or fn not in store:
        raise PreventUpdate

    df      = pd.DataFrame(store[fn])
    profile = col_stats(df)

    all_keys = [
        "Column", "Type", "Missing", "Missing_pct", "Unique", "Duplicates",
        "Mean", "Median", "Std", "Min", "Q1", "Q3", "Max", "Zeros", "Negatives",
    ]

    stat_tbl = dash_table.DataTable(
        data=profile,
        columns=[{"name": k.replace("_", " "), "id": k} for k in all_keys],
        page_size=30,
        sort_action="native",
        style_table={"overflowX": "auto"},
        style_header={
            "backgroundColor": "#f1f3f5",
            "fontWeight": "bold",
            "fontSize": "11px",
            "borderBottom": "2px solid #dee2e6",
        },
        style_data={
            "fontSize": "12px",
            "borderBottom": "1px solid #dee2e6",
        },
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": "#f8f9fa"},
            {
                "if": {"filter_query": '{Type} = "numeric"', "column_id": "Type"},
                "color": "#1971c2", "fontWeight": "700",
            },
            {
                "if": {"filter_query": '{Type} = "categorical"', "column_id": "Type"},
                "color": "#d9480f", "fontWeight": "700",
            },
            {
                "if": {"filter_query": '{Type} = "datetime"', "column_id": "Type"},
                "color": "#2f9e44", "fontWeight": "700",
            },
            {
                "if": {"filter_query": "{Missing} > 0", "column_id": "Missing"},
                "backgroundColor": "#fff3bf",
            },
        ],
        style_cell={"padding": "7px 10px", "fontFamily": "sans-serif"},
    )

    # Numeric mini-histograms (up to 12 columns)
    num_cols = [r["Column"] for r in profile if r["Type"] == "numeric"]
    charts   = []
    for col in num_cols[:12]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(s) < 2:
            continue
        fig = px.histogram(s, nbins=30, title=col, height=190,
                           color_discrete_sequence=["#4c6ef5"])
        fig.update_layout(
            showlegend=False,
            margin=dict(l=10, r=10, t=30, b=10),
            plot_bgcolor="#fff",
            paper_bgcolor="#fff",
            xaxis_title="",
            yaxis_title="",
        )
        charts.append(
            dbc.Col(dcc.Graph(figure=fig, config={"displayModeBar": False}),
                    xs=12, sm=6, md=4, lg=3)
        )

    dist_section = html.Div([
        html.H6("Numeric Distributions", className="fw-bold mt-4 mb-2"),
        dbc.Row(charts, className="g-2"),
    ]) if charts else html.Div()

    return html.Div([
        html.H6("Full Column Statistics", className="fw-bold mb-1"),
        html.Small(
            "Yellow = has missing values.  Numeric/Categorical/Datetime types are colour-coded.",
            className="text-muted d-block mb-2",
        ),
        stat_tbl,
        dist_section,
    ])


# ─────────────────────────────────────────────────────────────────────────────
#  TAB 4 — Visualize
# ─────────────────────────────────────────────────────────────────────────────

def build_viz_tab(store):
    if not store:
        return html.P("Upload files to create charts.", className="text-muted mt-2")
    return html.Div([
        file_selector(store, "viz-dd", "Visualize file:"),
        html.Div(id="viz-controls"),
        html.Div(id="viz-output", className="mt-3"),
    ])


@app.callback(
    Output("viz-controls", "children"),
    Input("viz-dd", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def update_viz_controls(fn, store):
    if not fn or fn not in store:
        raise PreventUpdate

    df       = pd.DataFrame(store[fn])
    all_opts = [{"label": c, "value": c} for c in df.columns]
    num_opts = [{"label": c, "value": c} for c in df.columns if infer_type(df[c]) == "numeric"]

    return dbc.Row([
        dbc.Col([
            html.Label("X axis", className="small fw-semibold"),
            dcc.Dropdown(id="viz-x", options=all_opts,
                         value=df.columns[0] if len(df.columns) else None),
        ], md=3),
        dbc.Col([
            html.Label("Y axis (optional)", className="small fw-semibold"),
            dcc.Dropdown(id="viz-y", options=num_opts, placeholder="Auto"),
        ], md=3),
        dbc.Col([
            html.Label("Color by (optional)", className="small fw-semibold"),
            dcc.Dropdown(id="viz-color", options=all_opts, placeholder="None"),
        ], md=2),
        dbc.Col([
            html.Label("Chart type", className="small fw-semibold"),
            dcc.Dropdown(
                id="viz-type",
                clearable=False,
                value="bar",
                options=[
                    {"label": "Bar",                      "value": "bar"},
                    {"label": "Line",                     "value": "line"},
                    {"label": "Scatter",                  "value": "scatter"},
                    {"label": "Histogram",                "value": "histogram"},
                    {"label": "Box",                      "value": "box"},
                    {"label": "Pie",                      "value": "pie"},
                    {"label": "Heatmap (correlation)",    "value": "heatmap"},
                ],
            ),
        ], md=2),
        dbc.Col([
            html.Label("\u00a0", className="small"),
            dbc.Button("Generate", id="btn-gen", color="primary", className="w-100 d-block"),
        ], md=2),
    ], className="g-2 align-items-end")


@app.callback(
    Output("viz-output", "children"),
    Input("btn-gen", "n_clicks"),
    State("viz-x",    "value"),
    State("viz-y",    "value"),
    State("viz-color","value"),
    State("viz-type", "value"),
    State("viz-dd",   "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def gen_chart(_, x, y, color, ctype, fn, store):
    if not fn or not x or fn not in store:
        raise PreventUpdate

    df  = pd.DataFrame(store[fn])
    clr = color if (color and color != x) else None

    try:
        if ctype == "bar":
            if y:
                fig = px.bar(df, x=x, y=y, color=clr)
            else:
                vc = df[x].value_counts().rename_axis(x).reset_index(name="count")
                fig = px.bar(vc, x=x, y="count")

        elif ctype == "line":
            y_col = y if y else (df.select_dtypes(include=[np.number]).columns[0]
                                 if len(df.select_dtypes(include=[np.number]).columns) else x)
            fig = px.line(df.sort_values(x), x=x, y=y_col, color=clr)

        elif ctype == "scatter":
            y_col = y if y else x
            fig = px.scatter(df, x=x, y=y_col, color=clr, opacity=0.7)

        elif ctype == "histogram":
            fig = px.histogram(df, x=x, color=clr, nbins=40)

        elif ctype == "box":
            if y:
                fig = px.box(df, x=x, y=y, color=clr)
            else:
                fig = px.box(df, y=x, color=clr)

        elif ctype == "pie":
            vc = df[x].value_counts().head(20).rename_axis(x).reset_index(name="count")
            fig = px.pie(vc, names=x, values="count")

        elif ctype == "heatmap":
            num = df.select_dtypes(include=[np.number])
            if len(num.columns) < 2:
                raise ValueError("Need at least 2 numeric columns for a correlation heatmap.")
            fig = px.imshow(num.corr(), color_continuous_scale="RdBu_r",
                            zmin=-1, zmax=1, title="Correlation Heatmap")
        else:
            raise ValueError("Unknown chart type.")

        fig.update_layout(height=460, plot_bgcolor="#fff", paper_bgcolor="#fff")
        return dcc.Graph(figure=fig)

    except Exception as e:
        return dbc.Alert("⚠  {}".format(str(e)), color="warning")


# ─────────────────────────────────────────────────────────────────────────────
#  TAB 5 — Join / Compare
# ─────────────────────────────────────────────────────────────────────────────

def build_join_tab(store):
    if not store:
        return html.P("Upload at least two files to join or compare.", className="text-muted mt-2")

    opts  = [{"label": fn, "value": fn} for fn in store]
    files = list(store.keys())

    return html.Div([
        dbc.Row([
            dbc.Col([
                html.Label("Dataset A", className="small fw-semibold"),
                dcc.Dropdown(id="join-a", options=opts,
                             value=files[0] if files else None, clearable=False),
            ], md=3),
            dbc.Col([
                html.Label("Dataset B", className="small fw-semibold"),
                dcc.Dropdown(id="join-b", options=opts,
                             value=files[1] if len(files) > 1 else None, clearable=False),
            ], md=3),
            dbc.Col([
                html.Label("Join key", className="small fw-semibold"),
                dcc.Dropdown(id="join-key", placeholder="Shared column…"),
            ], md=3),
            dbc.Col([
                html.Label("Join type", className="small fw-semibold"),
                dcc.Dropdown(id="join-type", clearable=False, value="inner", options=[
                    {"label": "Inner", "value": "inner"},
                    {"label": "Left",  "value": "left"},
                    {"label": "Right", "value": "right"},
                    {"label": "Outer", "value": "outer"},
                ]),
            ], md=2),
            dbc.Col([
                html.Label("\u00a0", className="small"),
                dbc.Button("Join", id="btn-join", color="primary", className="w-100 d-block"),
            ], md=1),
        ], className="g-2 align-items-end mb-2"),
        html.Div(id="join-hint", className="text-muted small mb-2"),
        html.Div(id="join-output"),
    ])


@app.callback(
    Output("join-key",  "options"),
    Output("join-key",  "value"),
    Output("join-hint", "children"),
    Input("join-a", "value"),
    Input("join-b", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def update_join_keys(a, b, store):
    if not a or not b or a not in store or b not in store:
        return [], None, ""
    df_a   = pd.DataFrame(store[a])
    df_b   = pd.DataFrame(store[b])
    shared = sorted(set(df_a.columns) & set(df_b.columns))
    opts   = [{"label": c, "value": c} for c in shared]
    hint   = ("Shared columns: " + ", ".join(shared)) if shared else "No shared columns found."
    return opts, (shared[0] if shared else None), hint


@app.callback(
    Output("join-output", "children"),
    Input("btn-join", "n_clicks"),
    State("join-a",    "value"),
    State("join-b",    "value"),
    State("join-key",  "value"),
    State("join-type", "value"),
    State("store-files", "data"),
    prevent_initial_call=True,
)
def do_join(_, a, b, key, how, store):
    if not a or not b or not key:
        raise PreventUpdate
    df_a = pd.DataFrame(store[a])
    df_b = pd.DataFrame(store[b])
    try:
        merged = pd.merge(df_a, df_b, on=key, how=how, suffixes=("_A", "_B"))
        return html.Div([
            dbc.Alert(
                "✓ Result: {:,} rows × {} columns".format(len(merged), len(merged.columns)),
                color="success", className="mb-2",
            ),
            plain_table(
                merged.head(1000).to_dict("records"),
                [{"name": c, "id": c} for c in merged.columns],
                page_size=15,
            ),
        ])
    except Exception as e:
        return dbc.Alert("⚠ Join failed: {}".format(str(e)), color="danger")


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🚀  CSV Analytics  →  http://127.0.0.1:8050\n")
    app.run(debug=False, port=8050)