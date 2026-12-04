/**
 * A session in the user's browser (#117): once its start is approved, the
 * conversation says what to do (attach a tab in the RoboScope extension) and
 * shows the session's state, until it ends.
 */
import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises, RouterLinkStub, enableAutoUnmount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import de from '@/i18n/locales/de'
import fr from '@/i18n/locales/fr'
import es from '@/i18n/locales/es'
import type { PendingAction } from '@/api/assistant.api'

const { getSession } = vi.hoisted(() => ({ getSession: vi.fn() }))
vi.mock('@/api/assistant.api', () => ({ getSession }))
vi.mock('@/api/governance.api', () => ({}))
vi.mock('@/api/ai.api', () => ({}))

import AssistantChat from '@/components/assistant/AssistantChat.vue'
import { useAssistant } from '@/composables/useAssistant'

enableAutoUnmount(afterEach)
afterEach(() => {
  getSession.mockReset()
  vi.useRealTimers()
})

const start = (runsIn: string, state: PendingAction['state'] = 'executed'): PendingAction => ({
  id: 4,
  tool_call_id: 'c1',
  action: 'POST /sessions/{conversation_id}/{repo_id}',
  values: { conversation_id: 1, repo_id: 2, target: 'shop', runs_in: runsIn },
  classification: 'changing',
  state,
  status_code: 200,
  outcome: '{}',
  plan_id: null,
  step: null,
  created_at: '',
  updated_at: '',
})

async function show(actions: PendingAction[], locale = 'en') {
  useAssistant().current.value = {
    id: 1,
    title: 't',
    provider_name: null,
    tokens_used: 0,
    tokens_estimated: false,
    created_at: '',
    updated_at: '',
    messages: [{ role: 'user', content: 'Build a login test in my browser' }],
    actions,
  }
  const w = mount(AssistantChat, {
    props: { page: true },
    global: {
      plugins: [createI18n({ legacy: false, locale, messages: { en, de, fr, es } })],
      stubs: { RouterLink: RouterLinkStub },
    },
  })
  await flushPromises()
  return w
}

describe('a session in the user browser', () => {
  it('while it waits, says to attach a tab in the extension; then shows it attached', async () => {
    vi.useFakeTimers()
    getSession.mockResolvedValueOnce({ target: 'shop', runs_in: 'browser', status: 'waiting' })
    const w = await show([start('browser')])
    const hint = w.get('[data-testid="assistant-browser-session"]')
    expect(hint.attributes('data-status')).toBe('waiting')
    expect(hint.text()).toContain('waiting for a tab')
    expect(hint.text()).toContain('open the RoboScope extension in Chrome')
    expect(hint.text()).toContain('target shop')
    expect(getSession).toHaveBeenCalledWith(1)

    getSession.mockResolvedValueOnce({ target: 'shop', runs_in: 'browser', status: 'attached' })
    await vi.advanceTimersByTimeAsync(4000)
    expect(w.get('[data-testid="assistant-browser-session"]').text()).toContain('runs in the tab you attached')

    getSession.mockResolvedValueOnce(null) // ended: detached, stopped or idle
    await vi.advanceTimersByTimeAsync(4000)
    expect(w.find('[data-testid="assistant-browser-session"]').exists()).toBe(false)
    await vi.advanceTimersByTimeAsync(20000)
    expect(getSession).toHaveBeenCalledTimes(3) // no polling after the end
  })

  it.each(['de', 'fr', 'es'])('is said in %s', async (locale) => {
    getSession.mockResolvedValue({ target: 'shop', runs_in: 'browser', status: 'waiting' })
    const w = await show([start('browser')], locale)
    const text = w.get('[data-testid="assistant-browser-session"]').text()
    expect(text).toContain('RoboScope')
    expect(text).not.toContain('open the RoboScope extension in Chrome')
  })

  it('is not shown for a session on the server, or a start not approved', async () => {
    await show([start('server'), start('browser', 'pending')])
    expect(getSession).not.toHaveBeenCalled()
  })
})
