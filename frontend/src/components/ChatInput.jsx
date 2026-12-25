import { Send } from 'lucide-react'
import { useState } from 'react'

export default function ChatInput({ onSend, disabled, selectedCategoryLabel }) {
  const [value, setValue] = useState('')

  const submit = () => {
    const trimmed = value.trim()
    if (!trimmed || disabled) return
    onSend(trimmed)
    setValue('')
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  return (
    <div className="input-bar">
      <div className="input-inner">
        <div className="input-box">
          <textarea
            rows={1}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about FinBase policies, fees, rates, or KYC..."
            disabled={disabled}
            aria-label="Ask a financial support question"
          />
          <button
            className="send-btn"
            onClick={submit}
            disabled={disabled || !value.trim()}
            aria-label="Send question"
          >
            <Send size={16} />
          </button>
        </div>
        <div className="input-hint">
          <span>Scope: {selectedCategoryLabel}</span>
          <span>Enter to send · Shift+Enter for newline</span>
        </div>
      </div>
    </div>
  )
}
