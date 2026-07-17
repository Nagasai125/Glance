import { useState, useEffect } from 'react';
import { Play, Pause, Square, RefreshCw, PlayCircle, AlertCircle, X, Download } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { useEval } from '../EvalContext';
import { api } from '../api/client';

export default function Evaluation() {
    const { evalState, startEval, pauseEval, resumeEval, cancelEval, clearError, resetEval } = useEval();
    const [runs, setRuns] = useState<any[]>([]);
    const [samplesPerDiff, setSamplesPerDiff] = useState(1);
    const [runFull, setRunFull] = useState(false);

    useEffect(() => {
        api.getEvalResults().then(setRuns).catch(() => { });
    }, [evalState.status]);

    const handleStart = async () => {
        try {
            await startEval({ run_full: runFull, samples_per_difficulty: samplesPerDiff });
        } catch (err: any) { alert('Failed to start: ' + err.message); }
    };

    const result = evalState.result;
    const isRunning = evalState.status === 'running';
    const isPaused = evalState.status === 'paused' || evalState.status === 'pausing';
    const isActive = isRunning || isPaused || evalState.status === 'cancelling';

    const chartData = result ? [
        { difficulty: 'Simple', EX: result.ex_scores?.simple || 0, F1: result.f1_scores?.simple || 0, VES: result.ves_scores?.simple || 0 },
        { difficulty: 'Moderate', EX: result.ex_scores?.moderate || 0, F1: result.f1_scores?.moderate || 0, VES: result.ves_scores?.moderate || 0 },
        { difficulty: 'Challenging', EX: result.ex_scores?.challenging || 0, F1: result.f1_scores?.challenging || 0, VES: result.ves_scores?.challenging || 0 },
        { difficulty: 'Overall', EX: result.ex_scores?.all || 0, F1: result.f1_scores?.all || 0, VES: result.ves_scores?.all || 0 },
    ] : [];

    return (
        <>
            <div className="page-header">
                <h1>Evaluation</h1>
                <p>Run evaluations on the BIRD mini-dev dataset — runs in background, navigate freely</p>
            </div>

            {/* Config & Run */}
            <div className="card" style={{ marginBottom: 20 }}>
                <div className="card-header">
                    <span className="card-title">Run Evaluation</span>
                    {isActive && (
                        <span className="badge" style={{
                            background: isPaused ? 'var(--accent-amber-glow)' : 'var(--accent-emerald-glow)',
                            color: isPaused ? 'var(--accent-amber)' : 'var(--accent-emerald)',
                        }}>
                            ● {isPaused ? 'Paused' : 'Running in background'}
                        </span>
                    )}
                </div>
                <div style={{ display: 'flex', gap: 16, alignItems: 'flex-end', flexWrap: 'wrap' }}>
                    <div className="input-group" style={{ marginBottom: 0, minWidth: 180 }}>
                        <label>Samples per Difficulty</label>
                        <input type="number" className="input-field" min={1} max={50} value={samplesPerDiff}
                            onChange={e => setSamplesPerDiff(parseInt(e.target.value) || 1)} disabled={isActive} />
                    </div>
                    <div className="input-group" style={{ marginBottom: 0 }}>
                        <label>Full Eval</label>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 0' }}>
                            <input type="checkbox" checked={runFull} onChange={e => setRunFull(e.target.checked)}
                                style={{ width: 18, height: 18 }} disabled={isActive} />
                            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>All 500 samples</span>
                        </div>
                    </div>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        {evalState.status === 'idle' && (
                            <button className="btn btn-primary" onClick={handleStart}>
                                <Play size={16} /> Start Evaluation
                            </button>
                        )}
                        {isRunning && (
                            <button className="btn btn-warning" onClick={pauseEval}>
                                <Pause size={16} /> Pause
                            </button>
                        )}
                        {isPaused && (
                            <button className="btn btn-primary" onClick={resumeEval}>
                                <PlayCircle size={16} /> Resume
                            </button>
                        )}
                        {isActive && (
                            <button className="btn btn-danger" onClick={cancelEval}>
                                <Square size={16} /> Stop
                            </button>
                        )}
                        {(evalState.status === 'completed' || evalState.status === 'cancelled' || evalState.status === 'failed') && (
                            <button className="btn btn-primary" onClick={resetEval}>
                                <RefreshCw size={16} /> New Evaluation
                            </button>
                        )}
                    </div>
                </div>
            </div>

            {/* Error Banner */}
            {evalState.lastError && (
                <div style={{
                    padding: 16, marginBottom: 20, borderRadius: 'var(--radius-md)',
                    background: 'var(--accent-red-glow)', border: '1px solid var(--accent-red)',
                    display: 'flex', alignItems: 'flex-start', gap: 12,
                }}>
                    <AlertCircle size={20} style={{ color: 'var(--accent-red)', flexShrink: 0, marginTop: 2 }} />
                    <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 700, color: 'var(--accent-red)', marginBottom: 4 }}>
                            {evalState.lastError.message}
                        </div>
                        <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                            Sample {evalState.lastError.sample} · {evalState.lastError.db_id}
                            {isPaused && ' · Evaluation paused — fix the issue and click Resume, or Stop to cancel.'}
                        </div>
                    </div>
                    <button onClick={clearError} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                        <X size={18} />
                    </button>
                </div>
            )}

            {/* Progress Bar */}
            {isActive && (
                <div className="card" style={{ marginBottom: 20 }}>
                    <div className="card-header">
                        <span className="card-title">
                            {isPaused ? '⏸ Paused' : evalState.status === 'cancelling' ? 'Cancelling...' : 'Evaluation Progress'}
                        </span>
                        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                            {evalState.currentSample}/{evalState.totalSamples} · {typeof evalState.elapsedSeconds === 'number' ? evalState.elapsedSeconds.toFixed(1) : evalState.elapsedSeconds}s
                        </span>
                    </div>
                    <div style={{
                        width: '100%', height: 8, background: 'var(--accent-primary-glow)',
                        borderRadius: 4, overflow: 'hidden', marginBottom: 14,
                    }}>
                        <div style={{
                            width: `${evalState.progress}%`, height: '100%',
                            background: isPaused ? 'var(--accent-amber)' : 'var(--gradient-teal)',
                            borderRadius: 4, transition: 'width 0.5s ease',
                        }} />
                    </div>
                    {/* Pipeline step strip */}
                    {(() => {
                        const steps = [
                            'Schema Linking', 'Schema Construction', 'Few-Shot', 'AST Generation',
                            'AST Validation', 'Prompt Assembly', 'SQL Generation', 'Ranking', 'Refinement'
                        ];
                        return (
                            <div style={{ display: 'flex', gap: 4, marginBottom: 12, flexWrap: 'wrap' }}>
                                {steps.map((s, idx) => {
                                    const stepNum = idx + 1;
                                    const active = evalState.currentStepNum === stepNum;
                                    const done = evalState.currentStepNum > stepNum;
                                    return (
                                        <div key={idx} style={{
                                            padding: '3px 8px', borderRadius: 10, fontSize: '0.68rem', fontWeight: active ? 700 : 400,
                                            background: active ? 'var(--accent-amber)' : done ? 'var(--accent-emerald-glow)' : 'var(--bg-secondary)',
                                            color: active ? '#fff' : done ? 'var(--accent-emerald)' : 'var(--text-muted)',
                                            border: `1px solid ${active ? 'var(--accent-amber)' : done ? 'var(--accent-emerald)' : 'var(--border-subtle)'}`,
                                            transition: 'all 0.3s ease',
                                            animation: active ? 'stepPulse 1.2s ease-in-out infinite' : 'none',
                                        }}>
                                            {done ? '✓ ' : active ? '⚙ ' : ''}{stepNum}. {s}
                                        </div>
                                    );
                                })}
                            </div>
                        );
                    })()}
                    <div style={{ display: 'flex', gap: 24, fontSize: '0.82rem', flexWrap: 'wrap', alignItems: 'center' }}>
                        <div>
                            <span style={{ color: 'var(--text-muted)' }}>Progress: </span>
                            <span style={{ fontWeight: 700, color: 'var(--ust-teal)' }}>{evalState.progress}%</span>
                        </div>
                        <div>
                            <span style={{ color: 'var(--text-muted)' }}>Database: </span>
                            <span style={{ fontWeight: 600 }}>{evalState.currentDb}</span>
                        </div>
                        {evalState.currentStep && (
                            <div>
                                <span style={{ color: 'var(--text-muted)' }}>Step: </span>
                                <span style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>⚙ {evalState.currentStep}</span>
                            </div>
                        )}
                        {evalState.provider && (
                            <div>
                                <span style={{ color: 'var(--text-muted)' }}>Agent: </span>
                                <span style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>🤖 {evalState.provider}/{evalState.modelName}</span>
                            </div>
                        )}
                    </div>
                    {evalState.currentQuestion && (
                        <div style={{ marginTop: 8, fontSize: '0.8rem', color: 'var(--text-secondary)', fontStyle: 'italic' }}>
                            "{evalState.currentQuestion}..."
                        </div>
                    )}
                </div>
            )}

            {evalState.status === 'cancelled' && !evalState.result && (
                <div style={{ padding: 16, background: 'var(--accent-amber-glow)', borderRadius: 'var(--radius-md)', color: 'var(--accent-amber)', marginBottom: 20 }}>
                    ⚠️ Evaluation was stopped at {evalState.currentSample}/{evalState.totalSamples} samples
                </div>
            )}

            {evalState.status === 'failed' && (
                <div style={{ padding: 16, background: 'var(--accent-red-glow)', borderRadius: 'var(--radius-md)', color: 'var(--accent-red)', marginBottom: 20 }}>
                    ⚠️ Evaluation failed: {evalState.error}
                </div>
            )}

            {/* Results */}
            {result && (
                <>
                    <div className="metrics-grid">
                        <div className="metric-card teal">
                            <div className="metric-label">Execution Accuracy (EX)</div>
                            <div className="metric-value teal">{result.ex_scores?.all?.toFixed(1)}%</div>
                            <div className="metric-sub">{result.total_samples} samples · {result.duration_seconds?.toFixed(1)}s</div>
                        </div>
                        <div className="metric-card emerald">
                            <div className="metric-label">Soft-F1 Score</div>
                            <div className="metric-value emerald">{result.f1_scores?.all?.toFixed(1)}%</div>
                        </div>
                        <div className="metric-card amber">
                            <div className="metric-label">R-VES Score</div>
                            <div className="metric-value amber">{result.ves_scores?.all?.toFixed(1)}%</div>
                        </div>
                    </div>
                    <div className="grid-2" style={{ marginBottom: 20 }}>
                        <div className="card">
                            <div className="card-header"><span className="card-title">Scores by Difficulty</span></div>
                            <div style={{ height: 300 }}>
                                <ResponsiveContainer>
                                    <BarChart data={chartData}>
                                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                                        <XAxis dataKey="difficulty" stroke="var(--text-muted)" />
                                        <YAxis domain={[0, 100]} stroke="var(--text-muted)" />
                                        <Tooltip contentStyle={{ background: 'var(--bg-card)', border: '1px solid var(--border-subtle)', borderRadius: 8, color: 'var(--text-primary)' }} />
                                        <Legend />
                                        <Bar dataKey="EX" fill="#00676F" radius={[3, 3, 0, 0]} />
                                        <Bar dataKey="F1" fill="#059669" radius={[3, 3, 0, 0]} />
                                        <Bar dataKey="VES" fill="#D97706" radius={[3, 3, 0, 0]} />
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>
                        <div className="card">
                            <div className="card-header"><span className="card-title">Score Breakdown</span></div>
                            <table className="data-table">
                                <thead><tr><th>Difficulty</th><th>EX</th><th>F1</th><th>VES</th></tr></thead>
                                <tbody>
                                    {['simple', 'moderate', 'challenging'].map(d => (
                                        <tr key={d}>
                                            <td><span className={`badge ${d}`}>{d}</span></td>
                                            <td>{result.ex_scores?.[d]?.toFixed(1)}%</td>
                                            <td>{result.f1_scores?.[d]?.toFixed(1)}%</td>
                                            <td>{result.ves_scores?.[d]?.toFixed(1)}%</td>
                                        </tr>
                                    ))}
                                    <tr style={{ fontWeight: 700 }}>
                                        <td>Overall</td>
                                        <td>{result.ex_scores?.all?.toFixed(1)}%</td>
                                        <td>{result.f1_scores?.all?.toFixed(1)}%</td>
                                        <td>{result.ves_scores?.all?.toFixed(1)}%</td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                    <div className="card">
                        <div className="card-header"><span className="card-title">Per-Query Results</span></div>
                        <div style={{ overflowX: 'auto', maxHeight: 500, overflowY: 'auto' }}>
                            <table className="data-table">
                                <thead><tr><th>#</th><th>Database</th><th>Question</th><th>Difficulty</th><th>EX</th><th>F1</th><th>VES</th></tr></thead>
                                <tbody>
                                    {(result.detailed_results || []).map((r: any, i: number) => (
                                        <tr key={i}>
                                            <td>{r.question_id}</td>
                                            <td style={{ fontSize: '0.8rem' }}>{r.db_id}</td>
                                            <td style={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.question}</td>
                                            <td><span className={`badge ${r.difficulty}`}>{r.difficulty}</span></td>
                                            <td><span className={`badge ${r.ex_score >= 1 ? 'success' : 'error'}`}>{r.ex_score >= 1 ? '✓' : '✗'}</span></td>
                                            <td>{(r.f1_score * 100).toFixed(0)}%</td>
                                            <td>{(r.ves_score * 100).toFixed(0)}%</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </>
            )}

            {runs.length > 0 && (
                <div className="card" style={{ marginTop: 20 }}>
                    <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span className="card-title">Past Evaluation Runs</span>
                        <button className="btn btn-warning btn-sm" onClick={() => {
                            if (window.confirm('Are you sure you want to delete all evaluation history?')) {
                                api.clearEvalHistory().then(() => setRuns([])).catch((e: any) => alert(e.message));
                            }
                        }} style={{ padding: '6px 12px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                            <RefreshCw size={14} /> Clear History
                        </button>
                    </div>
                    <table className="data-table">
                        <thead><tr><th>Run ID</th><th>Date</th><th>Samples</th><th>EX</th><th>F1</th><th>VES</th><th>Provider</th><th>Duration</th><th>Actions</th></tr></thead>
                        <tbody>
                            {runs.map(r => (
                                <tr key={r.run_id}>
                                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>{r.run_id}</td>
                                    <td>{r.timestamp ? new Date(r.timestamp).toLocaleString() : '-'}</td>
                                    <td>{r.total_samples}</td>
                                    <td>{r.ex_all?.toFixed(1)}%</td>
                                    <td>{r.f1_all?.toFixed(1)}%</td>
                                    <td>{r.ves_all?.toFixed(1)}%</td>
                                    <td>{r.provider}/{r.model_name}</td>
                                    <td>{r.duration_seconds != null ? `${r.duration_seconds.toFixed(1)}s` : '-'}</td>
                                    <td style={{ display: 'flex', gap: 2, alignItems: 'center' }}>
                                        <button title="Export run as JSON" onClick={async () => {
                                            try {
                                                const data = await api.getEvalResult(r.run_id);
                                                const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
                                                const url = URL.createObjectURL(blob);
                                                const a = document.createElement('a');
                                                a.href = url; a.download = `eval-${r.run_id}.json`;
                                                a.click(); URL.revokeObjectURL(url);
                                            } catch (e: any) { alert('Export failed: ' + e.message); }
                                        }} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: '2px 4px' }}>
                                            <Download size={14} />
                                        </button>
                                        <button title="Delete run" onClick={() => {
                                            if (window.confirm(`Delete run ${r.run_id}?`)) {
                                                api.deleteEvalRun(r.run_id).then(() => setRuns(prev => prev.filter(x => x.run_id !== r.run_id))).catch((e: any) => alert(e.message));
                                            }
                                        }} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--accent-red)', padding: '2px 4px' }}>
                                            <X size={14} />
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </>
    );
}
