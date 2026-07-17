import { useState } from 'react';
import { Routes, Route, NavLink, useLocation } from 'react-router-dom';
import {
  Activity, BarChart3, ClipboardList, Cpu, Database, Eye, Home,
  LayoutDashboard, Lightbulb, Menu, MessageSquare, Moon, Settings,
  Sparkles, Sun, X,
} from 'lucide-react';
import { useTheme } from './ThemeContext';
import { useEval } from './EvalContext';
import Landing from './pages/Landing';
import Dashboard from './pages/Dashboard';
import SchemaExplorer from './pages/SchemaExplorer';
import QueryAgent from './pages/QueryAgent';
import Evaluation from './pages/Evaluation';
import AgentObservations from './pages/AgentObservations';
import AuditTrail from './pages/AuditTrail';
import InsightsChat from './pages/InsightsChat';
import Modeling from './pages/Modeling';
import SettingsPage from './pages/Settings';
import PersonaDashboards from './pages/PersonaDashboards';
import NL2SQLPipeline from './pages/NL2SQLPipeline';

const navGroups = [
  {
    label: 'Workspace',
    items: [
      { path: '/', icon: Home, label: 'Home' },
      { path: '/dashboard', icon: LayoutDashboard, label: 'Dashboard studio' },
      { path: '/persona-dashboards', icon: Sparkles, label: 'Persona views' },
      { path: '/pipeline', icon: Activity, label: 'Pipeline' },
    ],
  },
  {
    label: 'Build',
    items: [
      { path: '/schema', icon: Database, label: 'Schema explorer' },
      { path: '/query', icon: MessageSquare, label: 'Query agent' },
      { path: '/insights', icon: Lightbulb, label: 'Insights chat' },
      { path: '/modeling', icon: Cpu, label: 'Modeling' },
    ],
  },
  {
    label: 'Observe',
    items: [
      { path: '/evaluation', icon: BarChart3, label: 'Evaluation' },
      { path: '/observations', icon: Eye, label: 'Observations' },
      { path: '/audit', icon: ClipboardList, label: 'Audit trail' },
      { path: '/settings', icon: Settings, label: 'Settings' },
    ],
  },
];

export default function App() {
  const location = useLocation();
  const { theme, toggleTheme } = useTheme();
  const { evalState } = useEval();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="app-layout">
      <header className="mobile-header">
        <NavLink to="/" className="brand-lockup" aria-label="Glance home">
          <span className="brand-mark">G</span>
          <span className="brand-copy"><strong>Glance</strong><small>Intelligence workspace</small></span>
        </NavLink>
        <button className="icon-button" onClick={() => setMenuOpen((open) => !open)} aria-label="Toggle navigation">
          {menuOpen ? <X size={19} /> : <Menu size={19} />}
        </button>
      </header>

      {menuOpen && <button className="nav-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}

      <aside className={`sidebar ${menuOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <NavLink to="/" className="brand-lockup" aria-label="Glance home">
            <span className="brand-mark">G</span>
            <span className="brand-copy"><strong>Glance</strong><small>Intelligence workspace</small></span>
          </NavLink>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          {navGroups.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="sidebar-section-label">{group.label}</div>
              {group.items.map(({ path, icon: Icon, label }) => (
                <NavLink
                  key={path}
                  to={path}
                  end={path === '/'}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                >
                  <Icon aria-hidden="true" />
                  <span>{label}</span>
                  {path === '/evaluation' && ['running', 'paused'].includes(evalState.status) && (
                    <span className={`nav-status ${evalState.status}`} aria-label={`Evaluation ${evalState.status}`} />
                  )}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="system-status"><span /> API workspace <strong>online</strong></div>
          <button className="theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}>
            {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
            <span>{theme === 'light' ? 'Dark mode' : 'Light mode'}</span>
          </button>
        </div>
      </aside>

      {evalState.lastError && (
        <div className="toast-container" role="alert">
          <div className="toast error">
            <div>
              <strong>Evaluation error</strong>
              <p>{evalState.lastError.message}</p>
              {evalState.lastError.db_id && <small>Sample {evalState.lastError.sample} · {evalState.lastError.db_id}</small>}
              {evalState.status === 'paused' && <small>Evaluation paused. Open Evaluation to resume or cancel.</small>}
            </div>
          </div>
        </div>
      )}

      <main className="main-content">
        <div className={`page-container ${location.pathname === '/' ? 'landing-container' : ''}`} key={location.pathname}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/persona-dashboards" element={<PersonaDashboards />} />
            <Route path="/pipeline" element={<NL2SQLPipeline />} />
            <Route path="/schema" element={<SchemaExplorer />} />
            <Route path="/query" element={<QueryAgent />} />
            <Route path="/insights" element={<InsightsChat />} />
            <Route path="/modeling" element={<Modeling />} />
            <Route path="/evaluation" element={<Evaluation />} />
            <Route path="/observations" element={<AgentObservations />} />
            <Route path="/audit" element={<AuditTrail />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
