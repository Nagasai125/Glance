// Auto-generated: CTO Dashboard — Technical & Operational Metrics
// Dataset: 52 rows × 6 columns
// Template: dashboard_template.py
import React, { useRef, useEffect } from 'react';
import * as d3 from 'd3';

/* ══ Tooltip CSS injection ══ */
const TOOLTIP_STYLE = `.d3tip {
  position: fixed; pointer-events: none; background: rgba(30,30,30,.9);
  color: #fff; padding: 7px 10px; border-radius: 6px; font-size: 12px;
  line-height: 1.5; z-index: 9999; transition: opacity .1s;
}`;
if (typeof document !== 'undefined' && !document.getElementById('d3tip-style')) {
  const s = document.createElement('style');
  s.id = 'd3tip-style'; s.textContent = TOOLTIP_STYLE;
  document.head.appendChild(s);
}

/* ══ Shared Utilities ══ */

function fmtNum(n) {
  if (n == null || isNaN(n)) return '—';
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return n.toLocaleString(undefined, {maximumFractionDigits: 1});
}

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


/* ══ Embedded Data ══ */
const KPI_DATA = [{"label": "Total budget_amount", "value": 4200.0, "suffix": ""}, {"label": "None Coverage", "value": 2, "suffix": ""}];
const CHART_0_DATA = [{"x": "2019-09-01", "y": 300.0}, {"x": "2019-09-03", "y": 150.0}, {"x": "2019-09-03", "y": 350.0}, {"x": "2019-09-10", "y": 20.0}, {"x": "2019-09-10", "y": 150.0}, {"x": "2019-09-10", "y": 55.0}, {"x": "2019-09-24", "y": 25.0}, {"x": "2019-09-24", "y": 10.0}, {"x": "2019-09-24", "y": 75.0}, {"x": "2019-09-24", "y": 150.0}, {"x": "2019-10-08", "y": 20.0}, {"x": "2019-10-08", "y": 150.0}, {"x": "2019-10-08", "y": 55.0}, {"x": "2019-10-22", "y": 155.0}, {"x": "2019-10-22", "y": 10.0}, {"x": "2019-10-22", "y": 75.0}, {"x": "2019-10-22", "y": 25.0}, {"x": "2019-11-05", "y": 20.0}, {"x": "2019-11-05", "y": 150.0}, {"x": "2019-11-05", "y": 55.0}, {"x": "2019-11-19", "y": 75.0}, {"x": "2019-11-19", "y": 150.0}, {"x": "2019-11-19", "y": 25.0}, {"x": "2019-11-19", "y": 10.0}, {"x": "2020-01-14", "y": 20.0}, {"x": "2020-01-14", "y": 150.0}, {"x": "2020-01-14", "y": 55.0}, {"x": "2020-01-28", "y": 25.0}, {"x": "2020-01-28", "y": 150.0}, {"x": "2020-01-28", "y": 75.0}, {"x": "2020-01-28", "y": 10.0}, {"x": "2020-02-11", "y": 20.0}, {"x": "2020-02-11", "y": 55.0}, {"x": "2020-02-11", "y": 150.0}, {"x": "2020-02-26", "y": 75.0}, {"x": "2020-02-26", "y": 25.0}, {"x": "2020-02-26", "y": 10.0}, {"x": "2020-02-26", "y": 150.0}, {"x": "2020-03-10", "y": 20.0}, {"x": "2020-03-10", "y": 150.0}, {"x": "2020-03-10", "y": 55.0}, {"x": "2020-03-24", "y": 10.0}, {"x": "2020-03-24", "y": 75.0}, {"x": "2020-03-24", "y": 25.0}, {"x": "2020-03-24", "y": 150.0}, {"x": "2020-04-07", "y": 20.0}, {"x": "2020-04-07", "y": 55.0}, {"x": "2020-04-07", "y": 150.0}, {"x": "2020-04-21", "y": 10.0}, {"x": "2020-04-21", "y": 75.0}, {"x": "2020-04-21", "y": 150.0}, {"x": "2020-04-21", "y": 25.0}];
const CHART_1_DATA = [{"label": "Advertisement", "value": 1060.0}, {"label": "Club T-Shirts", "value": 300.0}, {"label": "Food", "value": 2595.0}, {"label": "Parking", "value": 70.0}, {"label": "Speaker Gifts", "value": 175.0}];

/* ══ KPI Card Component ══ */
function KPICard({ label, value, suffix = '' }) {
  const display = typeof value === 'number' ? fmtNum(value) : String(value);
  return React.createElement('div', {
    style: {
      flex: 1, minWidth: 160, background: '#fff', borderRadius: 10,
      padding: '18px 20px', boxShadow: '0 1px 6px rgba(0,0,0,.08)',
      borderTop: '4px solid #d62728',
    }
  },
    React.createElement('div', {
      style: { fontSize: 12, color: '#888', textTransform: 'uppercase',
               letterSpacing: '0.6px', marginBottom: 6 }
    }, label),
    React.createElement('div', {
      style: { fontSize: 26, fontWeight: 700, color: '#d62728' }
    }, display + suffix)
  );
}

/* ══ Chart Components ══ */
function Chart0() {
  const ref = React.useRef(null);
  useLineChart(ref, CHART_0_DATA, {"fillArea": true, "color": "#d62728", "title": "Activity / Usage Trend"});
  return React.createElement('div', { ref, style: { background:'#fff', borderRadius:10, padding:'18px 16px 12px', boxShadow:'0 1px 6px rgba(0,0,0,.08)' } });
}
function Chart1() {
  const ref = React.useRef(null);
  useBarChart(ref, CHART_1_DATA, {"color": "#ff7f0e", "title": "Issues by Category"});
  return React.createElement('div', { ref, style: { background:'#fff', borderRadius:10, padding:'18px 16px 12px', boxShadow:'0 1px 6px rgba(0,0,0,.08)' } });
}

/* ══ Main Dashboard ══ */
export default function Dashboard() {
  return React.createElement('div', {
    style: {
      fontFamily: '"Inter", "Segoe UI", Arial, sans-serif',
      background: '#f4f6f9', color: '#333', padding: 24,
      minHeight: '100vh',
    }
  },
    React.createElement('h1', {
      style: {
        fontSize: 22, fontWeight: 700, color: '#d62728',
        marginBottom: 20, paddingBottom: 10,
        borderBottom: '3px solid #d62728',
      }
    }, 'CTO Dashboard — Technical & Operational Metrics'),

    /* KPI Row */
    React.createElement('div', {
      style: { display: 'flex', gap: 16, marginBottom: 24, flexWrap: 'wrap' }
    },
      ...KPI_DATA.map((kpi, i) =>
        React.createElement(KPICard, { key: i, ...kpi })
      )
    ),

    /* Chart Grid */
    React.createElement('div', {
      style: {
        display: 'grid', gridTemplateColumns: '1fr 1fr',
        gap: 20,
      }
    },
      React.createElement(Chart0, { key: 'Chart0' }),
      React.createElement(Chart1, { key: 'Chart1' })
    )
  );
}
