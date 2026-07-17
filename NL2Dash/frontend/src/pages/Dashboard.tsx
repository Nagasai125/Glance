import { useState, useEffect } from 'react';
import { LayoutDashboard, Send, Plus, Terminal, Maximize2, Minimize2, Pencil, Trash2, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { api } from '../api/client';

const getStarterQuestions = (dbId: string) => {
  const map: Record<string, string[]> = {
    'debit_card_specializing': [
      "What is the total transaction volume across all debit cards?",
      "Show the average transaction amount by merchant category.",
      "Which branch has the highest number of newly issued debit cards?",
      "What is the distribution of transaction statuses (approved vs declined)?",
      "Show the total monthly fees collected per geographic region.",
      "What are the top 5 merchants with the highest fraud incidence?",
      "Calculate the average card balance by customer age group.",
      "Show the daily trend of ATM cash withdrawals over the past month.",
      "What is the total revenue generated from foreign transaction fees?",
      "Compare the total number of active vs inactive debit cards.",
      "Show the correlation between transaction amount and time of day."
    ],
    'student_club': [
      "What is the total number of active student clubs?",
      "Show the average member count across all academic clubs.",
      "Which club has the highest overall funding budget?",
      "What is the distribution of clubs by category (sports, arts, tech)?",
      "Show the total amount of funds raised by each club this year.",
      "Who are the top 5 clubs with the most recorded volunteer hours?",
      "Calculate the average overall event attendance per club.",
      "Show the monthly trend of new membership registrations.",
      "Which club category has the highest retention rate?",
      "Compare the total expenditures between sports and academic clubs.",
      "Show the correlation between club funding and event attendance."
    ],
    'thrombosis_prediction': [
      "What is the overall prevalence of thrombosis in the dataset?",
      "Show the average age of patients diagnosed with thrombosis.",
      "Which hospital ward has the highest incidence rate?",
      "What is the distribution of thrombosis types (DVT vs PE)?",
      "Show the average D-dimer levels for positive vs negative cases.",
      "What are the top 5 comorbidities associated with thrombosis?",
      "Calculate the average hospital stay duration for treated patients.",
      "Show the correlation between BMI and thrombosis risk.",
      "What is the mortality rate among patients with severe thrombosis?",
      "Compare the incidence rate between male and female patients.",
      "Show the temporal trend of diagnoses over the last 12 months."
    ],
    'european_football_2': [
      "What is the total number of matches played this season?",
      "Show the average goals scored per match by league.",
      "Which team has the highest total number of wins?",
      "What is the distribution of match outcomes (home win, away win, draw)?",
      "Show the total goals scored by the top 5 strikers.",
      "What is the average stadium attendance across different countries?",
      "Calculate the total number of red and yellow cards per team.",
      "Show the trend of goals scored over the course of the season.",
      "Which team has the highest clean sheet percentage?",
      "Compare the total transfer spent among the top 3 leagues.",
      "Show the correlation between ball possession and win percentage."
    ],
    'formula_1': [
      "What is the total number of races recorded in the database?",
      "Show the average pit stop duration by constructor.",
      "Which driver has the most all-time championship wins?",
      "What is the distribution of race finishes vs retirements?",
      "Show the total championship points accumulated by the top 5 teams.",
      "What is the average lap time variation on wet vs dry tracks?",
      "Calculate the total number of overtakes per circuit.",
      "Show the historical trend of top speeds across the last decade.",
      "Which constructor has the highest reliability score?",
      "Compare the total number of pole positions between the top 3 drivers.",
      "Show the correlation between grid starting position and final race position."
    ],
    'superhero': [
      "What is the total number of superheroes in the registry?",
      "Show the average power level grouped by superhero alignment (good/bad).",
      "Which publisher has the highest number of characters?",
      "What is the distribution of primary superpowers?",
      "Show the average weight and height by gender.",
      "What are the top 5 most common superhero origin cities?",
      "Calculate the proportion of heroes with flight capability.",
      "Show the timeline of superhero character introductions by decade.",
      "Which alignment has the highest average intelligence score?",
      "Compare the total number of mutant vs human heroes.",
      "Show the correlation between strength level and combat skill."
    ],
    'codebase_community': [
      "What is the total number of active repositories?",
      "Show the average number of stars per repository language.",
      "Which user has the most approved pull requests?",
      "What is the distribution of open vs closed issues?",
      "Show the total lines of code contributed by the top 5 developers.",
      "What is the average resolution time for critical bugs?",
      "Calculate the total number of forks across all internal projects.",
      "Show the weekly trend of repository commits.",
      "Which programming language has the highest growth rate in usage?",
      "Compare the average cyclomatic complexity between microservices.",
      "Show the correlation between test coverage and issue frequency."
    ],
    'card_games': [
      "What is the total number of unique card decks printed?",
      "Show the average win rate of the top 5 player archetypes.",
      "Which expansion set generated the highest gross revenue?",
      "What is the distribution of card rarities (common, rare, legendary)?",
      "Show the most frequently played card in tournament finals.",
      "What is the average match duration by game format?",
      "Calculate the total prize money distributed out last year.",
      "Show the monthly active user trend of the digital client.",
      "Which card class has the highest overall popularity score?",
      "Compare the win rates of aggro vs control strategies.",
      "Show the correlation between deck cost and tournament win rate."
    ],
    'toxicology': [
      "What is the total number of chemical compounds tested?",
      "Show the average toxicity threshold by chemical class.",
      "Which laboratory conducted the most safety trials?",
      "What is the distribution of hazard severity ratings?",
      "Show the total number of reported adverse reactions by organ system.",
      "What are the top 5 most frequently tested environmental toxins?",
      "Calculate the average dosage limit for acute exposure.",
      "Show the trend of flagged toxic compounds over the last 5 years.",
      "Which testing methodology has the highest accuracy rate?",
      "Compare the toxicity levels of synthetic vs natural compounds.",
      "Show the correlation between molecular weight and cellular toxicity."
    ],
    'california_schools': [
      "What is the total number of public schools?",
      "Show the average SAT scores grouped by county.",
      "Which district has the highest total enrollment?",
      "What is the distribution of student-to-teacher ratios?",
      "Show the total state funding allocated per region.",
      "What are the top 5 high schools with the highest graduation rates?",
      "Calculate the average chronic absenteeism rate by district.",
      "Show the 10-year trend of overall API test scores.",
      "Which county has the highest percentage of charter schools?",
      "Compare the average expenditure per student in urban vs rural schools.",
      "Show the correlation between per-pupil spending and graduation rate."
    ],
    'financial': [
      "What is the total valuation of all assets under management?",
      "Show the average daily trading volume by stock sector.",
      "Which portfolio manager has the highest annual yield?",
      "What is the distribution of risk profiles (conservative, moderate, aggressive)?",
      "Show the total dividends paid out to clients this quarter.",
      "What are the top 5 highest performing tech equities?",
      "Calculate the average expense ratio across all mutual funds.",
      "Show the monthly trend of net capital inflows.",
      "Which asset class is driving the highest return on investment?",
      "Compare the performance of ESG funds vs traditional funds.",
      "Show the correlation between market volatility and bond purchases."
    ]
  };

  return map[dbId] || [
    "What is the total number of records?",
    "Show me a breakdown of the primary metric by category.",
    "Show me a time-series trend of the most important metric.",
    "What are the top 5 highest performing categories?",
    "Show me the average value grouped by status.",
    "Calculate the correlation between the two main numeric columns.",
    "What is the overall distribution of the categorical column?",
    "Show me the overall outliers in the dataset.",
    "Identify the geographic distribution of records.",
    "Show me a pie chart of the top 3 segments.",
    "Generate a comprehensive dashboard covering the entire dataset."
  ];
};

export default function Dashboard() {
  const [databases, setDatabases] = useState<any[]>([]);
  const [dbId, setDbId] = useState('');
  
  // Sessions
  const [sessions, setSessions] = useState<{id: string, name: string, query: string, dbId: string, htmlBundle: string | null, trace: any[]}[]>(() => {
    return JSON.parse(localStorage.getItem('dashboard_sessions') || '[]');
  });
  const [activeSessionId, setActiveSessionId] = useState<string>('');
  
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [htmlBundle, setHtmlBundle] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [trace, setTrace] = useState<any[]>([]);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  useEffect(() => {
    api.listDatabases().then(dbs => {
      setDatabases(dbs);
      if (dbs.length > 0 && !dbId) setDbId(dbs[0].db_id);
    }).catch(() => {});
  }, []);

  // Save sessions to local storage
  useEffect(() => {
    localStorage.setItem('dashboard_sessions', JSON.stringify(sessions));
  }, [sessions]);

  // Load session when active changes
  useEffect(() => {
    if (activeSessionId) {
      const sess = sessions.find(s => s.id === activeSessionId);
      if (sess) {
        setQuery(sess.query);
        setDbId(sess.dbId);
        setHtmlBundle(sess.htmlBundle);
        setTrace(sess.trace || []);
      }
    } else {
      setQuery('');
      setHtmlBundle(null);
      setTrace([]);
      setError('');
    }
  }, [activeSessionId]);

  const handleNewSession = () => {
    setActiveSessionId('');
    setQuery('');
    setHtmlBundle(null);
    setTrace([]);
    setError('');
  };

  const saveCurrentSession = (newHtml: string, newTrace: any[]) => {
    setSessions(prev => {
      if (activeSessionId) {
        return prev.map(s => s.id === activeSessionId ? { ...s, query, htmlBundle: newHtml, trace: newTrace, dbId } : s);
      } else {
        const newId = Date.now().toString();
        const newName = `Dash: ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ${new Date().toLocaleDateString()}`;
        setActiveSessionId(newId);
        return [{ id: newId, name: newName, query, dbId, htmlBundle: newHtml, trace: newTrace }, ...prev];
      }
    });
  };

  const handleRenameSession = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const sess = sessions.find(s => s.id === id);
    if (!sess) return;
    const newName = prompt('Enter new session name:', sess.name);
    if (newName && newName.trim()) {
      setSessions(prev => prev.map(s => s.id === id ? { ...s, name: newName.trim() } : s));
    }
  };

  const handleDeleteSession = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to delete this session?')) {
      setSessions(prev => prev.filter(s => s.id !== id));
      if (activeSessionId === id) {
        handleNewSession();
      }
    }
  };

  const handleSubmit = async (e?: React.FormEvent, customQuery?: string) => {
    if (e) e.preventDefault();
    const qStr = customQuery || query;
    if (!qStr.trim() || !dbId) return;

    if (customQuery) setQuery(customQuery);
    
    setLoading(true); setError(''); setHtmlBundle(null); setTrace([]);
    try {
      const res = await api.orchestrate({ query: qStr, db_id: dbId });
      if (res.html) {
        setHtmlBundle(res.html);
        setTrace(res.agent_trace || []);
        saveCurrentSession(res.html, res.agent_trace || []);
      } else {
        setError('Dashboard generation succeeded but returned empty graphics bundle.');
      }
    } catch (err: any) {
      setError(err.message || 'Failed to generate dashboard');
    }
    setLoading(false);
  };

  return (
    <>
      <div className="page-header">
        <h1>Glance Dashboard</h1>
        <p>Ask a question in natural language and get an interactive dashboard with insights, charts, and data</p>
      </div>

      <div className="dashboard-workspace">
        {/* Sidebar Sessions */}
        {isSidebarOpen && (
        <div className="dashboard-history">
          <button className="btn btn-primary" onClick={handleNewSession} style={{ width: '100%', justifyContent: 'center' }}>
            <Plus size={16} /> New Dashboard
          </button>
          <div style={{ fontWeight: 600, fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 12 }}>Recent Dashboards</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, overflowY: 'auto' }}>
            {sessions.map(s => (
              <div key={s.id} onClick={() => setActiveSessionId(s.id)}
                   style={{ padding: '8px 12px', borderRadius: 6, fontSize: '0.85rem', cursor: 'pointer',
                            background: activeSessionId === s.id ? 'var(--accent-glow)' : 'transparent',
                            color: activeSessionId === s.id ? 'var(--accent)' : 'var(--text-main)',
                            border: `1px solid ${activeSessionId === s.id ? 'var(--accent)' : 'var(--border-subtle)'}`,
                            display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', flex: 1 }} title={s.name}>{s.name}</span>
                <div style={{ display: 'flex', gap: 4, flexShrink: 0 }}>
                  <button type="button" onClick={(e) => handleRenameSession(s.id, e)} style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 2, color: 'inherit', opacity: 0.6 }} title="Rename">
                    <Pencil size={12} />
                  </button>
                  <button type="button" onClick={(e) => handleDeleteSession(s.id, e)} style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 2, color: 'inherit', opacity: 0.6 }} title="Delete">
                    <Trash2 size={12} />
                  </button>
                </div>
              </div>
            ))}
            {sessions.length === 0 && <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No recent dashboards.</div>}
          </div>
        </div>
        )}

        {/* Main Content Area */}
        <div className="dashboard-main-panel">
          {/* Query Bar */}
          <div className="card" style={{ marginBottom: 24, flexShrink: 0, position: 'relative' }}>
            <button className="btn btn-secondary btn-sm" onClick={() => setIsSidebarOpen(!isSidebarOpen)} title="Toggle History Sidebar" style={{ position: 'absolute', top: 16, right: 16, padding: '6px' }}>
                {isSidebarOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
            </button>
            <form className="dashboard-query-form" onSubmit={e => handleSubmit(e)}>
              <div className="input-group dashboard-database-field" style={{ marginBottom: 0 }}>
                <label>Database</label>
                <select className="input-field" value={dbId} onChange={e => { handleNewSession(); setDbId(e.target.value); }}>
                  {databases.map((d: any) => <option key={d.db_id} value={d.db_id}>{d.db_id}</option>)}
                </select>
              </div>
              <div className="input-group dashboard-question-field" style={{ marginBottom: 0 }}>
                <label>What would you like to explore?</label>
                <input className="input-field" value={query} onChange={e => setQuery(e.target.value)}
                  placeholder="e.g. show me the number of transactions per user and average amount" />
              </div>
              <button type="submit" className="btn btn-primary" disabled={loading || !query.trim()}>
                {loading ? <><div className="spinner" /> Generating...</> : <><Send size={16} /> Create</>}
              </button>
            </form>
          </div>

          {error && (
            <div style={{ padding: 12, background: 'var(--accent-red-glow)', borderRadius: 'var(--radius-md)', color: 'var(--accent-red)', fontSize: '0.85rem', marginBottom: 16 }}>
              {error}
            </div>
          )}

          {/* Dashboard Iframe Panel */}
          {htmlBundle && (
            <div style={
              isFullscreen 
                ? { position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, zIndex: 9999, background: '#fff', display: 'flex', flexDirection: 'column' }
                : { width: '100%', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', background: '#fff', marginBottom: 16, display: 'flex', flexDirection: 'column', height: 600, flexShrink: 0 }
            }>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 16px', borderBottom: '1px solid var(--border-subtle)', background: '#fafafa' }}>
                <span style={{ fontWeight: 600, fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Live Interactive Dashboard</span>
                <button type="button" onClick={() => setIsFullscreen(!isFullscreen)} className="btn btn-secondary btn-sm" style={{ padding: '4px 12px' }}>
                  {isFullscreen ? <><Minimize2 size={14} /> Exit Fullscreen</> : <><Maximize2 size={14} /> Fullscreen</>}
                </button>
              </div>
              <iframe 
                srcDoc={htmlBundle} 
                title="Generated Dashboard" 
                style={{ width: '100%', border: 'none', flex: 1, minHeight: 0 }}
                sandbox="allow-scripts allow-same-origin"
              />
            </div>
          )}

          {/* Execution Trace Toggle */}
          {trace.length > 0 && (
            <details style={{ background: '#fafafa', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', padding: 12, marginBottom: 24 }}>
              <summary style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600, color: 'var(--text-secondary)', fontSize: '0.85rem', outline: 'none' }}>
                <Terminal size={14} /> View Orchestrator Execution Trace
              </summary>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 16 }}>
                {trace.map((t, idx) => (
                  <div key={idx} style={{ padding: '8px 12px', border: '1px dashed var(--border-subtle)', borderRadius: 4, background: '#fff' }}>
                    <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--accent)', marginBottom: 4 }}>
                      Step {idx + 1}: {t.step}
                    </div>
                    {t.output_data && (
                      <pre style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', margin: 0, whiteSpace: 'pre-wrap', maxHeight: 200, overflowY: 'auto' }}>
                        {typeof t.output_data === 'object' ? JSON.stringify(t.output_data, null, 2) : t.output_data}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </details>
          )}

          {!loading && !htmlBundle && !error && (
            <div className="loading-state" style={{ padding: 80 }}>
              <LayoutDashboard size={56} style={{ color: 'var(--text-muted)', opacity: 0.4 }} />
              <p style={{ fontSize: '1rem', fontWeight: 500 }}>Ask a question to generate your dashboard</p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center', marginTop: 8 }}>
                {getStarterQuestions(dbId).map((q, i) => (
                  <button key={i} type="button" className="btn btn-secondary btn-sm" onClick={() => handleSubmit(undefined, q)} style={{ fontSize: '0.78rem' }}>
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
