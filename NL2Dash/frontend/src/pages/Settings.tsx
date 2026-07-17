import { useState, useEffect, useRef } from 'react';
import { Save, Zap, Check, AlertCircle, RefreshCw } from 'lucide-react';
import { api } from '../api/client';

const PROVIDER_ICONS: Record<string, string> = { openai: '🤖', gemini: '✨', groq: '⚡', anthropic: '🧠' };

export default function Settings() {
    const [providers, setProviders] = useState<any[]>([]);
    const [provider, setProvider] = useState('openai');
    const [modelName, setModelName] = useState('gpt-4o');
    const [apiKey, setApiKey] = useState('');
    const [models, setModels] = useState<string[]>([]);
    const [loadingModels, setLoadingModels] = useState(false);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [testing, setTesting] = useState(false);
    const [testResult, setTestResult] = useState<any>(null);
    const [saveMsg, setSaveMsg] = useState('');

    const isInitialLoad = useRef(true);
    const savedModelRef = useRef('');

    useEffect(() => {
        Promise.all([
            api.getConfig().catch(() => null),
            api.getProviders().catch(() => ({ providers: [] })),
        ]).then(([c, p]) => {
            if (c) {
                setProvider(c.model_provider || c.provider || 'openai');
                setModelName(c.model_name);
                savedModelRef.current = c.model_name;
            }
            if (p) {
                // Determine if backend returns `providers` as array directly, or inside `{providers: []}`
                const provList = Array.isArray(p) ? p : Array.isArray(p.providers) ? p.providers : Object.keys(p).map(k => ({id: p[k], name: p[k]}));
                
                // Normalizing to have string array or object array with `id`, `name`, `api_key_set`, etc.
                if (provList.length > 0 && typeof provList[0] === 'string') {
                    setProviders(provList.map((str: string) => ({ id: str, name: str.charAt(0).toUpperCase() + str.slice(1), api_key_set: false })));
                } else {
                    setProviders(provList);
                }
            }
            setLoading(false);
        });
    }, []);

    // Fetch models when provider changes
    useEffect(() => {
        if (!provider || loading) return;
        setLoadingModels(true);
        api.getModels(provider).then((data: any) => {
            const modelList = Array.isArray(data) ? data : data.models || [];
            setModels(modelList);

            if (isInitialLoad.current) {
                isInitialLoad.current = false;
                if (modelList.length > 0 && savedModelRef.current && modelList.includes(savedModelRef.current)) {
                    setModelName(savedModelRef.current);
                } else if (modelList.length > 0) {
                    setModelName(modelList[0]);
                }
            } else {
                if (modelList.length > 0) {
                    setModelName(modelList[0]);
                }
            }
            setLoadingModels(false);
        }).catch(() => setLoadingModels(false));
    }, [provider, loading]);

    const refreshModels = () => {
        setLoadingModels(true);
        api.getModels(provider).then((data: any) => {
            const modelList = Array.isArray(data) ? data : data.models || [];
            setModels(modelList);
            setLoadingModels(false);
        }).catch(() => setLoadingModels(false));
    };

    const handleSave = async () => {
        setSaving(true);
        setSaveMsg('');
        try {
            await api.updateConfig({ provider, model_name: modelName, api_key: apiKey || undefined });
            savedModelRef.current = modelName;
            setSaveMsg('Configuration saved successfully!');
            setApiKey('');
            
            api.getProviders().then((p: any) => {
                const provList = Array.isArray(p) ? p : p.providers || [];
                if (provList.length > 0 && typeof provList[0] !== 'string') {
                    setProviders(provList);
                }
            });
        } catch (err: any) {
            setSaveMsg(`Error: ${err.message}`);
        }
        setSaving(false);
    };

    const handleTest = async () => {
        setTesting(true);
        setTestResult(null);
        try {
            const result = await api.testConnection();
            setTestResult(result);
        } catch (err: any) {
            setTestResult({ success: false, error: err.message });
        }
        setTesting(false);
    };

    if (loading) return <div className="loading-state"><div className="spinner" /><p>Loading settings...</p></div>;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
            <div className="page-header" style={{ textAlign: 'center', width: '100%', maxWidth: 640 }}>
                <h1 style={{ justifyContent: 'center' }}>Settings</h1>
                <p>Configure LLM provider, model, and API keys limitlessly</p>
            </div>

            <div style={{ maxWidth: 640, width: '100%' }}>
                <div className="card" style={{ marginBottom: 20 }}>
                    <div className="card-header"><span className="card-title">LLM Provider</span></div>

                    {/* Provider Buttons */}
                    <div className="input-group">
                        <label>Provider</label>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 8 }}>
                            {providers.map(p => (
                                <button key={p.id || p} onClick={() => setProvider(p.id || p)}
                                    type="button"
                                    className={`btn ${(provider === p.id || provider === p) ? 'btn-primary' : 'btn-secondary'}`}
                                    style={{ justifyContent: 'center', position: 'relative', padding: '12px 8px', flexDirection: 'column', gap: 4 }}>
                                    <span style={{ fontSize: '1.2rem' }}>{PROVIDER_ICONS[p.id || p] || '🔧'}</span>
                                    <span style={{ fontSize: '0.8rem' }}>{p.name || p}</span>
                                    {p.api_key_set && (
                                        <span style={{
                                            position: 'absolute', top: 4, right: 4, width: 8, height: 8,
                                            borderRadius: '50%', background: 'var(--accent-emerald)',
                                        }} title="API key configured" />
                                    )}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Model Selector */}
                    <div className="input-group">
                        <label style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                            <span>Model</span>
                            <button type="button" onClick={refreshModels} className="btn btn-secondary btn-sm"
                                style={{ padding: '2px 8px', fontSize: '0.7rem' }} disabled={loadingModels}>
                                <RefreshCw size={12} style={{ animation: loadingModels ? 'spin 1s linear infinite' : 'none' }} />
                                Refresh
                            </button>
                        </label>
                        {loadingModels ? (
                            <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 0', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                                <div className="spinner" /> Fetching models from {provider}...
                            </div>
                        ) : (
                            <select className="input-field" value={modelName} onChange={e => setModelName(e.target.value)}>
                                {models.length > 0 ? (
                                    models.map(m => <option key={m} value={m}>{m}</option>)
                                ) : (
                                    <option value="">No models available — set API key first</option>
                                )}
                            </select>
                        )}
                        {models.length > 0 && (
                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: 4 }}>
                                {models.length} models available from {provider}
                            </div>
                        )}
                    </div>

                    {/* API Key */}
                    <div className="input-group">
                        <label>
                            API Key for {provider.charAt(0).toUpperCase() + provider.slice(1)}
                            {providers.find(p => (p.id === provider || p === provider))?.api_key_set && (
                                <span style={{ color: 'var(--accent-emerald)', fontSize: '0.7rem', marginLeft: 8 }}>● configured</span>
                            )}
                        </label>
                        <input type="password" className="input-field" value={apiKey} onChange={e => setApiKey(e.target.value)}
                            placeholder={providers.find(p => (p.id === provider || p === provider))?.api_key_set
                                ? '••••••••••• (leave blank to keep current)'
                                : `Enter ${provider} API key`} />
                    </div>

                    {/* Actions */}
                    <div style={{ display: 'flex', gap: 10, marginTop: 4 }}>
                        <button type="button" className="btn btn-primary" onClick={handleSave} disabled={saving}>
                            {saving ? <><div className="spinner" /> Saving...</> : <><Save size={16} /> Save Configuration</>}
                        </button>
                        <button type="button" className="btn btn-secondary" onClick={handleTest} disabled={testing}>
                            {testing ? <><div className="spinner" /> Testing...</> : <><Zap size={16} /> Test Connection</>}
                        </button>
                    </div>

                    {saveMsg && (
                        <div style={{
                            marginTop: 12, padding: 10, borderRadius: 'var(--radius-sm)', fontSize: '0.85rem',
                            background: saveMsg.startsWith('Error') ? 'var(--accent-red-glow)' : 'var(--accent-emerald-glow)',
                            color: saveMsg.startsWith('Error') ? 'var(--accent-red)' : 'var(--accent-emerald)',
                            display: 'flex', alignItems: 'center', gap: 6,
                        }}>
                            {saveMsg.startsWith('Error') ? <AlertCircle size={14} /> : <Check size={14} />}
                            {saveMsg}
                        </div>
                    )}
                </div>

                {/* Test Result */}
                {testResult && (
                    <div className="card" style={{ marginBottom: 20 }}>
                        <div className="card-header">
                            <span className="card-title">Connection Test</span>
                            <span className={`badge ${testResult.success ? 'success' : 'error'}`}>
                                {testResult.success ? 'Connected' : 'Failed'}
                            </span>
                        </div>
                        <div className="code-block" style={{ fontSize: '0.8rem' }}>
                            {JSON.stringify(testResult, null, 2)}
                        </div>
                    </div>
                )}

                {/* Provider Status */}
                <div className="card" style={{ marginBottom: 20 }}>
                    <div className="card-header"><span className="card-title">Provider Status</span></div>
                    <table className="data-table">
                        <thead><tr><th>Provider</th><th>API Key</th><th>Status</th></tr></thead>
                        <tbody>
                            {providers.map(p => (
                                <tr key={p.id || p}>
                                    <td style={{ fontWeight: 600 }}>{PROVIDER_ICONS[p.id || p]} {p.name || p}</td>
                                    <td><span className={`badge ${p.api_key_set ? 'success' : 'error'}`}>
                                        {p.api_key_set ? 'Configured' : 'Not Set'}
                                    </span></td>
                                    <td>{p.active || provider === (p.id||p) ? <span className="badge success">Active</span> : '—'}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>

                {/* About */}
                <div className="card">
                    <div className="card-header"><span className="card-title">System Status</span></div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.8 }}>
                        <p><strong>Glance Orchestrator Platform</strong></p>
                        <p>Fully autonomous multi-agent intelligence pipeline running over standard SQLite schemas.</p>
                        <p style={{ marginTop: 8 }}>
                            <strong>Supported Providers:</strong> OpenAI, Google Gemini, Groq, Anthropic
                        </p>
                    </div>
                </div>
            </div>
        </div>
    );
}
