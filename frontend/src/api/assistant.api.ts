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
  /** An unattended repair of this failed run (#119); null for a conversation with a person. */
  repair_run_id?: number | null
  /** Autonomous building is on (ADR-0010): building steps run without a click. */
  autonomous?: boolean
  /** And, with it: a change whose run passed goes into the project without a click (ADR-0011). */
  auto_accept?: boolean
  created_at: string
  updated_at: string
}

/** A changing action the assistant proposed; it runs only when the user approves it. */
export interface PendingAction {
  id: number
  /** The assistant's call that proposed it. */
  tool_call_id: string
  /** e.g. "POST /runs" */
  action: string
  values: Record<string, unknown>
  classification: string
  /** accepted: a plan step the user approved, waiting for the steps before it;
   *  running: executed, the long operation it started goes on;
   *  skipped: a step left when its plan ended. */
  state:
    | 'pending'
    | 'accepted'
    | 'approved'
    | 'running'
    | 'executed'
    | 'failed'
    | 'declined'
    | 'skipped'
  status_code: number | null
  outcome: string | null
  /** From the API schema: the action's summary and its fields' titles. */
  summary?: string
  labels?: Record<string, string>
  /** The plan it is a step of (the id of its first step), and its place there from 1. */
  plan_id: number | null
  step: number | null
  /** The long operation it started, e.g. "run:12": shown as its building block. */
  operation?: string | null
  /** Of the values as stored: sent back on approval, so another tab's edit is noticed. */
  digest?: string
  /** A plan step's values taken from earlier steps that have run, as the server resolved them. */
  resolved?: Record<string, unknown>
  /** A published change's pull request or compare link, built by the server from the repository's host. */
  link?: string | null
  /** Run without a click, by autonomous building. */
  automatic?: boolean
  created_at: string
  updated_at: string
}

export interface Conversation extends ConversationSummary {
  messages: AssistantMessage[]
  actions: PendingAction[]
  /** A turn runs now: the user's, or one continued after a long operation. */
  working?: boolean
  /** The user may switch autonomous building on now (its flags and role floor). */
  autonomous_available?: boolean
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

/** The provider the chat sends to: one an administrator opted in for the assistant. */
export interface ProviderInUse {
  name: string
  provider_type: string
  model_name: string
}

/** Null when no provider is opted in for the assistant: the chat is unavailable. */
export async function getChatProvider(): Promise<ProviderInUse | null> {
  return (await apiClient.get<ProviderInUse | null>('/assistant/provider')).data
}

/** Whether the user may build and repair tests in the chat now (#114), and do so in auto mode. */
export interface TestBuilding {
  available: boolean
  autonomous?: boolean
}
export async function getTestBuilding(): Promise<TestBuilding> {
  return (await apiClient.get<TestBuilding>('/assistant/test-building')).data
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

/** Switch autonomous building of a conversation on or off; refused (403) with the reason. */
export async function switchAutonomous(
  id: number,
  on: boolean,
  accept = false,
): Promise<ConversationSummary> {
  const body = { on, accept: on && accept }
  return (await apiClient.put<ConversationSummary>(`/assistant/conversations/${id}/autonomous`, body))
    .data
}

/** Save what was recorded on the conversation's card into its workspace. */
export async function saveChatRecording(
  id: number,
  body: { repo_id: number; path: string; flow: unknown },
): Promise<{ path: string }> {
  return (await apiClient.post<{ path: string }>(`/assistant/conversations/${id}/recordings`, body)).data
}

export async function renameConversation(id: number, title: string): Promise<ConversationSummary> {
  return (await apiClient.patch<ConversationSummary>(`/assistant/conversations/${id}`, { title })).data
}

/** The assistant's workspace of a repository in a conversation: its diff against its base (#112). */
export interface WorkspaceState {
  repo_id: number
  /** git: a worktree on `branch`; copy: a copy of a plain folder. */
  kind: 'git' | 'copy'
  branch: string | null
  diff: string
  /** SHA-256 of `diff`: an accept names the diff it was proposed for. */
  digest: string
}

export async function getWorkspace(conversationId: number, repoId: number): Promise<WorkspaceState> {
  return (await apiClient.get<WorkspaceState>(`/workspaces/${conversationId}/${repoId}`)).data
}

export async function discardWorkspace(conversationId: number, repoId: number): Promise<void> {
  await apiClient.delete(`/workspaces/${conversationId}/${repoId}`)
}

/** The conversation's session (`GET /sessions/{id}`); a browser session waits for a tab
 *  or is attached (#117). */
export interface SessionState {
  target: string
  runs_in: 'server' | 'browser' | 'desktop'
  status: 'running' | 'waiting' | 'attached'
}

export async function getSession(conversationId: number): Promise<SessionState | null> {
  return (await apiClient.get<SessionState | null>(`/sessions/${conversationId}`)).data
}

/** End the conversation's session. */
export async function stopSession(conversationId: number): Promise<void> {
  await apiClient.delete(`/sessions/${conversationId}`)
}

/** The screenshot an observation in the conversation's session took (#113), as an image. */
export async function getScreenshot(conversationId: number, callId: string): Promise<Blob> {
  const url = `/sessions/${conversationId}/screenshots/${encodeURIComponent(callId)}`
  return (await apiClient.get<Blob>(url, { responseType: 'blob' })).data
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
  /** A pending action was proposed, or (approval) executed or failed. */
  onAction?: (action: PendingAction) => void
  onDone: (data: {
    message_id: number | null
    tokens_used: number
    tokens_estimated: boolean
    stopped: boolean
  }) => void
  onError: (detail: string) => void
}

function post(path: string, body: object): Promise<Response> {
  return fetch(`${apiClient.defaults.baseURL}/assistant/conversations/${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${localStorage.getItem('access_token')}`,
    },
    // The interface language, so the assistant answers in it.
    body: JSON.stringify({ ...body, locale: i18n.global.locale.value }),
  })
}

/** Post a message and read the answer's server-sent events. */
export function streamMessage(id: number, content: string, h: StreamHandlers): Promise<void> {
  return streamPost(`${id}/messages`, { content }, h)
}

/** Approve a pending action: the server executes it, streams it as `action`
 *  (executed or failed), then the conversation's continued answer. */
export function approveAction(
  id: number,
  actionId: number,
  digests: Record<number, string>,
  h: StreamHandlers,
): Promise<void> {
  return streamPost(`${id}/actions/${actionId}/approve`, { digests }, h)
}

/** Approve a plan: its steps run in order; an irreversible step waits for its own approval.
 *  `digests`: of the values shown, by action id; refused (409) if they changed since. */
export function approvePlan(
  id: number,
  planId: number,
  digests: Record<number, string>,
  h: StreamHandlers,
): Promise<void> {
  return streamPost(`${id}/plans/${planId}/approve`, { digests }, h)
}

/** Approve everything that waits in the conversation, as the digests show it. */
export function approveAll(
  id: number,
  digests: Record<number, string>,
  h: StreamHandlers,
): Promise<void> {
  return streamPost(`${id}/approve-all`, { digests }, h)
}

/** Replace a pending action's values with the user's (all of them); it stays pending. */
export async function editAction(
  id: number,
  actionId: number,
  values: Record<string, unknown>,
): Promise<PendingAction> {
  return (
    await apiClient.patch<PendingAction>(`/assistant/conversations/${id}/actions/${actionId}`, {
      values,
    })
  ).data
}

/** Decline a pending action; the assistant reads it at the next message. */
export async function declineAction(id: number, actionId: number): Promise<PendingAction> {
  return (
    await apiClient.post<PendingAction>(`/assistant/conversations/${id}/actions/${actionId}/decline`)
  ).data
}

/**
 * A POST cannot go through EventSource, so this reads the event stream from
 * fetch. Like EventSource's `open`, `onOpen` fires when the response arrives,
 * before the first event.
 */
async function streamPost(path: string, body: object, h: StreamHandlers): Promise<void> {
  let res = await post(path, body)
  if (res.status === 401) {
    // fetch bypasses the axios refresh: let an axios call refresh the token, retry once.
    await listConversations()
    res = await post(path, body)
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
      else if (event === 'action') h.onAction?.(data)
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
