import apiClient from './client'
import i18n from '@/i18n'

export interface AssistantMessage {
  id?: number
  role: 'user' | 'assistant'
  content: string
}

export interface ConversationSummary {
  id: number
  title: string
  provider_name: string | null
  tokens_used: number
  created_at: string
  updated_at: string
}

export interface Conversation extends ConversationSummary {
  messages: AssistantMessage[]
}

export async function listConversations(): Promise<ConversationSummary[]> {
  return (await apiClient.get<ConversationSummary[]>('/assistant/conversations')).data
}

export async function createConversation(): Promise<ConversationSummary> {
  return (await apiClient.post<ConversationSummary>('/assistant/conversations')).data
}

export async function getConversation(id: number): Promise<Conversation> {
  return (await apiClient.get<Conversation>(`/assistant/conversations/${id}`)).data
}

export async function renameConversation(id: number, title: string): Promise<ConversationSummary> {
  return (await apiClient.patch<ConversationSummary>(`/assistant/conversations/${id}`, { title })).data
}

export async function deleteConversation(id: number): Promise<void> {
  await apiClient.delete(`/assistant/conversations/${id}`)
}

export interface StreamHandlers {
  /** The server accepted the message and the stream is open. */
  onOpen: () => void
  onDelta: (text: string) => void
  onDone: (data: { message_id: number; tokens_used: number }) => void
  onError: (detail: string) => void
}

function post(id: number, content: string): Promise<Response> {
  return fetch(`${apiClient.defaults.baseURL}/assistant/conversations/${id}/messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${localStorage.getItem('access_token')}`,
    },
    // The interface language, so the assistant answers in it.
    body: JSON.stringify({ content, locale: i18n.global.locale.value }),
  })
}

/**
 * Post a message and read the answer's server-sent events.
 *
 * A POST cannot go through EventSource, so this reads the event stream from
 * fetch. Like EventSource's `open`, `onOpen` fires when the response arrives,
 * before the first event.
 */
export async function streamMessage(id: number, content: string, h: StreamHandlers): Promise<void> {
  let res = await post(id, content)
  if (res.status === 401) {
    // fetch bypasses the axios refresh: let an axios call refresh the token, retry once.
    await listConversations()
    res = await post(id, content)
  }
  if (!res.ok || !res.body) {
    let detail = res.statusText
    try {
      detail = (await res.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    h.onError(String(detail))
    return
  }
  h.onOpen()
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) return
    buffer += decoder.decode(value, { stream: true })
    let end: number
    while ((end = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, end)
      buffer = buffer.slice(end + 2)
      const event = /^event: (.*)$/m.exec(block)?.[1]
      const data = JSON.parse(/^data: (.*)$/m.exec(block)?.[1] ?? '{}')
      if (event === 'delta') h.onDelta(data.text)
      else if (event === 'done') h.onDone(data)
      else if (event === 'error') h.onError(data.detail)
    }
  }
}
