import { AlertCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import ChatInput from './components/ChatInput'
import ChatMessage from './components/ChatMessage'
import EvaluationView from './components/EvaluationView'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import SuggestedQuestions from './components/SuggestedQuestions'
import {
  fetchEvaluation,
  fetchHealth,
  resetConversation,
  sendChatMessage,
  streamChatMessage,
} from './services/api'

const CATEGORY_LABELS = {
  '': 'All Products',
  fixed_deposits_wealth: 'Fixed Deposits & Wealth',
  payments_upi: 'Payments & UPI',
  credit_cards: 'Credit Cards',
  savings_banking: 'Savings Accounts',
  personal_loans: 'Personal Loans',
  kyc_security: 'KYC & Security',
}

function makeSessionId() {
  return `sess_${Math.random().toString(36).slice(2, 10)}`
}

export default function App() {
  const [activeTab, setActiveTab] = useState('chat')
  const [health, setHealth] = useState(null)
  const [evalData, setEvalData] = useState(null)
  const [evalLoading, setEvalLoading] = useState(false)
  const [evalError, setEvalError] = useState('')

  const [conversationId, setConversationId] = useState(makeSessionId)
  const [selectedCategory, setSelectedCategory] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [messages, setMessages] = useState([])
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')
  const scrollRef = useRef(null)

  const refreshHealth = async () => {
    try {
      const data = await fetchHealth()
      setHealth(data)
    } catch {
      setHealth(null)
    }
  }

  const loadEvaluation = async () => {
    setEvalLoading(true)
    setEvalError('')
    try {
      const data = await fetchEvaluation()
      setEvalData(data)
    } catch (err) {
      setEvalError(err.message)
      setEvalData(null)
    } finally {
      setEvalLoading(false)
    }
  }

  useEffect(() => {
    refreshHealth()
  }, [])

  useEffect(() => {
    if (activeTab === 'eval' && !evalData && !evalLoading) {
      loadEvaluation()
    }
  }, [activeTab])

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages, isSending])

  const handleNewChat = async () => {
    const oldId = conversationId
    setMessages([])
    setError('')
    setConversationId(makeSessionId())
    resetConversation(oldId).catch(() => {})
  }

  const handleSend = async (question) => {
    setError('')
    const userMsg = { id: `u_${Date.now()}`, role: 'user', content: question }
    const botId = `a_${Date.now()}`
    const botPlaceholder = {
      id: botId,
      role: 'assistant',
      content: '',
      sources: [],
      abstained: false,
      rewrittenQuery: null,
      retrievalMode: null,
      confidence: null,
      cacheHit: false,
      latencyMs: null,
    }

    setMessages((prev) => [...prev, userMsg, botPlaceholder])
    setIsSending(true)

    const updateBot = (patch) => {
      setMessages((prev) =>
        prev.map((m) => (m.id === botId ? { ...m, ...(typeof patch === 'function' ? patch(m) : patch) } : m))
      )
    }

    try {
      let streamFailed = false
      try {
        await streamChatMessage(
          { question, conversationId, categoryFilter: selectedCategory },
          {
            onMeta: (meta) => {
              updateBot({
                sources: meta.sources || [],
                abstained: Boolean(meta.abstained),
                rewrittenQuery: meta.rewritten_query || null,
                retrievalMode: meta.retrieval_mode,
                confidence: meta.confidence,
                cacheHit: Boolean(meta.cache_hit),
              })
            },
            onDelta: (chunk) => {
              updateBot((m) => ({ content: (m.content || '') + chunk }))
            },
            onDone: (done) => {
              updateBot({ latencyMs: done.latency_ms })
            },
            onError: (detail) => {
              streamFailed = true
              throw new Error(detail)
            },
          }
        )
      } catch (streamErr) {
        if (streamFailed) throw streamErr
        // Fallback to standard POST /api/chat if streaming fails mid-flight
        const res = await sendChatMessage({
          question,
          conversationId,
          categoryFilter: selectedCategory,
        })
        updateBot({
          content: res.answer,
          sources: res.sources || [],
          abstained: Boolean(res.abstained),
          rewrittenQuery: res.rewritten_query || null,
          retrievalMode: res.retrieval_mode,
          confidence: res.confidence,
          cacheHit: Boolean(res.cache_hit),
          latencyMs: res.latency_ms,
        })
      }
      refreshHealth()
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== botId))
      setError(err.message || 'Unable to reach FinBase backend. Please try again.')
    } finally {
      setIsSending(false)
    }
  }

  return (
    <div className="app-shell">
      <Header
        activeTab={activeTab}
        onTabChange={setActiveTab}
        health={health}
        onNewChat={handleNewChat}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
      />

      <div className="workspace">
        {activeTab === 'chat' ? (
          <>
            <Sidebar
              selectedCategory={selectedCategory}
              onSelectCategory={setSelectedCategory}
              health={health}
              isOpen={sidebarOpen}
              onClose={() => setSidebarOpen(false)}
            />
            <main className="chat-panel">
              <div className="chat-scroll" ref={scrollRef}>
                <div className="chat-container">
                  {messages.length === 0 ? (
                    <SuggestedQuestions onSelect={handleSend} />
                  ) : (
                    messages.map((msg) => <ChatMessage key={msg.id} message={msg} />)
                  )}

                  {error && (
                    <div className="error-banner" role="alert">
                      <AlertCircle size={16} />
                      <span>{error}</span>
                    </div>
                  )}
                </div>
              </div>
              <ChatInput
                onSend={handleSend}
                disabled={isSending}
                selectedCategoryLabel={CATEGORY_LABELS[selectedCategory] || 'All Products'}
              />
            </main>
          </>
        ) : (
          <EvaluationView
            data={evalData}
            loading={evalLoading}
            error={evalError}
            onRefresh={loadEvaluation}
          />
        )}
      </div>
    </div>
  )
}
