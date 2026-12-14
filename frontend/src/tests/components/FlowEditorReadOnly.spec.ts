/**
 * FlowEditor read-only mode: a user without EDITOR on the repository
 * (`useCanEdit` → RobotEditor `readOnly`) can view, select and switch
 * test cases, but nothing they do reaches `props.form`.
 */
import { describe, it, expect, vi } from 'vitest'
import { mount, shallowMount, flushPromises } from '@vue/test-utils'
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
import KeywordPalette from '@/components/editor/flow/KeywordPalette.vue'
import RobotEditor from '@/components/editor/RobotEditor.vue'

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

function mountFlow(readOnly: boolean, form = makeForm()) {
  const w = mount(FlowEditor, {
    props: { form, readOnly },
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { KeywordPalette: true, SelectorPicker: true, DebugPanel: true, DebugPrereqDialog: true, KeywordDocModal: true, Teleport: true },
    },
  })
  return { w, form }
}

describe('FlowEditor read-only mode', () => {
  it('editable by default: palette and add-test-case render', () => {
    const { w } = mountFlow(false)
    expect(w.findComponent(KeywordPalette).exists()).toBe(true)
    expect(w.find('[data-testid="flow-add-test-case"]').exists()).toBe(true)
  })

  it('read-only: no palette, no add buttons, panel inputs disabled', async () => {
    const { w } = mountFlow(true)
    expect(w.findComponent(KeywordPalette).exists()).toBe(false)
    expect(w.find('[data-testid="flow-add-test-case"]').exists()).toBe(false)

    for (const toggle of ['flow-libraries-toggle', 'flow-variables-toggle', 'flow-suite-settings-toggle']) {
      await w.find(`[data-testid="${toggle}"]`).trigger('click')
    }
    const controls = w.findAll('[data-testid="flow-variables-panel"] input, [data-testid="flow-variables-panel"] button, [data-testid="flow-suite-settings-panel"] input, [data-testid="flow-suite-settings-panel"] button, [data-testid="flow-library-input"], [data-testid="flow-library-remove"]')
    expect(controls.length).toBeGreaterThan(0)
    for (const c of controls) {
      expect((c.element as HTMLInputElement).matches(':disabled')).toBe(true)
    }
  })

  it('read-only: selecting and switching still work, Delete and the detail inputs do not change the form', async () => {
    const { w, form } = mountFlow(true)
    const before = JSON.stringify(form)

    // switch item tabs (viewing)
    const tabs = w.findAll('.flow-item-tab')
    await tabs[1].trigger('click')
    await tabs[0].trigger('click')

    // select a step: the detail panel opens
    w.findComponent({ name: 'VueFlow' }).vm.$emit('node-click', { node: { id: 'tc0-step-0', type: 'keyword', data: { stepType: 'keyword', step: step('Log', ['a']), sectionIndex: 0 } } })
    await flushPromises()
    const panel = w.find('.flow-detail-panel')
    expect(panel.exists()).toBe(true)
    expect(panel.find('.flow-action-delete').exists()).toBe(false)
    for (const c of panel.findAll('input, textarea, select')) {
      expect((c.element as HTMLInputElement).matches(':disabled')).toBe(true)
    }

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete' }))
    await flushPromises()
    expect(JSON.stringify(form)).toBe(before)
    w.unmount()
  })

  it.each([true, false])('RobotEditor forwards readOnly=%s to the FlowEditor', async (readOnly) => {
    const w = shallowMount(RobotEditor, {
      props: { content: '*** Test Cases ***\nA\n    Log    a\n\nB\n    Log    b\n', filePath: 'a.robot', readOnly },
      global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
    })
    await flushPromises()
    expect(w.findComponent(FlowEditor).props('readOnly')).toBe(readOnly)
  })
})
