/** Recording a Windows application: what the launcher hands over and what the live view does with it. */
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

const { api, push } = vi.hoisted(() => ({
  push: vi.fn(),
  api: {
    startV2Browser: vi.fn(async () => ({ session_id: 5, task_id: 't' })),
    restartV2Browser: vi.fn(),
    abortV2Session: vi.fn(async () => {}),
    saveV2Flow: vi.fn(async (_flow: unknown) => ({ saved_path: 'x.robot', bytes_written: 1 })),
  },
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { sessionId: '5' }, query: {} }),
  useRouter: () => ({ push }),
  onBeforeRouteLeave: vi.fn(),
}))
vi.mock('@/api/recording-v2.api', () => api)

import RecordingLiveView from '@/views/RecordingLiveView.vue'
import { stashLaunch, stashedLaunch } from '@/utils/recorderLaunch'

class Stream {
  static last: Stream
  handlers: Record<string, (ev: { data: string }) => void> = {}
  constructor() { Stream.last = this }
  addEventListener(name: string, fn: (ev: { data: string }) => void) { this.handlers[name] = fn }
  close() {}
}

const click = {
  id: 'a', index: 0, keyword: 'Pointer Click', args: {}, active_candidate_index: 0,
  selector_candidates: [{ strategy: 'uia_name', value: '/app:Application[@Name="n"]//Button', quality_score: 75, verified_unique: true }],
}

async function live() {
  const w = mount(RecordingLiveView, {
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })], stubs: { SelectorPicker: true } },
  })
  await flushPromises()
  Stream.last.handlers.lifecycle({ data: JSON.stringify({ phase: 'browser_ready', ts: 1 }) })
  Stream.last.handlers.command({ data: JSON.stringify(click) })
  await flushPromises()
  return w
}

describe('recording a Windows application', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
    sessionStorage.setItem('recorder.repo.5', '1')
    vi.stubGlobal('EventSource', Stream)
  })
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

  it('is a web recording when nothing was handed over', () => {
    expect(stashedLaunch(5)).toEqual({ transport: 'web_playwright', program: undefined })
  })

  it('starts the program, offers no browser restart, and saves as a desktop recording', async () => {
    stashLaunch(5, 'desktop_windows', ' notepad.exe ')
    const w = await live()
    expect(api.startV2Browser).toHaveBeenCalledWith(5, expect.objectContaining({ transport: 'desktop_windows', program: 'notepad.exe' }))
    expect(w.text()).toContain(en.recorder.live.desktop.browser_ready)
    expect(w.find('.recording-live__restart-browser').exists()).toBe(false)

    vi.useFakeTimers()
    const save = w.findAll('button').find((b) => b.text() === en.recorder.live.stopAndSave)!
    await save.trigger('click')
    expect(api.abortV2Session).not.toHaveBeenCalled() // the last step is still on its way
    Stream.last.handlers.command({ data: JSON.stringify({ ...click, id: 'b', keyword: 'Keyboard Type' }) })
    await vi.advanceTimersByTimeAsync(1000)
    const flow = api.saveV2Flow.mock.calls[0][0] as { transport: string; commands: unknown[] }
    expect(flow.transport).toBe('desktop_windows')
    expect(flow.commands).toHaveLength(2)
  })

  it('keeps the restart button for a web recording', async () => {
    const w = await live()
    expect(w.find('.recording-live__restart-browser').exists()).toBe(true)
  })
})
