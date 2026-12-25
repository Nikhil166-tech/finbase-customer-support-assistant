const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

function buildUrl(path) {
  return `${API_BASE}${path}`
}

export async function fetchHealth() {
  const res = await fetch(buildUrl('/api/health'))
  if (!res.ok) throw new Error(`Health check failed (${res.status})`)
  return res.json()
}

export async function fetchEvaluation() {
  const res = await fetch(buildUrl('/api/evaluation'))
  if (!res.ok) throw new Error(`Could not load evaluation results (${res.status})`)
  return res.json()
}

export async function resetConversation(conversationId) {
  const res = await fetch(buildUrl('/api/chat/reset'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ conversation_id: conversationId }),
  })
  if (!res.ok) throw new Error('Failed to reset conversation')
  return res.json()
}

export async function sendChatMessage({ question, conversationId, categoryFilter }) {
  const res = await fetch(buildUrl('/api/chat'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
      category_filter: categoryFilter || null,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Request failed (${res.status})`)
  }
  return res.json()
}

/**
 * Streams assistant answer tokens over SSE from POST /api/chat/stream.
 * Backend emits JSON lines with `event:` types: meta, delta, done, error.
 */
export async function streamChatMessage(
  { question, conversationId, categoryFilter },
  { onMeta, onDelta, onDone, onError }
) {
  const res = await fetch(buildUrl('/api/chat/stream'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
      category_filter: categoryFilter || null,
    }),
  })

  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Stream request failed (${res.status})`)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''

    for (const block of blocks) {
      let eventType = 'message'
      let dataStr = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) eventType = line.slice(6).trim()
        if (line.startsWith('data:')) dataStr += line.slice(5).trim()
      }
      if (!dataStr) continue
      const payload = JSON.parse(dataStr)

      if (eventType === 'meta') onMeta?.(payload)
      else if (eventType === 'delta') onDelta?.(payload.text || '')
      else if (eventType === 'done') onDone?.(payload)
      else if (eventType === 'error') onError?.(payload.detail || 'Streaming error')
    }
  }
}
