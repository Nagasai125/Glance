// Auto-generated: CFO Dashboard — Financial & Efficiency Analysis
// Dataset: 23179 rows × 6 columns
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


/* ══ Embedded Data ══ */
const KPI_DATA = [{"label": "Total points", "value": 36207.55, "suffix": ""}, {"label": "Total year", "value": 46059840.0, "suffix": ""}, {"label": "Net None", "value": -46023632.45, "suffix": ""}, {"label": "None", "value": -127110.6, "suffix": "%"}];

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
      
    )
  );
}
