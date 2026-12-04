/**
 * Building blocks in the conversation (#94): derived from the stored tool
 * calls, loaded fresh through the normal API, each linking into its view.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises, RouterLinkStub, enableAutoUnmount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import type { AssistantMessage } from '@/api/assistant.api'

const { getRun, getRunFailures, getRepo, getEnvironment, getWorkspace, discardWorkspace, getScreenshot } = vi.hoisted(() => ({
  getScreenshot: vi.fn(),
  getWorkspace: vi.fn(),
  discardWorkspace: vi.fn(),
  getRun: vi.fn(),
  getRunFailures: vi.fn(),
  getRepo: vi.fn(),
  getEnvironment: vi.fn(),
}))
vi.mock('@/api/execution.api', () => ({ getRun, getRunFailures }))
vi.mock('@/api/repos.api', () => ({ getRepo }))
vi.mock('@/api/environments.api', () => ({ getEnvironment }))
vi.mock('@/api/assistant.api', () => ({ getWorkspace, discardWorkspace, getScreenshot }))
vi.mock('@/api/governance.api', () => ({}))
vi.mock('@/api/ai.api', () => ({}))

import AssistantChat from '@/components/assistant/AssistantChat.vue'
import { useAssistant } from '@/composables/useAssistant'

/** The stored shape of one action call: the call on the assistant message, its result as a `tool` row. */
// The chat's state is a singleton: an earlier test's chat would render this test's blocks too.
enableAutoUnmount(afterEach)

let nextId = 1
function called(action: string, params: Record<string, unknown>, result = '{}'): AssistantMessage[] {
  const id = `c-${action}-${JSON.stringify(params)}`
  return [
    {
      id: nextId++,
      role: 'assistant',
      content: '',
      tool_calls: [{ id, name: 'call_action', arguments: { name: action, params } }],
    },
    { id: nextId++, role: 'tool', content: result, tool_call_id: id },
  ]
}

async function show(messages: AssistantMessage[]) {
  useAssistant().current.value = {
    id: 1,
    title: 't',
    provider_name: null,
    tokens_used: 0,
    tokens_estimated: false,
    created_at: '',
    updated_at: '',
    messages: [{ role: 'user', content: 'Why did it fail?' }, ...messages],
  }
  const w = mount(AssistantChat, {
    props: { page: true },
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { RouterLink: RouterLinkStub },
    },
  })
  await flushPromises()
  return w
}

const run = (over = {}) => ({
  id: 7,
  status: 'failed',
  target_path: 'tests/order.robot',
  branch: 'main',
  duration_seconds: 12.5,
  created_at: '2026-11-30T10:00:00',
  ...over,
})

const digest = {
  tests: 3,
  failed: 1,
  skipped: 0,
  log: null,
  errors: [],
  causes: [
    {
      count: 1,
      tests: ['Shop.Order Works'],
      source: 'tests/order.robot',
      line: 12,
      chain: [{ name: 'Browser.Click', args: ['id=buy'] }],
      inherited: null,
      locator: 'id=buy',
      message: ['<b>Element not found</b>'],
      screenshots: [],
    },
  ],
  omitted: { causes: 0, tests: 0, errors: 0 },
  heals: null,
}

const httpError = (status: number) => Object.assign(new Error(`HTTP ${status}`), { response: { status } })

describe('building blocks in the conversation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
  })

  it('a failed run shows the run card with its status and the failure digest, linked to the run', async () => {
    getRun.mockResolvedValue(run())
    getRunFailures.mockResolvedValue(digest)
    const w = await show(called('GET /runs/{run_id}/failures', { run_id: 7 }))
    const block = w.find('[data-testid="assistant-block-run"]')
    expect(block.text()).toContain('#7')
    expect(block.text()).toContain('failed')
    expect(block.text()).toContain('tests/order.robot')
    const digestEl = w.find('[data-testid="failure-digest"]')
    expect(digestEl.text()).toContain('1 of 3 tests failed')
    expect(digestEl.text()).toContain('Shop.Order Works')
    expect(digestEl.text()).toContain('id=buy')
    // Text from a result is shown as text, never as HTML.
    expect(digestEl.text()).toContain('<b>Element not found</b>')
    expect(digestEl.find('b').exists()).toBe(false)
    expect(getRun).toHaveBeenCalledWith(7)
    expect(block.findComponent(RouterLinkStub).props('to')).toEqual({ path: '/runs', query: { run: '7' } })
  })

  it('a passed run shows the card without a digest', async () => {
    getRun.mockResolvedValue(run({ status: 'passed' }))
    const w = await show(called('GET /runs/{run_id}', { run_id: 7 }))
    expect(w.find('[data-testid="assistant-block-run"]').text()).toContain('passed')
    expect(w.find('[data-testid="failure-digest"]').exists()).toBe(false)
    expect(getRunFailures).not.toHaveBeenCalled()
  })

  it('a repository block links to its explorer, an environment block to that environment', async () => {
    getRepo.mockResolvedValue({ id: 3, name: 'shop-tests', repo_type: 'git', git_url: 'https://git/x', default_branch: 'main' })
    getEnvironment.mockResolvedValue({ id: 4, name: 'browser-env', python_version: '3.12', is_default: false })
    const w = await show([
      ...called('GET /repos/{repo_id}', { repo_id: 3 }),
      ...called('GET /environments/{env_id}/packages', { env_id: 4 }),
    ])
    const repo = w.find('[data-testid="assistant-block-repo"]')
    expect(repo.text()).toContain('shop-tests')
    expect(repo.findComponent(RouterLinkStub).props('to')).toBe('/explorer/3')
    const env = w.find('[data-testid="assistant-block-environment"]')
    expect(env.text()).toContain('browser-env')
    expect(env.findComponent(RouterLinkStub).props('to')).toEqual({ path: '/environments', query: { env: '4' } })
  })

  it('a call that failed, a list call, and a repeated object give no extra block', async () => {
    getRun.mockResolvedValue(run({ status: 'passed' }))
    const w = await show([
      ...called('GET /runs/{run_id}', { run_id: 9 }, 'Error: the application refused with HTTP 404: {}'),
      ...called('GET /repos', {}),
      ...called('GET /runs/{run_id}', { run_id: 7 }),
      ...called('GET /runs/{run_id}/report', { run_id: 7 }),
    ])
    expect(w.findAll('[data-testid^="assistant-block-"]')).toHaveLength(1)
    expect(getRun).toHaveBeenCalledTimes(1)
  })

  it('a block whose object was deleted says so', async () => {
    getRepo.mockRejectedValue(httpError(404))
    const w = await show(called('GET /repos/{repo_id}', { repo_id: 3 }))
    expect(w.find('[data-testid="assistant-block-repo"]').text()).toContain('no longer exists')
  })

  it('a block the user may no longer see says so', async () => {
    getRun.mockRejectedValue(httpError(403))
    const w = await show(called('GET /runs/{run_id}', { run_id: 7 }))
    expect(w.find('[data-testid="assistant-block-run"]').text()).toContain('no access')
  })

  it('a digest names the failed tests it does not list and the errors it leaves out', async () => {
    getRun.mockResolvedValue(run())
    const cause = { ...digest.causes[0], count: 10, tests: ['A', 'B', 'C', 'D'] }
    getRunFailures.mockResolvedValue({
      ...digest,
      errors: ['Importing library X failed'],
      causes: [cause],
      omitted: { causes: 0, tests: 0, errors: 2 },
    })
    const text = (await show(called('GET /runs/{run_id}', { run_id: 7 }))).find('[data-testid="failure-digest"]').text()
    expect(text).toMatch(/Also: B, C, D\s*\+6/)
    expect(text).toContain('Importing library X failed')
    expect(text).toContain('2 more errors not shown')
  })

  it('a digest that cannot be read is told apart from a run without results', async () => {
    getRun.mockResolvedValue(run())
    getRunFailures.mockRejectedValue(httpError(422))
    const w = await show(called('GET /runs/{run_id}', { run_id: 7 }))
    expect(w.find('[data-testid="assistant-block-run"]').text()).toContain('Failure digest: could not be loaded')
  })
})

describe('the workspace diff block (#112)', () => {
  const DIFF = '--- a/tests/login.robot\n+++ b/tests/login.robot\n@@ -1 +1 @@\n-old\n+new <b>x</b>'
  function used(tool: string, args: Record<string, unknown>, result = 'Wrote it'): AssistantMessage[] {
    const id = `w-${nextId}`
    return [
      { id: nextId++, role: 'assistant', content: '', tool_calls: [{ id, name: tool, arguments: args }] },
      { id: nextId++, role: 'tool', content: result, tool_call_id: id },
    ]
  }
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
  })

  it('a write or a diff of the workspace shows its diff, loaded fresh, once per answer', async () => {
    getWorkspace.mockResolvedValue({ repo_id: 3, kind: 'git', branch: 'assistant/c1', diff: DIFF, digest: 'd1' })
    const w = await show([
      ...used('write_workspace_file', { repo_id: 3, path: 'tests/login.robot', content: '[note]' }),
      ...used('show_workspace_diff', { repo_id: 3 }, DIFF),
      ...used('read_workspace_file', { repo_id: 4, path: 'x.robot' }),
      ...used('write_workspace_file', { repo_id: 5, path: 'x.py' }, 'Error: no program code'),
    ])
    const blocks = w.findAll('[data-testid="assistant-block-workspace"]')
    expect(blocks).toHaveLength(1)
    expect(getWorkspace).toHaveBeenCalledWith(1, 3)
    expect(blocks[0].text()).toContain('assistant/c1')
    expect(blocks[0].find('.block__diff-add').text()).toBe('+new <b>x</b>') // text, never HTML
    expect(blocks[0].find('.block__diff-del').text()).toBe('-old')
  })

  it('the user discards the workspace from its block', async () => {
    getWorkspace.mockResolvedValue({ repo_id: 3, kind: 'copy', branch: null, diff: DIFF, digest: 'd1' })
    discardWorkspace.mockResolvedValue(undefined)
    const w = await show(used('write_workspace_file', { repo_id: 3, path: 'a.robot' }))
    await w.find('[data-testid="assistant-workspace-discard"]').trigger('click')
    await flushPromises()
    expect(discardWorkspace).toHaveBeenCalledWith(1, 3)
    expect(w.find('[data-testid="assistant-block-workspace"]').text()).toContain('no longer exists')
  })

  it('an accepted or discarded workspace says so', async () => {
    getWorkspace.mockRejectedValue(httpError(404))
    const w = await show(used('show_workspace_diff', { repo_id: 3 }, DIFF))
    expect(w.find('[data-testid="assistant-block-workspace"]').text()).toContain('no longer exists')
  })
})

describe('the screenshot block of a session on the server (#113)', () => {
  function observed(args: Record<string, unknown>, result = 'page "Shop"  https://shop.test/'): AssistantMessage[] {
    const id = `o-${nextId}`
    return [
      { id: nextId++, role: 'assistant', content: '', tool_calls: [{ id, name: 'observe_session', arguments: args }] },
      { id: nextId++, role: 'tool', content: result, tool_call_id: id },
    ]
  }
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    URL.createObjectURL = vi.fn(() => 'blob:shot')
    URL.revokeObjectURL = vi.fn()
  })

  it('an observation of the page shows the stored screenshot; a database or a failed one none', async () => {
    getScreenshot.mockResolvedValue(new Blob(['png']))
    const page = observed({})
    const w = await show([
      ...page,
      ...observed({ target: 'orders-db' }, 'database orders-db: 2 tables'),
      ...observed({}, 'Error: There is no session in this conversation.'),
    ])
    const blocks = w.findAll('[data-testid="assistant-block-screenshot"]')
    expect(blocks).toHaveLength(1)
    expect(getScreenshot).toHaveBeenCalledWith(1, page[0].tool_calls![0].id)
    expect(blocks[0].find('img').attributes('src')).toBe('blob:shot')
  })

  it('a screenshot that is gone says so', async () => {
    getScreenshot.mockRejectedValue(httpError(404))
    const w = await show(observed({}))
    expect(w.find('[data-testid="assistant-block-screenshot"]').text()).toContain('no longer exists')
  })
})

describe('what the chat may not do links to its view (spec stories 23, 49)', () => {
  function told(tool: string, result: string, content = ''): AssistantMessage[] {
    const id = `t-${nextId}`
    return [
      { id: nextId++, role: 'assistant', content, tool_calls: [{ id, name: tool, arguments: {} }] },
      { id: nextId++, role: 'tool', content: result, tool_call_id: id },
    ]
  }

  it('links the view the server named, once per view', async () => {
    const w = await show([
      ...told('find_action', '/webhooks/tokens: API tokens are credentials; not available in the chat; open /settings'),
      ...told('describe_action', 'Error: PATCH /settings is not available in the chat; open /settings'),
      ...told('call_action', 'Error: PUT /repos/{repo_id}/team is not available in the chat; open /admin/teams'),
    ])
    const links = w.findAll('[data-testid="assistant-view-link"]')
    expect(links.map((l) => l.findComponent(RouterLinkStub).props('to'))).toEqual(['/settings', '/admin/teams'])
    expect(links[0].text()).toContain('/settings')
  })

  it('never builds a link from what the model wrote or from an application result', async () => {
    const w = await show([
      ...told('find_action', 'No action matches.', 'not available in the chat; open /evil'),
      ...told('call_action', '{"name":"x not available in the chat; open /evil"}'),
      ...told('call_action', 'Error: the application refused with HTTP 404: not available in the chat; open /evil'),
    ])
    expect(w.findAll('[data-testid="assistant-view-link"]')).toHaveLength(0)
  })
})
