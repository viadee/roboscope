/**
 * The assistant's chat on the start page: availability, the user's
 * conversations, and the streaming of an answer.
 *
 * Singleton state, so a conversation survives navigating away and back.
 * Every server call is gated on a login token (CLAUDE.md: "Singleton
 * composables + authenticated endpoints"): a 401 from here would send the
 * axios interceptor into the login redirect loop.
 */
import { computed, ref, watch } from 'vue'
import { getFeatures } from '@/api/governance.api'
import { getProviders } from '@/api/ai.api'
import { extractErrorDetail } from '@/utils/errors'
import i18n from '@/i18n'
import {
  approveAction,
  approveAll,
  approvePlan,
  createConversation,
  declineAction,
  deleteConversation,
  editAction,
  getChatProvider,
  getConversation,
  getTestBuilding,
  renameConversation,
  listConversations,
  stopAnswer,
  streamMessage,
  switchAutonomous,
  type Conversation,
  type ConversationSummary,
  type PendingAction,
  type ProviderInUse,
  type StreamHandlers,
} from '@/api/assistant.api'

export type StreamState = 'idle' | 'connecting' | 'live' | 'error'

const available = ref(false)
/** Where the chat's words go, named near the prompt. */
const provider = ref<ProviderInUse | null>(null)
/** What is still missing before the assistant can be used: the start page's
 *  setup card. Null when it is ready, or refused for this user. */
export interface AssistantSetup {
  enabled: boolean
  hasProvider: boolean
  /** A provider that can call tools is opted in for the assistant. */
  optedIn: boolean
}
const setup = ref<AssistantSetup | null>(null)
const conversations = ref<ConversationSummary[]>([])
const current = ref<Conversation | null>(null)
const streamState = ref<StreamState>('idle')
const error = ref('')
const busy = computed(() => streamState.value === 'connecting' || streamState.value === 'live')
/** The server continues the open conversation by itself, after a run or build
 *  it waited for ended (#99): no stream of ours, the result arrives on reload. */
const continuing = computed(() => !busy.value && !!current.value?.working)
/** The user may build and repair tests in the chat, and may do so in auto mode. */
const building = ref(false)
const autonomousAvailable = ref(false)
/** Auto mode for the conversation the next message begins: off again after each. */
const autonomousNext = ref(false)
/** With auto mode: a change whose run passed goes into the project at once. The
 *  user's last choice, kept in this browser for the next conversations. */
const ACCEPT_KEY = 'assistant.autoAccept'
const acceptNext = ref(localStorage.getItem(ACCEPT_KEY) === 'true')
/** The prompt's text, shared so a tile on the start page can fill it. */
const draft = ref('')

const hasToken = () => !!localStorage.getItem('access_token')
const message = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** Shown only with the flag explicitly on and a provider opted in for the
 *  assistant. Reads the flags directly: useFeatureFlags treats a flag as on
 *  while loading, which would flash this default-off feature. */
let initializing: Promise<void> | null = null
/** The sidebar and the start page both call this; concurrent calls share one
 *  round of requests, so the card does not flicker. */
function init(): Promise<void> {
  if (!hasToken()) return Promise.resolve()
  initializing ??= load().finally(() => (initializing = null))
  return initializing
}

async function load(): Promise<void> {
  try {
    const { flags } = await getFeatures()
    const enabled = flags.assistant === true
    // Refused (403) below the chat's role floor: the prompt stays hidden, and
    // so does the setup card (the assistant is set up, just not for this user).
    provider.value = enabled ? await getChatProvider() : null
    if (provider.value) {
      const [list, may] = await Promise.all([
        listConversations(),
        getTestBuilding().catch(() => ({ available: false, autonomous: false })), // refused: not offered
      ])
      conversations.value = list
      building.value = may.available
      autonomousAvailable.value = !!may.autonomous
    }
    available.value = provider.value !== null
    if (available.value) {
      setup.value = null
      return
    }
    const providers = await getProviders().catch(() => [])
    setup.value = {
      enabled,
      hasProvider: providers.length > 0,
      optedIn: providers.some((p) => p.assistant_opt_in && p.supports_tools),
    }
  } catch {
    available.value = false
    setup.value = null
  }
}

let opening = 0
async function open(id: number): Promise<void> {
  if (!hasToken()) return
  const ticket = ++opening
  const conv = await getConversation(id)
  if (ticket !== opening) return // a later open (back, forward) won
  current.value = conv
  streamState.value = 'idle'
  error.value = ''
}

function startNew(): void {
  current.value = null
  streamState.value = 'idle'
  error.value = ''
}

async function send(content: string): Promise<void> {
  if (!hasToken() || !content.trim()) return
  error.value = ''
  streamState.value = 'connecting'
  try {
    if (!current.value) {
      let begun = await createConversation()
      // Before the first message, so that its answer already works in auto mode.
      if (autonomousNext.value) begun = { ...begun, ...(await switchAutonomous(begun.id, true, acceptNext.value)) }
      autonomousNext.value = false
      current.value = {
        ...begun,
        autonomous_available: autonomousAvailable.value,
        messages: [],
        actions: [],
      }
    }
  } catch (e) {
    streamState.value = 'error'
    error.value = extractErrorDetail(e, message(e))
    if (!draft.value) draft.value = content // nothing was sent: the words stay
    return
  }
  const conv = current.value
  conv.messages.push({ role: 'user', content })
  await follow(conv, 1, (h) => streamMessage(conv.id, content, h))
}

/** Approve a pending action: the server runs it and the assistant goes on with its outcome. */
async function approve(action: PendingAction): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv || busy.value) return
  error.value = ''
  streamState.value = 'connecting'
  // What the card shows: refused (409, then reloaded) if another tab changed it.
  const digests = { [action.id]: action.digest ?? '' }
  await follow(conv, 0, (h) => approveAction(conv.id, action.id, digests, h))
}

/** Approve a plan as a whole: its steps run in order, the assistant goes on with their outcomes. */
async function approveWholePlan(planId: number): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv || busy.value) return
  error.value = ''
  streamState.value = 'connecting'
  const digests = Object.fromEntries(
    (conv.actions ?? []).filter((a) => a.plan_id === planId).map((a) => [a.id, a.digest ?? '']),
  )
  await follow(conv, 0, (h) => approvePlan(conv.id, planId, digests, h))
}

/** Approve everything that waits in the conversation, in order, as it is shown. */
async function approveEverything(): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv || busy.value) return
  error.value = ''
  streamState.value = 'connecting'
  const digests = Object.fromEntries(
    (conv.actions ?? []).filter((a) => a.state === 'pending').map((a) => [a.id, a.digest ?? '']),
  )
  await follow(conv, 0, (h) => approveAll(conv.id, digests, h))
}

async function decline(action: PendingAction): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv || busy.value) return
  error.value = ''
  try {
    upsertAction(conv, await declineAction(conv.id, action.id))
    // Declining a step ends its plan: show the steps the server skipped.
    if (action.plan_id) await reload(conv)
  } catch (e) {
    streamState.value = 'error'
    error.value = extractErrorDetail(e, message(e))
  }
}

/** Store the user's values for a pending action. Throws the server's reason
 *  when the action does not take them, for the card to show. */
async function edit(action: PendingAction, values: Record<string, unknown>): Promise<void> {
  const conv = current.value
  // Never a silent no-op: the card would close as if saved.
  if (!hasToken() || !conv || busy.value) throw new Error(i18n.global.t('assistant.failed'))
  try {
    upsertAction(conv, await editAction(conv.id, action.id, values))
  } catch (e) {
    throw new Error(extractErrorDetail(e, message(e)))
  }
}

/**
 * The notification socket says the server continued a conversation by itself
 * (`working`) or finished doing so (`idle`). Only the id travels: the open
 * conversation is reloaded through the owner-only endpoint.
 */
async function changed(id: number, state: string): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv || conv.id !== id || busy.value) return
  if (state === 'working') {
    conv.working = true
    return
  }
  try {
    await reload(conv)
  } catch {
    return // gone, or no longer ours: the next open says so
  }
  listConversations().then((list) => (conversations.value = list), () => {})
}

/**
 * Fallback for an `idle` the notification socket never delivered (a reconnect,
 * a dropped message): while the open conversation waits for the server (it
 * continues by itself, or an action waits for its run or build), ask again.
 * ponytail: a fixed 5 s poll of one conversation; fine for one open page per user.
 */
const POLL_MS = 5000
const waiting = computed(
  () =>
    !busy.value &&
    !!current.value &&
    (!!current.value.working || (current.value.actions ?? []).some((a) => a.state === 'running')),
)
let poll: ReturnType<typeof setInterval> | undefined
watch(waiting, (on) => {
  clearInterval(poll)
  poll = on
    ? setInterval(() => {
        const conv = current.value
        if (conv && hasToken() && !busy.value) reload(conv).catch(() => {})
      }, POLL_MS)
    : undefined
})

async function reload(conv: Conversation): Promise<void> {
  const stored = await getConversation(conv.id)
  if (current.value?.id === conv.id) current.value = stored
}

function upsertAction(conv: Conversation, action: PendingAction): void {
  conv.actions = [...(conv.actions ?? []).filter((a) => a.id !== action.id), action].sort(
    (a, b) => a.id - b.id,
  )
}

/**
 * Stream an answer into `conv`, then show what the server stored. `added` is
 * the number of messages shown locally before the stream (the answer is one
 * more), dropped again when the server refused before opening the stream.
 */
async function follow(
  conv: Conversation,
  added: number,
  start: (h: StreamHandlers) => Promise<void>,
): Promise<void> {
  conv.messages.push({ role: 'assistant', content: '' })
  const answer = conv.messages[conv.messages.length - 1]
  let opened = false
  let done = false
  try {
    await start({
      onOpen: () => {
        opened = true
        streamState.value = 'live'
      },
      onDelta: (text) => (answer.content += text),
      onToolCall: (call) => (answer.tool_calls = [...(answer.tool_calls ?? []), call]),
      onAction: (action) => upsertAction(conv, action),
      onDone: (data) => {
        done = true
        conv.tokens_used = data.tokens_used
        conv.tokens_estimated = data.tokens_estimated
      },
      onError: (detail) => (error.value = detail),
    })
  } catch (e) {
    error.value = message(e)
  }
  // The server stored each completed step (answer, tool calls, results) and
  // never a failed one: show what it kept.
  try {
    const stored = await getConversation(conv.id)
    if (current.value?.id === conv.id) current.value = stored
  } catch {
    if (!opened) conv.messages.splice(conv.messages.length - added - 1) // refused
  }
  streamState.value = done ? 'idle' : 'error'
  listConversations().then((list) => (conversations.value = list), () => {})
  // An administrator may have changed the opt-in meanwhile: name the provider in use now.
  getChatProvider().then((p) => (provider.value = p), () => {})
}

/** Ask the server to stop the running answer; its stream then ends as usual. */
async function stop(): Promise<void> {
  if (!hasToken() || !current.value || !(busy.value || continuing.value)) return
  try {
    await stopAnswer(current.value.id)
  } catch (e) {
    error.value = message(e)
  }
}

/** Forget the previous user's chat on logout. */
function reset(): void {
  available.value = false
  provider.value = null
  setup.value = null
  conversations.value = []
  draft.value = ''
  building.value = false
  autonomousAvailable.value = false
  autonomousNext.value = false
  startNew()
}

/** Begin a new conversation, in auto mode when the user may, with this request. */
function begin(content: string): Promise<void> {
  startNew()
  autonomousNext.value = autonomousAvailable.value
  return send(content)
}

/** Switch autonomous building of the open conversation; off works also while it
 *  answers. Throws the server's reason (flag off, role too low) for the switch to show. */
async function setAutonomous(on: boolean, accept = acceptNext.value): Promise<void> {
  const conv = current.value
  if (!hasToken() || !conv) return
  try {
    const now = await switchAutonomous(conv.id, on, accept)
    conv.autonomous = now.autonomous
    conv.auto_accept = now.auto_accept
  } catch (e) {
    throw new Error(extractErrorDetail(e, message(e)))
  }
}

/** Whether a proven change goes into the project at once: remembered for the next
 *  conversations, and set in the open one when its auto mode is on. */
async function setAutoAccept(accept: boolean, open: boolean): Promise<void> {
  if (open) await setAutonomous(true, accept)
  acceptNext.value = accept
  localStorage.setItem(ACCEPT_KEY, String(accept))
}

async function rename(id: number, title: string): Promise<void> {
  if (!hasToken()) return
  const renamed = await renameConversation(id, title)
  conversations.value = conversations.value.map((c) => (c.id === id ? { ...c, ...renamed } : c))
  if (current.value?.id === id) current.value.title = renamed.title
}

async function remove(id: number): Promise<void> {
  if (!hasToken()) return
  await deleteConversation(id)
  conversations.value = conversations.value.filter((c) => c.id !== id)
  if (current.value?.id === id) startNew()
}

export function useAssistant() {
  return {
    available,
    provider,
    setup,
    conversations,
    current,
    streamState,
    busy,
    continuing,
    changed,
    error,
    draft,
    building,
    autonomousAvailable,
    autonomousNext,
    begin,
    init,
    open,
    startNew,
    send,
    approve,
    approveWholePlan,
    approveEverything,
    decline,
    edit,
    stop,
    rename,
    remove,
    reset,
    setAutonomous,
    acceptNext,
    setAutoAccept,
  }
}
