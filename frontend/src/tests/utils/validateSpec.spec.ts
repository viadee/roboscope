/**
 * `.roboscope` spec validation runs in the browser (the backend
 * /ai/validate endpoint went with the generation in #115). Same rules
 * as the old backend `validate_spec`.
 */
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import { validateSpec } from '@/utils/validateSpec'

vi.mock('@/api/environments.api', () => ({ getInstalledPackages: vi.fn(async () => []), getEnvironments: vi.fn(async () => []) }))
vi.mock('@/api/ai.api', () => ({ searchKeywords: vi.fn(async () => []) }))
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as any

const VALID = `version: "2"
metadata:
  title: Login
  target_file: tests/login.robot
test_sets:
  - name: Auth
    test_cases:
      - name: Good login
        steps: ["open page", {action: "click", target: "#go"}]
      - name: Bad login
`

describe('validateSpec', () => {
  it('accepts a valid spec and counts its test cases', () => {
    expect(validateSpec(VALID)).toEqual({ valid: true, errors: [], test_count: 2 })
  })

  it('reports broken YAML', () => {
    const r = validateSpec('version: "2"\nmetadata: [unclosed')
    expect(r.valid).toBe(false)
    expect(r.errors[0]).toMatch(/^Invalid YAML/)
  })

  it('reports a non-mapping root', () => {
    expect(validateSpec('- a\n- b').errors).toEqual(['Spec must be a YAML mapping'])
  })

  it('reports missing fields and bad nested values', () => {
    const r = validateSpec(`version: "3"
metadata:
  external_id: 7
test_sets:
  - test_cases:
      - steps: [{target: x}, 5]
        preconditions: [1]
  - 4
`)
    expect(r.valid).toBe(false)
    expect(r.errors).toEqual([
      "version must be '1' or '2'",
      'metadata.title is required',
      'metadata.target_file is required',
      'metadata.external_id must be a string',
      'test_sets[0].name is required',
      'test_sets[0].test_cases[0].name is required',
      'test_sets[0].test_cases[0].preconditions must contain only strings',
      "test_sets[0].test_cases[0].steps[0]: structured step must have 'action'",
      "test_sets[0].test_cases[0].steps[1]: step must be a string or object with 'action'",
      'test_sets[1] must be a mapping',
    ])
    expect(r.test_count).toBe(1)
  })
})

describe('SpecEditor Validate button', () => {
  it('shows the result and lists errors', async () => {
    const SpecEditor = (await import('@/components/ai/SpecEditor.vue')).default
    const w = mount(SpecEditor, {
      props: { content: 'version: "2"\nmetadata:\n  title: x\ntest_sets: []\n', filePath: 'a.roboscope' },
      global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
    })
    await flushPromises()
    await w.find('[data-testid="spec-validate"]').trigger('click')
    expect(w.find('.badge-danger').text()).toBe(en.ai.invalid)
    expect(w.find('.validation-errors').text()).toContain('metadata.target_file is required')

    await w.setProps({ content: VALID })
    await flushPromises()
    expect(w.find('.validation-errors').exists()).toBe(false)
    await w.find('[data-testid="spec-validate"]').trigger('click')
    expect(w.find('.badge-success').text()).toContain(en.ai.valid)
  })
})
