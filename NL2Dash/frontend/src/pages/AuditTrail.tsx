import { useState, useEffect, useRef } from 'react';
import { Activity, Trash2, Pause, Play } from 'lucide-react';
import { api } from '../api/client';
import { useEval } from '../EvalContext';

const LEVEL_STYLES: Record<string, any> = {
    INFO: { bg: 'var(--bg-secondary)', border: 'var(--border-subtle)', color: 'var(--text-secondary)', icon: 'ℹ' },
    SUCCESS: { bg: 'var(--accent-emerald-glow)', border: 'var(--accent-emerald)', color: 'var(--accent-emerald)', icon: '✔' },
    WARN: { bg: 'var(--accent-amber-glow)', border: 'var(--accent-amber)', color: 'var(--accent-amber)', icon: '⚠' },
    ERROR: { bg: 'var(--accent-red-glow)', border: 'var(--accent-red)', color: 'var(--accent-red)', icon: '✖' },
};

function formatTs(ts: number) {
    const d = new Date(ts * 1000);
    return d.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })
        + '.' + String(d.getMilliseconds()).padStart(3, '0');
}

export default function AuditTrail() {
    const { evalState } = useEval();
    const [entries, setEntries] = useState<any[]>([]);
    const [autoScroll, setAutoScroll] = useState(true);
    const [filterLevel, setFilterLevel] = useState('ALL');
    const sinceIndexRef = useRef(0);
    const bottomRef = useRef<HTMLDivElement>(null);
    const intervalRef = useRef<any>(null);

    const isActive = ['running', 'pausing', 'paused'].includes(evalState.status);

    const fetchLogs = async () => {
        try {
            const data = await api.getAuditLog(sinceIndexRef.current);
            if (data.entries && data.entries.length > 0) {
                sinceIndexRef.current += data.entries.length;
                setEntries(prev => [...prev, ...data.entries]);
            }
        } catch { /* ignore */ }
    };

    // Poll while active
    useEffect(() => {
        fetchLogs(); // Initial load
        if (isActive) {
            intervalRef.current = setInterval(fetchLogs, 1200);
        }
        return () => clearInterval(intervalRef.current);
    }, [evalState.status]);

    // Auto-scroll to bottom
    useEffect(() => {
        if (autoScroll && bottomRef.current) {
            bottomRef.current.scrollIntoView({ behavior: 'smooth' });
        }
    }, [entries, autoScroll]);

    const filtered = filterLevel === 'ALL' ? entries : entries.filter(e => e.level === filterLevel);

    const counts = entries.reduce((acc: any, e: any) => {
        acc[e.level] = (acc[e.level] || 0) + 1;
        return acc;
    }, {});

    return (
        <>
            <div className="page-header">
                <h1>Audit Trail</h1>
                <p>Real-time pipeline execution log — every agent action, step, error and decision</p>
            </div>

            {/* Stats bar */}
            <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
                {['INFO', 'SUCCESS', 'WARN', 'ERROR'].map(level => {
                    const s = LEVEL_STYLES[level];
                    const active = filterLevel === level;
                    return (
                        <button key={level} onClick={() => setFilterLevel(active ? 'ALL' : level)}
                            style={{
                                padding: '6px 14px', borderRadius: 20, fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer',
                                background: active ? s.border : s.bg,
                                color: active ? '#fff' : s.color,
                                border: `1px solid ${s.border}`,
                                transition: 'all 0.2s',
                            }}>
                            {s.icon} {level} <span style={{ opacity: 0.7 }}>({counts[level] || 0})</span>
                        </button>
                    );
                })}
                <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
                    <button onClick={() => setAutoScroll(a => !a)} style={{
                        padding: '6px 12px', borderRadius: 12, fontSize: '0.78rem',
                        background: autoScroll ? 'var(--accent-primary-glow)' : 'var(--bg-secondary)',
                        color: autoScroll ? 'var(--accent-primary)' : 'var(--text-muted)',
                        border: `1px solid ${autoScroll ? 'var(--accent-primary)' : 'var(--border-subtle)'}`,
                        cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 6,
                    }}>
                        {autoScroll ? <Pause size={12} /> : <Play size={12} />}
                        {autoScroll ? 'Auto-scroll ON' : 'Auto-scroll OFF'}
                    </button>
                    <button onClick={() => { setEntries([]); sinceIndexRef.current = 0; }} style={{
                        padding: '6px 12px', borderRadius: 12, fontSize: '0.78rem',
                        background: 'var(--bg-secondary)', color: 'var(--text-muted)',
                        border: '1px solid var(--border-subtle)', cursor: 'pointer',
                        display: 'flex', alignItems: 'center', gap: 6,
                    }}>
                        <Trash2 size={12} /> Clear
                    </button>
                </div>
            </div>

            {/* Live status indicator */}
            {isActive && (
                <div style={{
                    display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12,
                    padding: '8px 14px', borderRadius: 'var(--radius-md)',
                    background: 'var(--accent-emerald-glow)', border: '1px solid var(--accent-emerald)',
                    fontSize: '0.82rem', color: 'var(--accent-emerald)', fontWeight: 600,
                }}>
                    <Activity size={14} style={{ animation: 'pulse 1s infinite' }} />
                    Live — {evalState.provider}/{evalState.modelName} &nbsp;·&nbsp;
                    Sample {evalState.currentSample}/{evalState.totalSamples} &nbsp;·&nbsp;
                    {evalState.currentStep && <>⚙ {evalState.currentStep}</>}
                </div>
            )}

            {/* Log window */}
            <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
                <div style={{
                    height: '60vh', overflowY: 'auto', fontFamily: 'var(--font-mono)',
                    fontSize: '0.78rem', padding: '12px 0',
                    background: 'var(--bg-page)',
                }}>
                    {filtered.length === 0 ? (
                        <div style={{
                            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                            height: '100%', color: 'var(--text-muted)', gap: 12,
                        }}>
                            <Activity size={32} style={{ opacity: 0.3 }} />
                            <div>{isActive ? 'Waiting for log entries...' : 'Start an evaluation to see the audit trail'}</div>
                        </div>
                    ) : filtered.map((entry, idx) => {
                        const s = LEVEL_STYLES[entry.level] || LEVEL_STYLES.INFO;
                        return (
                            <div key={idx} style={{
                                display: 'flex', gap: 10, padding: '5px 16px',
                                borderBottom: '1px solid var(--border-subtle)',
                                background: idx % 2 === 0 ? 'transparent' : 'var(--bg-secondary)',
                                alignItems: 'flex-start',
                            }}>
                                {/* Timestamp */}
                                <span style={{ color: 'var(--text-muted)', minWidth: 95, flexShrink: 0, fontSize: '0.72rem', marginTop: 1 }}>
                                    {formatTs(entry.ts)}
                                </span>
                                {/* Level badge */}
                                <span style={{
                                    minWidth: 60, fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase',
                                    padding: '1px 6px', borderRadius: 8,
                                    background: s.bg, color: s.color, border: `1px solid ${s.border}`,
                                    flexShrink: 0, textAlign: 'center', marginTop: 1,
                                }}>
                                    {entry.level}
                                </span>
                                {/* Message */}
                                <span style={{ color: 'var(--text-primary)', flex: 1, wordBreak: 'break-word' }}>
                                    {entry.message}
                                </span>
                                {/* Context tags */}
                                <div style={{ display: 'flex', gap: 4, flexShrink: 0, marginTop: 1 }}>
                                    {entry.sample && (
                                        <span style={{ fontSize: '0.66rem', padding: '1px 5px', borderRadius: 6, background: 'var(--bg-secondary)', color: 'var(--text-muted)' }}>
                                            #{entry.sample}
                                        </span>
                                    )}
                                    {entry.db && (
                                        <span style={{ fontSize: '0.66rem', padding: '1px 5px', borderRadius: 6, background: 'var(--accent-primary-glow)', color: 'var(--accent-primary)' }}>
                                            {entry.db}
                                        </span>
                                    )}
                                    {entry.step && (
                                        <span style={{ fontSize: '0.66rem', padding: '1px 5px', borderRadius: 6, background: 'var(--accent-blue-glow)', color: 'var(--accent-blue)' }}>
                                            {entry.step}
                                        </span>
                                    )}
                                </div>
                            </div>
                        );
                    })}
                    <div ref={bottomRef} />
                </div>
            </div>

            <div style={{ marginTop: 8, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                {filtered.length} / {entries.length} entries shown &nbsp;·&nbsp; Polling every 1.2s when active
            </div>

            <style>{`
                @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }
            `}</style>
        </>
    );
}
