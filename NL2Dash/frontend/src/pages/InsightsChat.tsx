import { useState, useEffect } from 'react';
import { Lightbulb, Send, Database, Plus, Terminal, Pencil, Trash2, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { api } from '../api/client';

export default function InsightsChat() {
  const [databases, setDatabases] = useState<any[]>([]);
  const [dbId, setDbId] = useState('');
  
  // Sessions
  const [sessions, setSessions] = useState<{id: string, name: string, messages: any[], dbId: string}[]>(() => {
    return JSON.parse(localStorage.getItem('insights_sessions') || '[]');
  });
  const [activeSessionId, setActiveSessionId] = useState<string>('');
  const [messages, setMessages] = useState<any[]>([]);
  
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  useEffect(() => {
    api.listDatabases().then(dbs => {
      setDatabases(dbs);
      if (dbs.length > 0 && !dbId) setDbId(dbs[0].db_id);
    }).catch(() => {});
  }, []);

  // Save sessions to local storage
  useEffect(() => {
    localStorage.setItem('insights_sessions', JSON.stringify(sessions));
  }, [sessions]);

  // Load session messages when active session changes
  useEffect(() => {
    if (activeSessionId) {
      const sess = sessions.find(s => s.id === activeSessionId);
      if (sess) {
        setMessages(sess.messages);
        setDbId(sess.dbId);
      }
    } else {
      setMessages([]);
    }
  }, [activeSessionId]);

  const handleNewSession = () => {
    setActiveSessionId('');
    setMessages([]);
    setInput('');
  };

  const saveCurrentSession = (newMessages: any[]) => {
    setSessions(prev => {
      if (activeSessionId) {
        return prev.map(s => s.id === activeSessionId ? { ...s, messages: newMessages } : s);
      } else {
        const newId = Date.now().toString();
        const newName = `Chat: ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ${new Date().toLocaleDateString()}`;
        setActiveSessionId(newId);
        return [{ id: newId, name: newName, messages: newMessages, dbId }, ...prev];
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

  const handleSend = async (e?: React.FormEvent, customInput?: string) => {
    if (e) e.preventDefault();
    const queryStr = customInput || input;
    if (!queryStr.trim() || !dbId) return;
    
    const userMsg = queryStr.trim();
    const newMsgs = [...messages, { role: 'user', content: userMsg }];
    setMessages(newMsgs);
    setInput('');
    setLoading(true);

    try {
      const res = await api.invokeInsights({
        query: userMsg,
        history: messages,
        context_source: dbId
      });

      let rawResponse = res.response || "";
      let activeFollowUps: string[] = [];
      const followUpRegex = /\[FOLLOW-UP:\s*(.*?)\]/g;
      const matches = [...rawResponse.matchAll(followUpRegex)];
      if (matches.length > 0) {
        activeFollowUps = matches.map(m => m[1].trim());
        rawResponse = rawResponse.replace(followUpRegex, "").trim();
      }

      const finalMsgs = [...newMsgs, { 
        role: 'assistant', 
        content: rawResponse,
        stepLog: res.step_log,
        followUps: activeFollowUps,
        plotPath: res.plot_path
      }];
      setMessages(finalMsgs);
      saveCurrentSession(finalMsgs);
    } catch (err: any) {
      const finalMsgs = [...newMsgs, { role: 'assistant', content: `⚠️ Error: ${err.message}` }];
      setMessages(finalMsgs);
      saveCurrentSession(finalMsgs);
    }
    setLoading(false);
  };

  const latestFollowUps = messages.length > 0 ? messages[messages.length - 1].followUps || [] : [];

  return (
    <>
      <div className="page-header">
        <h1>Data Insights Chat</h1>
        <p>Chat with the PRISM analysis agent to explore datasets, query live data and generate insights</p>
      </div>

      <div style={{ display: 'flex', gap: 24, height: 'calc(100vh - 160px)', minHeight: 0 }}>
        {/* Sidebar Sessions */}
        {isSidebarOpen && (
        <div style={{ width: 250, display: 'flex', flexDirection: 'column', gap: 12, borderRight: '1px solid var(--border-subtle)', paddingRight: 16, height: '100%', overflowY: 'auto' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <button className="btn btn-primary" onClick={handleNewSession} style={{ flex: 1, justifyContent: 'center', marginRight: 8 }}>
              <Plus size={16} /> New Session
            </button>
            <button className="btn btn-secondary btn-sm" onClick={() => setIsSidebarOpen(false)} title="Collapse History Sidebar" style={{ padding: '6px' }}>
              <PanelLeftClose size={18} />
            </button>
          </div>
          <div style={{ fontWeight: 600, fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 12 }}>Recent Chats</div>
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
            {sessions.length === 0 && <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No recent sessions.</div>}
          </div>
        </div>
        )}

        {/* Collapsed Sidebar Handle */}
        {!isSidebarOpen && (
          <div style={{ borderRight: '1px solid var(--border-subtle)', paddingRight: 16, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
             <button className="btn btn-secondary btn-sm" onClick={() => setIsSidebarOpen(true)} title="Expand History Sidebar" style={{ padding: '6px' }}>
               <PanelLeftOpen size={18} />
             </button>
          </div>
        )}

        {/* Main Chat Area */}
        <div className="chat-container" style={{ flex: 1, height: '100%', margin: 0, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
          <div style={{ marginBottom: 16, display: 'flex', gap: 16, alignItems: 'center', flexShrink: 0 }}>
          {dbId && (
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <span className="badge simple" style={{ padding: '6px 12px' }}>
                <Database size={14} style={{ marginRight: 6 }} /> Active Database: {dbId}
              </span>
              <select className="input-field" style={{ width: 200, padding: '4px 8px', fontSize: '0.8rem', margin: 0 }}
                value={dbId} onChange={e => { handleNewSession(); setDbId(e.target.value); }}>
                {databases.map(d => <option key={d.db_id} value={d.db_id}>{d.db_id}</option>)}
              </select>
            </div>
          )}
          </div>

          <div className="card chat-messages" style={{ display: 'flex', flexDirection: 'column', flex: 1, overflowY: 'auto' }}>
            {messages.length === 0 ? (
              <div className="loading-state" style={{ flex: 1 }}>
                <Lightbulb size={48} style={{ color: 'var(--text-muted)', opacity: 0.3 }} />
                <p>Ask a question about your database to begin</p>
              </div>
            ) : (
              <div style={{ padding: '0 20px', flex: 1 }}>
                {messages.map((m, i) => (
                  <div key={i} className={`chat-bubble ${m.role}`}>
                    <div style={{ fontWeight: 700, fontSize: '0.75rem', textTransform: 'uppercase', opacity: 0.8, marginBottom: 4 }}>
                      {m.role === 'user' ? 'You' : 'Insights Agent'}
                    </div>
                    {m.role === 'user' ? (
                      <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                    ) : (
                      <div className="markdown-body">
                        <ReactMarkdown>{m.content}</ReactMarkdown>
                      </div>
                    )}
                    
                    {/* Plot Rendering */}
                    {m.plotPath && (
                      <div style={{ marginTop: 12 }}>
                        <img 
                          src={`http://localhost:8000/api/insights/plot?path=${encodeURIComponent(m.plotPath)}`} 
                          alt="Generated Plot" 
                          style={{ maxWidth: '100%', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }} 
                        />
                      </div>
                    )}

                    {/* Collapsible Trace */}
                    {m.stepLog && m.stepLog.length > 0 && (
                      <details style={{ marginTop: 12, borderTop: '1px dashed var(--border)', paddingTop: 8 }}>
                        <summary style={{ fontSize: '0.75rem', color: 'var(--accent)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                          <Terminal size={12} /> View Execution Logs
                        </summary>
                        <div style={{ marginTop: 8, padding: 8, background: 'rgba(0,0,0,0.03)', borderRadius: 4, maxHeight: 150, overflowY: 'auto' }}>
                          {m.stepLog.map((step: string, idx: number) => (
                            <div key={idx} style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: 4 }}>• {step}</div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                ))}
                {loading && (
                  <div className="chat-bubble assistant">
                    <div className="spinner" style={{ width: 16, height: 16 }} />
                  </div>
                )}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 16 }}>
            {/* Proactive Follow-up Chips */}
            {!loading && latestFollowUps.length > 0 && (
              <div style={{ display: 'flex', gap: 8, overflowX: 'auto', paddingBottom: 4 }}>
                {latestFollowUps.map((q: string, idx: number) => (
                  <button key={idx} type="button" onClick={() => handleSend(undefined, q)}
                          style={{ background: 'var(--accent-glow)', border: '1px solid var(--accent)', color: 'var(--accent)', 
                                   borderRadius: 16, padding: '6px 14px', fontSize: '0.75rem', cursor: 'pointer', whiteSpace: 'nowrap' }}>
                    {q}
                  </button>
                ))}
              </div>
            )}

            <form onSubmit={e => handleSend(e)} className="chat-input-bar">
              <input className="input-field" style={{ flex: 1, margin: 0 }}
                value={input} onChange={e => setInput(e.target.value)}
                placeholder="Ask a question about your data..." />
              <button type="submit" className="btn btn-primary" disabled={loading || !input.trim()}>
                <Send size={16} /> Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </>
  );
}
