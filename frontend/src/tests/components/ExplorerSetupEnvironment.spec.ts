/**
 * A project without an environment: the editor's banner sets one up with
 * one click, assigns it to the open project and disappears.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { shallowMount, flushPromises } from '@vue/test-utils'
import { reactive } from 'vue'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import { useAuthStore } from '@/stores/auth.store'
import type { Role } from '@/types/domain.types'

const query = vi.hoisted(() => ({}) as { path?: string })
vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { repoId: '1' }, query }),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}))

const ROBOT_FILE = { path: 'tests/a.robot', name: 'a.robot', extension: '.robot', content: '*** Test Cases ***\n', line_count: 1, is_binary: false }

const explorer = reactive({
  tree: {
    path: '', name: 'root', type: 'directory', test_count: 1,
    children: [{
      path: 'tests', name: 'tests', type: 'directory', test_count: 1,
      children: [{ path: 'tests/a.robot', name: 'a.robot', type: 'file', extension: '.robot', test_count: 1 }],
    }],
  } as any,
  selectedFile: null as any,
  searchResults: [] as any[],
  loading: false,
  keywordsLoading: false,
  fetchTree: vi.fn(async () => {}),
  openFile: vi.fn(async () => {}),
  saveFile: vi.fn(async () => {}),
  createFile: vi.fn(),
  renameFileAction: vi.fn(),
  deleteFileAction: vi.fn(),
  clearAll: vi.fn(),
  clearSelection: vi.fn(),
  preloadKeywords: vi.fn(),
  refreshKeywords: vi.fn(async () => {}),
})
vi.mock('@/stores/explorer.store', () => ({ useExplorerStore: () => explorer }))
const repos = reactive({
  repos: [{ id: 1, name: 'r', repo_type: 'git', environment_id: null as number | null, local_path: '/x' }],
  fetchRepos: vi.fn(async () => {}),
})
vi.mock('@/stores/repos.store', () => ({ useReposStore: () => repos }))
const envs = reactive({
  environments: [] as { id: number; name: string; is_default?: boolean; default_runner_type?: string }[],
  fetchEnvironments: vi.fn(async () => {}),
  setupDefault: vi.fn(async () => { envs.environments.push({ id: 7, name: 'roboscope-default' }) }),
})
vi.mock('@/stores/environments.store', () => ({ useEnvironmentsStore: () => envs }))
vi.mock('@/stores/repoStatus.store', () => ({
  useRepoStatusStore: () => ({ refresh: vi.fn(), get: vi.fn(), dirtyCount: () => 2 }),
}))
vi.mock('@/api/explorer.api', () => ({ checkLibraries: vi.fn(async () => ({ libraries: [], missing_count: 0 })) }))
vi.mock('@/api/repos.api', () => ({ updateRepo: vi.fn(async (_id: number, data: object) => data) }))
vi.mock('@/api/environments.api', () => ({ installPackage: vi.fn(), buildDockerImage: vi.fn() }))
vi.mock('@/api/execution.api', () => ({ createRun: vi.fn(async () => ({ id: 5 })) }))

import ExplorerView from '@/views/ExplorerView.vue'
import { updateRepo } from '@/api/repos.api'
import { createRun } from '@/api/execution.api'

const t = en.explorer as any

async function mountAs(globalRole: Role, repoRole: Role, file: object = ROBOT_FILE) {
  const auth = useAuthStore()
  auth.user = {
    id: 1, email: 'u@x', username: 'u', role: globalRole, is_active: true,
    created_at: '', last_login_at: null, effective_roles_by_repo: { '1': repoRole },
  }
  explorer.selectedFile = { ...file }
  const w = shallowMount(ExplorerView, {
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
  })
  await flushPromises()
  return w
}

const button = (w: any) => w.find('[data-testid="explorer-setup-env"]')

describe('Setting up the environment from the editor', () => {
  beforeEach(() => {
    envs.environments = []
    repos.repos[0].environment_id = null
    envs.setupDefault.mockClear()
  })

  it('creates it, assigns it to the open project and removes the banner', async () => {
    const w = await mountAs('editor', 'editor')
    expect(button(w).text()).toBe(t.setupEnvironment)
    await button(w).trigger('click')
    await flushPromises()
    expect(envs.setupDefault).toHaveBeenCalledOnce()
    expect(updateRepo).toHaveBeenCalledWith(1, { environment_id: 7 })
    expect(w.text()).not.toContain(t.noEnvironment)
  })

  it('a viewer gets no button', async () => {
    const w = await mountAs('viewer', 'viewer')
    expect(w.text()).toContain(t.noEnvironment)
    expect(button(w).exists()).toBe(false)
  })
})

describe('A link to one file', () => {
  beforeEach(() => {
    explorer.openFile.mockClear()
    localStorage.clear()
    delete query.path
  })

  it('opens it, e.g. the recording that was just saved', async () => {
    query.path = 'tests/a.robot'
    await mountAs('editor' as Role, 'editor' as Role)
    expect(explorer.openFile).toHaveBeenCalledWith(1, 'tests/a.robot')
  })

  it('ignores a file the project does not have', async () => {
    query.path = 'tests/gone.robot'
    await mountAs('editor' as Role, 'editor' as Role)
    expect(explorer.openFile).not.toHaveBeenCalled()
  })
})

describe('Running a file from the editor', () => {
  beforeEach(() => {
    vi.mocked(createRun).mockClear()
    envs.environments = [
      { id: 7, name: 'roboscope-default', is_default: true, default_runner_type: 'subprocess' },
      { id: 8, name: 'own', is_default: false, default_runner_type: 'docker' },
    ]
  })

  it.each([
    ['its own environment', 8, { environment_id: 8, runner_type: 'docker' }],
    ['the default one if it has none', null, { environment_id: 7, runner_type: 'subprocess' }],
  ])('uses the project\'s environment: %s', async (_name, own, expected) => {
    const w = await mountAs('editor' as Role, 'editor' as Role)
    repos.repos[0].environment_id = own
    await flushPromises()
    await (w.vm as any).checkAndRunRobot({ path: 'tests/a.robot', name: 'a.robot' })
    await flushPromises()
    expect(createRun).toHaveBeenCalledWith({ repository_id: 1, target_path: 'tests/a.robot', ...expected })
  })
})
