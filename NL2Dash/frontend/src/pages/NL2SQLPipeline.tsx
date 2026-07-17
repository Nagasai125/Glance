import { 
  Database, GitBranch, Terminal, ShieldCheck, CheckCircle2, 
  Workflow, Cpu, Network, ArrowRight 
} from 'lucide-react';

const PIPELINE_STEPS = [
  {
    title: 'Schema Linking (Vector Search)',
    icon: Database,
    color: '#00676F',
    description: 'Embeds table and column schemas to retrieve the most semantically relevant elements for the natural language query. Limits context window to necessary tables only.'
  },
  {
    title: 'Foreign Key (FK) Expansion',
    icon: Network,
    color: '#007E88',
    description: 'Traces 1-hop and 2-hop foreign key relationships from the linked tables to ensure necessary join paths are available for generating complex SQL queries.'
  },
  {
    title: 'Few-Shot Example Retrieval',
    icon: GitBranch,
    color: '#059669',
    description: 'Searches historical ground-truth pairs (NL Query + Expected SQL) matching the difficulty and structure of the requested command, to provide context hints.'
  },
  {
    title: 'Structured AST Generation',
    icon: Workflow,
    color: '#D97706',
    description: 'Instead of directly predicting a SQL string, the LLM first predicts an Abstract Syntax Tree (AST), breaking the query down into INTENT, TABLES, JOINS, FILTERS, and GROUPING elements.'
  },
  {
    title: 'AST Validation & Repair',
    icon: ShieldCheck,
    color: '#DC2626',
    description: 'Validates every AST component strictly against the retrieved schema. If an invalid column or incorrect join path is found, a targeted repair prompt is triggered.'
  },
  {
    title: 'Multi-Candidate SQL Assembly',
    icon: Cpu,
    color: '#7C3AED',
    description: 'Generates final SQL queries using 3 different strategies/temperatures (e.g. 0.0, 0.3, 0.7) to generate diverse candidate paths for execution.'
  },
  {
    title: 'Execution & Consensus Ranking',
    icon: Terminal,
    color: '#8B5CF6',
    description: 'Executes all 3 candidates on the actual database. The results are compared, and the query yielding the majority consensus result set is selected.'
  },
  {
    title: 'Self-Correction Loop',
    icon: CheckCircle2,
    color: '#10B981',
    description: 'If all candidate executions fail (e.g. runtime syntax error), the error message is fed back into the agent to refine the SQL up to a maximum of 3 times.'
  }
];

export default function NL2SQLPipeline() {
  return (
    <>
      <div className="page-header" style={{ marginBottom: 40, textAlign: 'center' }}>
        <h1 style={{ fontSize: '2.5rem', marginBottom: 12 }}>NL2SQL Agent Pipeline</h1>
        <p style={{ fontSize: '1.1rem', maxWidth: 800, margin: '0 auto' }}>
          Explore the internal architecture dictating how natural language inquiries are decomposed, validated, and translated into robust SQL execution paths based on the multi-agent BIRD-bench system.
        </p>
      </div>

      <div style={{ maxWidth: 800, margin: '0 auto', position: 'relative' }}>
        {/* Connection Line */}
        <div style={{ position: 'absolute', left: 35, top: 40, bottom: 40, width: 2, background: 'var(--border-subtle)', zIndex: 0 }} />
        
        {PIPELINE_STEPS.map((step, idx) => (
          <div key={idx} className="fade-in" style={{ display: 'flex', gap: 24, marginBottom: 32, position: 'relative', zIndex: 1, animationDelay: `${idx * 0.1}s` }}>
            <div style={{ flexShrink: 0, width: 72, height: 72, borderRadius: '50%', background: 'var(--bg-card)', border: `3px solid ${step.color}`, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: 'var(--shadow-md)', color: step.color }}>
              <step.icon size={32} />
            </div>
            
            <div className="card" style={{ flex: 1, padding: '24px 32px', position: 'relative' }}>
              {/* Arrow pointer */}
              <div style={{ position: 'absolute', left: -8, top: 28, width: 16, height: 16, background: 'var(--bg-card)', borderLeft: '1px solid var(--border-subtle)', borderBottom: '1px solid var(--border-subtle)', transform: 'rotate(45deg)' }} />
              
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 12 }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 800, color: step.color, background: `${step.color}15`, padding: '4px 10px', borderRadius: 12 }}>
                  Phase 0{idx + 1}
                </span>
                <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0 }}>{step.title}</h2>
              </div>
              
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem', lineHeight: 1.6, margin: 0 }}>
                {step.description}
              </p>
            </div>
          </div>
        ))}
      </div>
      
      <div style={{ textAlign: 'center', marginTop: 40 }}>
        <button className="btn btn-primary" onClick={() => window.location.href = '/query'} style={{ padding: '14px 28px', fontSize: '1.05rem' }}>
          Try the Query Agent <ArrowRight size={18} />
        </button>
      </div>
    </>
  );
}
