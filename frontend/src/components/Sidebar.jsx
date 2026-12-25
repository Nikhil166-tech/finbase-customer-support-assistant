import {
  CreditCard,
  Database,
  Landmark,
  Layers,
  PiggyBank,
  ShieldCheck,
  Smartphone,
  Wallet,
} from 'lucide-react'
import { CATEGORIES } from '../data/categories'

const ICON_BY_ID = {
  '': Layers,
  fixed_deposits_wealth: PiggyBank,
  payments_upi: Smartphone,
  credit_cards: CreditCard,
  savings_banking: Landmark,
  personal_loans: Wallet,
  kyc_security: ShieldCheck,
}

export default function Sidebar({
  selectedCategory,
  onSelectCategory,
  messageCounts,
  health,
  isOpen,
  onClose,
}) {
  return (
    <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
      <div>
        <div className="sidebar-section-title">Product Workspaces</div>
        <div className="category-list">
          {CATEGORIES.map(({ id, label }) => {
            const Icon = ICON_BY_ID[id] || Layers
            const count = messageCounts?.[id] || 0
            return (
              <button
                key={id || 'all'}
                className={`category-btn ${selectedCategory === id ? 'active' : ''}`}
                onClick={() => {
                  onSelectCategory(id)
                  onClose?.()
                }}
              >
                <Icon size={16} />
                <span className="category-btn-label">{label}</span>
                {count > 0 && (
                  <span className="cat-badge" title={`${count} messages in this chat`}>
                    {count}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </div>

      <div className="kb-card">
        <div className="kb-card-title">
          <Database size={14} />
          <span>Index Status</span>
        </div>
        {health ? (
          <>
            <div className="kb-row">
              <span>Documents</span>
              <strong>{health.indexed_documents} PDFs</strong>
            </div>
            <div className="kb-row">
              <span>Chunks</span>
              <strong>{health.indexed_chunks}</strong>
            </div>
            <div className="kb-row">
              <span>Retrieval</span>
              <strong>{health.retrieval_mode}</strong>
            </div>
            <div className="kb-row">
              <span>LLM</span>
              <strong>{health.llm_model}</strong>
            </div>
            <div className="kb-row">
              <span>Cache hits</span>
              <strong>
                {health.cache_stats?.hits ?? 0} /{' '}
                {(health.cache_stats?.hits ?? 0) + (health.cache_stats?.misses ?? 0)}
              </strong>
            </div>
            {!health.gemini_configured && (
              <div className="kb-warn">
                GEMINI_API_KEY is not set. Add it in <code>backend/.env</code> to enable dense
                embeddings and Gemini answers.
              </div>
            )}
          </>
        ) : (
          <div className="kb-row">
            <span>Backend unreachable</span>
          </div>
        )}
      </div>
    </aside>
  )
}
