import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

const { getFeatures, getProviders, api } = vi.hoisted(() => ({
  getFeatures: vi.fn(),
  getProviders: vi.fn(),
  api: {
    listConversations: vi.fn(),
    getConversation: vi.fn(),
    createConversation: vi.fn(),
    renameConversation: vi.fn(),
    deleteConversation: vi.fn(),
    streamMessage: vi.fn(),
  },
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
vi.mock('@/api/ai.api', () => ({ getProviders }))
vi.mock('@/api/assistant.api', () => api)
vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))

import DashboardView from '@/views/DashboardView.vue'

async function mountDashboard() {
  const w = mount(DashboardView, {
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
  })
  await flushPromises()
  return w
}

describe('start page with the assistant', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    getProviders.mockResolvedValue([{ id: 1 }])
    api.listConversations.mockResolvedValue([])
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

  it('is the plain dashboard without a provider', async () => {
    getProviders.mockResolvedValue([])
    const w = await mountDashboard()
    expect(w.find('[data-testid="assistant-chat"]').exists()).toBe(false)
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

  it('opens a recent conversation on click', async () => {
    api.listConversations.mockResolvedValue([{ id: 3, title: 'Earlier' }])
    api.getConversation.mockResolvedValue({
      id: 3,
      title: 'Earlier',
      messages: [{ role: 'user', content: 'Why did it fail?' }],
    })
    const w = await mountDashboard()
    await w.find('[data-testid="conversation-open-3"]').trigger('click')
    await flushPromises()
    expect(api.getConversation).toHaveBeenCalledWith(3)
    expect(w.find('[data-testid="assistant-chat"]').text()).toContain('Why did it fail?')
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
