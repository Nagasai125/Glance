// Auto-generated: CFO Dashboard — Financial & Efficiency Analysis
// Dataset: 1056320 rows × 6 columns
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


/* ══ Embedded Data ══ */
const KPI_DATA = [{"label": "Total amount", "value": 6257862197.0, "suffix": ""}, {"label": "Total amount", "value": 6257862197.0, "suffix": ""}, {"label": "Net balance", "value": 40687734247.0, "suffix": ""}, {"label": "None", "value": 650.2, "suffix": "%"}];
const CHART_0_DATA = [{"label": "PRIJEM", "A": 3227482664.0}, {"label": "VYBER", "A": 208603758.0}, {"label": "VYDAJ", "A": 2821775775.0}];

/* ══ KPI Card Component ══ */
function KPICard({ label, value, suffix = '' }) {
  const display = typeof value === 'number' ? fmtNum(value) : String(value);
  return React.createElement('div', {
    style: {
      flex: 1, minWidth: 160, background: '#fff', borderRadius: 10,
      padding: '18px 20px', boxShadow: '0 1px 6px rgba(0,0,0,.08)',
      borderTop: '4px solid #2ca02c',
    }
  },
    React.createElement('div', {
      style: { fontSize: 12, color: '#888', textTransform: 'uppercase',
               letterSpacing: '0.6px', marginBottom: 6 }
    }, label),
    React.createElement('div', {
      style: { fontSize: 26, fontWeight: 700, color: '#2ca02c' }
    }, display + suffix)
  );
}

/* ══ Chart Components ══ */
function Chart0() {
  const ref = React.useRef(null);
  useGroupedBarChart(ref, CHART_0_DATA, 'amount', 'None', {"colorA": "#2ca02c", "colorB": "#d62728", "title": "Inflow vs Outflow by Category"});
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
        fontSize: 22, fontWeight: 700, color: '#2ca02c',
        marginBottom: 20, paddingBottom: 10,
        borderBottom: '3px solid #2ca02c',
      }
    }, 'CFO Dashboard — Financial & Efficiency Analysis'),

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
        display: 'grid', gridTemplateColumns: '1fr',
        gap: 20,
      }
    },
      React.createElement(Chart0, { key: 'Chart0' })
    )
  );
}
