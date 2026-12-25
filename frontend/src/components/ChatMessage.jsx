import { AlertTriangle, Clock, CornerDownRight, Zap } from 'lucide-react'
import SourceReferences from './SourceReferences'

function renderInline(text) {
  // Handle **bold** and `code` cleanly without bringing in a heavy markdown dependency.
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={i}>{part.slice(2, -2)}</strong>
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={i}>{part.slice(1, -1)}</code>
    }
    return part
  })
}

function FormattedAnswer({ text }) {
  const lines = (text || '').split('\n')
  const blocks = []
  let listItems = []

  const flushList = () => {
    if (listItems.length > 0) {
      blocks.push(
        <ul key={`ul-${blocks.length}`}>
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      )
      listItems = []
    }
  }

  for (const raw of lines) {
    const line = raw.trim()
    if (!line) {
      flushList()
      continue
    }
    if (/^[-*•]\s+/.test(line)) {
      listItems.push(line.replace(/^[-*•]\s+/, ''))
    } else if (/^\d+\.\s+/.test(line)) {
      listItems.push(line.replace(/^\d+\.\s+/, ''))
    } else {
      flushList()
      blocks.push(<p key={`p-${blocks.length}`}>{renderInline(line)}</p>)
    }
  }
  flushList()

  return <div className="msg-content">{blocks}</div>
}

export default function ChatMessage({ message }) {
  if (message.role === 'user') {
    return (
      <div className="msg-row user">
        <div className="msg-bubble-wrap">
          <div className="msg-bubble user">{message.content}</div>
        </div>
      </div>
    )
  }

  return (
    <div className="msg-row assistant">
      <div className="avatar assistant">FB</div>
      <div className="msg-bubble-wrap">
        {message.rewrittenQuery && (
          <div className="rewritten-chip" title="Follow-up rewritten for standalone retrieval">
            <CornerDownRight size={12} />
            <span>Searched as: “{message.rewrittenQuery}”</span>
          </div>
        )}

        <div className={`msg-bubble assistant ${message.abstained ? 'abstained' : ''}`}>
          {message.abstained && (
            <div className="abstain-header">
              <AlertTriangle size={14} />
              <span>Not available in the knowledge base</span>
            </div>
          )}

          {message.content ? (
            <FormattedAnswer text={message.content} />
          ) : (
            <div className="typing-dots" aria-label="Thinking">
              <span />
              <span />
              <span />
            </div>
          )}
        </div>

        <SourceReferences sources={message.sources} />

        {(message.latencyMs != null || message.retrievalMode) && (
          <div className="msg-meta">
            {message.retrievalMode && (
              <span className="meta-badge">{message.retrievalMode} retrieval</span>
            )}
            {typeof message.confidence === 'number' && !message.abstained && (
              <span className="meta-badge">
                confidence {Math.round(message.confidence * 100)}%
              </span>
            )}
            {message.cacheHit && (
              <span className="meta-badge cached">
                <Zap size={11} />
                cached
              </span>
            )}
            {message.latencyMs != null && (
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                <Clock size={11} />
                {Math.round(message.latencyMs)} ms
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
