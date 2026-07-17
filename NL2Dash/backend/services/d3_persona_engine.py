"""
Persona Dashboard Template — Agent-Driven D3.js + React Generator
=================================================================
A LangChain/LangGraph agent imports this file and calls its functions to
generate persona-specific (CEO / CFO / CTO) React + D3.js dashboard components.

Agent flow
----------
1. schema = get_schema(df)                   # understand the data
2. spec   = get_spec(df, "CEO")              # get KPI/chart blueprint with suggestions
3. agent fills spec (maps columns to slots)  # LLM decides best column mapping
4. jsx    = generate(df, "CEO", filled_spec) # get complete JSX string
5. write jsx to a .jsx file                  # drop into Vite + React project

Works across all 11 BIRD-bench datasets:
  Financial, Debit Card, Student Club, Thrombosis Prediction,
  European Football 2, Formula 1, Superhero, Codebase Community,
  Card Games, Toxicology, California Schools.
"""

import json
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional


# ═══════════════════════════════════════════════
# SECTION 1: DATA CLASSES
# ═══════════════════════════════════════════════

@dataclass
class KPISlot:
    """Defines one KPI card slot that the agent fills with a column mapping."""
    slot_id: str
    label_template: str          # e.g. "Total {col}"
    keywords: list               # heuristic keywords for suggestion
    agg: str                     # sum, mean, count, nunique
    required: bool
    value_type: Optional[str] = None   # "row_count", "percentage", "numeric_col_count"
    derived_from: Optional[tuple] = None  # ("slot_a", "slot_b", "subtract"|"divide_pct")


@dataclass
class ChartSlot:
    """Defines one chart slot that the agent fills with column mappings."""
    slot_id: str
    chart_type: str              # line, bar, grouped_bar, donut
    needs: list                  # e.g. ["date_col", "value_col"]
    title: str
    options: dict = field(default_factory=dict)


@dataclass
class PersonaConfig:
    """Full persona configuration with KPIs and charts."""
    title: str
    accent: str
    kpis: list                   # list of KPISlot
    charts: list                 # list of ChartSlot


# ═══════════════════════════════════════════════
# SECTION 2: PERSONA CONFIGURATIONS
# ═══════════════════════════════════════════════

PERSONA_CONFIGS = {
    "CEO": PersonaConfig(
        title="Executive Overview",
        accent="#1f77b4",
        kpis=[
            KPISlot(
                slot_id="volume_metric",
                label_template="Total {col}",
                keywords=["count", "total", "number", "volume", "quantity",
                          "enrollment", "attendance", "matches", "races",
                          "transactions", "patients", "members"],
                agg="sum",
                required=True,
            ),
            KPISlot(
                slot_id="primary_value",
                label_template="Total {col}",
                keywords=["revenue", "sales", "income", "amount", "price",
                          "score", "points", "value", "sum", "budget",
                          "goals", "wins", "appearances"],
                agg="sum",
                required=False,
            ),
            KPISlot(
                slot_id="avg_value",
                label_template="Avg {col}",
                keywords=["revenue", "sales", "income", "amount", "price",
                          "score", "points", "value", "average", "rating"],
                agg="mean",
                required=False,
            ),
            KPISlot(
                slot_id="unique_entities",
                label_template="{col} Count",
                keywords=["account", "customer", "player", "student", "member",
                          "team", "driver", "school", "compound", "character",
                          "repo", "district", "id"],
                agg="nunique",
                required=False,
            ),
        ],
        charts=[
            ChartSlot(
                slot_id="trend",
                chart_type="line",
                needs=["date_col", "value_col"],
                title="Trend Over Time",
                options={"fillArea": True, "color": "#1f77b4"},
            ),
            ChartSlot(
                slot_id="distribution",
                chart_type="donut",
                needs=["category_col", "value_col"],
                title="Distribution by Category",
            ),
        ],
    ),

    "CFO": PersonaConfig(
        title="Financial & Efficiency Analysis",
        accent="#2ca02c",
        kpis=[
            KPISlot(
                slot_id="inflow",
                label_template="Total {col}",
                keywords=["revenue", "income", "credit", "amount", "received",
                          "sales", "budget", "funding", "points", "wins",
                          "score", "goals_for"],
                agg="sum",
                required=True,
            ),
            KPISlot(
                slot_id="outflow",
                label_template="Total {col}",
                keywords=["cost", "expense", "spent", "expenditure", "spend",
                          "debit", "price", "fee", "penalty", "loss",
                          "goals_against", "errors"],
                agg="sum",
                required=True,
            ),
            KPISlot(
                slot_id="net_value",
                label_template="Net {col}",
                keywords=["profit", "margin", "net", "remaining", "balance",
                          "surplus", "deficit", "ebitda", "difference"],
                agg="sum",
                required=False,
                derived_from=("inflow", "outflow", "subtract"),
            ),
            KPISlot(
                slot_id="efficiency_ratio",
                label_template="{col}",
                keywords=["margin", "rate", "ratio", "efficiency", "pct",
                          "percentage", "yield", "roi", "approval_rate"],
                agg="mean",
                required=False,
                value_type="percentage",
                derived_from=("net_value", "inflow", "divide_pct"),
            ),
        ],
        charts=[
            ChartSlot(
                slot_id="comparison",
                chart_type="grouped_bar",
                needs=["category_col", "inflow_col", "outflow_col"],
                title="Inflow vs Outflow by Category",
                options={"colorA": "#2ca02c", "colorB": "#d62728"},
            ),
            ChartSlot(
                slot_id="cost_breakdown",
                chart_type="donut",
                needs=["category_col", "outflow_col"],
                title="Outflow Breakdown",
            ),
        ],
    ),

    "CTO": PersonaConfig(
        title="Technical & Operational Metrics",
        accent="#d62728",
        kpis=[
            KPISlot(
                slot_id="quality_metric",
                label_template="Total {col}",
                keywords=["error", "fault", "failure", "bug", "incident",
                          "anomaly", "defect", "reject", "invalid", "fail",
                          "issue", "warning", "exception"],
                agg="sum",
                required=True,
            ),
            KPISlot(
                slot_id="performance_metric",
                label_template="Avg {col}",
                keywords=["latency", "response", "uptime", "time", "duration",
                          "speed", "cpu", "memory", "load", "lap_time",
                          "processing", "throughput", "fps"],
                agg="mean",
                required=False,
            ),
            KPISlot(
                slot_id="throughput_metric",
                label_template="Total {col}",
                keywords=["user", "session", "request", "traffic", "visitor",
                          "active", "commit", "transaction", "match", "test",
                          "query", "call", "event"],
                agg="sum",
                required=False,
            ),
            KPISlot(
                slot_id="coverage_metric",
                label_template="{col} Coverage",
                keywords=["type", "category", "species", "district", "test_type",
                          "metric", "sensor", "endpoint"],
                agg="nunique",
                required=False,
                value_type="numeric_col_count",
            ),
        ],
        charts=[
            ChartSlot(
                slot_id="activity_trend",
                chart_type="line",
                needs=["date_col", "value_col"],
                title="Activity / Usage Trend",
                options={"fillArea": True, "color": "#d62728"},
            ),
            ChartSlot(
                slot_id="quality_breakdown",
                chart_type="bar",
                needs=["category_col", "value_col"],
                title="Issues by Category",
                options={"color": "#ff7f0e"},
            ),
        ],
    ),
}

VALID_PERSONAS = set(PERSONA_CONFIGS.keys())


# ═══════════════════════════════════════════════
# SECTION 3: COLUMN DETECTION & HEURISTICS
# ═══════════════════════════════════════════════

def detect_column_types(df: pd.DataFrame) -> dict:
    """Classify columns into numeric / categorical / date / high_card."""
    types = {"numeric": [], "categorical": [], "date": [], "high_card": []}
    for col in df.columns:
        dtype = df[col].dtype
        if pd.api.types.is_datetime64_any_dtype(dtype):
            types["date"].append(col)
        elif pd.api.types.is_numeric_dtype(dtype):
            types["numeric"].append(col)
        elif dtype == object or pd.api.types.is_categorical_dtype(dtype):
            if df[col].nunique() <= 20:
                types["categorical"].append(col)
            else:
                types["high_card"].append(col)
    return types


def _pick(columns: list, keywords: list, fallback_index: int = 0) -> Optional[str]:
    """Pick first column matching any keyword (case-insensitive)."""
    if not columns:
        return None
    lower_map = {c.lower(): c for c in columns}
    for kw in keywords:
        for lc, orig in lower_map.items():
            if kw in lc:
                return orig
    return columns[min(fallback_index, len(columns) - 1)]


def _suggest_column(columns: list, keywords: list) -> Optional[str]:
    """Like _pick but returns None instead of a fallback if no keyword matches."""
    if not columns:
        return None
    lower_map = {c.lower(): c for c in columns}
    for kw in keywords:
        for lc, orig in lower_map.items():
            if kw in lc:
                return orig
    return None


# ═══════════════════════════════════════════════
# SECTION 4: DATA AGGREGATION HELPERS
# ═══════════════════════════════════════════════

def _to_json(obj) -> str:
    """Serialize Python object to JSON string, handling dates and numpy types."""
    return json.dumps(obj, default=str)


def _safe_agg(df, group_col, value_col, agg="sum") -> list:
    """Group and aggregate → list of {label, value} dicts."""
    if not group_col or not value_col:
        return []
    sub = df[[group_col, value_col]].dropna()
    if sub.empty:
        return []
    grouped = sub.groupby(group_col)[value_col].agg(agg).reset_index()
    return [{"label": str(row[group_col]), "value": round(float(row[value_col]), 2)}
            for _, row in grouped.iterrows()]


def _trend_records(df, date_col, value_col) -> list:
    """Return sorted [{x, y}] records for a line/area chart."""
    if not value_col:
        return []
    if not date_col:
        return [{"x": i, "y": round(float(v), 2)}
                for i, v in enumerate(df[value_col].dropna())]
    sub = df[[date_col, value_col]].dropna().sort_values(date_col)
    return [{"x": str(row[date_col])[:10], "y": round(float(row[value_col]), 2)}
            for _, row in sub.iterrows()]


def _grouped_bar_records(df, group_col, col_a, col_b,
                         label_a="A", label_b="B") -> list:
    """Return [{label, a, b}] records for a grouped bar chart."""
    if not group_col:
        return []
    cols = [c for c in [group_col, col_a, col_b] if c]
    sub = df[cols].dropna()
    if sub.empty:
        return []
    result = []
    for grp, rows in sub.groupby(group_col):
        entry = {"label": str(grp)}
        if col_a:
            entry[label_a] = round(float(rows[col_a].sum()), 2)
        if col_b:
            entry[label_b] = round(float(rows[col_b].sum()), 2)
        result.append(entry)
    return result


# ═══════════════════════════════════════════════
# SECTION 5: D3.JS REACT HOOKS (JavaScript strings)
# ═══════════════════════════════════════════════

_D3_HOOKS = {
    "line": r"""
function useLineChart(ref, data, opts = {}) {
  const { color = '#1f77b4', fillArea = false, title = '' } = opts;
  React.useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    el.innerHTML = '';

    if (title) {
      const t = document.createElement('div');
      t.style.cssText = 'font-size:13px;font-weight:600;color:#555;margin-bottom:10px;text-transform:uppercase;letter-spacing:.4px';
      t.textContent = title; el.appendChild(t);
    }

    const W = el.offsetWidth || 480, H = 240;
    const m = {top:10, right:20, bottom:45, left:65};
    const w = W - m.left - m.right, h = H - m.top - m.bottom;

    const isDate = isNaN(+data[0].x);
    const parsed = data.map(d => ({...d, _x: isDate ? new Date(d.x) : +d.x}));

    const xSc = isDate
      ? d3.scaleTime().domain(d3.extent(parsed, d => d._x)).range([0, w])
      : d3.scaleLinear().domain(d3.extent(parsed, d => d._x)).range([0, w]);
    const ySc = d3.scaleLinear().domain([0, d3.max(parsed, d => d.y)*1.12]).nice().range([h, 0]);

    const svg = d3.select(el).append('svg').attr('width', W).attr('height', H)
      .append('g').attr('transform', `translate(${m.left},${m.top})`);

    svg.append('g').attr('class','grid')
      .call(d3.axisLeft(ySc).tickSize(-w).tickFormat(''))
      .selectAll('line').style('stroke','#ebebeb').style('stroke-dasharray','3,3');
    svg.select('.grid .domain').remove();

    svg.append('g').attr('transform',`translate(0,${h})`)
      .call(d3.axisBottom(xSc).ticks(6)
        .tickFormat(isDate ? d3.timeFormat('%b %y') : null))
      .selectAll('text').attr('dy','1em').style('font-size','11px');

    svg.append('g')
      .call(d3.axisLeft(ySc).ticks(5).tickFormat(d => fmtNum(d)))
      .selectAll('text').style('font-size','11px');

    if (fillArea) {
      svg.append('path').datum(parsed)
        .attr('fill', color).attr('opacity', 0.12)
        .attr('d', d3.area().x(d=>xSc(d._x)).y0(h).y1(d=>ySc(d.y)).curve(d3.curveMonotoneX));
    }

    svg.append('path').datum(parsed)
      .attr('fill','none').attr('stroke', color).attr('stroke-width', 2.5)
      .attr('d', d3.line().x(d=>xSc(d._x)).y(d=>ySc(d.y)).curve(d3.curveMonotoneX));

    if (parsed.length <= 60) {
      svg.selectAll('.dot').data(parsed).join('circle')
        .attr('class','dot').attr('r', 3)
        .attr('cx', d=>xSc(d._x)).attr('cy', d=>ySc(d.y))
        .attr('fill', color).attr('stroke','#fff').attr('stroke-width',1.5);
    }

    const tip = d3.select('body').append('div').attr('class','d3tip').style('opacity',0);
    svg.append('rect').attr('width',w).attr('height',h)
      .attr('fill','none').attr('pointer-events','all')
      .on('mousemove', function(event) {
        const [mx] = d3.pointer(event);
        const bisect = d3.bisector(d => d._x).left;
        const idx = Math.min(bisect(parsed, xSc.invert(mx), 1), parsed.length-1);
        const d = parsed[idx];
        const label = isDate ? d3.timeFormat('%b %Y')(d._x) : d.x;
        tip.style('opacity',0.95)
          .html(`<strong>${label}</strong><br/>Value: <b>${fmtNum(d.y)}</b>`)
          .style('left',(event.pageX+14)+'px').style('top',(event.pageY-28)+'px');
      })
      .on('mouseleave', () => tip.style('opacity', 0));

    return () => { el.innerHTML = ''; tip.remove(); };
  }, [data]);
}
""",

    "bar": r"""
function useBarChart(ref, data, opts = {}) {
  const { color = '#2ca02c', title = '' } = opts;
  React.useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    el.innerHTML = '';

    if (title) {
      const t = document.createElement('div');
      t.style.cssText = 'font-size:13px;font-weight:600;color:#555;margin-bottom:10px;text-transform:uppercase;letter-spacing:.4px';
      t.textContent = title; el.appendChild(t);
    }

    const W = el.offsetWidth || 480, H = 240;
    const m = {top:10, right:20, bottom:55, left:65};
    const w = W - m.left - m.right, h = H - m.top - m.bottom;

    const xSc = d3.scaleBand().domain(data.map(d=>d.label)).range([0,w]).padding(0.25);
    const ySc = d3.scaleLinear().domain([0, d3.max(data, d=>d.value)*1.12]).nice().range([h,0]);

    const svg = d3.select(el).append('svg').attr('width',W).attr('height',H)
      .append('g').attr('transform',`translate(${m.left},${m.top})`);

    svg.append('g').attr('class','grid')
      .call(d3.axisLeft(ySc).tickSize(-w).tickFormat(''))
      .selectAll('line').style('stroke','#ebebeb').style('stroke-dasharray','3,3');
    svg.select('.grid .domain').remove();

    svg.append('g').attr('transform',`translate(0,${h})`)
      .call(d3.axisBottom(xSc))
      .selectAll('text').attr('dy','0.9em').attr('transform','rotate(-25)')
      .style('text-anchor','end').style('font-size','11px');

    svg.append('g').call(d3.axisLeft(ySc).ticks(5).tickFormat(d=>fmtNum(d)))
      .selectAll('text').style('font-size','11px');

    const tip = d3.select('body').append('div').attr('class','d3tip').style('opacity',0);
    svg.selectAll('.bar').data(data).join('rect')
      .attr('class','bar').attr('x', d=>xSc(d.label))
      .attr('y', d=>ySc(d.value)).attr('width', xSc.bandwidth())
      .attr('height', d=>h - ySc(d.value))
      .attr('fill', color).attr('rx', 3)
      .on('mouseover', function(event, d) {
        d3.select(this).attr('opacity', 0.8);
        tip.style('opacity',0.95)
          .html(`<strong>${d.label}</strong><br/>Value: <b>${fmtNum(d.value)}</b>`)
          .style('left',(event.pageX+14)+'px').style('top',(event.pageY-28)+'px');
      })
      .on('mouseleave', function() { d3.select(this).attr('opacity',1); tip.style('opacity',0); });

    return () => { el.innerHTML = ''; tip.remove(); };
  }, [data]);
}
""",

    "grouped_bar": r"""
function useGroupedBarChart(ref, data, keyA, keyB, opts = {}) {
  const { colorA = '#2ca02c', colorB = '#d62728', title = '' } = opts;
  React.useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    el.innerHTML = '';

    if (title) {
      const t = document.createElement('div');
      t.style.cssText = 'font-size:13px;font-weight:600;color:#555;margin-bottom:10px;text-transform:uppercase;letter-spacing:.4px';
      t.textContent = title; el.appendChild(t);
    }

    const W = el.offsetWidth || 480, H = 240;
    const m = {top:10, right:20, bottom:55, left:65};
    const w = W - m.left - m.right, h = H - m.top - m.bottom;

    const xSc = d3.scaleBand().domain(data.map(d=>d.label)).range([0,w]).padding(0.2);
    const xInner = d3.scaleBand().domain([keyA,keyB]).range([0,xSc.bandwidth()]).padding(0.05);
    const ySc = d3.scaleLinear()
      .domain([0, d3.max(data, d=>Math.max(d[keyA]||0, d[keyB]||0))*1.12]).nice().range([h,0]);

    const svg = d3.select(el).append('svg').attr('width',W).attr('height',H)
      .append('g').attr('transform',`translate(${m.left},${m.top})`);

    svg.append('g').attr('class','grid')
      .call(d3.axisLeft(ySc).tickSize(-w).tickFormat(''))
      .selectAll('line').style('stroke','#ebebeb').style('stroke-dasharray','3,3');
    svg.select('.grid .domain').remove();

    svg.append('g').attr('transform',`translate(0,${h})`)
      .call(d3.axisBottom(xSc))
      .selectAll('text').attr('dy','0.9em').attr('transform','rotate(-25)')
      .style('text-anchor','end').style('font-size','11px');

    svg.append('g').call(d3.axisLeft(ySc).ticks(5).tickFormat(d=>fmtNum(d)))
      .selectAll('text').style('font-size','11px');

    const colorMap = {[keyA]: colorA, [keyB]: colorB};
    const tip = d3.select('body').append('div').attr('class','d3tip').style('opacity',0);

    [keyA, keyB].forEach(key => {
      svg.selectAll(`.bar-${key}`).data(data).join('rect')
        .attr('class',`bar-${key}`)
        .attr('x', d=>xSc(d.label) + xInner(key))
        .attr('y', d=>ySc(d[key]||0))
        .attr('width', xInner.bandwidth())
        .attr('height', d=>h - ySc(d[key]||0))
        .attr('fill', colorMap[key]).attr('rx', 2)
        .on('mouseover', function(event, d) {
          d3.select(this).attr('opacity',0.8);
          tip.style('opacity',0.95)
            .html(`<strong>${d.label}</strong><br/>${key}: <b>${fmtNum(d[key])}</b>`)
            .style('left',(event.pageX+14)+'px').style('top',(event.pageY-28)+'px');
        })
        .on('mouseleave', function() { d3.select(this).attr('opacity',1); tip.style('opacity',0); });
    });

    // legend
    const legend = svg.append('g').attr('transform',`translate(${w-120},-2)`);
    [[keyA, colorA],[keyB, colorB]].forEach(([k, c], i) => {
      legend.append('rect').attr('x', i*60).attr('width',10).attr('height',10).attr('fill',c).attr('rx',2);
      legend.append('text').attr('x', i*60+13).attr('y',9).style('font-size','11px').text(k);
    });

    return () => { el.innerHTML = ''; tip.remove(); };
  }, [data]);
}
""",

    "donut": r"""
function useDonutChart(ref, data, opts = {}) {
  const { title = '' } = opts;
  React.useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    el.innerHTML = '';

    if (title) {
      const t = document.createElement('div');
      t.style.cssText = 'font-size:13px;font-weight:600;color:#555;margin-bottom:10px;text-transform:uppercase;letter-spacing:.4px';
      t.textContent = title; el.appendChild(t);
    }

    const SIZE = Math.min(el.offsetWidth || 260, 260), R = SIZE / 2;
    const innerR = R * 0.52;
    const colors = d3.schemeTableau10;
    const colorSc = (d, i) => colors[i % colors.length];

    const svg = d3.select(el).append('svg').attr('width', SIZE).attr('height', SIZE)
      .append('g').attr('transform',`translate(${R},${R})`);

    const arc = d3.arc().innerRadius(innerR).outerRadius(R - 6);
    const arcHover = d3.arc().innerRadius(innerR).outerRadius(R - 2);
    const pie = d3.pie().value(d => d.value).sort(null);

    const tip = d3.select('body').append('div').attr('class','d3tip').style('opacity',0);
    const total = d3.sum(data, d => d.value);

    svg.selectAll('.arc').data(pie(data)).join('path')
      .attr('class','arc').attr('d', arc)
      .attr('fill', (d, i) => colorSc(d, i))
      .attr('stroke','#fff').attr('stroke-width', 2)
      .on('mouseover', function(event, d) {
        d3.select(this).transition().duration(120).attr('d', arcHover);
        const pct = ((d.data.value / total) * 100).toFixed(1);
        tip.style('opacity',0.95)
          .html(`<strong>${d.data.label}</strong><br/>${fmtNum(d.data.value)} (${pct}%)`)
          .style('left',(event.pageX+14)+'px').style('top',(event.pageY-28)+'px');
      })
      .on('mouseleave', function() {
        d3.select(this).transition().duration(120).attr('d', arc);
        tip.style('opacity',0);
      });

    // centre total
    svg.append('text').attr('text-anchor','middle').attr('dy','0.35em')
      .style('font-size','13px').style('font-weight','700').style('fill','#444')
      .text(fmtNum(total));

    // legend below
    const lg = document.createElement('div');
    lg.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px 14px;padding-top:8px;font-size:12px;color:#555';
    data.forEach((d, i) => {
      const pct = ((d.value/total)*100).toFixed(1);
      lg.innerHTML += `<span style="display:flex;align-items:center;gap:5px">
        <span style="width:10px;height:10px;border-radius:50%;flex-shrink:0;background:${colors[i%colors.length]}"></span>
        ${d.label} <span style="color:#888">${pct}%</span>
      </span>`;
    });
    el.appendChild(lg);

    return () => { el.innerHTML = ''; tip.remove(); };
  }, [data]);
}
""",
}

_FMT_NUM_JS = """
function fmtNum(n) {
  if (n == null || isNaN(n)) return '\u2014';
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return n.toLocaleString(undefined, {maximumFractionDigits: 1});
}
"""

_TOOLTIP_CSS = """
.d3tip {
  position: fixed; pointer-events: none; background: rgba(30,30,30,.9);
  color: #fff; padding: 7px 10px; border-radius: 6px; font-size: 12px;
  line-height: 1.5; z-index: 9999; transition: opacity .1s;
}
"""


# ═══════════════════════════════════════════════
# SECTION 6: REACT COMPONENT GENERATION
# ═══════════════════════════════════════════════

def _fmt_kpi_value(value: float) -> str:
    """Format KPI value for display in JSX."""
    if abs(value) >= 1e6:
        return f"{value/1e6:,.1f}M"
    elif abs(value) >= 1e3:
        return f"{value/1e3:,.1f}K"
    elif isinstance(value, float):
        return f"{value:,.2f}"
    else:
        return f"{int(value):,}"


def _compute_kpi_values(df: pd.DataFrame, filled_kpis: list,
                        col_types: dict) -> list:
    """Compute KPI values from the DataFrame using the filled spec."""
    computed = {}
    results = []

    for kpi in filled_kpis:
        slot_id = kpi["slot_id"]
        column = kpi.get("column")
        label = kpi.get("label", slot_id)
        agg = kpi.get("agg", "sum")
        suffix = kpi.get("suffix", "")
        value_type = kpi.get("value_type")
        derived_from = kpi.get("derived_from")

        value = None

        # Special value types
        if value_type == "row_count":
            value = len(df)
        elif value_type == "numeric_col_count":
            value = len(col_types["numeric"])
        # Direct column aggregation
        elif column and column in df.columns:
            if agg == "sum":
                value = float(df[column].sum())
            elif agg == "mean":
                value = round(float(df[column].mean()), 2)
            elif agg == "count":
                value = int(df[column].count())
            elif agg == "nunique":
                value = int(df[column].nunique())
        # Derived from other KPIs
        elif derived_from and len(derived_from) == 3:
            src_a, src_b, op = derived_from
            val_a = computed.get(src_a)
            val_b = computed.get(src_b)
            if val_a is not None and val_b is not None:
                if op == "subtract":
                    value = val_a - val_b
                elif op == "divide_pct" and val_b != 0:
                    value = round((val_a / val_b) * 100, 1)
                    suffix = "%"

        if value is not None:
            computed[slot_id] = value
            results.append({"label": label, "value": value, "suffix": suffix})

    return results


def _compute_chart_data(df: pd.DataFrame, filled_charts: list) -> list:
    """Compute chart data arrays from the DataFrame using the filled spec."""
    charts_out = []

    for chart in filled_charts:
        chart_type = chart["chart_type"]
        columns = chart.get("columns", {})
        title = chart.get("title", "")
        options = chart.get("options", {})

        data = []

        if chart_type == "line":
            date_col = columns.get("date_col")
            value_col = columns.get("value_col")
            data = _trend_records(df, date_col, value_col)

        elif chart_type == "bar":
            cat_col = columns.get("category_col")
            value_col = columns.get("value_col")
            data = _safe_agg(df, cat_col, value_col)

        elif chart_type == "grouped_bar":
            cat_col = columns.get("category_col")
            col_a = columns.get("inflow_col")
            col_b = columns.get("outflow_col")
            label_a = chart.get("label_a", "A")
            label_b = chart.get("label_b", "B")
            data = _grouped_bar_records(df, cat_col, col_a, col_b,
                                        label_a=label_a, label_b=label_b)

        elif chart_type == "donut":
            cat_col = columns.get("category_col")
            value_col = columns.get("value_col") or columns.get("outflow_col")
            data = _safe_agg(df, cat_col, value_col) if cat_col and value_col else []

        if data:
            charts_out.append({
                "slot_id": chart["slot_id"],
                "chart_type": chart_type,
                "title": title,
                "options": options,
                "data": data,
                "columns": columns,
            })

    return charts_out


def _generate_jsx(persona: str, config: PersonaConfig,
                  kpi_values: list, charts: list,
                  row_count: int, col_count: int) -> str:
    """Assemble a complete React + D3.js JSX component string."""
    accent = config.accent

    # Determine which D3 hooks are needed
    chart_types_used = set(c["chart_type"] for c in charts)

    # Build data constants
    data_lines = [f"const KPI_DATA = {_to_json(kpi_values)};"]
    for i, chart in enumerate(charts):
        var_name = f"CHART_{i}_DATA"
        data_lines.append(f"const {var_name} = {_to_json(chart['data'])};")

    # Build chart components
    chart_components = []
    chart_renders = []
    for i, chart in enumerate(charts):
        var_name = f"CHART_{i}_DATA"
        comp_name = f"Chart{i}"
        ct = chart["chart_type"]
        opts = chart["options"].copy()
        opts["title"] = chart["title"]
        opts_json = json.dumps(opts)

        if ct == "line":
            chart_components.append(
                f"function {comp_name}() {{\n"
                f"  const ref = React.useRef(null);\n"
                f"  useLineChart(ref, {var_name}, {opts_json});\n"
                f"  return React.createElement('div', {{ ref, "
                f"style: {{ background:'var(--bg-card)', borderRadius:10, padding:'18px 16px 12px', "
                f"boxShadow:'0 1px 6px rgba(0,0,0,.08)' }} }});\n"
                f"}}"
            )
        elif ct == "bar":
            chart_components.append(
                f"function {comp_name}() {{\n"
                f"  const ref = React.useRef(null);\n"
                f"  useBarChart(ref, {var_name}, {opts_json});\n"
                f"  return React.createElement('div', {{ ref, "
                f"style: {{ background:'var(--bg-card)', borderRadius:10, padding:'18px 16px 12px', "
                f"boxShadow:'0 1px 6px rgba(0,0,0,.08)' }} }});\n"
                f"}}"
            )
        elif ct == "grouped_bar":
            cols = chart["columns"]
            label_a = chart.get("label_a", cols.get("inflow_col", "A"))
            label_b = chart.get("label_b", cols.get("outflow_col", "B"))
            chart_components.append(
                f"function {comp_name}() {{\n"
                f"  const ref = React.useRef(null);\n"
                f"  useGroupedBarChart(ref, {var_name}, "
                f"'{label_a}', '{label_b}', {opts_json});\n"
                f"  return React.createElement('div', {{ ref, "
                f"style: {{ background:'var(--bg-card)', borderRadius:10, padding:'18px 16px 12px', "
                f"boxShadow:'0 1px 6px rgba(0,0,0,.08)' }} }});\n"
                f"}}"
            )
        elif ct == "donut":
            chart_components.append(
                f"function {comp_name}() {{\n"
                f"  const ref = React.useRef(null);\n"
                f"  useDonutChart(ref, {var_name}, {opts_json});\n"
                f"  return React.createElement('div', {{ ref, "
                f"style: {{ background:'var(--bg-card)', borderRadius:10, padding:'18px 16px 12px', "
                f"boxShadow:'0 1px 6px rgba(0,0,0,.08)' }} }});\n"
                f"}}"
            )

        chart_renders.append(f"React.createElement({comp_name}, {{ key: '{comp_name}' }})")

    # Grid columns based on chart count
    grid_cols = "'1fr 1fr'" if len(charts) >= 2 else "'1fr'"

    # Build hooks block
    hooks_block = _FMT_NUM_JS
    for ct in sorted(chart_types_used):
        if ct in _D3_HOOKS:
            hooks_block += _D3_HOOKS[ct]

    # Assemble JSX
    jsx = f"""// Auto-generated: {persona} Dashboard — {config.title}
// Dataset: {row_count} rows × {col_count} columns
// Template: dashboard_template.py
import React, {{ useRef, useEffect }} from 'react';
import * as d3 from 'd3';

/* ══ Tooltip CSS injection ══ */
const TOOLTIP_STYLE = `{_TOOLTIP_CSS.strip()}`;
if (typeof document !== 'undefined' && !document.getElementById('d3tip-style')) {{
  const s = document.createElement('style');
  s.id = 'd3tip-style'; s.textContent = TOOLTIP_STYLE;
  document.head.appendChild(s);
}}

/* ══ Shared Utilities ══ */
{hooks_block}

/* ══ Embedded Data ══ */
{chr(10).join(data_lines)}

/* ══ KPI Card Component ══ */
function KPICard({{ label, value, suffix = '' }}) {{
  const display = typeof value === 'number' ? fmtNum(value) : String(value);
  return React.createElement('div', {{
    style: {{
      flex: 1, minWidth: 160, background: 'var(--bg-card)', borderRadius: 10,
      padding: '18px 20px', boxShadow: '0 1px 6px rgba(0,0,0,.08)',
      borderTop: '4px solid {accent}',
    }}
  }},
    React.createElement('div', {{
      style: {{ fontSize: 12, color: 'var(--text-muted)', textTransform: 'uppercase',
               letterSpacing: '0.6px', marginBottom: 6 }}
    }}, label),
    React.createElement('div', {{
      style: {{ fontSize: 26, fontWeight: 700, color: '{accent}' }}
    }}, display + suffix)
  );
}}

/* ══ Chart Components ══ */
{chr(10).join(chart_components)}

/* ══ Main Dashboard ══ */
export default function Dashboard() {{
  return React.createElement('div', {{
    style: {{
      fontFamily: '"Inter", "Segoe UI", Arial, sans-serif',
      background: 'transparent', color: 'var(--text-main)', padding: 24,
      minHeight: '100vh',
    }}
  }},

    /* KPI Row */
    React.createElement('div', {{
      style: {{ display: 'flex', gap: 16, marginBottom: 24, flexWrap: 'wrap' }}
    }},
      ...KPI_DATA.map((kpi, i) =>
        React.createElement(KPICard, {{ key: i, ...kpi }})
      )
    ),

    /* Chart Grid */
    React.createElement('div', {{
      style: {{
        display: 'grid', gridTemplateColumns: {grid_cols},
        gap: 20,
      }}
    }},
      {(',' + chr(10) + '      ').join(chart_renders)}
    )
  );
}}
"""
    return jsx


# ═══════════════════════════════════════════════
# SECTION 7: PUBLIC API
# ═══════════════════════════════════════════════

def get_schema(df: pd.DataFrame) -> dict:
    """
    Returns DataFrame schema for agent inspection.

    The agent uses this to understand column names, types, and sample values
    before deciding how to fill the persona spec.
    """
    col_types = detect_column_types(df)

    # Sample values: first 3 non-null values per column
    samples = {}
    for col in df.columns:
        vals = df[col].dropna().head(3).tolist()
        samples[col] = [str(v) if not isinstance(v, (int, float)) else v
                        for v in vals]

    return {
        "columns": col_types,
        "row_count": len(df),
        "col_count": len(df.columns),
        "column_names": list(df.columns),
        "sample_values": samples,
    }


def get_spec(df: pd.DataFrame, persona: str) -> dict:
    """
    Returns the unfilled spec for a persona, with heuristic suggestions.

    The agent receives this, reviews the suggested column mappings,
    and fills in the actual column assignments.
    """
    persona = persona.strip().upper()
    if persona not in VALID_PERSONAS:
        raise ValueError(f"Unknown persona '{persona}'. Choose from: {', '.join(sorted(VALID_PERSONAS))}")

    config = PERSONA_CONFIGS[persona]
    col_types = detect_column_types(df)

    # Build KPI spec with suggestions
    kpi_spec = []
    for kpi in config.kpis:
        # Find suggested column based on agg type
        if kpi.value_type in ("row_count", "numeric_col_count"):
            suggested = None
        elif kpi.agg == "nunique":
            # For nunique, look across categorical + high_card columns
            all_cols = col_types["categorical"] + col_types["high_card"]
            suggested = _suggest_column(all_cols, kpi.keywords)
        else:
            suggested = _suggest_column(col_types["numeric"], kpi.keywords)

        kpi_spec.append({
            "slot_id": kpi.slot_id,
            "label_template": kpi.label_template,
            "agg": kpi.agg,
            "required": kpi.required,
            "column": None,            # agent fills this
            "suggested_column": suggested,
            "keywords_used": kpi.keywords,
            "value_type": kpi.value_type,
            "derived_from": list(kpi.derived_from) if kpi.derived_from else None,
        })

    # Build chart spec with suggestions
    chart_spec = []
    for chart in config.charts:
        suggested_cols = {}
        col_map = {}
        for need in chart.needs:
            col_map[need] = None  # agent fills these
            # Auto-suggest
            if "date" in need:
                s = _suggest_column(col_types["date"], ["date", "month", "year", "period", "time"])
                if not s:
                    s = _suggest_column(col_types["numeric"], ["year", "month", "quarter"])
                suggested_cols[need] = s
            elif "category" in need:
                suggested_cols[need] = _suggest_column(
                    col_types["categorical"],
                    ["category", "segment", "region", "department", "product",
                     "type", "team", "country", "district"])
            elif "inflow" in need:
                suggested_cols[need] = _suggest_column(
                    col_types["numeric"],
                    ["revenue", "income", "credit", "amount", "sales", "budget"])
            elif "outflow" in need:
                suggested_cols[need] = _suggest_column(
                    col_types["numeric"],
                    ["cost", "expense", "spent", "expenditure", "price"])
            elif "value" in need:
                suggested_cols[need] = _suggest_column(
                    col_types["numeric"],
                    ["revenue", "sales", "amount", "count", "total", "score"])

        chart_spec.append({
            "slot_id": chart.slot_id,
            "chart_type": chart.chart_type,
            "title": None,            # agent fills this
            "suggested_title": chart.title,
            "columns": col_map,
            "suggested_columns": suggested_cols,
            "options": chart.options,
        })

    return {
        "persona": persona,
        "title": config.title,
        "accent": config.accent,
        "kpis": kpi_spec,
        "charts": chart_spec,
    }


def fill_and_validate(df: pd.DataFrame, filled_spec: dict) -> dict:
    """
    Validates the agent's filled spec against the actual DataFrame.

    Returns the validated spec or raises ValueError with details.
    """
    errors = []
    col_names = set(df.columns)
    col_types = detect_column_types(df)

    persona = filled_spec.get("persona", "").upper()
    if persona not in VALID_PERSONAS:
        raise ValueError(f"Invalid persona in spec: '{persona}'")

    config = PERSONA_CONFIGS[persona]

    # Validate KPIs
    for kpi in filled_spec.get("kpis", []):
        col = kpi.get("column")
        value_type = kpi.get("value_type")
        derived_from = kpi.get("derived_from")

        # Column validation (skip for special types and derived KPIs)
        if col and col not in col_names:
            errors.append(f"KPI '{kpi['slot_id']}': column '{col}' not found in DataFrame. "
                          f"Available: {sorted(col_names)}")
        # Check required KPIs have a source
        if kpi.get("required") and not col and not value_type and not derived_from:
            slot_id = kpi["slot_id"]
            # Try fallback: first numeric column
            if col_types["numeric"]:
                kpi["column"] = col_types["numeric"][0]
                kpi["label"] = kpi.get("label", f"Total {col_types['numeric'][0]}")
            else:
                errors.append(f"Required KPI '{slot_id}' has no column, value_type, or derivation rule")

    # Validate charts
    for chart in filled_spec.get("charts", []):
        columns = chart.get("columns", {})
        for key, col in columns.items():
            if col and col not in col_names:
                errors.append(f"Chart '{chart['slot_id']}' → {key}: column '{col}' not found. "
                              f"Available: {sorted(col_names)}")

    if errors:
        raise ValueError("Spec validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    return filled_spec


def generate(df: pd.DataFrame, persona: str, filled_spec: dict) -> str:
    """
    Main entry point: generates a complete React + D3.js component string.

    Parameters
    ----------
    df          : pandas DataFrame (NL2SQL output)
    persona     : "CEO", "CFO", or "CTO"
    filled_spec : The spec from get_spec() with columns filled by the agent

    Returns
    -------
    str — complete JSX component source; write to a .jsx file.
    """
    persona = persona.strip().upper()
    config = PERSONA_CONFIGS[persona]
    col_types = detect_column_types(df)

    # Validate
    filled_spec["persona"] = persona
    fill_and_validate(df, filled_spec)

    # Resolve KPIs: merge persona config defaults with agent overrides
    resolved_kpis = []
    for kpi_spec in filled_spec.get("kpis", []):
        slot_id = kpi_spec["slot_id"]
        # Find the config default
        config_kpi = next((k for k in config.kpis if k.slot_id == slot_id), None)

        resolved = {
            "slot_id": slot_id,
            "column": kpi_spec.get("column"),
            "label": kpi_spec.get("label",
                                  config_kpi.label_template.format(
                                      col=kpi_spec.get("column", "")) if config_kpi else slot_id),
            "agg": kpi_spec.get("agg", config_kpi.agg if config_kpi else "sum"),
            "suffix": kpi_spec.get("suffix", ""),
            "value_type": kpi_spec.get("value_type", config_kpi.value_type if config_kpi else None),
            "derived_from": kpi_spec.get("derived_from",
                                         list(config_kpi.derived_from) if config_kpi and config_kpi.derived_from else None),
        }
        resolved_kpis.append(resolved)

    # Resolve Charts
    resolved_charts = []
    for chart_spec in filled_spec.get("charts", []):
        slot_id = chart_spec["slot_id"]
        config_chart = next((c for c in config.charts if c.slot_id == slot_id), None)

        resolved = {
            "slot_id": slot_id,
            "chart_type": chart_spec.get("chart_type",
                                          config_chart.chart_type if config_chart else "bar"),
            "title": chart_spec.get("title",
                                     config_chart.title if config_chart else ""),
            "columns": chart_spec.get("columns", {}),
            "options": {**(config_chart.options if config_chart else {}),
                        **chart_spec.get("options", {})},
            "label_a": chart_spec.get("label_a", "A"),
            "label_b": chart_spec.get("label_b", "B"),
        }
        resolved_charts.append(resolved)

    # Skip charts if DataFrame too small
    if len(df) < 2:
        resolved_charts = []
        print("[info] DataFrame has <2 rows — skipping charts, showing KPIs only")

    # Compute values
    kpi_values = _compute_kpi_values(df, resolved_kpis, col_types)
    chart_data = _compute_chart_data(df, resolved_charts)

    # Generate JSX
    jsx = _generate_jsx(
        persona=persona,
        config=config,
        kpi_values=kpi_values,
        charts=chart_data,
        row_count=len(df),
        col_count=len(df.columns),
    )

    return jsx


# ═══════════════════════════════════════════════
# SECTION 8: CONVENIENCE — AUTO-FILL SPEC
# ═══════════════════════════════════════════════

def auto_fill_spec(df: pd.DataFrame, persona: str) -> dict:
    """
    Automatically fill a spec using heuristics (no agent needed).
    Useful for testing or as a baseline the agent can refine.
    """
    spec = get_spec(df, persona)

    # Auto-fill KPIs: accept all suggestions
    for kpi in spec["kpis"]:
        if kpi["suggested_column"]:
            kpi["column"] = kpi["suggested_column"]
            col_name = kpi["column"]
            kpi["label"] = kpi["label_template"].format(col=col_name)

    # Auto-fill Charts: accept all suggestions
    for chart in spec["charts"]:
        for key, suggested in chart["suggested_columns"].items():
            if suggested:
                chart["columns"][key] = suggested
        chart["title"] = chart["suggested_title"]

    return spec


# ═══════════════════════════════════════════════
# SECTION 9: CLI FOR TESTING
# ═══════════════════════════════════════════════
# Usage:
#   python3 dashboard_template.py                           → all 3 personas, sample data
#   python3 dashboard_template.py CEO                       → CEO only
#   python3 dashboard_template.py CFO mydata.csv            → CFO from your file
#   python3 dashboard_template.py CTO mydata.csv --show-spec → print spec before generating

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate persona-based React+D3.js dashboard components.")
    parser.add_argument("persona", nargs="?", default="ALL",
                        choices=["CEO", "CFO", "CTO", "ALL"],
                        help="Persona (default: ALL)")
    parser.add_argument("file", nargs="?", default=None,
                        help="CSV or Excel file path (default: sample_data.csv)")
    parser.add_argument("--show-spec", action="store_true",
                        help="Print the spec before generating")
    parser.add_argument("--show-schema", action="store_true",
                        help="Print the schema and exit")
    args = parser.parse_args()

    # Load data
    filepath = args.file or "sample_data.csv"
    if not Path(filepath).exists():
        # Generate sample data inline
        np.random.seed(42)
        n = 120
        dates = pd.date_range("2015-01", periods=n, freq="MS")
        pd.DataFrame({
            "date": dates,
            "region": np.random.choice(["North", "South", "East", "West"], n),
            "product": np.random.choice(["ProductA", "ProductB", "ProductC"], n),
            "revenue": np.random.normal(500_000, 80_000, n).clip(100_000).round(2),
            "cost": (np.random.normal(500_000, 80_000, n).clip(100_000)
                     * np.random.uniform(0.55, 0.75, n)).round(2),
            "profit": np.random.normal(150_000, 30_000, n).clip(10_000).round(2),
            "users": np.random.randint(1_000, 10_000, n),
            "errors": np.random.poisson(15, n),
            "latency": np.random.normal(200, 40, n).clip(50).round(1),
        }).to_csv(filepath, index=False)
        print(f"[info] Generated sample data → {filepath}")

    df = pd.read_csv(filepath)
    # Auto-parse date columns
    for col in df.select_dtypes(include="object").columns:
        try:
            df[col] = pd.to_datetime(df[col], infer_datetime_format=True)
        except (ValueError, TypeError):
            pass

    print(f"[info] Loaded {len(df)} rows × {len(df.columns)} columns from '{filepath}'")
    print(df.head(3), "\n")

    if args.show_schema:
        schema = get_schema(df)
        print(json.dumps(schema, indent=2, default=str))
        exit(0)

    personas = ["CEO", "CFO", "CTO"] if args.persona == "ALL" else [args.persona]

    for persona in personas:
        print(f"\n{'='*50}")
        print(f"  {persona} — {PERSONA_CONFIGS[persona].title}")
        print(f"{'='*50}")

        # Phase 1: Get and auto-fill spec (simulating agent)
        spec = auto_fill_spec(df, persona)

        if args.show_spec:
            print("\n[SPEC]:")
            print(json.dumps(spec, indent=2, default=str))

        # Phase 2: Generate
        jsx = generate(df, persona, spec)

        out_file = f"{persona}_Dashboard.jsx"
        Path(out_file).write_text(jsx, encoding="utf-8")
        print(f"[OK] {persona} dashboard → {out_file} ({len(jsx):,} chars)")
