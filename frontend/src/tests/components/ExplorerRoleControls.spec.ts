/**
 * #104 — Explorer write controls follow the effective role on the
 * repository (`useCanEdit`), not only the global role. Viewers and
 * runners see no create / rename / delete / save / publish controls,
 * the editors get `readOnly`, and nothing they type reaches a save.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { shallowMount, flushPromises } from '@vue/test-utils'
import { reactive } from 'vue'
import { createI18n } from 'vue-i18n'
import en from '@/i18n/locales/en'
import { useAuthStore } from '@/stores/auth.store'
import type { Role } from '@/types/domain.types'

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { repoId: '1' }, query: {} }),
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
vi.mock('@/stores/repos.store', () => ({
  useReposStore: () => reactive({
    repos: [{ id: 1, name: 'r', repo_type: 'git', environment_id: 1, local_path: '/x' }],
    fetchRepos: vi.fn(async () => {}),
  }),
}))
vi.mock('@/stores/environments.store', () => ({
  useEnvironmentsStore: () => reactive({ environments: [{ id: 1, name: 'default' }], fetchEnvironments: vi.fn(async () => {}) }),
}))
vi.mock('@/stores/repoStatus.store', () => ({
  useRepoStatusStore: () => ({ refresh: vi.fn(), get: vi.fn(), dirtyCount: () => 2 }),
}))
vi.mock('@/api/explorer.api', () => ({ checkLibraries: vi.fn(async () => ({ items: [] })) }))
vi.mock('@/api/repos.api', () => ({ updateRepo: vi.fn() }))
vi.mock('@/api/environments.api', () => ({ installPackage: vi.fn(), buildDockerImage: vi.fn() }))
vi.mock('@/api/execution.api', () => ({ createRun: vi.fn() }))

import ExplorerView from '@/views/ExplorerView.vue'
import RobotEditor from '@/components/editor/RobotEditor.vue'
import ReadOnlyBanner from '@/components/editor/ReadOnlyBanner.vue'
import SpecEditor from '@/components/ai/SpecEditor.vue'

const t = en.explorer as any
const WRITE_TITLES = [t.newFile, t.newFileHere, t.rename, (en.common as any).delete]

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

const titled = (w: any, title: string) => w.findAll(`button[title="${title}"]`)

describe('Explorer write controls follow the repository role (#104)', () => {
  beforeEach(() => { explorer.saveFile.mockClear() })

  it.each<[Role, Role]>([
    ['editor', 'viewer'],
    ['admin', 'runner'],
  ])('global %s but %s on this repo: no write controls, read-only editor, nothing saved', async (globalRole, repoRole) => {
    const w = await mountAs(globalRole, repoRole)
    for (const title of WRITE_TITLES) expect(titled(w, title)).toHaveLength(0)
    expect(w.find('[data-testid="repo-save-btn"]').exists()).toBe(false)

    const editor = w.findComponent(RobotEditor)
    expect(editor.props('readOnly')).toBe(true)
    expect(w.findComponent(ReadOnlyBanner).props('role')).toBe(repoRole)

    editor.vm.$emit('update:content', 'changed')
    editor.vm.$emit('save', 'changed')
    await flushPromises()
    expect(w.text()).not.toContain(t.unsaved)
    expect(explorer.saveFile).not.toHaveBeenCalled()
  })

  it('global viewer but editor on this repo: controls render as before and save works', async () => {
    const w = await mountAs('viewer', 'editor')
    for (const title of WRITE_TITLES) expect(titled(w, title).length).toBeGreaterThan(0)
    expect(w.find('[data-testid="repo-save-btn"]').exists()).toBe(true)

    const editor = w.findComponent(RobotEditor)
    expect(editor.props('readOnly')).toBe(false)

    editor.vm.$emit('update:content', 'changed')
    await flushPromises()
    expect(w.text()).toContain(t.unsaved)
    editor.vm.$emit('save', 'changed')
    await flushPromises()
    expect(explorer.saveFile).toHaveBeenCalledWith(1, 'tests/a.robot', 'changed')
  })

  it('the .roboscope spec editor follows the same role', async () => {
    const spec = { ...ROBOT_FILE, path: 'tests/a.roboscope', name: 'a.roboscope', extension: '.roboscope' }
    expect((await mountAs('editor', 'viewer', spec)).findComponent(SpecEditor).props('readOnly')).toBe(true)
    expect((await mountAs('viewer', 'editor', spec)).findComponent(SpecEditor).props('readOnly')).toBe(false)
  })
})

describe('Leaving the explorer and coming back', () => {
  it('shows the open file at once, never an empty editor whose save would empty it', async () => {
    localStorage.clear()
    const w = await mountAs('editor', 'editor')
    expect(w.findComponent(RobotEditor).props('content')).toBe(ROBOT_FILE.content)
    expect(w.text()).not.toContain(t.unsaved)
  })

  it('remembers a file it just created as the last open one', async () => {
    localStorage.clear()
    const w = await mountAs('editor', 'editor')
    const vm = w.vm as any
    vm.newFilePath = ROBOT_FILE.path
    await vm.handleCreate()
    expect(localStorage.setItem).toHaveBeenCalledWith('explorer-file-1', ROBOT_FILE.path)
  })
})
