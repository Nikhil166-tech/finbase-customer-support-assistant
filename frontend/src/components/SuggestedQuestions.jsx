import { ShieldCheck } from 'lucide-react'

const SUGGESTIONS = [
  {
    tag: 'Fixed Deposits',
    text: 'What is the minimum fixed deposit amount and senior citizen FD rate?',
  },
  {
    tag: 'Payments & UPI',
    text: 'When will a failed UPI transaction be reversed and what is the limit after a PIN reset?',
  },
  {
    tag: 'Credit Cards',
    text: 'What are the annual fee and cashback benefits of the FinBase Neo Credit Card?',
  },
  {
    tag: 'Personal Loans',
    text: 'What is the foreclosure charge if I close my personal loan within 18 months?',
  },
  {
    tag: 'KYC & Security',
    text: 'What documents are required for Video KYC?',
  },
  {
    tag: 'Abstention Test',
    text: 'Does FinBase provide a home loan with a 30-year tenure?',
    unsupported: true,
  },
]

export default function SuggestedQuestions({ onSelect }) {
  return (
    <div className="welcome">
      <div className="welcome-badge">
        <ShieldCheck size={14} />
        <span>Answers strictly grounded in FinBase policy PDFs</span>
      </div>
      <h2>How can we help you today?</h2>
      <p>
        Ask about Fixed Deposits, UPI settlements, Credit Cards, Savings Accounts, Personal Loans,
        or KYC compliance. Every answer includes verifiable document citations.
      </p>

      <div className="suggestions-grid">
        {SUGGESTIONS.map((item) => (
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
