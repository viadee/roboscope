/**
 * The Settings page shows human labels (raw key secondary), switches and role
 * pickers, in the order of settingsLayout, and follows a deep link.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter } from 'vue-router'
import en from '@/i18n/locales/en'

const row = (key: string, value: string, value_type = 'string', category = 'x') => ({ key, value, value_type, category, description: 'db text' })
const SETTINGS = [
  row('log_level', 'INFO'),
  row('assistant_steps_per_answer', '40', 'int'),
  row('features.assistant.role', 'viewer'),
  row('features.assistant', 'false', 'bool'),
  row('brand_new_setting', 'x'),
  row('enable_notifications', 'true', 'bool'),
]
vi.mock('@/api/settings.api', () => ({
  getSettings: vi.fn(async () => SETTINGS),
  updateSettings: vi.fn(),
  getDockerStatus: vi.fn(),
}))
vi.mock('@/api/auth.api', () => ({ getUsers: vi.fn(async () => []) }))
vi.mock('@/api/assistant.api', () => ({ getUsage: vi.fn(async () => []) }))
vi.mock('@/api/governance.api', () => ({ getFeatures: vi.fn(async () => ({ flags: {}, locked: {} })) }))
vi.mock('@/stores/ai.store', () => ({ useAiStore: () => ({ fetchRfMcpStatus: vi.fn(), rfMcpEnvId: null }) }))
vi.mock('@/stores/environments.store', () => ({ useEnvironmentsStore: () => ({ fetchEnvironments: vi.fn(), environments: [] }) }))

import SettingsView from '@/views/SettingsView.vue'

async function mountAt(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/settings', component: SettingsView }],
  })
  await router.push(path)
  const w = mount(SettingsView, {
    attachTo: document.body,
    global: {
      plugins: [router, createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { ProviderConfig: true },
    },
  })
  await flushPromises()
  return w
}

describe('SettingsView layout', () => {
  beforeEach(() => vi.mocked(localStorage.getItem).mockReturnValue('tok'))

  it('labels each setting, with the raw key small underneath', async () => {
    const w = await mountAt('/settings')
    const r = w.find('[data-testid="setting-log_level"]')
    expect(r.find('label').text()).toBe('Log level')
    expect(r.find('.setting-key').text()).toBe('log_level')
    // Unknown: a label derived from the key, in "Other settings".
    const other = w.find('[data-testid="settings-group-other"]')
    expect(other.find('h3').text()).toBe('Other settings')
    expect(other.find('label').text()).toBe('Brand new setting')
    w.unmount()
  })

  it('orders the General tab by meaning and keeps assistant settings off it (empty groups show no card)', async () => {
    const w = await mountAt('/settings')
    expect(w.findAll('[data-testid^="settings-group-"]').map((g) => g.attributes('data-testid'))).toEqual([
      'settings-group-general',
      'settings-group-other',
    ])
    expect(w.findAll('[data-testid="settings-group-general"] .setting-row').map((r) => r.attributes('data-focus'))).toEqual([
      'enable_notifications',
      'log_level',
    ])
    expect(w.find('[data-testid="setting-features.assistant"]').exists()).toBe(false)
    w.unmount()
  })

  it('a deep link opens the AI tab, highlights the switch and focuses it; role floors are pickers', async () => {
    const w = await mountAt('/settings?tab=ai&focus=features.assistant')
    expect(w.find('[data-testid="settings-tab-ai"]').classes()).toContain('active')
    const sw = w.find('[data-testid="setting-features.assistant"]')
    expect(sw.classes()).toContain('setting-highlight')
    const input = sw.find('input[role="switch"]')
    expect(document.activeElement).toBe(input.element)
    expect(sw.find('.setting-key').text()).toContain('ROBOSCOPE_FEATURE_ASSISTANT')
    // Switch, then its role floor, then the providers, then the limits.
    const html = w.html()
    const at = (id: string) => html.indexOf(id)
    expect(at('setting-features.assistant"')).toBeLessThan(at('setting-features.assistant.role'))
    expect(at('setting-features.assistant.role')).toBeLessThan(at('settings-providers'))
    expect(at('settings-providers')).toBeLessThan(at('setting-assistant_steps_per_answer'))
    const picker = w.find('[data-testid="setting-features.assistant.role"] select')
    expect(picker.findAll('option').map((o) => o.text())).toEqual(['Viewer and up', 'Runner and up', 'Editor and up', 'Admins only'])

    await input.setValue(true)
    expect(w.find('[data-testid="unsaved-count"]').text()).toBe('1 unsaved change')
    w.unmount()
  })
})
