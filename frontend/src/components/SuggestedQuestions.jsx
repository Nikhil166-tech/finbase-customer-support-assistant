import { ShieldCheck } from 'lucide-react'

export default function SuggestedQuestions({ category, onSelect }) {
  return (
    <div className="welcome">
      <div className="welcome-badge">
        <ShieldCheck size={14} />
        <span>Grounded in {category.sourceLabel}</span>
      </div>
      <h2>{category.headline}</h2>
      <p>{category.description}</p>

      <div className="suggestions-grid">
        {category.suggestions.map((item) => (
          <button
            key={item.text}
            className="suggestion-card"
            onClick={() => onSelect(item.text)}
          >
            <span className={`suggestion-tag ${item.unsupported ? 'unsupported' : ''}`}>
              {item.tag}
            </span>
            <span className="suggestion-text">{item.text}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
