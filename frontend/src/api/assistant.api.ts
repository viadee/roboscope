import apiClient from './client'
import i18n from '@/i18n'

export interface ToolCall {
  id: string
  name: string
  arguments: Record<string, unknown>
}

/** A `tool` message is the result of the assistant message's call `tool_call_id`. */
export interface AssistantMessage {
  id?: number
  role: 'user' | 'assistant' | 'tool'
  content: string
  tool_calls?: ToolCall[] | null
  tool_call_id?: string | null
}

export interface ConversationSummary {
  id: number
  title: string
  provider_name: string | null
  tokens_used: number
  /** Some of the tokens were estimated: the provider reported none. */
  tokens_estimated: boolean
  created_at: string
  updated_at: string
}

export interface Conversation extends ConversationSummary {
  messages: AssistantMessage[]
}

/** One user's assistant usage, for administrators: counts only, never content. */
export interface UsageRow {
  user_id: number
  username: string
  tokens_today: number
  tokens_total: number
  estimated: boolean
  conversations: number
}

export async function getUsage(): Promise<UsageRow[]> {
  return (await apiClient.get<UsageRow[]>('/assistant/usage')).data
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

/** Stop the running answer; the stream then ends with `done` and `stopped: true`. */
export async function stopAnswer(id: number): Promise<void> {
  await apiClient.post(`/assistant/conversations/${id}/stop`)
}

export interface StreamHandlers {
  /** The server accepted the message and the stream is open. */
  onOpen: () => void
  onDelta: (text: string) => void
  onToolCall: (call: ToolCall) => void
  onDone: (data: {
    message_id: number | null
    tokens_used: number
    tokens_estimated: boolean
    stopped: boolean
  }) => void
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
      else if (event === 'tool_call') h.onToolCall(data)
      else if (event === 'done') h.onDone(data)
      // A reached budget ('conversation' or 'day') is told in the interface language.
      else if (event === 'error')
        h.onError(
          data.budget
            ? i18n.global.t(`assistant.budget.${data.budget}`, { limit: data.limit })
            : data.detail,
        )
    }
  }
}
