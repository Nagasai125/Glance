import { useState, useEffect } from 'react';
import { api } from '../api/client';

export default function AgentObservations() {
    const [runs, setRuns] = useState<any[]>([]);
    const [selectedRun, setSelectedRun] = useState<string | null>(null);
    const [runDetail, setRunDetail] = useState<any>(null);
    const [selectedSample, setSelectedSample] = useState<any>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.getEvalResults().then((r: any[]) => { setRuns(r); setLoading(false); }).catch(() => setLoading(false));
    }, []);

    const loadRunDetail = async (runId: string) => {
        setSelectedRun(runId);
        setSelectedSample(null);
        try {
            const detail = await api.getEvalResult(runId);
            setRunDetail(detail);
        } catch { setRunDetail(null); }
    };

    if (loading) return <div className="loading-state"><div className="spinner" /><p>Loading...</p></div>;

    return (
        <>
            <div className="page-header">
                <h1>Agent Observations</h1>
                <p>Deep-dive into per-query agent decisions: schema linking, prompt construction, LLM responses, and refinement</p>
            </div>

            {runs.length === 0 && (
                <div className="card">
                    <div className="loading-state" style={{ padding: 40 }}>
                        <p>No evaluation runs yet. Run an evaluation first to see agent observations.</p>
                    </div>
                </div>
            )}

            {runs.length > 0 && !selectedRun && (
                <div className="card">
                    <div className="card-header"><span className="card-title">Select an Evaluation Run</span></div>
                    <table className="data-table">
                        <thead><tr><th>Run ID</th><th>Date</th><th>Samples</th><th>EX</th><th>Provider</th></tr></thead>
                        <tbody>
                            {runs.map(r => (
                                <tr key={r.run_id} onClick={() => loadRunDetail(r.run_id)} style={{ cursor: 'pointer' }}>
                                    <td style={{ fontFamily: 'var(--font-mono)' }}>{r.run_id}</td>
                                    <td>{r.timestamp?.split('T')[0]}</td>
                                    <td>{r.total_samples}</td>
                                    <td>{r.ex_all?.toFixed(1)}%</td>
                                    <td>{r.provider}/{r.model_name}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {selectedRun && runDetail && (
                <>
                    <div style={{ marginBottom: 16, cursor: 'pointer', color: 'var(--accent-blue)' }}
                        onClick={() => { setSelectedRun(null); setRunDetail(null); setSelectedSample(null); }}>
                        ← Back to Runs
                    </div>

                    <div className="grid-2">
                        {/* Sample List */}
                        <div className="card">
                            <div className="card-header">
                                <span className="card-title">Queries ({runDetail.detailed_results?.length || 0})</span>
                            </div>
                            <div style={{ maxHeight: 600, overflowY: 'auto' }}>
                                {(runDetail.detailed_results || []).map((sample: any, i: number) => (
                                    <div key={i} onClick={() => setSelectedSample(sample)}
                                        style={{
                                            padding: '12px', borderBottom: '1px solid var(--border-subtle)', cursor: 'pointer',
                                            background: selectedSample?.question_id === sample.question_id ? 'var(--accent-blue-glow)' : 'transparent',
                                            transition: 'background 150ms',
                                        }}>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                                            <span className={`badge ${sample.ex_score >= 1 ? 'success' : 'error'}`}>
                                                {sample.ex_score >= 1 ? '✓' : '✗'}
                                            </span>
                                            <span className={`badge ${sample.difficulty}`}>{sample.difficulty}</span>
                                            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{sample.db_id}</span>
                                        </div>
                                        <div style={{ fontSize: '0.85rem', lineHeight: 1.4 }}>{sample.question?.slice(0, 100)}...</div>
                                    </div>
                                ))}
                            </div>
                        </div>

                        {/* Sample Detail */}
                        <div className="card" style={{ maxHeight: 700, overflowY: 'auto' }}>
                            {selectedSample ? (
                                <>
                                    <div className="card-header">
                                        <span className="card-title">Query Detail</span>
                                        <span className={`badge ${selectedSample.ex_score >= 1 ? 'success' : 'error'}`}>
                                            EX: {selectedSample.ex_score >= 1 ? 'Pass' : 'Fail'}
                                        </span>
                                    </div>

                                    <div style={{ marginBottom: 16 }}>
                                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>QUESTION</div>
                                        <div style={{ fontSize: '0.9rem', lineHeight: 1.6 }}>{selectedSample.question}</div>
                                    </div>

                                    {selectedSample.evidence && (
                                        <div style={{ marginBottom: 16 }}>
                                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>EVIDENCE</div>
                                            <div style={{ fontSize: '0.85rem', color: 'var(--accent-amber)' }}>{selectedSample.evidence}</div>
                                        </div>
                                    )}

                                    <div style={{ marginBottom: 16 }}>
                                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>GOLD SQL</div>
                                        <div className="code-block">{selectedSample.gold_sql}</div>
                                    </div>

                                    <div style={{ marginBottom: 16 }}>
                                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>PREDICTED SQL</div>
                                        <div className="code-block">{selectedSample.predicted_sql}</div>
                                    </div>

                                    <div className="metrics-grid" style={{ marginBottom: 16 }}>
                                        <div style={{ padding: 12, background: 'var(--accent-blue-glow)', borderRadius: 'var(--radius-md)', textAlign: 'center' }}>
                                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 600 }}>EX</div>
                                            <div style={{ fontSize: '1.2rem', fontWeight: 700, color: 'var(--accent-blue)' }}>{selectedSample.ex_score}</div>
                                        </div>
                                        <div style={{ padding: 12, background: 'var(--accent-emerald-glow)', borderRadius: 'var(--radius-md)', textAlign: 'center' }}>
                                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 600 }}>F1</div>
                                            <div style={{ fontSize: '1.2rem', fontWeight: 700, color: 'var(--accent-emerald)' }}>{(selectedSample.f1_score * 100).toFixed(1)}%</div>
                                        </div>
                                        <div style={{ padding: 12, background: 'var(--accent-amber-glow)', borderRadius: 'var(--radius-md)', textAlign: 'center' }}>
                                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 600 }}>VES</div>
                                            <div style={{ fontSize: '1.2rem', fontWeight: 700, color: 'var(--accent-amber)' }}>{(selectedSample.ves_score * 100).toFixed(1)}%</div>
                                        </div>
                                    </div>

                                    {selectedSample.gold_output && (
                                        <div style={{ marginBottom: 16 }}>
                                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>GOLD OUTPUT</div>
                                            <div className="code-block" style={{ maxHeight: 150, overflow: 'auto', fontSize: '0.75rem' }}>{selectedSample.gold_output}</div>
                                        </div>
                                    )}
                                    {selectedSample.predicted_output && (
                                        <div style={{ marginBottom: 16 }}>
                                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>PREDICTED OUTPUT</div>
                                            <div className="code-block" style={{ maxHeight: 150, overflow: 'auto', fontSize: '0.75rem' }}>{selectedSample.predicted_output}</div>
                                        </div>
                                    )}

                                    {selectedSample.context_passed?.focused_schema && (
                                        <div style={{ marginBottom: 16 }}>
                                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600, marginBottom: 4 }}>FOCUSED SCHEMA (CONTEXT)</div>
                                            <div className="code-block" style={{ maxHeight: 200, overflow: 'auto', fontSize: '0.75rem' }}>{selectedSample.context_passed.focused_schema}</div>
                                        </div>
                                    )}

                                    {/* PIPELINE TRACE SECTION */}
                                    {selectedSample.trace && selectedSample.trace.length > 0 && (
                                        <div style={{ marginTop: 24, paddingTop: 16, borderTop: '1px solid var(--border-subtle)' }}>
                                            <div style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                                                <span>Pipeline Execution Trace</span>
                                                <span className="badge" style={{ background: 'var(--accent-blue-glow)', color: 'var(--accent-blue)' }}>{selectedSample.trace.length} Steps</span>
                                            </div>
                                            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                                                {selectedSample.trace.map((step: any, idx: number) => (
                                                    <div key={idx} style={{ padding: 12, background: 'var(--bg-secondary)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)' }}>
                                                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                                                            <strong style={{ fontSize: '0.9rem', color: 'var(--text-primary)' }}>
                                                                <span style={{ color: 'var(--accent-blue)', marginRight: 6 }}>{idx + 1}.</span>
                                                                {step.step}
                                                            </strong>
                                                            <span style={{ fontSize: '0.75rem', background: 'var(--bg-primary)', color: 'var(--text-muted)', padding: '2px 8px', borderRadius: 12, border: '1px solid var(--border-subtle)' }}>
                                                                {step.duration_ms}ms
                                                            </span>
                                                        </div>
                                                        <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                                                            {step.input_data && Object.keys(step.input_data).length > 0 && (
                                                                <details style={{ marginBottom: 6 }}>
                                                                    <summary style={{ cursor: 'pointer', fontWeight: 500, color: 'var(--text-muted)' }}>Input Data</summary>
                                                                    <div className="code-block" style={{ marginTop: 6, padding: 8, fontSize: '0.75rem', maxHeight: 200, overflowY: 'auto' }}>
                                                                        {JSON.stringify(step.input_data, null, 2)}
                                                                    </div>
                                                                </details>
                                                            )}
                                                            {step.output_data && Object.keys(step.output_data).length > 0 && (
                                                                <details>
                                                                    <summary style={{ cursor: 'pointer', fontWeight: 500, color: 'var(--text-muted)' }}>Output Data</summary>
                                                                    <div className="code-block" style={{ marginTop: 6, padding: 8, fontSize: '0.75rem', maxHeight: 400, overflowY: 'auto' }}>
                                                                        {JSON.stringify(step.output_data, null, 2)}
                                                                    </div>
                                                                </details>
                                                            )}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </>
                            ) : (
                                <div className="loading-state" style={{ padding: 40 }}>
                                    <p>Select a query to view details</p>
                                </div>
                            )}
                        </div>
                    </div>
                </>
            )}
        </>
    );
}
