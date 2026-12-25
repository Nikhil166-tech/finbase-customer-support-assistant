import { BarChart3, Menu, MessageSquare, RotateCcw } from 'lucide-react'

export default function Header({
  activeTab,
  onTabChange,
  health,
  onNewChat,
  onToggleSidebar,
}) {
  const isOnline = Boolean(health)

  return (
    <header className="app-header">
      <div className="header-left">
        <button
          className="icon-btn-mobile"
          onClick={onToggleSidebar}
          aria-label="Toggle product categories"
        >
          <Menu size={18} />
        </button>
        <div className="brand-mark">FB</div>
        <div className="brand-text">
          <h1>
            FinBase Support
            <span className={`status-pill ${isOnline ? '' : 'offline'}`}>
              <span className="status-dot" />
              {isOnline ? 'Online' : 'Offline'}
            </span>
          </h1>
          <p>Grounded financial policy assistant</p>
        </div>
      </div>

      <nav className="header-nav" aria-label="Workspace views">
        <button
          className={`nav-tab ${activeTab === 'chat' ? 'active' : ''}`}
          onClick={() => onTabChange('chat')}
        >
          <MessageSquare size={15} />
          <span>Chat</span>
        </button>
        <button
          className={`nav-tab ${activeTab === 'eval' ? 'active' : ''}`}
          onClick={() => onTabChange('eval')}
        >
          <BarChart3 size={15} />
          <span>Evaluation</span>
        </button>
      </nav>

      <div className="header-actions">
        {activeTab === 'chat' && (
          <button className="btn-outline" onClick={onNewChat} title="Start a new conversation">
            <RotateCcw size={14} />
            <span>New chat</span>
          </button>
        )}
      </div>
    </header>
  )
}
