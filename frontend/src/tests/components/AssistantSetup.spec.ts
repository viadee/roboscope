/**
 * The start page's setup card while the assistant is not ready: which steps an
 * administrator still has to do, each a deep link into the settings; a hint for
 * everyone else; gone once ready or dismissed.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { h } from 'vue'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'
import en from '@/i18n/locales/en'

const { getFeatures, getProviders, api } = vi.hoisted(() => ({
  getFeatures: vi.fn(),
  getProviders: vi.fn(),
  api: {
    listConversations: vi.fn(),
    getChatProvider: vi.fn(),
    getTestBuilding: vi.fn(),
  },
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
vi.mock('@/api/ai.api', () => ({ getProviders }))
vi.mock('@/api/assistant.api', () => api)

import DashboardView from '@/views/DashboardView.vue'
import { useAuthStore } from '@/stores/auth.store'

const toolProvider = { assistant_opt_in: false, supports_tools: true }
let stored: Record<string, string> = {}

async function mountDashboard(role = 'admin') {
  useAuthStore().user = { id: 7, role } as never
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/dashboard', component: DashboardView },
      { path: '/:rest(.*)*', component: { render: () => null } },
    ],
  })
  await router.push('/dashboard')
  const w = mount({ render: () => h(RouterView) }, {
    global: { plugins: [router, createI18n({ legacy: false, locale: 'en', messages: { en } })] },
  })
  await flushPromises()
  return Object.assign(w, { router })
}
const card = (w: Awaited<ReturnType<typeof mountDashboard>>) => w.find('[data-testid="assistant-setup"]')
const done = (w: Awaited<ReturnType<typeof mountDashboard>>) =>
  Object.fromEntries(
    w.findAll('[data-testid^="assistant-setup-step-"]').map((s) => [
      s.attributes('data-testid')!.replace('assistant-setup-step-', ''),
      s.attributes('data-done') === 'true',
    ]),
  )

describe('assistant setup card', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    stored = { access_token: 'tok' }
    vi.mocked(localStorage.getItem).mockImplementation((k: string) => stored[k] ?? null)
    vi.mocked(localStorage.setItem).mockImplementation((k: string, v: string) => void (stored[k] = v))
    getFeatures.mockResolvedValue({ flags: { assistant: false }, locked: {} })
    getProviders.mockResolvedValue([])
    api.getChatProvider.mockResolvedValue(null)
    api.listConversations.mockResolvedValue([])
    api.getTestBuilding.mockResolvedValue({ available: false })
  })

  it('a fresh install: an administrator sees all three steps open, above the dashboard', async () => {
    const w = await mountDashboard()
    expect(done(w)).toEqual({ enable: false, provider: false, optIn: false })
    expect(w.find('[data-testid="tip-of-the-day"]').exists()).toBe(true)
    expect(w.html().indexOf('assistant-setup')).toBeLessThan(w.html().indexOf('tip-of-the-day'))
  })

  it('switched on, no provider yet', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    expect(done(await mountDashboard())).toEqual({ enable: true, provider: false, optIn: false })
  })

  it('a provider, not allowed for the assistant', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    getProviders.mockResolvedValue([toolProvider])
    expect(done(await mountDashboard())).toEqual({ enable: true, provider: true, optIn: false })
  })

  it('an opted-in provider that cannot call tools does not count', async () => {
    getProviders.mockResolvedValue([{ assistant_opt_in: true, supports_tools: false }])
    expect(done(await mountDashboard())).toEqual({ enable: false, provider: true, optIn: false })
  })

  it('provider allowed, only the switch is off', async () => {
    getProviders.mockResolvedValue([{ ...toolProvider, assistant_opt_in: true }])
    expect(done(await mountDashboard())).toEqual({ enable: false, provider: true, optIn: true })
  })

  it('each step leads to the exact place in the settings', async () => {
    const w = await mountDashboard()
    await w.find('[data-testid="assistant-setup-go-enable"]').trigger('click')
    await flushPromises()
    expect(w.router.currentRoute.value.fullPath).toBe('/settings?tab=ai&focus=features.assistant')

    await w.router.push('/dashboard')
    await flushPromises()
    await w.find('[data-testid="assistant-setup-go-optIn"]').trigger('click')
    await flushPromises()
    expect(w.router.currentRoute.value.fullPath).toBe('/settings?tab=ai&focus=providers')
  })

  it('a non-administrator is told to ask an administrator, without steps', async () => {
    const w = await mountDashboard('runner')
    expect(card(w).text()).toContain('Ask an administrator')
    expect(w.findAll('[data-testid^="assistant-setup-step-"]')).toHaveLength(0)
  })

  it('is gone once the assistant is ready: the prompt instead', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    api.getChatProvider.mockResolvedValue({ name: 'Local', provider_type: 'ollama', model_name: 'qwen3' })
    const w = await mountDashboard()
    expect(card(w).exists()).toBe(false)
    expect(w.find('[data-testid="assistant-chat"]').exists()).toBe(true)
  })

  it('is gone for a user below the role floor (refused), not "not set up"', async () => {
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    api.getChatProvider.mockRejectedValue(new Error('403'))
    const w = await mountDashboard('viewer')
    expect(card(w).exists()).toBe(false)
  })

  it('can be dismissed, per user, and stays dismissed', async () => {
    const w = await mountDashboard()
    await w.find('[data-testid="assistant-setup-dismiss"]').trigger('click')
    expect(card(w).exists()).toBe(false)
    expect(stored.roboscope_assistant_setup_dismissed_7).toBe('true')
    expect(w.find('[data-testid="tip-of-the-day"]').exists()).toBe(true)
    expect(card(await mountDashboard()).exists()).toBe(false)
  })

  it('still shows when the browser storage throws', async () => {
    vi.mocked(localStorage.getItem).mockImplementation((k: string) => {
      if (k === 'access_token') return 'tok'
      throw new Error('blocked')
    })
    vi.mocked(localStorage.setItem).mockImplementation(() => {
      throw new Error('blocked')
    })
    const w = await mountDashboard()
    expect(card(w).exists()).toBe(true)
    await w.find('[data-testid="assistant-setup-dismiss"]').trigger('click')
    expect(card(w).exists()).toBe(false)
  })
})
