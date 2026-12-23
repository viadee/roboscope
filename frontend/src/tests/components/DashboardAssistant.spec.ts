import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { h } from 'vue'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'
import en from '@/i18n/locales/en'

const { getFeatures, api } = vi.hoisted(() => ({
  getFeatures: vi.fn(),
  api: {
    listConversations: vi.fn(),
    getChatProvider: vi.fn(),
    getConversation: vi.fn(),
    createConversation: vi.fn(),
    renameConversation: vi.fn(),
    deleteConversation: vi.fn(),
    streamMessage: vi.fn(),
    stopAnswer: vi.fn(),
    getTestBuilding: vi.fn(),
    switchAutonomous: vi.fn(),
  },
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
vi.mock('@/api/ai.api', () => ({ getProviders: vi.fn().mockResolvedValue([]) }))
vi.mock('@/api/assistant.api', () => api)

import DashboardView from '@/views/DashboardView.vue'
import AssistantConversationView from '@/views/AssistantConversationView.vue'
import { useAssistant } from '@/composables/useAssistant'
import { useAuthStore } from '@/stores/auth.store'

/** The app at `path`, with the start page and the conversation page routed. */
async function mountAt(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/dashboard', component: DashboardView },
      { path: '/assistant/:id(\\d+)', name: 'assistant-conversation', component: AssistantConversationView },
      { path: '/:rest(.*)*', component: { render: () => null } },
    ],
  })
  await router.push(path)
  const w = mount({ render: () => h(RouterView) }, {
    global: { plugins: [router, createI18n({ legacy: false, locale: 'en', messages: { en } })] },
  })
  await flushPromises()
  return Object.assign(w, { router })
}
const mountDashboard = () => mountAt('/dashboard')

describe('start page with the assistant', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    api.getChatProvider.mockResolvedValue({ name: 'Local', provider_type: 'ollama', model_name: 'qwen3' })
    api.listConversations.mockResolvedValue([])
    api.getTestBuilding.mockResolvedValue({ available: false })
  })

  it('offers building and repairing a test only when test building is available (#114)', async () => {
    const tiles = async () =>
      (await mountDashboard()).findAll('[data-testid="assistant-tiles"] button').map((b) => b.text())
    expect(await tiles()).not.toContain('Repair the last failed run')
    api.getTestBuilding.mockResolvedValue({ available: true })
    const shown = await tiles()
    expect(shown).toContain('Build a test for project … that checks …')
    expect(shown).toContain('Repair the last failed run')
  })

  it('shows the prompt above the dashboard with the flag on and a provider', async () => {
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-chat"]').exists()).toBe(true)
    expect(w.find('[data-testid="tip-of-the-day"]').exists()).toBe(true)
  })

  it('is the plain dashboard with the flag off', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: false }, locked: {} })
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-chat"]').exists()).toBe(false)
    expect(w.find('[data-testid="tip-of-the-day"]').exists()).toBe(true)
  })

  it('names the provider in use near the prompt', async () => {
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-provider"]').text()).toBe('Sent to Local (qwen3)')
  })

  it('without an opted-in provider there is no prompt, but the setup card (AssistantSetup.spec)', async () => {
    api.getChatProvider.mockResolvedValue(null)
    useAuthStore().user = { id: 1, role: 'admin' } as never
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-chat"]').exists()).toBe(false)
    expect(w.find('[data-testid="assistant-setup"]').exists()).toBe(true)
  })

  it('orders prompt, tiles, recent conversations, then the dashboard', async () => {
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    const html = (await mountDashboard()).html()
    const at = (id: string) => html.indexOf(`data-testid="${id}"`)
    expect(at('assistant-chat')).toBeGreaterThanOrEqual(0)
    expect(at('assistant-chat')).toBeLessThan(at('assistant-tiles'))
    expect(at('assistant-tiles')).toBeLessThan(at('assistant-recent'))
    expect(at('assistant-recent')).toBeLessThan(at('tip-of-the-day'))
  })

  it('a tile fills the prompt and does not send', async () => {
    const w = await mountDashboard()
    const tile = w.find('[data-testid="assistant-tiles"] button')
    await tile.trigger('click')
    const prompt = w.find<HTMLTextAreaElement>('#assistant-input').element
    expect(prompt.value).toBe(tile.text())
    expect(api.createConversation).not.toHaveBeenCalled()
    expect(api.streamMessage).not.toHaveBeenCalled()
  })

  it('opens a recent conversation on its own page', async () => {
    useAssistant().reset()
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    api.getConversation.mockResolvedValue({
      id: 3,
      title: 'Earlier',
      messages: [{ role: 'user', content: 'Why did it fail?' }],
    })
    const w = await mountDashboard()
    await w.find('[data-testid="conversation-open-3"]').trigger('click')
    await flushPromises()
    expect(w.router.currentRoute.value.fullPath).toBe('/assistant/3')
    expect(api.getConversation).toHaveBeenCalledWith(3)
    expect(w.find('h1').text()).toBe('Earlier')
    expect(w.find('[role="log"]').text()).toContain('Why did it fail?')
    expect(w.find('[data-testid="assistant-tiles"]').exists()).toBe(false)
  })

  it('renames a conversation by keyboard', async () => {
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    api.renameConversation.mockResolvedValue({ id: 3, title: 'Order process' })
    const w = await mountDashboard()
    await w.find('[data-testid="conversation-rename-3"]').trigger('click')
    const input = w.find('[data-testid="conversation-title-3"]')
    await input.setValue('Order process')
    await input.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(api.renameConversation).toHaveBeenCalledWith(3, 'Order process')
    expect(w.find('[data-testid="conversation-open-3"]').text()).toBe('Order process')
  })

  it('deletes a conversation after confirmation', async () => {
    vi.stubGlobal('confirm', vi.fn(() => true))
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    api.deleteConversation.mockResolvedValue(undefined)
    const w = await mountDashboard()
    await w.find('[data-testid="conversation-delete-3"]').trigger('click')
    await flushPromises()
    expect(api.deleteConversation).toHaveBeenCalledWith(3)
    expect(w.find('[data-testid="conversation-open-3"]').exists()).toBe(false)
  })
})

describe('the assistant chat during and after a turn', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    api.getChatProvider.mockResolvedValue({ name: 'Local', provider_type: 'ollama', model_name: 'qwen3' })
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    useAssistant().reset() // the composable is a singleton
    api.getTestBuilding.mockResolvedValue({ available: true, autonomous: true })
  })

  it('auto mode is switched at the start page prompt, before the first message is sent', async () => {
    const order: string[] = []
    api.createConversation.mockImplementation(async () => (order.push('create'), { id: 7, title: '' }))
    api.switchAutonomous.mockImplementation(async (_id: number, on: boolean) => (order.push('auto'), { id: 7, title: '', autonomous: on }))
    api.streamMessage.mockImplementation((_id: number, _c: string, h: { onOpen: () => void }) => {
      order.push('message')
      h.onOpen()
      return new Promise(() => {})
    })
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-autonomous"]').exists()).toBe(false) // off by default
    await w.find('[data-testid="assistant-autonomous-switch"]').setValue(true)
    expect(w.find('[data-testid="assistant-autonomous"]').text()).toContain('Auto mode is on')
    await w.find('#assistant-input').setValue('Repair it')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    expect(order).toEqual(['create', 'auto', 'message'])
    expect(api.switchAutonomous).toHaveBeenCalledWith(7, true, false)
    expect(w.router.currentRoute.value.fullPath).toBe('/assistant/7')
    expect(w.find('[data-testid="assistant-autonomous-off"]').exists()).toBe(true)
    expect(useAssistant().autonomousNext.value).toBe(false) // the next one starts off again
  })

  it('a refused auto mode sends nothing and keeps the words', async () => {
    api.createConversation.mockResolvedValue({ id: 7, title: '' })
    api.switchAutonomous.mockRejectedValue(new Error('Autonomous building is switched off.'))
    const w = await mountDashboard()
    await w.find('[data-testid="assistant-autonomous-switch"]').setValue(true)
    await w.find('#assistant-input').setValue('Repair it')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    expect(api.streamMessage).not.toHaveBeenCalled()
    expect(w.find('[role="alert"]').text()).toContain('switched off')
    expect(w.find<HTMLTextAreaElement>('#assistant-input').element.value).toBe('Repair it')
  })

  it('names the tools used and hides their raw results', async () => {
    api.getConversation.mockResolvedValue({
      id: 3,
      title: 'Earlier',
      messages: [
        { id: 1, role: 'user', content: 'Look' },
        { id: 2, role: 'assistant', content: '', tool_calls: [{ id: 'c1', name: 'echo', arguments: {} }] },
        { id: 3, role: 'tool', content: 'RAW RESULT', tool_call_id: 'c1' },
        { id: 4, role: 'assistant', content: 'Found it.' },
      ],
    })
    const w = await mountAt('/assistant/3')
    const chat = w.find('[data-testid="assistant-chat"]').text()
    expect(chat).toContain('Used tool: echo')
    expect(chat).toContain('Found it.')
    expect(chat).not.toContain('RAW RESULT')
  })

  it('offers stop instead of send while an answer runs', async () => {
    api.createConversation.mockResolvedValue({ id: 7, title: '' })
    api.streamMessage.mockImplementation((_id: number, _c: string, h: { onOpen: () => void }) => {
      h.onOpen()
      return new Promise(() => {}) // the answer keeps running
    })
    api.stopAnswer.mockResolvedValue(undefined)
    const w = await mountDashboard()
    await w.find('#assistant-input').setValue('A long question')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    expect(w.router.currentRoute.value.fullPath).toBe('/assistant/7')

    const stop = w.find('form.assistant__prompt button')
    expect(stop.text()).toBe('Stop')
    await stop.trigger('click')
    expect(api.stopAnswer).toHaveBeenCalledWith(7)
  })

  it('sending from the start page lands on the conversation page, where the answer streams', async () => {
    api.createConversation.mockResolvedValue({ id: 7, title: '' })
    let finish = () => {}
    api.streamMessage.mockImplementation(
      (_id: number, _c: string, h: { onOpen: () => void; onDelta: (t: string) => void; onDone: (d: object) => void }) => {
        h.onOpen()
        h.onDelta('Hello')
        return new Promise<void>((resolve) => (finish = () => (h.onDone({ tokens_used: 3 }), resolve())))
      },
    )
    const w = await mountDashboard()
    await w.find('#assistant-input').setValue('Hi there')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    expect(w.router.currentRoute.value.fullPath).toBe('/assistant/7')
    expect(w.find('[data-testid="assistant-tiles"]').exists()).toBe(false)
    // The page did not reload the conversation mid-stream: the answer streams on.
    expect(api.getConversation).not.toHaveBeenCalled()
    expect(w.find('[role="log"]').text()).toContain('Hi there')
    expect(w.find('[role="log"]').text()).toContain('Hello')

    api.getConversation.mockResolvedValue({
      id: 7,
      title: 'Hi there',
      messages: [
        { id: 1, role: 'user', content: 'Hi there' },
        { id: 2, role: 'assistant', content: 'Hello' },
      ],
    })
    finish()
    await flushPromises()
    expect(w.find('h1').text()).toBe('Hi there')
  })

  it('back on the start page during an answer, the next message still begins a new conversation', async () => {
    api.createConversation.mockResolvedValueOnce({ id: 7, title: '' }).mockResolvedValueOnce({ id: 8, title: '' })
    let finish = () => {}
    api.streamMessage.mockImplementation((_id: number, _c: string, h: { onOpen: () => void; onDone: (d: object) => void }) => {
      h.onOpen()
      return new Promise<void>((resolve) => (finish = () => (h.onDone({ tokens_used: 1 }), resolve())))
    })
    api.getConversation.mockImplementation(async (id: number) => ({ id, title: 'T', messages: [] }))
    const w = await mountDashboard()
    await w.find('#assistant-input').setValue('First')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    await w.router.push('/dashboard')
    await flushPromises()
    finish()
    await flushPromises()

    await w.find('#assistant-input').setValue('Second')
    await w.find('form.assistant__prompt').trigger('submit')
    await flushPromises()
    expect(api.createConversation).toHaveBeenCalledTimes(2)
    expect(api.streamMessage).toHaveBeenLastCalledWith(8, 'Second', expect.anything())
    expect(w.router.currentRoute.value.fullPath).toBe('/assistant/8')
  })

  it('quick back and forward shows the conversation of the address, whichever answer comes last', async () => {
    let late = (_: unknown) => {}
    api.getConversation.mockImplementation((id: number) =>
      id === 3
        ? new Promise((resolve) => (late = resolve))
        : Promise.resolve({ id, title: 'Newer', messages: [] }),
    )
    const w = await mountAt('/assistant/3')
    await w.router.push('/assistant/4')
    await flushPromises()
    late({ id: 3, title: 'Older', messages: [] })
    await flushPromises()
    expect(w.find('h1').text()).toBe('Newer')
  })

  it('a reload of the conversation page shows the stored conversation', async () => {
    api.getConversation.mockResolvedValue({
      id: 3,
      title: 'Earlier',
      messages: [{ id: 1, role: 'user', content: 'Why did it fail?' }],
    })
    const w = await mountAt('/assistant/3')
    expect(api.getConversation).toHaveBeenCalledWith(3)
    expect(w.find('h1').text()).toBe('Earlier')
    expect(w.find('[role="log"]').text()).toContain('Why did it fail?')
  })

  it('back on the start page shows the prompt, not the conversation', async () => {
    api.getConversation.mockResolvedValue({
      id: 3,
      title: 'Earlier',
      messages: [{ id: 1, role: 'user', content: 'Why did it fail?' }],
    })
    const w = await mountAt('/assistant/3')
    await w.router.push('/dashboard')
    await flushPromises()
    expect(w.find('[role="log"]').exists()).toBe(false)
    expect(w.find('#assistant-input').exists()).toBe(true)
    expect(w.find('[data-testid="assistant-tiles"]').exists()).toBe(true)
  })

  it('a conversation that is gone says so and links to the start page', async () => {
    api.getConversation.mockRejectedValue(new Error('404'))
    const w = await mountAt('/assistant/99')
    expect(w.find('[data-testid="assistant-missing"]').text()).toContain('This conversation does not exist')
    expect(w.find('[data-testid="assistant-missing"] a').attributes('href')).toBe('/dashboard')
  })
})
