/**
 * Uploading a report needs the runner role, the floor of starting a run.
 */
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import { createPinia, setActivePinia } from 'pinia'
import ReportsView from '@/views/ReportsView.vue'
import { useAuthStore } from '@/stores/auth.store'
import en from '@/i18n/locales/en'

vi.mock('@/api/reports.api', () => ({
  getReports: vi.fn(async () => []),
}))

async function uploadShown(role: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore().user = { role } as never
  const wrapper = mount(ReportsView, {
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } }), pinia],
      stubs: { 'router-link': true },
    },
  })
  await flushPromises()
  return wrapper.find('[data-testid="upload-report"]').exists()
}

describe('ReportsView — upload', () => {
  it('hidden for viewers', async () => {
    expect(await uploadShown('viewer')).toBe(false)
  })

  it('shown for runners', async () => {
    expect(await uploadShown('runner')).toBe(true)
  })
})
