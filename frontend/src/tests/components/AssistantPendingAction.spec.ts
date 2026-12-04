import { describe, it, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import AssistantPendingAction from '@/components/assistant/AssistantPendingAction.vue'
import AssistantPlan from '@/components/assistant/AssistantPlan.vue'
import type { PendingAction } from '@/api/assistant.api'

const { getRepo } = vi.hoisted(() => ({ getRepo: vi.fn() }))
vi.mock('@/api/repos.api', () => ({ getRepo }))
vi.mock('@/api/environments.api', () => ({ getEnvironment: vi.fn().mockRejectedValue(new Error('403')) }))
const { getRun } = vi.hoisted(() => ({ getRun: vi.fn() }))
vi.mock('@/api/execution.api', () => ({ getRun, getRunFailures: vi.fn().mockRejectedValue(new Error('404')) }))
const { getWorkspace } = vi.hoisted(() => ({ getWorkspace: vi.fn() }))
vi.mock('@/api/assistant.api', () => ({ getWorkspace, discardWorkspace: vi.fn() }))

const pending: PendingAction = {
  id: 4,
  tool_call_id: 'c1',
  action: 'POST /runs',
  values: { repository_id: 1, target_path: 'orders.robot', variables: { STAGE: 'test' } },
  classification: 'change',
  state: 'pending',
  status_code: null,
  outcome: null,
  plan_id: null,
  step: null,
  created_at: '',
  updated_at: '',
}

const i18n = () => createI18n({ legacy: false, locale: 'en', messages: { en } })

function mountCard(
  action: PendingAction,
  disabled = false,
  save?: (values: Record<string, unknown>) => Promise<void>,
) {
  getRepo.mockResolvedValue({ id: 1, name: 'orders' })
  return mount(AssistantPendingAction, {
    props: { action, disabled, save },
    global: { plugins: [i18n()], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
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

  it('says that a session start runs in the user\'s own browser, and names its target', () => {
    const start = { ...pending, action: 'POST /sessions/{conversation_id}/{repo_id}' }
    const values = { conversation_id: 3, repo_id: 1, target: 'shop' }
    const server = mountCard({ ...start, values }).text()
    const browser = mountCard({ ...start, values: { ...values, runs_in: 'browser' } }).text()
    expect(server).toContain('Start a session on the server')
    expect(browser).toContain('Start a session in your own browser')
    expect(browser).toContain('Target')
    expect(browser).toContain('shop')
  })

  it('shows a published change as a link, and only an http(s) one', () => {
    const PUBLISH = 'POST /workspaces/{conversation_id}/{repo_id}/publish'
    const published = { ...pending, action: PUBLISH, state: 'executed' as const }
    const w = mountCard({ ...published, link: 'https://github.com/acme/orders/pull/7' })
    const a = w.get('[data-testid="assistant-action-link"]')
    expect(a.attributes('href')).toBe('https://github.com/acme/orders/pull/7')
    expect(a.attributes('rel')).toBe('noopener noreferrer')
    expect(w.text()).toContain('Publish the assistant')
    const bad = mountCard({ ...published, link: 'javascript:alert(1)' })
    expect(bad.find('[data-testid="assistant-action-link"]').exists()).toBe(false)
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

  it('says that a webhook set up here sends unsigned until a secret is set', () => {
    const hook = { ...pending, action: 'POST /webhooks/hooks', values: { url: 'https://h/x' } }
    expect(mountCard(hook).text()).toContain('sends unsigned until you set a signing secret')
    expect(mountCard(pending).text()).not.toContain('unsigned')
  })
})

describe('AssistantPendingAction with a long operation (#99)', () => {
  it('shows that it waits for the run it started, with the run card, then its end', async () => {
    getRun.mockResolvedValue({ id: 12, status: 'running', target_path: '.', branch: 'main' })
    const running = { ...pending, state: 'running' as const, status_code: 201, operation: 'run:12' }
    const w = mountCard(running)
    await flushPromises()
    expect(w.text()).toContain('continues by itself when it ends')
    expect(w.find('[data-testid="assistant-block-run"]').text()).toContain('Run #12')
    expect(getRun).toHaveBeenCalledTimes(1)

    getRun.mockResolvedValue({ id: 12, status: 'failed', target_path: '.', branch: 'main' })
    await w.setProps({ action: { ...running, state: 'failed' } })
    await flushPromises()
    expect(getRun).toHaveBeenCalledTimes(2) // the card loads the ended run
    expect(w.text()).toContain('Started, but it did not succeed.')
    expect(w.text()).not.toContain('refused')
  })
})

describe('AssistantPendingAction names and editing', () => {
  it('shows the name beside an id the user may load, and the id alone otherwise', async () => {
    const w = mountCard({ ...pending, values: { repository_id: 1, environment_id: 2 } })
    await flushPromises()
    const shown = w.findAll('dd').map((d) => d.text())
    expect(shown).toEqual(['1 (orders)', '2'])
  })

  it('edits values with the keyboard and saves them typed as they were', async () => {
    const save = vi.fn().mockResolvedValue(undefined)
    const w = mountCard(pending, false, save)
    await w.findAll('button').find((b) => b.text() === 'Edit')!.trigger('click')

    const inputs = w.findAll('input')
    expect(w.find('label[for="action-4-target_path"]').text()).toBe('Tests')
    await inputs[1].setValue('smoke.robot')
    await inputs[2].setValue('{"STAGE":"prod"}')
    await w.find('form').trigger('submit')
    await flushPromises()

    expect(save).toHaveBeenCalledWith({
      repository_id: 1,
      target_path: 'smoke.robot',
      variables: { STAGE: 'prod' },
    })
    expect(w.find('form').exists()).toBe(false)
  })

  it('shows why the values were refused and keeps them for correction', async () => {
    const save = vi
      .fn()
      .mockRejectedValue(new Error("parameter 'repository_id' must be of type integer"))
    const w = mountCard(pending, false, save)
    await w.findAll('button').find((b) => b.text() === 'Edit')!.trigger('click')
    await w.findAll('input')[0].setValue('one')
    await w.find('form').trigger('submit')
    expect(w.find('[role="alert"]').text()).toContain('Repository (ID) is not a valid value')
    expect(save).not.toHaveBeenCalled()

    await w.findAll('input')[0].setValue('"one"')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('must be of type integer')
    expect(w.find('form').exists()).toBe(true)
  })

  it('shows a reference to an earlier step in plain words', () => {
    const w = mountCard({ ...pending, values: { repository_id: { from_step: 1, field: 'id' } } })
    expect(w.text()).toContain('the result of step 1: id')
  })

  // Chat-first review: the card never asks to approve a target nobody saw.
  const deleteStep = {
    ...pending,
    action: 'DELETE /repos/{repo_id}',
    classification: 'irreversible',
    plan_id: 3,
    step: 2,
    values: { repo_id: { from_step: 1, field: 'id' } },
  }

  it('once the earlier step ran, shows the value it takes and its name, not the pointer', async () => {
    const w = mountCard({ ...deleteStep, resolved: { repo_id: 1 } })
    await flushPromises()
    expect(w.find('dd').text()).toBe('1 (orders)')
    expect(w.text()).not.toContain('the result of step')
    const approve = w.findAll('button').find((b) => b.text() === 'Approve')!
    expect(approve.attributes('disabled')).toBeUndefined()
  })

  it('an irreversible step cannot be approved before the value it takes is known', () => {
    const w = mountCard(deleteStep)
    const approve = w.findAll('button').find((b) => b.text() === 'Approve')!
    expect(approve.attributes('disabled')).toBeDefined()
    expect(w.text()).toContain('once step 1 has run')
  })
})

describe('AssistantPlan', () => {
  const step = (id: number, n: number, extra: Partial<PendingAction> = {}): PendingAction => ({
    ...pending,
    id,
    plan_id: 10,
    step: n,
    ...extra,
  })

  function mountPlan(steps: PendingAction[]) {
    getRepo.mockResolvedValue({ id: 1, name: 'orders' })
    return mount(AssistantPlan, {
      props: { steps, save: vi.fn() },
      global: { plugins: [i18n()], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
  }

  it('lists the steps in order with their state; an irreversible one is approved on its own', async () => {
    const w = mountPlan([
      step(12, 2, {
        action: 'DELETE /repos/{repo_id}',
        classification: 'irreversible',
        values: { repo_id: 1 },
      }),
      step(10, 1, { state: 'executed', outcome: '{"id":1}' }),
    ])

    const items = w.findAll('ol > li')
    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('Done.')
    expect(items[1].text()).toContain('Delete a repository')
    expect(items[1].text()).toContain('Irreversible')
    // Only an irreversible step is left: Approve plan would accept nothing.
    expect(w.find('[data-testid="assistant-plan-approve"]').exists()).toBe(false)
    await items[1].findAll('button').find((b) => b.text() === 'Approve')!.trigger('click')
    expect(w.emitted('approve')![0][0]).toMatchObject({ id: 12 })
  })

  it('offers Approve plan while a changing step is pending', async () => {
    const w = mountPlan([step(10, 1), step(11, 2, { state: 'accepted' })])
    const button = w.find('[data-testid="assistant-plan-approve"]')
    expect(button.attributes('type')).toBe('button')
    await button.trigger('click')
    expect(w.emitted('approvePlan')).toHaveLength(1)
    // An accepted step can still be declined before it runs.
    const second = w.findAll('ol > li')[1]
    expect(second.text()).toContain('waits for the steps before it')
    await second.find('button').trigger('click')
    expect(w.emitted('decline')![0][0]).toMatchObject({ id: 11 })
  })
})

describe('AssistantPendingAction for any action of the application (#100)', () => {
  it('names an action and fields it has no words for by the API schema, else by name', () => {
    const w = mountCard({
      ...pending,
      action: 'POST /stats/quarantine',
      summary: 'Add Flaky Quarantine',
      labels: { suite_name: 'Suite Name' },
      values: { suite_name: 'Orders', odd_field: 3 },
    })

    expect(w.find('.pending-action__title').text()).toContain('Add Flaky Quarantine')
    expect(w.find('.pending-action__title').text()).toContain('POST /stats/quarantine')
    expect(w.findAll('dt').map((d) => d.text())).toEqual(['Suite Name', 'odd_field'])
  })

  it('shows a long or nested value as a readable block, and edits it in a text area', async () => {
    const content = '*** Test Cases ***\nOrder Is Placed\n    Log    placed\n'
    const config = { args: ['--dryrun'], modifiers: [{ name: 'a'.repeat(60), args: ['x'] }] }
    const save = vi.fn().mockResolvedValue(undefined)
    const w = mountCard(
      { ...pending, action: 'PUT /explorer/{repo_id}/file', values: { content, advanced_config: config } },
      false,
      save,
    )

    const blocks = w.findAll('pre.pending-action__long')
    expect(blocks).toHaveLength(2)
    expect(blocks[0].text()).toContain('Order Is Placed')
    expect(blocks[1].text()).toContain('"modifiers": [')
    await w.findAll('button').find((b) => b.text() === 'Edit')!.trigger('click')
    expect(w.findAll('textarea')).toHaveLength(2)
    await w.find('form').trigger('submit')
    expect(save).toHaveBeenCalledWith({ content, advanced_config: config })
  })
})

describe('accepting a workspace (#112)', () => {
  const accept: PendingAction = {
    ...pending,
    action: 'POST /workspaces/{conversation_id}/{repo_id}/accept',
    values: { conversation_id: 9, repo_id: 1, diff_sha256: 'd1' },
  }

  it('shows the diff it accepts, loaded fresh', async () => {
    getWorkspace.mockResolvedValue({ repo_id: 1, kind: 'git', branch: 'assistant/c9', diff: '+new', digest: 'd1' })
    const w = mountCard(accept)
    await flushPromises()
    expect(w.text()).toContain("Accept the assistant's changes")
    expect(getWorkspace).toHaveBeenCalledWith(9, 1)
    expect(w.find('[data-testid="assistant-block-workspace"]').text()).toContain('+new')
    expect(w.find('[data-testid="assistant-workspace-changed"]').exists()).toBe(false)
  })

  it('a run of the workspace shows the diff it runs (#114)', async () => {
    getWorkspace.mockResolvedValue({ repo_id: 1, kind: 'git', branch: 'assistant/c9', diff: '+new', digest: 'd1' })
    const w = mountCard({
      ...accept,
      action: 'POST /workspaces/{conversation_id}/{repo_id}/runs',
      values: { ...accept.values, path: 'tests' },
    })
    await flushPromises()
    expect(w.text()).toContain("Run the assistant's changes")
    expect(w.find('[data-testid="assistant-block-workspace"]').text()).toContain('+new')
  })

  it('warns when the workspace changed since it was proposed', async () => {
    getWorkspace.mockResolvedValue({ repo_id: 1, kind: 'git', branch: 'assistant/c9', diff: '+other', digest: 'd2' })
    const w = mountCard(accept)
    await flushPromises()
    expect(w.find('[data-testid="assistant-workspace-changed"]').exists()).toBe(true)
  })
})
