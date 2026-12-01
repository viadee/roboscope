import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

const { getFeatures, getProviders } = vi.hoisted(() => ({
  getFeatures: vi.fn(),
  getProviders: vi.fn(),
}))
vi.mock('@/api/governance.api', () => ({ getFeatures }))
vi.mock('@/api/ai.api', () => ({ getProviders }))
vi.mock('@/api/assistant.api', () => ({ listConversations: vi.fn().mockResolvedValue([]) }))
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
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    getFeatures.mockResolvedValue({ flags: { assistant: true }, locked: {} })
    getProviders.mockResolvedValue([{ id: 1 }])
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
})
