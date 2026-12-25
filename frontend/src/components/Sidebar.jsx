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

const CATEGORIES = [
  { id: '', label: 'All Products', icon: Layers },
  { id: 'fixed_deposits_wealth', label: 'Fixed Deposits', icon: PiggyBank },
  { id: 'payments_upi', label: 'Payments & UPI', icon: Smartphone },
  { id: 'credit_cards', label: 'Credit Cards', icon: CreditCard },
  { id: 'savings_banking', label: 'Savings Accounts', icon: Landmark },
  { id: 'personal_loans', label: 'Personal Loans', icon: Wallet },
  { id: 'kyc_security', label: 'KYC & Security', icon: ShieldCheck },
]

export default function Sidebar({
  selectedCategory,
  onSelectCategory,
  health,
  isOpen,
  onClose,
}) {
  return (
    <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
      <div>
        <div className="sidebar-section-title">Knowledge Base Scope</div>
        <div className="category-list">
          {CATEGORIES.map(({ id, label, icon: Icon }) => (
            <button
              key={id || 'all'}
              className={`category-btn ${selectedCategory === id ? 'active' : ''}`}
              onClick={() => {
                onSelectCategory(id)
                onClose?.()
              }}
            >
              <Icon size={16} />
              <span>{label}</span>
            </button>
          ))}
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
