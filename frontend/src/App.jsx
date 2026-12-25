import { AlertCircle, FileText } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import ChatInput from './components/ChatInput'
import ChatMessage from './components/ChatMessage'
import EvaluationView from './components/EvaluationView'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import SuggestedQuestions from './components/SuggestedQuestions'
import { CATEGORIES, CATEGORY_BY_ID } from './data/categories'
import {
  fetchEvaluation,
  fetchHealth,
  resetConversation,
  sendChatMessage,
  streamChatMessage,
} from './services/api'

function makeSessionId(categoryId) {
  const prefix = categoryId || 'all'
  return `sess_${prefix}_${Math.random().toString(36).slice(2, 9)}`
}

function createInitialSessions() {
  return Object.fromEntries(
    CATEGORIES.map((cat) => [
      cat.id,
      {
        conversationId: makeSessionId(cat.id),
        messages: [],
        error: '',
      },
    ])
  )
}

export default function App() {
  const [activeTab, setActiveTab] = useState('chat')
  const [health, setHealth] = useState(null)
  const [evalData, setEvalData] = useState(null)
  const [evalLoading, setEvalLoading] = useState(false)
  const [evalError, setEvalError] = useState('')

  const [selectedCategory, setSelectedCategory] = useState('')
  const [sessionsByCategory, setSessionsByCategory] = useState(createInitialSessions)
  const [sendingByCategory, setSendingByCategory] = useState({})
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const scrollRef = useRef(null)

  const activeCategory = CATEGORY_BY_ID[selectedCategory] || CATEGORIES[0]
  const activeSession = sessionsByCategory[selectedCategory]
  const isSending = Boolean(sendingByCategory[selectedCategory])

  const messageCounts = useMemo(() => {
    const counts = {}
    for (const cat of CATEGORIES) {
      counts[cat.id] = sessionsByCategory[cat.id]?.messages.length || 0
    }
    return counts
  }, [sessionsByCategory])

  const updateSession = (catId, updater) => {
    setSessionsByCategory((prev) => ({
      ...prev,
      [catId]: typeof updater === 'function' ? updater(prev[catId]) : { ...prev[catId], ...updater },
    }))
  }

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
  }, [selectedCategory, activeSession.messages, isSending])

  const handleNewChat = () => {
    const catId = selectedCategory
    const oldId = sessionsByCategory[catId].conversationId
    updateSession(catId, {
      conversationId: makeSessionId(catId),
      messages: [],
      error: '',
    })
    resetConversation(oldId).catch(() => {})
  }

  const handleSend = async (question) => {
    // Capture workspace ID so mid-stream tab switches never leak messages across categories.
    const catId = selectedCategory
    const conversationId = sessionsByCategory[catId].conversationId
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

    updateSession(catId, (sess) => ({
      ...sess,
      error: '',
      messages: [...sess.messages, userMsg, botPlaceholder],
    }))
    setSendingByCategory((prev) => ({ ...prev, [catId]: true }))

    const updateBot = (patch) => {
      updateSession(catId, (sess) => ({
        ...sess,
        messages: sess.messages.map((m) =>
          m.id === botId ? { ...m, ...(typeof patch === 'function' ? patch(m) : patch) } : m
        ),
      }))
    }

    try {
      let streamFailed = false
      try {
        await streamChatMessage(
          { question, conversationId, categoryFilter: catId },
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
        const res = await sendChatMessage({
          question,
          conversationId,
          categoryFilter: catId,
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
      updateSession(catId, (sess) => ({
        ...sess,
        messages: sess.messages.filter((m) => m.id !== botId),
        error: err.message || 'Unable to reach FinBase backend. Please try again.',
      }))
    } finally {
      setSendingByCategory((prev) => ({ ...prev, [catId]: false }))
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
              messageCounts={messageCounts}
              health={health}
              isOpen={sidebarOpen}
              onClose={() => setSidebarOpen(false)}
            />
            <main className="chat-panel">
              <div className="workspace-banner">
                <div className="workspace-banner-left">
                  <span className="workspace-title">{activeCategory.shortLabel}</span>
                  <span className="workspace-source">
                    <FileText size={12} />
                    {activeCategory.sourceLabel}
                  </span>
                </div>
                <span className="workspace-count">
                  {activeSession.messages.length === 0
                    ? 'New chat'
                    : `${activeSession.messages.length} messages`}
                </span>
              </div>

              <div className="chat-scroll" ref={scrollRef}>
                <div className="chat-container">
                  {activeSession.messages.length === 0 ? (
                    <SuggestedQuestions category={activeCategory} onSelect={handleSend} />
                  ) : (
                    activeSession.messages.map((msg) => (
                      <ChatMessage key={msg.id} message={msg} />
                    ))
                  )}

                  {activeSession.error && (
                    <div className="error-banner" role="alert">
                      <AlertCircle size={16} />
                      <span>{activeSession.error}</span>
                    </div>
                  )}
                </div>
              </div>
              <ChatInput
                onSend={handleSend}
                disabled={isSending}
                selectedCategoryLabel={activeCategory.shortLabel}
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
