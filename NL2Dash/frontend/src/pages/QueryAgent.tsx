import { useState, useEffect } from 'react';
import { Send, Database } from 'lucide-react';
import { api } from '../api/client';

export default function QueryAgent() {
  const [databases, setDatabases] = useState<any[]>([]);
  const [dbId, setDbId] = useState('');
  const [question, setQuestion] = useState('');
  const [evidence, setEvidence] = useState('');
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('result');

  useEffect(() => {
    api.listDatabases().then(dbs => {
      setDatabases(dbs);
      if (dbs.length > 0) setDbId(dbs[0].db_id);
    }).catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || !dbId) return;
    setLoading(true); setResult(null);
    try {
      const res = await api.generateSQL({ question, db_id: dbId, evidence });
      setResult(res); setActiveTab('result');
    } catch (err: any) { setResult({ success: false, error: err.message }); }
    setLoading(false);
  };

  return (
    <>
      <div className="page-header">
        <h1>Query Agent</h1>
        <p>Ask a natural language question and get SQL + results powered by the Text-to-SQL pipeline</p>
      </div>

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
        {/* Input */}
        <div className="card" style={{ flex: '1 1 350px' }}>
          <div className="card-header"><span className="card-title">Ask a Question</span></div>
          <form onSubmit={handleSubmit}>
            <div className="input-group">
              <label>Database</label>
              <select className="input-field" value={dbId} onChange={e => setDbId(e.target.value)}>
                {databases.map(d => <option key={d.db_id} value={d.db_id}>{d.db_id}</option>)}
              </select>
            </div>
            <div className="input-group">
              <label>Natural Language Question</label>
              <textarea className="input-field" rows={3} value={question} onChange={e => setQuestion(e.target.value)}
                placeholder="e.g. What is the ratio of customers who pay in EUR against CZK?" />
            </div>
            <div className="input-group">
              <label>Evidence / Hint (Optional)</label>
              <textarea className="input-field" rows={2} value={evidence} onChange={e => setEvidence(e.target.value)}
                placeholder="Any domain knowledge or formulas..." />
            </div>
            <button type="submit" className="btn btn-primary" disabled={loading || !question.trim()}>
              {loading ? <><div className="spinner" /> Generating...</> : <><Send size={16} /> Generate SQL</>}
            </button>
          </form>
        </div>

        {/* Result */}
        <div className="card" style={{ flex: '2 1 500px', overflowX: 'auto', maxWidth: '100%' }}>
          <div className="card-header">
            <span className="card-title">Result</span>
            {result && <span className={`badge ${result.success ? 'success' : 'error'}`}>{result.success ? result.stage || 'OK' : 'Failed'}</span>}
          </div>

          {!result && !loading && (
            <div className="loading-state" style={{ padding: 40 }}>
              <Database size={40} style={{ color: 'var(--text-muted)' }} />
              <p>Submit a question to see generated SQL and results</p>
            </div>
          )}

          {loading && <div className="loading-state"><div className="spinner" /><p>Agent is processing your question...</p></div>}

          {result && (
            <>
              <div className="tabs">
                <button className={`tab ${activeTab === 'result' ? 'active' : ''}`} onClick={() => setActiveTab('result')}>SQL & Results</button>
                <button className={`tab ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>Agent Trace</button>
                <button className={`tab ${activeTab === 'context' ? 'active' : ''}`} onClick={() => setActiveTab('context')}>Context</button>
              </div>

              {activeTab === 'result' && (
                <>
                  {result.sql_query && (
                    <div style={{ marginBottom: 16 }}>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 6, textTransform: 'uppercase', fontWeight: 600 }}>Generated SQL</div>
                      <div className="code-block">{result.sql_query}</div>
                    </div>
                  )}
                  {result.error && (
                    <div style={{ padding: 12, background: 'var(--accent-red-glow)', borderRadius: 'var(--radius-md)', color: 'var(--accent-red)', fontSize: '0.85rem', marginBottom: 16 }}>
                      ⚠️ {result.error}
                    </div>
                  )}
                  {result.execution_result && result.column_names && (
                    <div style={{ overflowX: 'auto' }}>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 6, textTransform: 'uppercase', fontWeight: 600 }}>
                        Query Results ({result.execution_result.length} rows)
                      </div>
                      <table className="data-table">
                        <thead><tr>{result.column_names.map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
                        <tbody>
                          {result.execution_result.slice(0, 50).map((row: any[], i: number) => (
                            <tr key={i}>{row.map((cell, j) => (
                              <td key={j} style={{ maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{String(cell ?? 'NULL')}</td>
                            ))}</tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              )}

              {activeTab === 'trace' && (
                <div>
                  {(result.agent_trace || []).map((step: any, i: number) => (
                    <TraceStep key={i} step={step} index={i} />
                  ))}
                  {(!result.agent_trace || result.agent_trace.length === 0) && (
                    <p style={{ color: 'var(--text-muted)' }}>No trace data available</p>
                  )}
                </div>
              )}

              {activeTab === 'context' && (
                <div>
                  {result.context?.focused_schema && (
                    <div style={{ marginBottom: 16 }}>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 6, fontWeight: 600 }}>FOCUSED SCHEMA</div>
                      <div className="code-block" style={{ maxHeight: 300, overflow: 'auto' }}>{result.context.focused_schema}</div>
                    </div>
                  )}
                  {result.context?.schema_map && (
                    <div style={{ marginBottom: 16 }}>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 6, fontWeight: 600 }}>SCHEMA MAP</div>
                      <div className="code-block" style={{ maxHeight: 200, overflow: 'auto' }}>{result.context.schema_map}</div>
                    </div>
                  )}
                  {result.context?.few_shot_examples && (
                    <div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 6, fontWeight: 600 }}>FEW-SHOT EXAMPLES</div>
                      <div className="code-block" style={{ maxHeight: 300, overflow: 'auto' }}>{result.context.few_shot_examples}</div>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}

function TraceStep({ step, index }: { step: any; index: number }) {
  const [open, setOpen] = useState(index < 2);
  return (
    <div className="trace-step">
      <div className="trace-step-header" onClick={() => setOpen(!open)}>
        <div className="trace-step-title">
          <span style={{
            width: 24, height: 24, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: '0.7rem', fontWeight: 700, background: 'var(--accent-primary-glow)', color: 'var(--nl2d-teal)',
          }}>{index + 1}</span>
          {step.step}
        </div>
        <span className="trace-step-duration">{step.duration_ms != null ? `${step.duration_ms}ms` : ''}</span>
      </div>
      {open && (
        <div className="trace-step-body" style={{ paddingTop: 12 }}>
          {step.input_data && (
            <div style={{ marginBottom: 8 }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginBottom: 4, fontWeight: 600 }}>INPUT</div>
              <div className="code-block" style={{ fontSize: '0.75rem', maxHeight: 150, overflow: 'auto' }}>
                {typeof step.input_data === 'string' ? step.input_data : JSON.stringify(step.input_data, null, 2)}
              </div>
            </div>
          )}
          {step.output_data && (
            <div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginBottom: 4, fontWeight: 600 }}>OUTPUT</div>
              <div className="code-block" style={{ fontSize: '0.75rem', maxHeight: 150, overflow: 'auto' }}>
                {typeof step.output_data === 'string' ? step.output_data : JSON.stringify(step.output_data, null, 2)}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
