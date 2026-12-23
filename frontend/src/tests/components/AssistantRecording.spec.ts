import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import de from '@/i18n/locales/de'
import fr from '@/i18n/locales/fr'
import es from '@/i18n/locales/es'
import AssistantApproveAll from '@/components/assistant/AssistantApproveAll.vue'
import AssistantDesktopSession from '@/components/assistant/AssistantDesktopSession.vue'
import AssistantRecording from '@/components/assistant/AssistantRecording.vue'
import * as recorder from '@/api/recording-v2.api'
import * as api from '@/api/assistant.api'

vi.mock('@/api/recording-v2.api', () => ({
  abortV2Session: vi.fn().mockResolvedValue(undefined),
  createV2Session: vi.fn().mockResolvedValue({ session_id: 5 }),
  getV2Capabilities: vi.fn(),
  startV2Browser: vi.fn().mockResolvedValue({}),
}))
vi.mock('@/api/assistant.api', () => ({
  saveChatRecording: vi.fn(),
  getSession: vi.fn(),
  stopSession: vi.fn().mockResolvedValue(undefined),
}))

class Source extends EventTarget {
  static last: Source
  close = vi.fn()
  constructor(public url: string) {
    super()
    Source.last = this
  }
  say(type: string, data?: unknown) {
    this.dispatchEvent(new MessageEvent(type, { data: JSON.stringify(data) }))
  }
}
vi.stubGlobal('EventSource', Source)

const global = { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] }
const by = (id: string) => `[data-testid="assistant-${id}"]`
const step = (keyword: string) => ({
  index: 0, timestamp_ms: 0, keyword, args: {}, selector_candidates: [], active_candidate_index: 0,
})

function card(open = true, offer = { repo_id: 3, kind: 'web', open: 'https://shop.test', path: 'flows/a.robot' }) {
  return mount(AssistantRecording, { props: { conversationId: 7, offer, open }, global })
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(recorder.getV2Capabilities).mockResolvedValue({
    web_playwright_viable: true, desktop_windows_viable: false, desktop_macos_viable: false,
  })
})

describe('AssistantRecording', () => {
  it('starts nothing by itself; a click records, and saving hands the file to the chat', async () => {
    const w = card()
    await flushPromises()
    expect(recorder.createV2Session).not.toHaveBeenCalled()

    await w.find(by('recording-start')).trigger('click')
    await flushPromises()
    expect(recorder.createV2Session).toHaveBeenCalledWith('web_playwright', 3)
    expect(recorder.startV2Browser).toHaveBeenCalledWith(5, {
      transport: 'web_playwright', targetUrl: 'https://shop.test',
    })
    Source.last.say('open')
    Source.last.say('command', step('Click'))
    Source.last.say('command', step('Oops'))
    await flushPromises()
    expect(w.findAll('li')).toHaveLength(2)
    await w.findAll('li button')[1].trigger('click') // drop a step

    vi.mocked(api.saveChatRecording).mockResolvedValue({ path: 'flows/a-2.robot' })
    await w.find(by('recording-save')).trigger('click')
    await flushPromises()
    expect(recorder.abortV2Session).toHaveBeenCalledWith(5)
    const [id, body] = vi.mocked(api.saveChatRecording).mock.calls[0]
    expect(id).toBe(7)
    expect(body).toMatchObject({ repo_id: 3, path: 'flows/a.robot' })
    expect((body.flow as { commands: { keyword: string }[] }).commands.map((c) => c.keyword)).toEqual(['Click'])
    expect(w.emitted('saved')).toEqual([['flows/a-2.robot']])
  })

  it('keeps the steps when saving is refused', async () => {
    const w = card()
    await w.find(by('recording-start')).trigger('click')
    await flushPromises()
    Source.last.say('command', step('Click'))
    vi.mocked(api.saveChatRecording).mockRejectedValue(new Error('no'))
    await flushPromises()
    await w.find(by('recording-save')).trigger('click')
    await flushPromises()
    expect(w.findAll('li')).toHaveLength(1)
    expect(w.find('[role="alert"]').exists()).toBe(true)
  })

  it('ends the recording when the card goes away', async () => {
    const w = card()
    await w.find(by('recording-start')).trigger('click')
    await flushPromises()
    w.unmount()
    expect(recorder.abortV2Session).toHaveBeenCalledWith(5)
  })

  it('says why a Windows program cannot be recorded from here, and cannot start', async () => {
    const w = card(true, { repo_id: 3, kind: 'desktop', open: 'notepad.exe', path: 'a' })
    await flushPromises()
    expect(w.find(by('recording-unviable')).text()).toContain('in a browser on that computer')
    expect(w.find(by('recording-start')).attributes('disabled')).toBeDefined()
  })

  it('an older offer cannot start any more', async () => {
    const w = card(false)
    await flushPromises()
    expect(w.find(by('recording-start')).exists()).toBe(false)
    expect(w.text()).toContain('no longer open')
  })
})

describe('AssistantApproveAll', () => {
  const action = (id: number, state = 'pending', classification = 'change') =>
    ({ id, state, classification }) as never
  const all = (...actions: never[]) => mount(AssistantApproveAll, { props: { actions }, global })

  it('is there only when more than one thing waits', () => {
    expect(all(action(1), action(2, 'executed')).find(by('approve-all')).exists()).toBe(false)
  })

  it('counts what waits and names what cannot be undone', async () => {
    const w = all(action(1), action(2), action(3, 'pending', 'irreversible'))
    expect(w.find(by('approve-all-button')).text()).toBe('Accept all (3)')
    expect(w.find(by('approve-all-irreversible')).text()).toContain('Cannot be undone: 1')
    await w.find(by('approve-all-button')).trigger('click')
    expect(w.emitted('approve')).toHaveLength(1)
    expect(all(action(1), action(2)).find(by('approve-all-irreversible')).exists()).toBe(false)
  })
})

describe('AssistantDesktopSession', () => {
  it('says that the mouse is in use as long as the session lives, and ends it', async () => {
    vi.mocked(api.getSession)
      .mockResolvedValueOnce({ target: 'portal', runs_in: 'desktop', status: 'running' })
      .mockResolvedValue(null)
    const w = mount(AssistantDesktopSession, { props: { conversationId: 7, started: 1 }, global })
    await flushPromises()
    expect(w.find(by('desktop-session')).text()).toContain('portal')
    await w.find(by('desktop-end')).trigger('click')
    await flushPromises()
    expect(api.stopSession).toHaveBeenCalledWith(7)
    expect(w.find(by('desktop-session')).exists()).toBe(false)
  })
})

it('the new words exist in every locale', () => {
  const keys = (m: unknown, k: string) =>
    Object.keys((m as { assistant: Record<string, object> }).assistant[k]).sort()
  for (const messages of [de, fr, es]) {
    for (const k of ['approveAll', 'autoAccept', 'recording', 'desktopSession']) {
      expect(keys(messages, k)).toEqual(keys(en, k))
    }
  }
})
