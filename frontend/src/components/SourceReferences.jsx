import { ChevronDown, ChevronRight, FileText } from 'lucide-react'
import { useState } from 'react'

export default function SourceReferences({ sources }) {
  const [expanded, setExpanded] = useState(false)

  if (!sources || sources.length === 0) return null

  return (
    <div className="sources-wrap">
      <button className="sources-toggle" onClick={() => setExpanded((prev) => !prev)}>
        {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <span>
          Sources ({sources.length} retrieved {sources.length === 1 ? 'chunk' : 'chunks'})
        </span>
      </button>

      {expanded && (
        <div className="sources-list">
          {sources.map((src, idx) => {
            const pct = Math.max(0, Math.min(100, Math.round((src.relevance_score || 0) * 100)))
            return (
              <div className="source-card" key={`${src.document}-${src.page}-${idx}`}>
                <div className="source-head">
                  <span className="source-file">
                    <FileText size={13} />
                    {src.document}
                  </span>
                  <span className="source-page">Page {src.page}</span>
                </div>
                <div className="source-section">{src.section}</div>
                {src.policy_ref && <div className="source-ref">Ref: {src.policy_ref}</div>}
                <p className="source-excerpt">{src.excerpt}</p>
                <div className="score-row">
                  <span className={`channel-pill ${src.retrieval_channel === 'hybrid' ? 'hybrid' : ''}`}>
                    {src.retrieval_channel}
                  </span>
                  <div className="score-bar-track" title={`Relevance score: ${pct}%`}>
                    <div className="score-bar-fill" style={{ width: `${pct}%` }} />
                  </div>
                  <span className="source-page">{pct}%</span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
