/** The run view's "Repair automatically": a conversation of its own, in auto mode when allowed. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, shallowMount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

const { push, api } = vi.hoisted(() => ({
  push: vi.fn(),
  api: {
    listConversations: vi.fn(async () => []),
    getChatProvider: vi.fn(async () => ({ name: 'Local', provider_type: 'ollama', model_name: 'm' })),
    getTestBuilding: vi.fn(),
    createConversation: vi.fn(async () => ({ id: 7, title: '' })),
    switchAutonomous: vi.fn(async () => ({ id: 7, title: '', autonomous: true })),
    streamMessage: vi.fn(() => new Promise(() => {})),
  },
}))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => ({ query: {} }) }))
vi.mock('@/api/governance.api', () => ({ getFeatures: vi.fn(async () => ({ flags: { assistant: true }, locked: {} })) }))
vi.mock('@/api/ai.api', () => ({ getProviders: vi.fn(async () => []) }))
vi.mock('@/api/assistant.api', () => api)
vi.mock('@/api/execution.api', () => ({ getRunReport: vi.fn(async () => ({ report_id: null })) }))

import RunDetailPanel from '@/components/execution/RunDetailPanel.vue'
import { useAssistant } from '@/composables/useAssistant'

const RUN = { id: 12, repository_id: 1, status: 'failed', target_path: 'flows/recording.robot', branch: 'main' }

async function panel(status = 'failed') {
  const w = shallowMount(RunDetailPanel, {
    props: { run: { ...RUN, status } as never },
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { BaseButton: { template: '<button><slot /></button>' } },
    },
  })
  await flushPromises()
  return w
}

describe('repairing a failed run from its view', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(localStorage.getItem).mockReturnValue('tok')
    useAssistant().reset()
    api.getTestBuilding.mockResolvedValue({ available: true, autonomous: true })
  })

  it('starts a conversation in auto mode with the request, and opens it', async () => {
    const w = await panel()
    await w.find('[data-testid="repair-btn"]').trigger('click')
    await flushPromises()
    expect(api.switchAutonomous).toHaveBeenCalledWith(7, true, false)
    expect(api.streamMessage).toHaveBeenCalledWith(7, expect.stringContaining('run 12 (flows/recording.robot)'), expect.anything())
    expect(push).toHaveBeenCalledWith({ name: 'assistant-conversation', params: { id: 7 } })
  })

  it('works without auto mode when that is not allowed: the assistant then asks', async () => {
    api.getTestBuilding.mockResolvedValue({ available: true, autonomous: false })
    const w = await panel()
    await w.find('[data-testid="repair-btn"]').trigger('click')
    await flushPromises()
    expect(api.switchAutonomous).not.toHaveBeenCalled()
    expect(api.streamMessage).toHaveBeenCalled()
  })

  it('is offered only for a failed run, and only where tests can be built', async () => {
    expect((await panel('passed')).find('[data-testid="repair-btn"]').exists()).toBe(false)
    useAssistant().reset()
    api.getTestBuilding.mockResolvedValue({ available: false, autonomous: false })
    expect((await panel()).find('[data-testid="repair-btn"]').exists()).toBe(false)
  })
})
