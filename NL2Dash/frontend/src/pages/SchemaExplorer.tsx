import { useState, useEffect } from 'react';
import { Database, ChevronRight, Table } from 'lucide-react';
import { api } from '../api/client';

export default function SchemaExplorer() {
  const [databases, setDatabases] = useState<any[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [schema, setSchema] = useState<any>(null);
  const [sampleData, setSampleData] = useState<any>(null);
  const [sampleTable, setSampleTable] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listDatabases().then(dbs => { setDatabases(dbs); setLoading(false); }).catch(() => setLoading(false));
  }, []);

  const selectDb = async (dbId: string) => {
    setSelected(dbId); setSampleData(null); setSampleTable('');
    try { const s = await api.getSchema(dbId); setSchema(s); } catch { setSchema(null); }
  };

  const loadSample = async (tableName: string) => {
    if (!selected) return;
    setSampleTable(tableName);
    try { const data = await api.getSampleData(selected, tableName); setSampleData(data); } catch { setSampleData(null); }
  };

  if (loading) return <div className="loading-state"><div className="spinner" /><p>Loading databases...</p></div>;

  return (
    <>
      <div className="page-header">
        <h1>Schema Explorer</h1>
        <p>Browse databases, inspect tables, columns, foreign keys, and sample data</p>
      </div>

      {!selected ? (
        <div className="schema-db-list">
          {databases.map(db => (
            <div key={db.db_id} className="schema-db-card" onClick={() => selectDb(db.db_id)}>
              <div className="schema-db-name"><Database size={16} style={{ color: 'var(--nl2d-teal)', marginRight: 8 }} />{db.db_id}</div>
              <div className="schema-db-stats">
                <span>{db.table_count || '?'} tables</span>
                <span>{db.column_count || '?'} columns</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <>
          <div style={{ marginBottom: 16 }}>
            <button className="btn btn-secondary btn-sm" onClick={() => { setSelected(null); setSchema(null); }}>
              ← All Databases
            </button>
            <span style={{ marginLeft: 12, fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: '1.1rem' }}>
              {selected}
            </span>
          </div>

          {schema && (
            <div className="grid-2">
              {/* Tables List */}
              <div className="card">
                <div className="card-header"><span className="card-title">Tables</span></div>
                {schema.tables?.map((t: any) => (
                  <div key={t.name || t.table_name} onClick={() => loadSample(t.original_name || t.table_name || t.name)}
                    style={{
                      padding: '10px 14px', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                      borderBottom: '1px solid var(--border-subtle)', transition: 'background var(--transition-fast)',
                      background: sampleTable === (t.original_name || t.table_name || t.name) ? 'var(--accent-primary-glow)' : 'transparent',
                    }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <Table size={14} style={{ color: 'var(--nl2d-teal)' }} />
                      <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{t.name || t.table_name}</span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{t.columns?.length || 0} cols</span>
                      <ChevronRight size={14} style={{ color: 'var(--text-muted)' }} />
                    </div>
                  </div>
                ))}
              </div>

              {/* Columns & Sample Data */}
              <div>
                {sampleTable && schema.tables && (
                  <div className="card" style={{ marginBottom: 16 }}>
                    <div className="card-header"><span className="card-title">Columns — {sampleTable}</span></div>
                    <table className="data-table">
                      <thead><tr><th>Column</th><th>Type</th></tr></thead>
                      <tbody>
                        {schema.tables.find((t: any) => (t.original_name || t.table_name || t.name) === sampleTable)?.columns?.map((c: any, i: number) => (
                          <tr key={i}>
                            <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}>{c.name || c.column_name}</td>
                            <td><span className="badge moderate">{c.type || c.column_type || 'TEXT'}</span></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {sampleData && (
                  <div className="card">
                    <div className="card-header"><span className="card-title">Sample Data</span></div>
                    <div style={{ overflowX: 'auto', maxHeight: 300 }}>
                      <table className="data-table">
                        <thead><tr>{sampleData.columns?.map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
                        <tbody>
                          {sampleData.rows?.slice(0, 10).map((row: any[], i: number) => (
                            <tr key={i}>{row.map((cell, j) => (
                              <td key={j} style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                {String(cell ?? 'NULL')}
                              </td>
                            ))}</tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {!sampleTable && (
                  <div className="card">
                    <div className="loading-state" style={{ padding: 40 }}>
                      <Database size={40} style={{ color: 'var(--text-muted)' }} />
                      <p>Select a table to view columns and sample data</p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </>
  );
}
