/**
 * Live output of an active run: the backend sends each (already masked)
 * line as `run_output` on /ws/runs/{id}; the pane shows them as they
 * arrive and follows the tail.
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import RunLiveOutput from '@/components/execution/RunLiveOutput.vue'

class FakeSocket {
  static all: FakeSocket[] = []
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  closed = false
  constructor(public url: string) { FakeSocket.all.push(this) }
  close() { this.closed = true; this.onclose?.() }
  emit(line: string) { this.onmessage?.({ data: JSON.stringify({ type: 'run_output', run_id: 5, line }) }) }
}

beforeEach(() => {
  FakeSocket.all = []
  vi.stubGlobal('WebSocket', FakeSocket)
})

function mountPane(status: string) {
  return mount(RunLiveOutput, {
    props: { runId: 5, status },
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
    attachTo: document.body,
  })
}

describe('RunLiveOutput', () => {
  it('streams the run output while running and follows the tail', async () => {
    const w = mountPane('running')
    expect(FakeSocket.all).toHaveLength(1)
    expect(FakeSocket.all[0].url).toMatch(/\/ws\/runs\/5\?token=/)

    const pre = w.find('[data-testid="run-live-output"]')
    const el = pre.element as HTMLElement
    Object.defineProperty(el, 'scrollHeight', { configurable: true, get: () => 500 })
    Object.defineProperty(el, 'clientHeight', { configurable: true, get: () => 100 })

    FakeSocket.all[0].emit('Login :: ok')
    FakeSocket.all[0].emit('password=***')
    await flushPromises()
    expect(pre.text()).toBe('Login :: ok\npassword=***')
    expect(el.scrollTop).toBe(500)

    // the user scrolled up: new lines no longer yank the view down
    el.scrollTop = 120
    await pre.trigger('scroll')
    FakeSocket.all[0].emit('more')
    await flushPromises()
    expect(el.scrollTop).toBe(120)
    w.unmount()
  })

  it('does not connect for a finished run; after the run ends it keeps the trailing lines, closing on unmount', async () => {
    const done = mountPane('passed')
    expect(FakeSocket.all).toHaveLength(0)
    expect(done.find('[data-testid="run-live-output"]').exists()).toBe(false)
    done.unmount()

    const w = mountPane('pending')
    expect(FakeSocket.all).toHaveLength(1)
    await w.setProps({ status: 'running' })
    expect(FakeSocket.all).toHaveLength(1)
    await w.setProps({ status: 'failed' })
    FakeSocket.all[0].emit('last line')
    await flushPromises()
    expect(w.find('[data-testid="run-live-output"]').text()).toBe('last line')
    expect(FakeSocket.all[0].closed).toBe(false)
    w.unmount()
    expect(FakeSocket.all[0].closed).toBe(true)
  })
})
