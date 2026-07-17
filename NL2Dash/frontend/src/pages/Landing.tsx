import { useNavigate } from 'react-router-dom';
import {
  ArrowRight, BarChart3, CheckCircle2, Database, LayoutDashboard,
  MessageSquare, Search, Settings, Waypoints,
} from 'lucide-react';

const actions = [
  { icon: LayoutDashboard, title: 'Dashboard studio', copy: 'Turn a natural-language request into an interactive dashboard.', path: '/dashboard' },
  { icon: MessageSquare, title: 'Query agent', copy: 'Generate, inspect, and execute SQL against a selected database.', path: '/query' },
  { icon: Database, title: 'Schema explorer', copy: 'Browse databases, tables, columns, and relationships.', path: '/schema' },
  { icon: BarChart3, title: 'Evaluation', copy: 'Measure query quality and review benchmark results.', path: '/evaluation' },
];

export default function Landing() {
  const navigate = useNavigate();

  return (
    <div className="console-home">
      <div className="console-home-header">
        <div>
          <p className="console-eyebrow">Glance workspace</p>
          <h1>Data intelligence console</h1>
          <p>Ask questions, validate SQL, and build decision-ready dashboards from one workspace.</p>
        </div>
        <button className="btn btn-primary" onClick={() => navigate('/dashboard')}>
          Create dashboard <ArrowRight size={16} />
        </button>
      </div>

      <div className="console-search" onClick={() => navigate('/query')} role="button" tabIndex={0} onKeyDown={(event) => event.key === 'Enter' && navigate('/query')}>
        <Search size={18} />
        <span>Ask a question about your data</span>
        <span className="console-search-action">Open query agent</span>
      </div>

      <section className="console-section">
        <div className="console-section-heading">
          <div><h2>Start work</h2><p>Choose a common task.</p></div>
        </div>
        <div className="console-action-grid">
          {actions.map(({ icon: Icon, title, copy, path }) => (
            <button className="console-action" key={path} onClick={() => navigate(path)}>
              <span className="console-action-icon"><Icon size={20} /></span>
              <span><strong>{title}</strong><small>{copy}</small></span>
              <ArrowRight size={16} />
            </button>
          ))}
        </div>
      </section>

      <div className="console-columns">
        <section className="console-panel">
          <div className="console-section-heading">
            <div><h2>Platform status</h2><p>Current local environment.</p></div>
            <span className="status-healthy"><CheckCircle2 size={14} /> Healthy</span>
          </div>
          <dl className="status-list">
            <div><dt>API service</dt><dd><span /> Online</dd></div>
            <div><dt>Active provider</dt><dd>Gemini</dd></div>
            <div><dt>Available schemas</dt><dd>11</dd></div>
            <div><dt>Execution mode</dt><dd>Local</dd></div>
          </dl>
        </section>

        <section className="console-panel">
          <div className="console-section-heading"><div><h2>Manage</h2><p>Configuration and visibility.</p></div></div>
          <div className="manage-links">
            <button onClick={() => navigate('/pipeline')}><Waypoints size={17} /><span><strong>Pipeline</strong><small>Review the NL2SQL process</small></span><ArrowRight size={15} /></button>
            <button onClick={() => navigate('/settings')}><Settings size={17} /><span><strong>Settings</strong><small>Configure provider and model</small></span><ArrowRight size={15} /></button>
          </div>
        </section>
      </div>
    </div>
  );
}
