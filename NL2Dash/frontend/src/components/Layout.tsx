import { NavLink, Outlet } from 'react-router-dom'
import {
  LayoutDashboard, Database, MessageSquare, BrainCircuit,
  Settings, Sparkles, BarChart3
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api/client'

const navItems = [
  { section: 'Core', items: [
    { path: '/', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/schema', label: 'Schema Explorer', icon: Database },
    { path: '/query', label: 'Query Agent', icon: MessageSquare },
  ]},
  { section: 'Analysis', items: [
    { path: '/insights', label: 'Insights Chat', icon: Sparkles },
    { path: '/modeling', label: 'Modeling', icon: BrainCircuit },
    { path: '/evaluation', label: 'Evaluation', icon: BarChart3 },
  ]},
  { section: 'System', items: [
    { path: '/settings', label: 'Settings', icon: Settings },
  ]},
]

export default function Layout() {
  const [status, setStatus] = useState<string>('connecting...')

  useEffect(() => {
    api.health()
      .then(h => setStatus(`${h.provider}/${h.model}`))
      .catch(() => setStatus('offline'))
  }, [])

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-brand">
            <div className="sidebar-brand-icon">N</div>
            <span className="sidebar-brand-text">Glance</span>
          </div>
        </div>
        <nav className="sidebar-nav">
          {navItems.map(section => (
            <div key={section.section}>
              <div className="nav-section-label">{section.section}</div>
              {section.items.map(item => (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
                >
                  <item.icon className="nav-icon" />
                  {item.label}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="sidebar-status">
            <span className="status-dot" style={status === 'offline' ? { background: '#f43f5e' } : {}} />
            <span>{status}</span>
          </div>
        </div>
      </aside>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  )
}
