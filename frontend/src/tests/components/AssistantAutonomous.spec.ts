import { describe, it, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import de from '@/i18n/locales/de'
import fr from '@/i18n/locales/fr'
import es from '@/i18n/locales/es'
import AssistantAutonomous from '@/components/assistant/AssistantAutonomous.vue'
import AssistantPendingAction from '@/components/assistant/AssistantPendingAction.vue'
import { useAuthStore } from '@/stores/auth.store'
import type { PendingAction } from '@/api/assistant.api'

vi.mock('@/api/repos.api', () => ({ getRepo: vi.fn().mockResolvedValue({ id: 1, name: 'shop' }) }))
vi.mock('@/api/environments.api', () => ({ getEnvironment: vi.fn() }))
vi.mock('@/api/execution.api', () => ({
  getRun: vi.fn().mockResolvedValue({ id: 7, status: 'passed' }),
  getRunFailures: vi.fn().mockRejectedValue(new Error('404')),
}))
vi.mock('@/api/assistant.api', () => ({ getWorkspace: vi.fn(), discardWorkspace: vi.fn() }))

const i18n = () => createI18n({ legacy: false, locale: 'en', messages: { en } })
const global = { plugins: [i18n()], stubs: { RouterLink: { template: '<a><slot /></a>' } } }

function mountSwitch(on: boolean, available: boolean, toggle = vi.fn().mockResolvedValue(undefined), accept = false) {
  const setAccept = vi.fn().mockResolvedValue(undefined)
  const props = { on, available, toggle, accept, setAccept }
  return { w: mount(AssistantAutonomous, { props, global }), toggle, setAccept }
}

describe('AssistantAutonomous', () => {
  it('offers the switch when it may be switched on, and switches it with one click', async () => {
    const { w, toggle } = mountSwitch(false, true)
    expect(w.text()).toContain('Auto mode')
    expect(w.find('[data-testid="assistant-autonomous"]').exists()).toBe(false)
    await w.find('[data-testid="assistant-autonomous-switch"]').setValue(true)
    expect(toggle).toHaveBeenCalledWith(true)
  })

  it('tells an administrator where to switch it on when it is not available', () => {
    useAuthStore().user = { id: 1, role: 'admin' } as never
    const { w } = mountSwitch(false, false)
    expect(w.find('[data-testid="assistant-autonomous-switch"]').exists()).toBe(false)
    expect(w.find('[data-testid="assistant-autonomous-setup"]').text()).toContain('switched off on this instance')
    useAuthStore().user = null
  })

  it('offers nothing when the flags or the role do not allow it', () => {
    const { w } = mountSwitch(false, false)
    expect(w.find('[data-testid="assistant-autonomous-switch"]').exists()).toBe(false)
    expect(w.text()).toBe('')
  })

  it('shows a permanent notice while on, with one click to switch it off, even when no longer available', async () => {
    const { w, toggle } = mountSwitch(true, false)
    const notice = w.find('[data-testid="assistant-autonomous"]')
    expect(notice.attributes('role')).toBe('status')
    expect(notice.text()).toContain('Auto mode is on')
    expect(notice.text()).toContain('Accepting the change into the project still asks')
    await w.find('[data-testid="assistant-autonomous-off"]').trigger('click')
    expect(toggle).toHaveBeenCalledWith(false)
  })

  it('takes proven changes over at once when the user ticks it, and says so', async () => {
    const off = mountSwitch(true, true)
    await off.w.find('[data-testid="assistant-auto-accept"]').setValue(true)
    expect(off.setAccept).toHaveBeenCalledWith(true)
    const on = mountSwitch(true, true, undefined, true).w
    expect(on.text()).toContain('puts the passed change straight into the project')
    expect(on.text()).toContain('Publishing, actions that cannot be undone and everything else still ask')
  })

  it("shows the server's reason when switching on is refused", async () => {
    const toggle = vi.fn().mockRejectedValue(new Error('Autonomous building is switched off on this instance.'))
    const { w } = mountSwitch(false, true, toggle)
    await w.find('[data-testid="assistant-autonomous-switch"]').setValue(true)
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toBe('Autonomous building is switched off on this instance.')
  })

  it('has its words in every locale', () => {
    for (const messages of [en, de, fr, es]) {
      const a = (messages as { assistant: { autonomous: Record<string, string>; action: Record<string, unknown> } })
        .assistant
      expect(Object.keys(a.autonomous).sort()).toEqual(['help', 'label', 'off', 'on', 'unavailable'])
      expect(a.action.automatic).toBeTruthy()
    }
  })
})

const run: PendingAction = {
  id: 9,
  tool_call_id: 'c1',
  action: 'POST /workspaces/{conversation_id}/{repo_id}/runs',
  values: { conversation_id: 3, repo_id: 1, path: 'tests', diff_sha256: 'abc' },
  classification: 'change',
  state: 'executed',
  status_code: 200,
  outcome: '{"id":7}',
  plan_id: null,
  step: null,
  operation: 'run:7',
  automatic: true,
  created_at: '',
  updated_at: '',
}

describe('an action run by autonomous building', () => {
  it('is one compact entry marked as done automatically, without Approve or values', async () => {
    const w = mount(AssistantPendingAction, { props: { action: run }, global })
    await flushPromises()
    expect(w.find('[data-testid="assistant-action-automatic"]').exists()).toBe(true)
    expect(w.find('[data-testid="assistant-action"]').exists()).toBe(false)
    expect(w.text()).toContain("Run the assistant's changes")
    expect(w.find('[data-testid="assistant-action-state"]').text()).toContain(
      'Done automatically (autonomous building).',
    )
    expect(w.findAll('button').map((b) => b.text())).not.toContain('Approve')
    expect(w.find('dl').exists()).toBe(false)
  })

  it('that asks after all shows why on its card', () => {
    const outcome = 'Not run automatically: the change check refused it (tests/a.robot adds the keyword Run Process).'
    const pending = { ...run, state: 'pending' as const, automatic: false, outcome, operation: null }
    const w = mount(AssistantPendingAction, { props: { action: pending }, global })
    expect(w.find('[data-testid="assistant-action-note"]').text()).toBe(outcome)
    expect(w.findAll('button').map((b) => b.text())).toContain('Approve')
  })
})
