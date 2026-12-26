/**
 * A test case or keyword is renamed in the flow editor: click its Start
 * node, edit the name. Checked on the SECOND item, where the form watcher
 * would otherwise jump back to the first one.
 */
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { defineComponent, h, reactive } from 'vue'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

vi.mock('@vue-flow/core', () => ({
  VueFlow: defineComponent({ name: 'VueFlow', emits: ['node-click', 'pane-click', 'drop', 'dragover', 'dragleave'], setup: () => () => h('div', { class: 'vue-flow-stub' }) }),
  useVueFlow: () => ({ fitView: vi.fn(), project: (p: unknown) => p }),
  Handle: defineComponent({ setup: () => () => null }),
  Position: { Top: 'top', Bottom: 'bottom', Left: 'left', Right: 'right' },
}))
vi.mock('@vue-flow/background', () => ({ Background: defineComponent({ setup: () => () => null }) }))
vi.mock('@vue-flow/controls', () => ({ Controls: defineComponent({ setup: () => () => null }) }))
vi.mock('@vue-flow/minimap', () => ({ MiniMap: defineComponent({ setup: () => () => null }) }))

globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as any

import FlowEditor from '@/components/editor/FlowEditor.vue'

function step(keyword: string, args: string[] = []) {
  return { type: 'keyword', keyword, args, returnVars: [], condition: '', loopVar: '', loopFlavor: '', loopValues: [], exceptPattern: '', exceptVar: '', varScope: '', comment: '' }
}

function makeForm() {
  return reactive({
    settings: [{ key: 'Library', value: 'Browser', args: [] }, { key: 'Suite Setup', value: 'Log', args: [] }],
    variables: [{ name: '${URL}', value: 'http://x' }],
    testCases: [
      { name: 'First', documentation: 'doc', tags: [], setup: '', teardown: '', timeout: '', template: '', steps: [step('Log', ['a']), step('Log', ['b'])] },
      { name: 'Second', documentation: '', tags: [], setup: '', teardown: '', timeout: '', template: '', steps: [step('Log', ['c'])] },
    ],
    keywords: [],
  }) as any
}

function mountFlow(readOnly = false, form = makeForm()) {
  const w = mount(FlowEditor, {
    props: { form, readOnly },
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { KeywordPalette: true, SelectorPicker: true, DebugPanel: true, DebugPrereqDialog: true, KeywordDocModal: true, Teleport: true },
    },
  })
  return { w, form }
}

async function openStart(w: ReturnType<typeof mountFlow>['w'], index: number) {
  await w.findAll('.flow-item-tab')[index].trigger('click')
  w.findComponent({ name: 'VueFlow' }).vm.$emit('node-click', { node: { id: `tc${index}-start`, type: 'start', data: {} } })
  await flushPromises()
  return w.find<HTMLInputElement>('[data-testid="flow-item-name"]')
}

describe('Renaming a test case in the flow editor', () => {
  it('renames the open test case and stays on it', async () => {
    const { w, form } = mountFlow()
    const input = await openStart(w, 1)
    expect(input.element.value).toBe('Second')
    await input.setValue('Basket shows the total')
    await input.trigger('change')
    await flushPromises()
    expect(form.testCases.map((tc: { name: string }) => tc.name)).toEqual(['First', 'Basket shows the total'])
    expect(w.findAll('.flow-item-tab')[1].classes()).toContain('active')
    expect(w.find('[data-testid="flow-item-name"]').exists()).toBe(true)
  })

  it.each([
    ['  # a   b ', 'a b'],
    ['   ', 'Second'],
    ['#', 'Second'],
  ])('%j becomes %j: a name never ends the cell, starts a comment or gets empty', async (typed, stored) => {
    const { w, form } = mountFlow()
    const input = await openStart(w, 1)
    await input.setValue(typed)
    await input.trigger('change')
    expect(form.testCases[1].name).toBe(stored)
    expect(input.element.value).toBe(stored)
  })

  it('read-only: the name is shown but cannot be changed', async () => {
    const { w } = mountFlow(true)
    const input = await openStart(w, 1)
    expect(input.element.value).toBe('Second')
    expect(input.element.disabled).toBe(true)
  })
})
