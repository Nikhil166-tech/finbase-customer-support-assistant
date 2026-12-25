import { AlertCircle, RefreshCw } from 'lucide-react'
import { useState } from 'react'

function pct(val) {
  if (typeof val !== 'number') return '—'
  return `${(val * 100).toFixed(1)}%`
}

export default function EvaluationView({ data, loading, error, onRefresh }) {
  const [filterType, setFilterType] = useState('all')

  if (loading) {
    return (
      <div className="eval-scroll">
        <div className="eval-container">
          <div className="eval-card">Loading evaluation report…</div>
        </div>
      </div>
    )
  }

  if (error || !data || !data.available) {
    return (
      <div className="eval-scroll">
        <div className="eval-container">
          <div className="eval-card">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
              <AlertCircle size={18} color="#b45309" />
              <h3 style={{ margin: 0 }}>Evaluation results not generated yet</h3>
            </div>
            <p style={{ fontSize: 13, color: '#475569', margin: '0 0 12px' }}>
              {error ||
                'Run the evaluation script from backend/ to populate real retrieval and answer metrics.'}
            </p>
            <pre
              style={{
                background: '#f8fafc',
                border: '1px solid #e2e8f0',
                padding: 12,
                borderRadius: 8,
                fontSize: 12.5,
                overflowX: 'auto',
              }}
            >
              python -m app.evaluation.evaluate
            </pre>
            <button className="btn-outline" onClick={onRefresh} style={{ marginTop: 12 }}>
              <RefreshCw size={14} />
              <span>Retry</span>
            </button>
          </div>
        </div>
      </div>
    )
  }

  const summary = data.summary || {}
  const comparisons = data.config_comparison || []
  const details = data.results || []
  const types = ['all', ...Array.from(new Set(details.map((r) => r.type)))]
  const visible = filterType === 'all' ? details : details.filter((r) => r.type === filterType)

  return (
    <div className="eval-scroll">
      <div className="eval-container">
        <div className="eval-header-card">
          <div>
            <h2>RAG Pipeline Evaluation Report</h2>
            <p>
              Mode: <strong>{data.mode}</strong> · Dataset: {data.total_questions} curated
              questions across 6 PDFs · Run at {data.generated_at}
            </p>
          </div>
          <button className="btn-outline" onClick={onRefresh}>
            <RefreshCw size={14} />
            <span>Refresh</span>
          </button>
        </div>

        <div className="metrics-grid">
          <div className="metric-card">
            <div className="metric-label">Hit Rate@{data.top_k}</div>
            <div className="metric-value">{pct(summary.hit_rate_at_k)}</div>
            <div className="metric-sub">Answerable queries finding target PDF</div>
          </div>
          <div className="metric-card">
            <div className="metric-label">Precision@{data.top_k}</div>
            <div className="metric-value">{pct(summary.precision_at_k)}</div>
            <div className="metric-sub">Relevant chunks among retrieved</div>
          </div>
          <div className="metric-card">
            <div className="metric-label">Recall@{data.top_k}</div>
            <div className="metric-value">{pct(summary.recall_at_k)}</div>
            <div className="metric-sub">Expected docs retrieved</div>
          </div>
          <div className="metric-card">
            <div className="metric-label">MRR</div>
            <div className="metric-value">
              {typeof summary.mrr === 'number' ? summary.mrr.toFixed(3) : '—'}
            </div>
            <div className="metric-sub">Mean reciprocal rank</div>
          </div>
          <div className="metric-card">
            <div className="metric-label">Key Fact Match</div>
            <div className="metric-value">{pct(summary.answer_keyword_accuracy)}</div>
            <div className="metric-sub">
              {data.llm_evaluated ? 'Generated answers' : 'Retrieved context check'}
            </div>
          </div>
          <div className="metric-card">
            <div className="metric-label">Abstention</div>
            <div className="metric-value">{pct(summary.abstention_accuracy)}</div>
            <div className="metric-sub">Unsupported queries rejected</div>
          </div>
        </div>

        {comparisons.length > 0 && (
          <div className="eval-card">
            <h3>Configuration Comparison</h3>
            <div className="table-wrap">
              <table className="eval-table">
                <thead>
                  <tr>
                    <th>Configuration</th>
                    <th>Top-K</th>
                    <th>Hit Rate@K</th>
                    <th>Precision@K</th>
                    <th>Recall@K</th>
                    <th>MRR</th>
                    <th>Abstention</th>
                  </tr>
                </thead>
                <tbody>
                  {comparisons.map((row) => (
                    <tr key={row.name}>
                      <td>
                        <strong>{row.name}</strong>
                      </td>
                      <td>{row.top_k}</td>
                      <td>{pct(row.hit_rate_at_k)}</td>
                      <td>{pct(row.precision_at_k)}</td>
                      <td>{pct(row.recall_at_k)}</td>
                      <td>{typeof row.mrr === 'number' ? row.mrr.toFixed(3) : '—'}</td>
                      <td>{pct(row.abstention_accuracy)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div className="eval-card">
          <h3>Question-Level Results ({visible.length})</h3>
          <div className="filter-row">
            {types.map((t) => (
              <button
                key={t}
                className={`filter-chip ${filterType === t ? 'active' : ''}`}
                onClick={() => setFilterType(t)}
              >
                {t}
              </button>
            ))}
          </div>
          <div className="table-wrap">
            <table className="eval-table">
              <thead>
                <tr>
                  <th>Question</th>
                  <th>Type</th>
                  <th>Expected Source</th>
                  <th>Retrieved Top Sources</th>
                  <th>Key Facts</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((r) => (
                  <tr key={r.id}>
                    <td>{r.question}</td>
                    <td>{r.type}</td>
                    <td>{r.expected_sources?.join(', ') || 'None (abstain)'}</td>
                    <td>{r.retrieved_sources?.slice(0, 3).join(', ') || '—'}</td>
                    <td>
                      {r.type === 'unanswerable'
                        ? r.abstained
                          ? 'Abstained'
                          : 'Did not abstain'
                        : `${r.matched_facts?.length ?? 0}/${r.expected_facts?.length ?? 0}`}
                    </td>
                    <td>
                      <span className={r.passed ? 'pill-pass' : 'pill-fail'}>
                        {r.passed ? 'Pass' : 'Fail'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
