import { describe, it, expect, vi, beforeEach } from 'vitest'

const {
  getFeatures,
  getProviders,
  listConversations,
  createConversation,
  getConversation,
  renameConversation,
  deleteConversation,
} = vi.hoisted(() => ({
  getFeatures: vi.fn(),
  getProviders: vi.fn(),
  listConversations: vi.fn(),
  createConversation: vi.fn(),
  getConversation: vi.fn(),
  renameConversation: vi.fn(),
  deleteConversation: vi.fn(),
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
vi.mock('@/api/ai.api', () => ({ getProviders }))
vi.mock('@/api/assistant.api', async (orig) => ({
  ...(await orig<typeof import('@/api/assistant.api')>()),
  listConversations,
  createConversation,
  getConversation,
  renameConversation,
  deleteConversation,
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
    getProviders.mockResolvedValue([{ id: 1, name: 'Claude' }])
    listConversations.mockResolvedValue([])
    createConversation.mockResolvedValue({ id: 7, title: '' })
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
    expect(getProviders).not.toHaveBeenCalled()
  })

  it('is unavailable without a provider', async () => {
    getProviders.mockResolvedValue([])
    const a = useAssistant()
    await a.init()
    expect(a.available.value).toBe(false)
  })

  it('is available with the flag on and a provider, and lists conversations', async () => {
    listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    const a = useAssistant()
    await a.init()
    expect(a.available.value).toBe(true)
    expect(a.conversations.value.map((c) => c.title)).toEqual(['Earlier'])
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

    s.send('done', { message_id: 9, tokens_used: 5 })
    s.close()
    await sending
    expect(a.streamState.value).toBe('idle')
    expect(vi.mocked(fetch).mock.calls[0][0]).toContain('/assistant/conversations/7/messages')
  })

  it('shows the error and drops the empty answer when the turn fails', async () => {
    const s = controlledStream()
    vi.mocked(fetch).mockResolvedValue(s.response)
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

  it('shares one prompt draft, so a tile can fill it without sending', () => {
    useAssistant().draft.value = 'Which tests are flaky?'
    expect(useAssistant().draft.value).toBe('Which tests are flaky?')
    expect(fetch).not.toHaveBeenCalled()
  })
})
