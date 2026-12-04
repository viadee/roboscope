/**
 * Links into one object of a view, as the assistant's blocks use them (#94):
 * /runs?run=N opens the run's detail even off the first page, and
 * /environments?env=N opens that environment.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, shallowMount, flushPromises } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'

const query: Record<string, string> = {}
vi.mock('vue-router', () => ({
  useRoute: () => ({ query }),
  useRouter: () => ({ push: vi.fn() }),
}))

const RUN = {
  id: 12, repository_id: 1, environment_id: null, run_type: 'single', runner_type: 'subprocess',
  status: 'passed', target_path: 'tests', branch: 'main', tags_include: null, tags_exclude: null,
  parallel: false, retry_count: 0, max_retries: 0, timeout_seconds: 3600, task_id: null,
  started_at: null, finished_at: null, duration_seconds: null, triggered_by: 1, error_message: null,
  created_at: '2026-09-25T02:00:00',
}

vi.mock('@/api/execution.api', () => ({
  getRuns: vi.fn(async () => ({ items: [RUN], total: 50, page: 1, page_size: 5 })),
  getRun: vi.fn(async (id: number) => ({ ...RUN, id, status: 'failed' })),
  getSchedules: vi.fn(async () => []),
}))
vi.mock('@/api/repos.api', () => ({ getRepos: vi.fn(async () => []) }))
vi.mock('@/api/environments.api', () => ({
  getEnvironments: vi.fn(async () => [{ id: 3, name: 'staging', python_version: '3.12' }]),
  getPopularPackages: vi.fn(async () => []),
  getPackages: vi.fn(async () => []),
  getInstalledPackages: vi.fn(async () => []),
  getVariables: vi.fn(async () => []),
}))
vi.mock('@/api/reports.api', () => ({}))
vi.mock('@/api/explorer.api', () => ({ getRepoTags: vi.fn(async () => []) }))
vi.mock('@/composables/useFeatureFlags', () => ({
  useFeatureFlags: () => ({ isEnabled: () => true }),
}))

import ExecutionView from '@/views/ExecutionView.vue'
import EnvironmentsView from '@/views/EnvironmentsView.vue'
import RunDetailPanel from '@/components/execution/RunDetailPanel.vue'

const i18n = () => createI18n({ legacy: false, locale: 'en', messages: { en } })

describe('links into one object of a view', () => {
  beforeEach(() => {
    for (const k of Object.keys(query)) delete query[k]
  })

  it('/runs?run=N opens a run that is not on the loaded page', async () => {
    query.run = '40'
    const w = shallowMount(ExecutionView, { global: { plugins: [i18n()] } })
    await flushPromises()
    expect(w.findComponent(RunDetailPanel).props('run')).toMatchObject({ id: 40, status: 'failed' })
  })

  it('/environments?env=N opens that environment', async () => {
    query.env = '3'
    const w = mount(EnvironmentsView, { global: { plugins: [i18n()] } })
    await flushPromises()
    expect(w.find('.env-details').exists()).toBe(true)
    w.unmount()
  })
})
