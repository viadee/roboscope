import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import AssistantPendingAction from '@/components/assistant/AssistantPendingAction.vue'
import type { PendingAction } from '@/api/assistant.api'

const pending: PendingAction = {
  id: 4,
  tool_call_id: 'c1',
  action: 'POST /runs',
  values: { repository_id: 1, target_path: 'orders.robot', variables: { STAGE: 'test' } },
  classification: 'change',
  state: 'pending',
  status_code: null,
  outcome: null,
  created_at: '',
  updated_at: '',
}

function mountCard(action: PendingAction, disabled = false) {
  return mount(AssistantPendingAction, {
    props: { action, disabled },
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
  })
}

describe('AssistantPendingAction', () => {
  it('shows the action and its values in plain words, with Approve and Decline', async () => {
    const w = mountCard(pending)

    expect(w.text()).toContain('Start a run')
    expect(w.text()).toContain('Tests')
    expect(w.text()).toContain('orders.robot')
    expect(w.text()).toContain('{"STAGE":"test"}')
    expect(w.text()).toContain('Waiting for your approval')
    const [approve, decline] = w.findAll('button')
    expect(approve.text()).toBe('Approve')
    expect(approve.attributes('type')).toBe('button') // native buttons: keyboard-operable
    await approve.trigger('click')
    await decline.trigger('click')
    expect(w.emitted('approve')).toHaveLength(1)
    expect(w.emitted('decline')).toHaveLength(1)
  })

  it('cannot be decided while the assistant is answering', () => {
    const w = mountCard(pending, true)
    expect(w.findAll('button').every((b) => b.attributes('disabled') !== undefined)).toBe(true)
  })

  it('shows the outcome once executed, without buttons', () => {
    const w = mountCard({ ...pending, state: 'executed', status_code: 201, outcome: '{"id":9}' })
    expect(w.findAll('button')).toHaveLength(0)
    expect(w.text()).toContain('Done.')
    expect(w.find('details').text()).toContain('{"id":9}')
  })
})
