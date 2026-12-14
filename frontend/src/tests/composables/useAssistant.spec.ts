import { describe, it, expect, vi, beforeEach } from 'vitest'

const {
  getFeatures,
  getChatProvider,
  listConversations,
  createConversation,
  getConversation,
  renameConversation,
  deleteConversation,
  stopAnswer,
  declineAction,
  editAction,
} = vi.hoisted(() => ({
  declineAction: vi.fn(),
  editAction: vi.fn(),
  getFeatures: vi.fn(),
  getChatProvider: vi.fn(),
  listConversations: vi.fn(),
  createConversation: vi.fn(),
  getConversation: vi.fn(),
  renameConversation: vi.fn(),
  deleteConversation: vi.fn(),
  stopAnswer: vi.fn(),
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
const getProviders = vi.hoisted(() => vi.fn())
vi.mock('@/api/ai.api', () => ({ getProviders }))
vi.mock('@/api/assistant.api', async (orig) => ({
  ...(await orig<typeof import('@/api/assistant.api')>()),
  getChatProvider,
  listConversations,
  createConversation,
  getConversation,
  renameConversation,
  deleteConversation,
  stopAnswer,
  declineAction,
  editAction,
}))

import { useAssistant } from '@/composables/useAssistant'
import i18n from '@/i18n'

function setToken(token: string | null) {
  vi.mocked(localStorage.getItem).mockReturnValue(token)
}

/** A fetch response whose body the test feeds chunk by chunk. */
function controlledStream() {
  let ctrl!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start: (c) => (ctrl = c) })
  const enc = new TextEncoder()
  return {
    response: new Response(body, { status: 200 }),
    send: (event: string, data: object) =>
      ctrl.enqueue(enc.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`)),
    close: () => ctrl.close(),
  }
}

const flush = () => new Promise((r) => setTimeout(r, 0))

describe('useAssistant', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.stubGlobal('fetch', vi.fn())
    setToken('tok')
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    getChatProvider.mockResolvedValue({ name: 'Claude', provider_type: 'anthropic', model_name: 'm' })
    listConversations.mockResolvedValue([])
    createConversation.mockResolvedValue({ id: 7, title: '' })
    getConversation.mockRejectedValue(new Error('not stubbed'))
    useAssistant().startNew()
  })

  it('does not call the server without a login token', async () => {
    setToken(null)
    const a = useAssistant()
    await a.init()
    await a.send('hello')
    await a.open(1)
    expect(getFeatures).not.toHaveBeenCalled()
    expect(createConversation).not.toHaveBeenCalled()
    expect(getConversation).not.toHaveBeenCalled()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('is unavailable with the flag off', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: false }, locked: {} })
    const a = useAssistant()
    await a.init()
    expect(a.available.value).toBe(false)
    expect(getChatProvider).not.toHaveBeenCalled()
  })

  it('is unavailable without a provider opted in for the assistant, and says what is missing', async () => {
    getChatProvider.mockResolvedValue(null)
    getProviders.mockResolvedValue([{ assistant_opt_in: false, supports_tools: true }])
    const a = useAssistant()
    await a.init()
    expect(a.available.value).toBe(false)
    expect(a.setup.value).toEqual({ enabled: true, hasProvider: true, optedIn: false })
    expect(listConversations).not.toHaveBeenCalled()
  })

  it('names the provider in use', async () => {
    const a = useAssistant()
    await a.init()
    expect(a.provider.value?.name).toBe('Claude')
    expect(a.setup.value).toBeNull()
  })

  it('is available with the flag on and a provider, and lists conversations', async () => {
    listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    const a = useAssistant()
    await a.init()
    expect(a.available.value).toBe(true)
    expect(a.conversations.value.map((c) => c.title)).toEqual(['Earlier'])
  })

  it('is unavailable below the role floor, where the server refuses the chat', async () => {
    listConversations.mockRejectedValue(Object.assign(new Error('403'), { response: { status: 403 } }))
    const a = useAssistant()
    a.reset()
    await a.init()
    expect(a.available.value).toBe(false)
  })

  it('tells a reached budget in the interface language', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    getConversation.mockResolvedValue({ id: 7, title: 'hi', messages: [] })
    i18n.global.locale.value = 'de'
    const a = useAssistant()
    const sending = a.send('hi')
    await flush()
    s.send('error', { budget: 'day', limit: 1000, detail: 'You have used your budget' })
    s.close()
    await sending
    i18n.global.locale.value = 'en'
    expect(a.streamState.value).toBe('error')
    expect(a.error.value).toBe(
      'Sie haben Ihr Tagesbudget von 1000 Tokens erreicht. Es erneuert sich um Mitternacht UTC.',
    )
  })

  it('shows the usage the done event reports', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    const a = useAssistant()
    const sending = a.send('hi')
    await flush()
    s.send('done', { message_id: 2, tokens_used: 1234, tokens_estimated: true, stopped: false })
    s.close()
    await sending // the refetch fails (not stubbed): the streamed version stays
    expect(a.current.value?.tokens_used).toBe(1234)
    expect(a.current.value?.tokens_estimated).toBe(true)
  })

  it('goes live on open, before any answer arrives, and streams the answer in', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    const a = useAssistant()

    const sending = a.send('Why did the run fail?')
    expect(a.streamState.value).toBe('connecting')
    await flush()
    expect(a.streamState.value).toBe('live')

    s.send('delta', { text: 'Three' })
    s.send('delta', { text: ' tests.' })
    await flush()
    expect(a.current.value?.messages.map((m) => [m.role, m.content])).toEqual([
      ['user', 'Why did the run fail?'],
      ['assistant', 'Three tests.'],
    ])

    const stored = {
      id: 7,
      title: 'Why did the run fail?',
      messages: [
        { id: 1, role: 'user', content: 'Why did the run fail?' },
        { id: 2, role: 'assistant', content: 'Three tests.' },
      ],
    }
    getConversation.mockResolvedValue(stored)
    s.send('done', { message_id: 2, tokens_used: 5, stopped: false })
    s.close()
    await sending
    expect(a.streamState.value).toBe('idle')
    expect(vi.mocked(fetch).mock.calls[0][0]).toContain('/assistant/conversations/7/messages')
    expect(getConversation).toHaveBeenCalledWith(7) // the stored version replaces the streamed one
    expect(a.current.value).toEqual(stored)
  })

  it('shows a tool call on the answer while it streams', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    const a = useAssistant()
    const sending = a.send('Look')
    await flush()

    s.send('tool_call', { id: 'c1', name: 'find_action', arguments: { query: 'runs' } })
    await flush()
    expect(a.current.value?.messages[1].tool_calls).toEqual([
      { id: 'c1', name: 'find_action', arguments: { query: 'runs' } },
    ])

    s.send('done', { message_id: 3, tokens_used: 1, stopped: false })
    s.close()
    await sending
  })

  it('stops a running answer through the server, and only while one runs', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    const a = useAssistant()
    await a.stop()
    expect(stopAnswer).not.toHaveBeenCalled()

    const sending = a.send('Long question')
    await flush()
    await a.stop()
    expect(stopAnswer).toHaveBeenCalledWith(7)

    s.send('done', { message_id: null, tokens_used: 0, stopped: true })
    s.close()
    await sending
    expect(a.streamState.value).toBe('idle')
  })

  it('forgets the previous user on reset', async () => {
    listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    getConversation.mockResolvedValue({ id: 3, title: 'Earlier', messages: [] })
    const a = useAssistant()
    await a.init()
    await a.open(3)
    a.draft.value = 'half typed'

    a.reset()

    expect(a.available.value).toBe(false)
    expect(a.conversations.value).toEqual([])
    expect(a.current.value).toBeNull()
    expect(a.draft.value).toBe('')
  })

  it('shows the error and what the server kept when the turn fails', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    getConversation.mockResolvedValue({
      id: 7,
      title: 'hi',
      messages: [{ id: 1, role: 'user', content: 'hi' }],
    })
    const a = useAssistant()
    const sending = a.send('hi')
    await flush()
    s.send('error', { detail: 'provider unreachable' })
    s.close()
    await sending
    expect(a.streamState.value).toBe('error')
    expect(a.error.value).toBe('provider unreachable')
    expect(a.current.value?.messages.map((m) => m.role)).toEqual(['user'])
  })

  it('drops the question too when the server refused it before the stream opened', async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ detail: 'No LLM provider configured' }), { status: 400 }),
    )
    const a = useAssistant()
    await a.send('hi')
    expect(a.streamState.value).toBe('error')
    expect(a.error.value).toBe('No LLM provider configured')
    expect(a.current.value?.messages).toEqual([])
  })

  it('reopens a stored conversation', async () => {
    getConversation.mockResolvedValue({ id: 3, title: 'Earlier', messages: [{ role: 'user', content: 'x' }] })
    const a = useAssistant()
    await a.open(3)
    expect(a.current.value?.id).toBe(3)
    expect(a.current.value?.messages).toHaveLength(1)
  })

  it('shows the conversation continuing by itself and its result, without a reload (#99)', async () => {
    getConversation.mockResolvedValue({ id: 3, title: 'Run', messages: [], actions: [], working: true })
    const a = useAssistant()
    await a.open(3) // reopened while the server continues it: shown as such
    expect(a.continuing.value).toBe(true)

    getConversation.mockResolvedValue({
      id: 3,
      title: 'Run',
      messages: [{ role: 'assistant', content: 'Your run passed.' }],
      actions: [],
      working: false,
    })
    await a.changed(4, 'idle') // another conversation: not this one
    expect(getConversation).toHaveBeenCalledTimes(1)
    await a.changed(3, 'idle')
    expect(a.continuing.value).toBe(false)
    expect(a.current.value?.messages.at(-1)?.content).toBe('Your run passed.')

    await a.changed(3, 'working')
    expect(a.continuing.value).toBe(true)
  })

  it('asks again while the server works, in case the socket missed its end', async () => {
    vi.useFakeTimers()
    try {
      const running = { id: 9, state: 'running' }
      getConversation.mockResolvedValue({ id: 3, title: 'Run', messages: [], actions: [running] })
      const a = useAssistant()
      await a.open(3) // waits for a run, and no `idle` will come
      await vi.advanceTimersByTimeAsync(5000)
      expect(getConversation).toHaveBeenCalledTimes(2)

      getConversation.mockResolvedValue({
        id: 3,
        title: 'Run',
        messages: [{ role: 'assistant', content: 'Your run passed.' }],
        actions: [{ ...running, state: 'executed' }],
        working: false,
      })
      await vi.advanceTimersByTimeAsync(5000)
      expect(a.current.value?.messages.at(-1)?.content).toBe('Your run passed.')
      await vi.advanceTimersByTimeAsync(20000) // nothing left to wait for: no more asking
      expect(getConversation).toHaveBeenCalledTimes(3)
    } finally {
      vi.useRealTimers()
    }
  })

  it('tells the server the interface language with a message', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    i18n.global.locale.value = 'fr'
    const sending = useAssistant().send('Bonjour')
    await flush()
    s.send('done', { message_id: 1, tokens_used: 1 })
    s.close()
    await sending
    const body = JSON.parse(vi.mocked(fetch).mock.calls[0][1]!.body as string)
    expect(body).toEqual({ content: 'Bonjour', locale: 'fr' })
  })

  it('renames a conversation in the list and in the open conversation', async () => {
    listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    getConversation.mockResolvedValue({ id: 3, title: 'Earlier', messages: [] })
    renameConversation.mockResolvedValue({ id: 3, title: 'Order process' })
    const a = useAssistant()
    await a.init()
    await a.open(3)
    await a.rename(3, 'Order process')
    expect(renameConversation).toHaveBeenCalledWith(3, 'Order process')
    expect(a.conversations.value[0].title).toBe('Order process')
    expect(a.current.value?.title).toBe('Order process')
  })

  it('deletes a conversation and closes it when it was open', async () => {
    listConversations.mockResolvedValue([{ id: 3, title: 'A' }, { id: 4, title: 'B' }])
    getConversation.mockResolvedValue({ id: 3, title: 'A', messages: [] })
    deleteConversation.mockResolvedValue(undefined)
    const a = useAssistant()
    await a.init()
    await a.open(3)
    await a.remove(3)
    expect(deleteConversation).toHaveBeenCalledWith(3)
    expect(a.conversations.value.map((c) => c.id)).toEqual([4])
    expect(a.current.value).toBeNull()
  })

  const pending = {
    id: 4,
    tool_call_id: 'c1',
    action: 'POST /runs',
    values: { repository_id: 1, target_path: 'orders.robot' },
    classification: 'change',
    state: 'pending',
    status_code: null,
    outcome: null,
    created_at: '',
    updated_at: '',
    digest: 'd-4',
  }

  it('approves a pending action and streams its outcome and the answer about it', async () => {
    getConversation.mockResolvedValue({ id: 7, title: 'run', messages: [], actions: [pending] })
    const a = useAssistant()
    await a.open(7)
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    getConversation.mockRejectedValue(new Error('offline')) // keep the streamed version

    const approving = a.approve(a.current.value!.actions[0])
    await flush()
    s.send('action', { ...pending, state: 'executed', status_code: 201, outcome: '{"id":9}' })
    s.send('delta', { text: 'Run 9 started.' })
    s.send('done', { message_id: 5, tokens_used: 3, tokens_estimated: false, stopped: false })
    s.close()
    await approving

    expect(vi.mocked(fetch).mock.calls[0][0]).toContain('/assistant/conversations/7/actions/4/approve')
    // What the card showed: the server refuses (409) if another tab changed it since.
    expect(JSON.parse(String(vi.mocked(fetch).mock.calls[0][1]?.body)).digests).toEqual({ 4: 'd-4' })
    expect(a.current.value?.actions.map((x) => x.state)).toEqual(['executed'])
    expect(a.current.value?.messages.at(-1)?.content).toBe('Run 9 started.')
    expect(a.streamState.value).toBe('idle')
  })

  it('declines a pending action', async () => {
    getConversation.mockResolvedValue({ id: 7, title: 'run', messages: [], actions: [pending] })
    declineAction.mockResolvedValue({ ...pending, state: 'declined' })
    const a = useAssistant()
    await a.open(7)

    await a.decline(a.current.value!.actions[0])

    expect(declineAction).toHaveBeenCalledWith(7, 4)
    expect(a.current.value?.actions.map((x) => x.state)).toEqual(['declined'])
    expect(fetch).not.toHaveBeenCalled()
  })

  const step = (id: number, n: number, state = 'pending') => ({
    ...pending,
    id,
    state,
    plan_id: 10,
    step: n,
    digest: `d-${id}`,
  })

  it('approves a plan as a whole and shows each step as it ends', async () => {
    getConversation.mockResolvedValue({
      id: 7,
      title: 'plan',
      messages: [],
      actions: [step(10, 1), step(11, 2)],
    })
    const a = useAssistant()
    await a.open(7)
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
    getConversation.mockRejectedValue(new Error('offline')) // keep the streamed version

    const approving = a.approveWholePlan(10)
    await flush()
    s.send('action', step(10, 1, 'executed'))
    s.send('action', step(11, 2, 'failed'))
    s.send('done', { message_id: 5, tokens_used: 3, tokens_estimated: false, stopped: false })
    s.close()
    await approving

    expect(vi.mocked(fetch).mock.calls[0][0]).toContain('/assistant/conversations/7/plans/10/approve')
    expect(JSON.parse(String(vi.mocked(fetch).mock.calls[0][1]?.body)).digests).toEqual({
      10: 'd-10',
      11: 'd-11',
    })
    expect(a.current.value?.actions.map((x) => x.state)).toEqual(['executed', 'failed'])
  })

  it('declining a plan step shows the steps the server skipped', async () => {
    getConversation.mockResolvedValue({
      id: 7,
      title: 'plan',
      messages: [],
      actions: [step(10, 1), step(11, 2)],
    })
    declineAction.mockResolvedValue(step(11, 2, 'declined'))
    const a = useAssistant()
    await a.open(7)
    getConversation.mockResolvedValue({
      id: 7,
      title: 'plan',
      messages: [],
      actions: [step(10, 1, 'skipped'), step(11, 2, 'declined')],
    })

    await a.decline(a.current.value!.actions[1])

    expect(a.current.value?.actions.map((x) => x.state)).toEqual(['skipped', 'declined'])
  })

  it('stores edited values, and hands back the reason when the server refuses them', async () => {
    getConversation.mockResolvedValue({ id: 7, title: 'run', messages: [], actions: [pending] })
    const a = useAssistant()
    await a.open(7)
    const values = { repository_id: 1, target_path: 'smoke.robot' }
    editAction.mockResolvedValueOnce({ ...pending, values })

    await a.edit(a.current.value!.actions[0], values)

    expect(editAction).toHaveBeenCalledWith(7, 4, values)
    expect(a.current.value?.actions[0].values).toEqual(values)
    editAction.mockRejectedValueOnce({ response: { data: { detail: 'unknown parameter(s)' } } })
    await expect(a.edit(a.current.value!.actions[0], { x: 1 })).rejects.toThrow(
      'unknown parameter(s)',
    )
  })

  it('shares one prompt draft, so a tile can fill it without sending', () => {
    useAssistant().draft.value = 'Which tests are flaky?'
    expect(useAssistant().draft.value).toBe('Which tests are flaky?')
    expect(fetch).not.toHaveBeenCalled()
  })
})
