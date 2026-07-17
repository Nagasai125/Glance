import { useState, useEffect } from 'react';
import { Cpu, Play, Activity, Plus, Terminal, Pencil, Trash2 } from 'lucide-react';
import { api } from '../api/client';

export default function Modeling() {
  const [databases, setDatabases] = useState<any[]>([]);
  const [dbId, setDbId] = useState('');
  
  // Sessions
  const [sessions, setSessions] = useState<{id: string, name: string, task: string, targetCol: string, dbId: string, result: any}[]>(() => {
    return JSON.parse(localStorage.getItem('modeling_sessions') || '[]');
  });
  const [activeSessionId, setActiveSessionId] = useState<string>('');
  
  const [task, setTask] = useState('');
  const [targetCol, setTargetCol] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    api.listDatabases().then(dbs => {
      setDatabases(dbs);
      if (dbs.length > 0 && !dbId) setDbId(dbs[0].db_id);
    }).catch(() => {});
  }, []);

  // Save sessions to local storage
  useEffect(() => {
    localStorage.setItem('modeling_sessions', JSON.stringify(sessions));
  }, [sessions]);

  // Load session when active changes
  useEffect(() => {
    if (activeSessionId) {
      const sess = sessions.find(s => s.id === activeSessionId);
      if (sess) {
        setTask(sess.task);
        setTargetCol(sess.targetCol);
        setDbId(sess.dbId);
        setResult(sess.result);
      }
    } else {
      setTask('');
      setTargetCol('');
      setResult(null);
    }
  }, [activeSessionId]);

  const handleNewSession = () => {
    setActiveSessionId('');
    setTask('');
    setTargetCol('');
    setResult(null);
  };

  const saveCurrentSession = (newResult: any) => {
    setSessions(prev => {
      if (activeSessionId) {
        return prev.map(s => s.id === activeSessionId ? { ...s, task, targetCol, dbId, result: newResult } : s);
      } else {
        const newId = Date.now().toString();
        const newName = `Mod: ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ${new Date().toLocaleDateString()}`;
        setActiveSessionId(newId);
        return [{ id: newId, name: newName, task, targetCol, dbId, result: newResult }, ...prev];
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

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!task.trim() || !dbId || !targetCol.trim()) return;
    
    setLoading(true); setResult(null);
    try {
      const res = await api.startModeling({
        task_description: task,
        source_data: dbId,
        target_column: targetCol
      });
      setResult(res);
      saveCurrentSession(res);
    } catch (err: any) {
      const errRes = { error: err.message };
      setResult(errRes);
      saveCurrentSession(errRes);
    }
    setLoading(false);
  };

  return (
    <>
      <div className="page-header">
        <h1>Predictive Modeling</h1>
        <p>Define a machine learning task entirely on your live SQLite database</p>
      </div>

      <div style={{ display: 'flex', gap: 24, height: 'calc(100vh - 200px)' }}>
        {/* Sidebar Sessions */}
        <div style={{ width: 250, flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 12, borderRight: '1px solid var(--border-subtle)', paddingRight: 16 }}>
          <button className="btn btn-primary" onClick={handleNewSession} style={{ width: '100%', justifyContent: 'center' }}>
            <Plus size={16} /> New Model Pipeline
          </button>
          <div style={{ fontWeight: 600, fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 12 }}>Recent Runs</div>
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
            {sessions.length === 0 && <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No recent runs.</div>}
          </div>
        </div>

        {/* Main Workspace */}
        <div style={{ flex: 1, display: 'flex', gap: 24, overflow: 'hidden', paddingRight: 8 }}>
          <div className="card" style={{ flex: 1, overflowY: 'auto', maxHeight: '100%', height: 'fit-content' }}>
            <div className="card-header"><span className="card-title">Define Task</span></div>
            <form onSubmit={handleStart}>
              <div className="input-group">
                <label>Database Context</label>
                <select className="input-field" value={dbId} onChange={e => { handleNewSession(); setDbId(e.target.value); }}>
                  {databases.map(d => <option key={d.db_id} value={d.db_id}>{d.db_id}</option>)}
                </select>
              </div>
              <div className="input-group">
                <label>Task Description & Table Specifier</label>
                <textarea className="input-field" rows={3} value={task} onChange={e => setTask(e.target.value)}
                  placeholder="e.g. Build a Random Forest classification model predicting customer churn based on the 'customers' table..." />
              </div>
              <div className="input-group">
                <label>Target Column to Predict</label>
                <input type="text" className="input-field" value={targetCol} onChange={e => setTargetCol(e.target.value)}
                  placeholder="e.g. is_churned" />
              </div>
              <button type="submit" className="btn btn-primary" disabled={loading || !task || !dbId || !targetCol}>
                {loading ? <><div className="spinner" /> Generating Pipeline...</> : <><Play size={16} /> Start Modeling Run</>}
              </button>
            </form>
          </div>

          <div className="card" style={{ flex: 1.5, display: 'flex', flexDirection: 'column', overflowY: 'auto', maxHeight: '100%' }}>
            <div className="card-header"><span className="card-title">Modeling Result</span></div>
            
            {!result && !loading && (
              <div className="loading-state" style={{ padding: 60, flex: 1 }}>
                <Cpu size={48} style={{ color: 'var(--text-muted)', opacity: 0.3 }} />
                <p>Submit a task to generate an ML pipeline</p>
              </div>
            )}

            {loading && (
              <div className="loading-state" style={{ flex: 1 }}>
                <Activity size={32} className="spinner" style={{ border: 'none', animation: 'pulse 1.5s infinite' }} />
                <p>PRISM Agent is designing your ML pipeline...</p>
              </div>
            )}

            {result && result.error && (
              <div style={{ padding: 16, background: 'var(--accent-red-glow)', color: 'var(--accent-red)', borderRadius: 'var(--radius-md)' }}>
                ⚠️ {result.error}
              </div>
            )}

            {result && !result.error && (
              <div style={{ display: 'flex', flexDirection: 'column', flex: 1 }}>
                <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
                  <span className="badge success">Run Complete</span>
                  <span className="badge moderate">Artifacts Saved</span>
                  {result.download_path && (
                    <a href={`http://localhost:8000/api/modeling/download?path=${result.download_path}`} className="btn btn-primary" style={{ marginLeft: 'auto', alignSelf: 'center', textDecoration: 'none', fontSize: '0.8rem', padding: '6px 12px' }} download>
                      📥 Download ML Pipeline (.zip)
                    </a>
                  )}
                </div>
                
                <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 8, color: 'var(--text-secondary)' }}>Generated Code:</div>
                <div className="code-block" style={{ maxHeight: 200, overflowY: 'auto', marginBottom: 16 }}>
                  {result.code}
                </div>
                
                <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 8, color: 'var(--text-secondary)' }}>Modeling Report:</div>
                <div className="code-block" style={{ maxHeight: 200, overflowY: 'auto', marginBottom: 16 }}>
                  {result.report}
                </div>

                {result.execution_log && (
                  <>
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 8, color: 'var(--text-secondary)' }}>Execution & Performance Metrics:</div>
                    <div className="code-block" style={{ maxHeight: 200, overflowY: 'auto' }}>
                      {result.execution_log}
                    </div>
                  </>
                )}

                {/* Collapsible Execution Trace */}
                {result.step_log && result.step_log.length > 0 && (
                  <details style={{ marginTop: 24, padding: 12, border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', background: '#fafafa' }}>
                    <summary style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600, outline: 'none' }}>
                      <Terminal size={14} /> View PRISM Execution Trace
                    </summary>
                    <div style={{ marginTop: 12, padding: 8, background: '#fff', border: '1px dashed var(--border-subtle)', borderRadius: 4, maxHeight: 150, overflowY: 'auto' }}>
                      {result.step_log.map((step: string, idx: number) => (
                        <div key={idx} style={{ fontSize: '0.75rem', color: 'var(--text-main)', marginBottom: 6 }}>
                          • {step}
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
