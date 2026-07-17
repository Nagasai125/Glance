import re
import pandas as pd
import numpy as np
from pathlib import Path
from dataclasses import dataclass, field

###############################################################################
# DATAFRAME ANALYZER
###############################################################################

@dataclass
class ColumnProfile:
    name: str
    dtype_raw: str
    dtype_class: str
    nunique: int = 0
    null_pct: float = 0.0
    sample_values: list = field(default_factory=list)
    is_id: bool = False
    is_constant: bool = False
    min_val: float = None
    max_val: float = None
    mean_val: float = None
    std_val: float = None
    min_date: str = None
    max_date: str = None

@dataclass
class DataFrameProfile:
    row_count: int
    col_count: int
    columns: list
    numeric_cols: list = field(default_factory=list)
    categorical_cols: list = field(default_factory=list)
    temporal_cols: list = field(default_factory=list)
    boolean_cols: list = field(default_factory=list)
    id_cols: list = field(default_factory=list)
    high_cardinality_cats: list = field(default_factory=list)
    low_cardinality_cats: list = field(default_factory=list)
    has_time_axis: bool = False
    has_geo: bool = False

def _classify_dtype(series: pd.Series, col_name: str) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "temporal"

    if series.dtype == object:
        sample = series.dropna().head(20)
        try:
            pd.to_datetime(sample, infer_datetime_format=True)
            return "temporal"
        except (ValueError, TypeError):
            pass

    nunique = series.nunique()
    total = len(series)
    if nunique / max(total, 1) < 0.5 or nunique <= 50:
        return "categorical"

    return "text"

def _is_likely_id(series: pd.Series, col_name: str) -> bool:
    name_lower = col_name.lower()
    id_hints = ["id", "_id", "key", "uuid", "guid", "code", "index", "pk"]
    if any(hint in name_lower for hint in id_hints):
        return True
    if series.nunique() == len(series) and pd.api.types.is_numeric_dtype(series):
        if series.is_monotonic_increasing or series.is_monotonic_decreasing:
            return True
    return False

_GEO_HINTS = ["lat", "lng", "lon", "long", "latitude", "longitude", "country", "state", "city", "region", "zip", "postal", "geo", "territory"]

def profile_dataframe(df: pd.DataFrame) -> DataFrameProfile:
    columns = []
    numeric_cols, categorical_cols, temporal_cols, boolean_cols, id_cols, high_card, low_card = [], [], [], [], [], [], []
    has_geo = False

    for col in df.columns:
        series = df[col]
        dtype_class = _classify_dtype(series, col)
        nunique = series.nunique()
        null_pct = series.isnull().mean()
        is_id = _is_likely_id(series, col)
        is_constant = nunique <= 1
        sample = series.dropna().head(5).tolist()

        prof = ColumnProfile(name=col, dtype_raw=str(series.dtype), dtype_class=dtype_class, nunique=nunique, null_pct=null_pct, sample_values=sample, is_id=is_id, is_constant=is_constant)

        if dtype_class == "numeric" and not is_id:
            if not series.empty:
                prof.min_val = float(series.min())
                prof.max_val = float(series.max())
                prof.mean_val = float(series.mean())
                prof.std_val = float(series.std())
            numeric_cols.append(col)
        elif dtype_class == "temporal":
            try:
                ts = pd.to_datetime(series, errors="coerce")
                prof.min_date = str(ts.min())
                prof.max_date = str(ts.max())
            except: pass
            temporal_cols.append(col)
        elif dtype_class == "categorical" and not is_id:
            categorical_cols.append(col)
            if nunique > 20: high_card.append(col)
            else: low_card.append(col)
        elif dtype_class == "boolean":
            boolean_cols.append(col)

        if is_id: id_cols.append(col)
        if any(g in col.lower() for g in _GEO_HINTS): has_geo = True
        columns.append(prof)

    return DataFrameProfile(row_count=len(df), col_count=len(df.columns), columns=columns, numeric_cols=numeric_cols, categorical_cols=categorical_cols, temporal_cols=temporal_cols, boolean_cols=boolean_cols, id_cols=id_cols, high_cardinality_cats=high_card, low_cardinality_cats=low_card, has_time_axis=len(temporal_cols)>0, has_geo=has_geo)


###############################################################################
# INTENT CLASSIFIER & ROLE RESOLVER
###############################################################################

ROLE_TIERS = {
    "executive": {"roles": ["ceo", "cto", "cmo", "cfo", "coo", "founder", "president", "chief", "c-suite", "executive", "board"], "max_kpis": 8, "max_charts": 4, "show_table": False, "show_filters": False},
    "management": {"roles": ["vp", "vice president", "director", "head of", "senior director", "general manager", "svp", "evp"], "max_kpis": 10, "max_charts": 6, "show_table": False, "show_filters": True},
    "operational": {"roles": ["manager", "lead", "team lead", "supervisor", "coordinator", "program manager", "product manager", "project manager"], "max_kpis": 12, "max_charts": 8, "show_table": True, "show_filters": True},
    "analytical": {"roles": ["analyst", "engineer", "data scientist", "researcher", "developer", "scientist", "specialist", "associate", "intern"], "max_kpis": 15, "max_charts": 10, "show_table": True, "show_filters": True},
}

INTENT_KEYWORDS = {
    "overview": {"keywords": ["overview", "summary", "snapshot", "status", "dashboard", "report", "overall", "kpi"], "tier_boost": "executive", "primary_charts": ["bar", "line", "indicator"]},
    "comparison": {"keywords": ["compare", "comparison", "versus", "vs", "difference", "between", "against"], "tier_boost": None, "primary_charts": ["grouped_bar", "bar", "line", "scatter"]},
    "trend": {"keywords": ["trend", "over time", "growth", "change", "progress", "evolution", "historical", "timeline", "yoy", "mom"], "tier_boost": None, "primary_charts": ["line", "bar"]},
    "distribution": {"keywords": ["distribution", "spread", "histogram", "range", "frequency", "density", "percentile"], "tier_boost": "analytical", "primary_charts": ["histogram", "box", "scatter"]},
    "correlation": {"keywords": ["correlation", "relationship", "impact", "affect", "influence", "regression", "predict"], "tier_boost": "analytical", "primary_charts": ["scatter", "heatmap", "line"]},
    "breakdown": {"keywords": ["break down", "breakdown", "by region", "by category", "per", "each", "segment", "group by", "split by"], "tier_boost": "operational", "primary_charts": ["bar", "stacked_bar", "pie", "treemap"]},
    "ranking": {"keywords": ["top", "bottom", "best", "worst", "highest", "lowest", "ranking", "most", "least"], "tier_boost": None, "primary_charts": ["bar", "funnel"]},
    "proportion": {"keywords": ["proportion", "percentage", "share", "composition", "ratio", "pie", "donut", "allocation"], "tier_boost": None, "primary_charts": ["pie", "stacked_bar", "treemap"]},
}

_EXPLICIT_AUDIENCE = {
    "executive": ["for the ceo", "for ceo", "for the board", "for executives", "board meeting", "c-suite"],
    "management": ["for vp", "for director", "management view"],
    "operational": ["for the team", "team view", "operational view"],
    "analytical": ["detailed view", "analyst view", "full detail", "deep dive", "drill down into"],
}

@dataclass
class QueryIntent:
    intents: list = field(default_factory=list)
    explicit_audience: str = ""
    recommended_charts: list = field(default_factory=list)
    tier_boost: str = ""
    raw_query: str = ""

@dataclass
class DashboardConfig:
    tier: str
    max_kpis: int
    max_charts: int
    show_table: bool
    show_filters: bool
    intents: list
    recommended_charts: list
    title: str = "Dashboard"

def classify_intent(query: str) -> QueryIntent:
    query_lower = query.lower().strip()
    result = QueryIntent(raw_query=query)
    chart_scores = {}

    for intent_name, intent_cfg in INTENT_KEYWORDS.items():
        if any(kw in query_lower for kw in intent_cfg["keywords"]):
            if intent_name not in result.intents:
                result.intents.append(intent_name)
            for ct in intent_cfg["primary_charts"]:
                chart_scores[ct] = chart_scores.get(ct, 0) + 1
            if intent_cfg["tier_boost"]: result.tier_boost = intent_cfg["tier_boost"]

    result.recommended_charts = sorted(chart_scores, key=chart_scores.get, reverse=True)

    for tier, phrases in _EXPLICIT_AUDIENCE.items():
        if any(p in query_lower for p in phrases):
            result.explicit_audience = tier
            break

    if not result.intents:
        result.intents = ["overview"]
        result.recommended_charts = ["bar", "line"]

    return result

def _resolve_role_to_tier(user_role: str) -> str:
    role_lower = user_role.lower().strip()
    for tier, cfg in ROLE_TIERS.items():
        if any(role_keyword in role_lower for role_keyword in cfg["roles"]):
            return tier
    return "operational"

def resolve_dashboard_config(user_query: str, user_role: str, dashboard_title: str="Dashboard") -> DashboardConfig:
    intent = classify_intent(user_query)
    role_tier = _resolve_role_to_tier(user_role)
    _TIER_PRIORITY = ["executive", "management", "operational", "analytical"]

    if intent.explicit_audience: final_tier = intent.explicit_audience
    elif intent.tier_boost:
        role_idx = _TIER_PRIORITY.index(role_tier) if role_tier in _TIER_PRIORITY else 2
        boost_idx = _TIER_PRIORITY.index(intent.tier_boost) if intent.tier_boost in _TIER_PRIORITY else 2
        final_tier = _TIER_PRIORITY[min(role_idx, boost_idx)]
    else:
        final_tier = role_tier

    tier_cfg = ROLE_TIERS[final_tier]

    return DashboardConfig(tier=final_tier, max_kpis=tier_cfg["max_kpis"], max_charts=tier_cfg["max_charts"], show_table=tier_cfg["show_table"], show_filters=tier_cfg["show_filters"], intents=intent.intents, recommended_charts=intent.recommended_charts or ["bar", "line"], title=dashboard_title)

###############################################################################
# CHART RECOMMENDER
###############################################################################

@dataclass
class ChartRecommendation:
    chart_type: str
    x_col: str = ""
    y_col: str = ""
    color_col: str = ""
    size_col: str = ""
    values_col: str = ""
    names_col: str = ""
    path_cols: list = field(default_factory=list)
    title: str = ""
    figure_var: str = ""
    chart_id: str = ""

@dataclass
class KPIRecommendation:
    label: str
    column: str
    aggregation: str
    prefix: str = ""
    suffix: str = ""
    fmt: str = ",.0f"
    value_var: str = ""

@dataclass
class FilterRecommendation:
    column: str
    label: str
    filter_type: str
    multi: bool = False
    filter_id: str = ""

@dataclass
class DashboardPlan:
    kpis: list = field(default_factory=list)
    charts: list = field(default_factory=list)
    filters: list = field(default_factory=list)
    table_columns: list = field(default_factory=list)
    show_table: bool = False

def _safe_var(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]', '_', name).lower().strip('_')

def _recommend_kpis(profile: DataFrameProfile, config: DashboardConfig) -> list:
    kpis = [KPIRecommendation(label="Total Records", column="__rowcount__", aggregation="count", fmt=",.0f", value_var="kpi_total_records")]
    for col in profile.numeric_cols:
        if len(kpis) >= config.max_kpis: break
        col_title = col.replace('_', ' ').title()
        kpis.append(KPIRecommendation(label=f"Total {col_title}", column=col, aggregation="sum", fmt=",.2f", value_var=f"kpi_sum_{_safe_var(col)}"))
        if len(kpis) >= config.max_kpis: break
        kpis.append(KPIRecommendation(label=f"Avg {col_title}", column=col, aggregation="mean", fmt=",.2f", value_var=f"kpi_avg_{_safe_var(col)}"))
        if len(kpis) >= config.max_kpis: break
        kpis.append(KPIRecommendation(label=f"Max {col_title}", column=col, aggregation="max", fmt=",.2f", value_var=f"kpi_max_{_safe_var(col)}"))
    for cat_col in profile.categorical_cols:
        if len(kpis) >= config.max_kpis: break
        kpis.append(KPIRecommendation(label=f"Unique {cat_col.replace('_', ' ').title()}", column=cat_col, aggregation="nunique", fmt=",.0f", value_var=f"kpi_unique_{_safe_var(cat_col)}"))
    return kpis[:config.max_kpis]

def _try_assign_chart(chart_type: str, cats: list, nums: list, temps: list, profile: DataFrameProfile, idx: int, used_combos: set) -> ChartRecommendation:
    var_suffix = f"chart_{idx + 1}"
    
    if chart_type == "bar" and cats and nums:
        for c in cats:
            for n in nums:
                combo = f"bar_{c}_{n}"
                if combo not in used_combos:
                    used_combos.add(combo)
                    return ChartRecommendation(chart_type="bar", x_col=c, y_col=n, title=f"{n.replace('_', ' ').title()} by {c.replace('_', ' ').title()}", figure_var=f"fig_{var_suffix}", chart_id=f"graph_{var_suffix}")

    elif chart_type == "grouped_bar" and len(cats) >= 2 and nums:
        for n in nums:
            combo = f"grouped_bar_{cats[0]}_{cats[1]}_{n}"
            if combo not in used_combos:
                used_combos.add(combo)
                return ChartRecommendation(chart_type="grouped_bar", x_col=cats[0], y_col=n, color_col=cats[1], title=f"{n.replace('_', ' ').title()} by {cats[0].replace('_', ' ').title()}", figure_var=f"fig_{var_suffix}", chart_id=f"graph_{var_suffix}")

    elif chart_type == "line" and (temps or cats) and nums:
        x_col = temps[0] if temps else cats[0]
        for n in nums:
            combo = f"line_{x_col}_{n}"
            if combo not in used_combos:
                used_combos.add(combo)
                return ChartRecommendation(chart_type="line", x_col=x_col, y_col=n, title=f"{n.replace('_', ' ').title()} Trends", figure_var=f"fig_{var_suffix}", chart_id=f"graph_{var_suffix}")

    elif chart_type == "pie" and cats and nums:
        for c in cats:
            for n in nums:
                combo = f"pie_{c}_{n}"
                if combo not in used_combos:
                    used_combos.add(combo)
                    return ChartRecommendation(chart_type="pie", names_col=c, values_col=n, title=f"{n.replace('_', ' ').title()} Share by {c.replace('_', ' ').title()}", figure_var=f"fig_{var_suffix}", chart_id=f"graph_{var_suffix}")

    return None

def _recommend_charts(profile: DataFrameProfile, config: DashboardConfig) -> list:
    charts, chart_counter, used_combos = [], 0, set()
    cats = profile.low_cardinality_cats or profile.categorical_cols[:3]
    nums = [c for c in profile.numeric_cols if c not in profile.id_cols]
    temps = profile.temporal_cols

    for chart_type in config.recommended_charts + ["bar", "line", "pie", "histogram"]:
        if chart_counter >= config.max_charts: break
        rec = _try_assign_chart(chart_type, cats, nums, temps, profile, chart_counter, used_combos)
        if rec:
            charts.append(rec)
            chart_counter += 1
    return charts

def _recommend_filters(profile: DataFrameProfile, config: DashboardConfig) -> list:
    if not config.show_filters: return []
    filters = []
    for col in profile.low_cardinality_cats[:3]:
        filters.append(FilterRecommendation(column=col, label=col.replace('_', ' ').title(), filter_type="dropdown", multi=True, filter_id=f"filter_{_safe_var(col)}"))
    return filters

def _recommend_table_columns(profile: DataFrameProfile, config: DashboardConfig) -> list:
    if not config.show_table: return []
    return [p.name for p in profile.columns if not p.is_id and not p.is_constant][:10]

def build_dashboard_plan(profile: DataFrameProfile, config: DashboardConfig) -> DashboardPlan:
    return DashboardPlan(kpis=_recommend_kpis(profile, config), charts=_recommend_charts(profile, config), filters=_recommend_filters(profile, config), table_columns=_recommend_table_columns(profile, config), show_table=config.show_table)

###############################################################################
# ENTERPRISE BASE TEMPLATE (Modified for FastAPI dynamic mount)
###############################################################################

ENTERPRISE_BASE_TEMPLATE = """
import dash
from dash import dcc, html, dash_table, Input, Output, State, callback
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np

# =============================================================================
# DATA LOADING
# =============================================================================
{data_loading}

# =============================================================================
# ENTERPRISE THEME & STYLING
# =============================================================================
COLORS = {{"background": "#ffffff", "sidebar_bg": "#1e293b", "card_bg": "#ffffff", "card_border": "#e2e8f0", "text_primary": "#0f172a", "text_secondary": "#64748b", "accent": "#3b82f6", "chart_colors": ["#3b82f6", "#8b5cf6", "#ec4899", "#f59e0b", "#10b981"]}}

CHART_TEMPLATE = go.layout.Template(
    layout=go.Layout(paper_bgcolor="rgba(255,255,255,1)", plot_bgcolor="rgba(249,250,251,1)", font=dict(family="Inter, sans-serif", color=COLORS["text_primary"], size=13), colorway=COLORS["chart_colors"])
)

GLOBAL_STYLE = {{"fontFamily": "Inter, sans-serif", "backgroundColor": "#f8fafc", "minHeight": "100vh", "margin": "0", "padding": "0"}}
HEADER_STYLE = {{"backgroundColor": COLORS["sidebar_bg"], "padding": "16px 32px", "display": "flex", "justifyContent": "space-between", "alignItems": "center"}}
CARD_STYLE = {{"backgroundColor": COLORS["card_bg"], "borderRadius": "8px", "border": f"1px solid {{COLORS['card_border']}}", "padding": "24px", "boxShadow": "0 1px 3px rgba(0,0,0,0.05)"}}
CONTAINER_STYLE = {{"padding": "32px", "maxWidth": "1600px", "margin": "0 auto"}}

# =============================================================================
# KPI CALCULATIONS
# =============================================================================
{kpi_calculations}

# =============================================================================
# CHART FIGURES
# =============================================================================
{chart_figures}

# =============================================================================
# ENTERPRISE LAYOUT
# =============================================================================
app = dash.Dash(__name__, requests_pathname_prefix="{url_prefix}", suppress_callback_exceptions=True)
app.title = "{dashboard_title}"

header = html.Div([
    html.Div([
        html.H1("{dashboard_title}", style={{"margin": "0", "fontSize": "20px", "fontWeight": "600", "color": "#ffffff"}}),
        html.P("{dashboard_subtitle}", style={{"margin": "4px 0 0 0", "fontSize": "13px", "color": "#94a3b8"}})
    ])
], style=HEADER_STYLE)

content = html.Div([{layout_content}], style=CONTAINER_STYLE)
app.layout = html.Div([header, content], style=GLOBAL_STYLE)

# =============================================================================
# CALLBACKS
# =============================================================================
{callbacks}
"""

###############################################################################
# CODE GENERATORS
###############################################################################

def single_kpi_card(kpi_id, label, value_var, fmt=",.0f"):
    return f'''
        html.Div([
            html.P("{label}", style={{"color": "#64748b", "fontSize": "13px", "fontWeight": "600", "margin": "0 0 8px 0"}}),
            html.H2(f"{{{value_var}:{fmt}}}", style={{"fontSize": "28px", "fontWeight": "700", "margin": "0", "color": "#0f172a"}})
        ], style={{**CARD_STYLE, "flex": "1", "minWidth": "200px"}}),
'''

def kpi_row(kpi_cards: list[str]) -> str:
    return f'''        html.Div(style={{"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "24px"}}, children=[{"".join(kpi_cards)}        ]),\n'''

def chart_card(chart_id, figure_var, title):
    return f'''
        html.Div([
            html.H3("{title}", style={{"fontSize": "15px", "fontWeight": "600", "color": "#0f172a", "margin": "0 0 16px 0"}}),
            dcc.Graph(id="{chart_id}", figure={figure_var}, style={{"height": "350px"}})
        ], style={{**CARD_STYLE, "flex": "1", "minWidth": "400px", "marginBottom": "24px"}}),
'''

def chart_row(chart_cards: list[str]) -> str:
    return f'''        html.Div(style={{"display": "flex", "gap": "24px", "flexWrap": "wrap"}}, children=[{"".join(chart_cards)}        ]),\n'''

def _gen_layout(plan, config):
    kpi_cards = [single_kpi_card(kpi.value_var, kpi.label, kpi.value_var, kpi.fmt) for kpi in plan.kpis]
    kpi_block = kpi_row(kpi_cards) if kpi_cards else ""
    chart_cards = [chart_card(c.chart_id, c.figure_var, c.title) for c in plan.charts]
    chart_rows = [chart_row(chart_cards[i:i+2]) for i in range(0, len(chart_cards), 2)]
    return f"{kpi_block}\n{''.join(chart_rows)}"

def generate_dashboard_code(df: pd.DataFrame, user_query: str, user_role: str, data_source: str, url_prefix: str, dashboard_title: str) -> str:
    profile = profile_dataframe(df)
    config = resolve_dashboard_config(user_query, user_role, dashboard_title)
    plan = build_dashboard_plan(profile, config)

    if data_source == "INJECTED":
        data_loading = "# Dataframe injected from execute context"
    else:
        data_loading = f'df = pd.read_csv("{data_source}")' if data_source.endswith(".csv") else f'df = pd.read_json("{data_source}")'
        
    kpi_calcs = "\n".join(f'{k.value_var} = df["{k.column}"].{k.aggregation}()' if k.column != "__rowcount__" else f'{k.value_var} = len(df)' for k in plan.kpis)
    
    chart_figures = []
    for c in plan.charts:
        if c.chart_type == "bar":
            f = f'{c.figure_var} = px.bar(df, x="{c.x_col}", y="{c.y_col}")\n{c.figure_var}.update_layout(template=CHART_TEMPLATE)'
        elif c.chart_type == "line":
            f = f'{c.figure_var} = px.line(df, x="{c.x_col}", y="{c.y_col}")\n{c.figure_var}.update_layout(template=CHART_TEMPLATE)'
        elif c.chart_type == "pie":
            f = f'{c.figure_var} = px.pie(df, names="{c.names_col}", values="{c.values_col}")\n{c.figure_var}.update_layout(template=CHART_TEMPLATE)'
        else:
            f = f'{c.figure_var} = go.Figure()'
        chart_figures.append(f)
    
    layout = _gen_layout(plan, config)
    
    code = ENTERPRISE_BASE_TEMPLATE.format(
        data_loading=data_loading,
        kpi_calculations=kpi_calcs,
        chart_figures="\n".join(chart_figures),
        dashboard_title=dashboard_title,
        dashboard_subtitle=f"Auto-generated \u2022 {config.tier.title()} View",
        url_prefix=url_prefix,
        layout_content=layout,
        callbacks="# No callbacks"
    )
    return code
