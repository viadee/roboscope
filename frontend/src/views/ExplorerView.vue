<script setup lang="ts">
import { onMounted, ref, watch, computed, nextTick, onUnmounted, shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useExplorerStore } from '@/stores/explorer.store'
import { useReposStore } from '@/stores/repos.store'
import { useEnvironmentsStore } from '@/stores/environments.store'
import { useToast } from '@/composables/useToast'
import { extractErrorDetail, extractErrorStatus } from '@/utils/errors'
import { createRun } from '@/api/execution.api'
import type { RunCreateRequest } from '@/types/api.types'
import { checkLibraries } from '@/api/explorer.api'
import { installPackage, buildDockerImage } from '@/api/environments.api'
import { updateRepo } from '@/api/repos.api'
import type { LibraryCheckItem } from '@/types/domain.types'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseSpinner from '@/components/ui/BaseSpinner.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import GenerateModal from '@/components/ai/GenerateModal.vue'
import SpecEditor from '@/components/ai/SpecEditor.vue'
import RobotEditor from '@/components/editor/RobotEditor.vue'
import PublishModal from '@/components/repos/PublishModal.vue'
import { useCanEdit } from '@/composables/useCanEdit'
import ReadOnlyBanner from '@/components/editor/ReadOnlyBanner.vue'
import { useRepoStatusStore } from '@/stores/repoStatus.store'
import type { TreeNode } from '@/types/domain.types'

// CodeMirror imports
import { EditorView, keymap, lineNumbers, highlightActiveLine, highlightSpecialChars } from '@codemirror/view'
import { EditorState } from '@codemirror/state'
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands'
import { python } from '@codemirror/lang-python'
import { LanguageSupport } from '@codemirror/language'
import { syntaxHighlighting, defaultHighlightStyle } from '@codemirror/language'
import { RF_BUILTINS, robotLanguage } from '@/utils/robotLanguage'

const route = useRoute()
const router = useRouter()
const explorer = useExplorerStore()
const repos = useReposStore()
const envs = useEnvironmentsStore()
const toast = useToast()
const { t } = useI18n()

const searchQuery = ref('')
const selectedRepoId = ref<number | null>(null)
const expandedPaths = ref<Set<string>>(new Set())
const editorContent = ref('')
const isDirty = ref(false)
const saving = ref(false)
const editorContainer = ref<HTMLElement | null>(null)
const editorView = shallowRef<EditorView | null>(null)
// #104 — write controls follow the effective role on THIS repo (backend 403s below EDITOR).
const { canEdit, role } = useCanEdit(computed(() => selectedRepoId.value))

// Dialogs
const showCreateDialog = ref(false)
const showRenameDialog = ref(false)
const showDeleteConfirm = ref(false)
const newFilePath = ref('')
const renameNewName = ref('')
const contextTarget = ref<TreeNode | null>(null)
const runningFile = ref<string | null>(null)
const runOverlay = ref<{ show: boolean; fileName: string; runId: number | null; error: string | null }>({
  show: false, fileName: '', runId: null, error: null,
})
const showEnvPrompt = ref(false)
const showSaveBeforeRunPrompt = ref(false)
const settingUpDefaultEnv = ref(false)
const pendingRunNode = ref<TreeNode | null>(null)
const ignoreContentUpdates = ref(false)
const skipNextWatch = ref(false)

// Missing library check before run
const showLibCheckPrompt = ref(false)
const missingLibraries = ref<LibraryCheckItem[]>([])
const installingLibs = ref(false)

// Docker image stale check before run
const showDockerStalePrompt = ref(false)
const rebuildingDocker = ref(false)

// Editor library check banner
const editorMissingLibs = ref<LibraryCheckItem[]>([])
const editorLibCheckLoading = ref(false)
const editorLibInstalling = ref<Set<string>>(new Set())

// AI Generation
const showGenerateModal = ref(false)
const aiMode = ref<'generate' | 'reverse'>('generate')
const aiFilePath = ref('')

// Breadcrumb
const breadcrumb = computed(() => {
  if (!explorer.selectedFile) return []
  const parts = explorer.selectedFile.path.split('/')
  return parts.map((p, i) => ({
    name: p,
    path: parts.slice(0, i + 1).join('/'),
    isLast: i === parts.length - 1,
  }))
})

const isEditable = computed(() => {
  if (!explorer.selectedFile) return false
  const ext = explorer.selectedFile.extension?.toLowerCase()
  const editableExtensions = ['.robot', '.resource', '.py', '.txt', '.yaml', '.yml', '.json', '.xml', '.csv', '.tsv', '.cfg', '.ini', '.toml', '.md', '.rst', '.html', '.css', '.js', '.ts', '.sh', '.bat', '.ps1', '.env', '.gitignore', '.roboscope']
  return ext ? editableExtensions.includes(ext) : true
})

const isRobot = computed(() => explorer.selectedFile?.extension?.toLowerCase() === '.robot')
const isRoboscope = computed(() => explorer.selectedFile?.extension?.toLowerCase() === '.roboscope')
const isRobotOrResource = computed(() => ['.robot', '.resource'].includes(explorer.selectedFile?.extension?.toLowerCase() ?? ''))
const isBinary = computed(() => explorer.selectedFile?.is_binary === true)

const isLocalhost = computed(() =>
  ['localhost', '127.0.0.1', '::1'].includes(window.location.hostname)
)

const currentRepo = computed(() =>
  repos.repos.find(r => r.id === selectedRepoId.value)
)

// Story REPO-1 — track dirty state for the active repo to render
// the "Save N changes" badge.
const repoStatus = useRepoStatusStore()
const publishOpen = ref(false)
const dirtyCount = computed(() => {
  const id = selectedRepoId.value
  if (id == null) return 0
  if (currentRepo.value?.repo_type !== 'git') return 0
  return repoStatus.dirtyCount(id)
})
const currentStatus = computed(() => {
  const id = selectedRepoId.value
  return id != null ? repoStatus.get(id) : null
})

// Refresh the status whenever the active repo changes or a save / file
// edit lands. Polls quietly: a single GET; the badge can lag the
// server by ~5 s and the user won't notice.
watch(
  selectedRepoId,
  (id) => { if (id != null) repoStatus.refresh(id) },
  { immediate: true },
)

const assignedEnv = computed(() => {
  const envId = currentRepo.value?.environment_id
  if (!envId) return null
  return envs.environments.find(e => e.id === envId) || null
})

const absolutePath = computed(() => {
  if (!isLocalhost.value || !currentRepo.value || !explorer.selectedFile) return null
  return currentRepo.value.local_path + '/' + explorer.selectedFile.path
})

onMounted(async () => {
  await Promise.all([repos.fetchRepos(), envs.fetchEnvironments().catch(() => {})])
  const repoId = Number(route.params.repoId)
  let targetRepoId: number | null = null
  if (repoId && repos.repos.find(r => r.id === repoId)) {
    targetRepoId = repoId
  } else {
    // Restore last repo from localStorage
    try {
      const saved = localStorage.getItem('explorer-last-repo')
      if (saved) {
        const id = Number(saved)
        if (repos.repos.find(r => r.id === id)) targetRepoId = id
      }
    } catch {}
    if (!targetRepoId && repos.repos.length) targetRepoId = repos.repos[0].id
  }
  if (targetRepoId) {
    skipNextWatch.value = true
    selectedRepoId.value = targetRepoId
    saveLastRepo()
    router.replace(`/explorer/${targetRepoId}`)
    await explorer.fetchTree(targetRepoId)
    autoExpandRoot()
    await restoreLastFile()
    // Auto-assign environment + preload keywords in background
    autoAssignEnvironmentAndPreload(targetRepoId)
  }
})

/** Auto-assign first available environment if repo has none, then preload keywords. */
async function autoAssignEnvironmentAndPreload(repoId: number) {
  const repo = repos.repos.find(r => r.id === repoId)
  if (!repo) return

  // Auto-assign environment if none set and environments exist (prefer "default")
  if (!repo.environment_id && envs.environments.length > 0) {
    const env = envs.environments.find(e => e.name.toLowerCase() === 'default') || envs.environments[0]
    try {
      const updated = await updateRepo(repoId, { environment_id: env.id })
      // Update local repo object
      const idx = repos.repos.findIndex(r => r.id === repoId)
      if (idx >= 0) repos.repos[idx] = { ...repos.repos[idx], ...updated }
    } catch { /* non-critical */ }
  }

  // Preload keywords (runs in background, non-blocking)
  explorer.preloadKeywords(repoId)
}

onUnmounted(() => {
  saveCursorState()
  editorView.value?.destroy()
})

watch(selectedRepoId, async (newId, oldId) => {
  if (skipNextWatch.value) {
    skipNextWatch.value = false
    return
  }
  if (newId) {
    if (oldId) saveCursorState()
    saveLastRepo()
    router.replace(`/explorer/${newId}`)
    explorer.clearAll()
    isDirty.value = false
    await explorer.fetchTree(newId)
    autoExpandRoot()
    await restoreLastFile()
    // Preload keywords for new repo
    autoAssignEnvironmentAndPreload(newId)
  }
})

const STORAGE_KEY_PREFIX = 'explorer-expanded-'

function getStorageKey(): string {
  return STORAGE_KEY_PREFIX + (selectedRepoId.value || 'default')
}

function saveExpandedPaths() {
  try {
    localStorage.setItem(getStorageKey(), JSON.stringify([...expandedPaths.value]))
  } catch { /* ignore quota errors */ }
}

function loadExpandedPaths() {
  try {
    const stored = localStorage.getItem(getStorageKey())
    if (stored) {
      const paths = JSON.parse(stored) as string[]
      expandedPaths.value = new Set(paths)
      return true
    }
  } catch { /* ignore parse errors */ }
  return false
}

function autoExpandRoot() {
  if (loadExpandedPaths()) return
  if (explorer.tree) {
    expandedPaths.value.add(explorer.tree.path)
  }
}

// --- Position persistence ---

function saveLastRepo() {
  if (!selectedRepoId.value) return
  try { localStorage.setItem('explorer-last-repo', String(selectedRepoId.value)) } catch {}
}

function saveLastFile() {
  if (!selectedRepoId.value || !explorer.selectedFile) return
  try { localStorage.setItem(`explorer-file-${selectedRepoId.value}`, explorer.selectedFile.path) } catch {}
}

function saveCursorState() {
  if (!selectedRepoId.value || !explorer.selectedFile) return
  const ev = editorView.value
  const data = ev
    ? { path: explorer.selectedFile.path, cursor: ev.state.selection.main.head, scroll: ev.scrollDOM.scrollTop }
    : { path: explorer.selectedFile.path, cursor: 0, scroll: 0 }
  try { localStorage.setItem(`explorer-cursor-${selectedRepoId.value}`, JSON.stringify(data)) } catch {}
}

function restoreCursorState() {
  if (!selectedRepoId.value || !explorer.selectedFile || !editorView.value) return
  try {
    const raw = localStorage.getItem(`explorer-cursor-${selectedRepoId.value}`)
    if (!raw) return
    const saved = JSON.parse(raw)
    if (saved.path !== explorer.selectedFile.path) return
    const pos = Math.min(saved.cursor || 0, editorView.value.state.doc.length)
    editorView.value.dispatch({ selection: { anchor: pos }, scrollIntoView: true })
    if (saved.scroll) editorView.value.scrollDOM.scrollTop = saved.scroll
  } catch {}
}

function fileExistsInTree(path: string): boolean {
  if (!explorer.tree) return false
  const check = (node: TreeNode): boolean => {
    if (node.type === 'file' && node.path === path) return true
    return node.children?.some(check) ?? false
  }
  return check(explorer.tree)
}

async function restoreLastFile() {
  if (!selectedRepoId.value) return
  try {
    const savedPath = localStorage.getItem(`explorer-file-${selectedRepoId.value}`)
    if (!savedPath || !fileExistsInTree(savedPath)) return
    ignoreContentUpdates.value = true
    isDirty.value = false
    await explorer.openFile(selectedRepoId.value, savedPath)
    if (explorer.selectedFile?.is_binary) {
      editorContent.value = ''
      ignoreContentUpdates.value = false
      return
    }
    editorContent.value = explorer.selectedFile?.content || ''
    await nextTick()
    initEditor()
    await nextTick()
    restoreCursorState()
    setTimeout(() => { ignoreContentUpdates.value = false }, 0)
  } catch {}
}

// --- Tree navigation ---

function toggleExpand(node: TreeNode) {
  const key = node.path
  if (expandedPaths.value.has(key)) {
    expandedPaths.value.delete(key)
  } else {
    expandedPaths.value.add(key)
  }
  saveExpandedPaths()
}

function isExpanded(node: TreeNode): boolean {
  return expandedPaths.value.has(node.path)
}

function collectAllDirPaths(node: TreeNode, paths: string[]) {
  if (node.type === 'directory') {
    paths.push(node.path)
    if (node.children) {
      for (const child of node.children) {
        collectAllDirPaths(child, paths)
      }
    }
  }
}

function expandAll() {
  if (!explorer.tree) return
  const paths: string[] = [explorer.tree.path]
  if (explorer.tree.children) {
    for (const child of explorer.tree.children) {
      collectAllDirPaths(child, paths)
    }
  }
  expandedPaths.value = new Set(paths)
  saveExpandedPaths()
}

function collapseAll() {
  expandedPaths.value.clear()
  saveExpandedPaths()
}

async function onNodeClick(node: TreeNode) {
  if (!selectedRepoId.value) return
  if (node.type === 'directory') {
    toggleExpand(node)
  } else {
    if (isDirty.value && !confirm(t('explorer.discardChanges'))) return
    saveCursorState()
    ignoreContentUpdates.value = true
    isDirty.value = false
    await explorer.openFile(selectedRepoId.value, node.path)
    saveLastFile()
    if (explorer.selectedFile?.is_binary) {
      editorContent.value = ''
      ignoreContentUpdates.value = false
      return
    }
    editorContent.value = explorer.selectedFile?.content || ''
    await nextTick()
    initEditor()
    setTimeout(() => { ignoreContentUpdates.value = false }, 0)
    checkEditorLibraries()
  }
}

async function checkEditorLibraries() {
  editorMissingLibs.value = []
  if (!selectedRepoId.value || !isRobotOrResource.value) return
  const env = currentRepo.value?.environment_id
  if (!env) return
  editorLibCheckLoading.value = true
  try {
    const result = await checkLibraries(selectedRepoId.value, env)
    editorMissingLibs.value = result.libraries.filter(l => l.status === 'missing')
  } catch { /* ignore */ }
  editorLibCheckLoading.value = false
}

async function installEditorLib(lib: LibraryCheckItem) {
  const envId = currentRepo.value?.environment_id
  if (!envId || !lib.pypi_package) return
  editorLibInstalling.value.add(lib.library_name)
  try {
    await installPackage(envId, { package_name: lib.pypi_package })
    editorMissingLibs.value = editorMissingLibs.value.filter(l => l.library_name !== lib.library_name)
    toast.success(t('explorer.libInstalled', { name: lib.pypi_package }))
  } catch (e: unknown) {
    toast.error(extractErrorDetail(e, 'Install failed'))
  }
  editorLibInstalling.value.delete(lib.library_name)
}

async function openBinaryAnyway() {
  if (!selectedRepoId.value || !explorer.selectedFile) return
  ignoreContentUpdates.value = true
  isDirty.value = false
  await explorer.openFile(selectedRepoId.value, explorer.selectedFile.path, true)
  editorContent.value = explorer.selectedFile?.content || ''
  await nextTick()
  initEditor()
  setTimeout(() => { ignoreContentUpdates.value = false }, 0)
}

// --- CodeMirror editor ---

function getLanguageExtension() {
  const ext = explorer.selectedFile?.extension?.toLowerCase()
  if (ext === '.py') return python()
  if (ext === '.robot' || ext === '.resource') return new LanguageSupport(robotLanguage())
  return []
}

function initEditor() {
  if (editorView.value) {
    editorView.value.destroy()
    editorView.value = null
  }
  if (!editorContainer.value || !explorer.selectedFile) return
  if (!isEditable.value) return

  const state = EditorState.create({
    doc: explorer.selectedFile.content,
    extensions: [
      lineNumbers(),
      highlightActiveLine(),
      highlightSpecialChars(),
      history(),
      keymap.of([...defaultKeymap, ...historyKeymap]),
      syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
      getLanguageExtension(),
      EditorState.readOnly.of(!canEdit.value),
      EditorView.editable.of(canEdit.value),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          editorContent.value = update.state.doc.toString()
          isDirty.value = editorContent.value !== explorer.selectedFile?.content
        }
      }),
      EditorView.theme({
        '&': { height: '100%', fontSize: '13px' },
        '.cm-content': { fontFamily: "'Fira Code', 'Consolas', 'Monaco', monospace", padding: '8px 0' },
        '.cm-gutters': { background: '#f8f9fa', borderRight: '1px solid #e0e0e0', color: '#999' },
        '.cm-activeLine': { background: 'rgba(60, 181, 161, 0.06)' },
        '.cm-activeLineGutter': { background: 'rgba(60, 181, 161, 0.1)' },
      }),
    ],
  })

  editorView.value = new EditorView({
    state,
    parent: editorContainer.value,
  })
}

// Role can resolve after a file is open (#104): rebuild CodeMirror with the new read-only state.
watch(canEdit, () => { if (editorView.value) initEditor() })

function onEditorContentUpdate(content: string) {
  if (!canEdit.value) return
  editorContent.value = content
  if (!ignoreContentUpdates.value) {
    isDirty.value = content !== explorer.selectedFile?.content
  }
}

// --- File actions ---

// Story EDITOR-1 — RobotEditor exposes saveSidecarIfDirty(); we call it
// alongside the .robot save so a swapped selector candidate persists in
// the same Save action that writes the .robot content. Passing the
// about-to-save text lets the editor also prune sidecar entries whose
// `# rbs:<id>` comment is no longer in the file (RECORDER-IDMAP — keeps
// the sidecar from accreting orphan rows after the user deletes a step).
const robotEditorRef = ref<{
  saveSidecarIfDirty?: (robotContent?: string) => Promise<void>
} | null>(null)

async function handleSave() {
  if (!canEdit.value || !selectedRepoId.value || !explorer.selectedFile || !isDirty.value) return
  saving.value = true
  try {
    // Persist the recording sidecar first (cheap; usually a no-op).
    // If it fails we still try to save the .robot — better one half-saved
    // than zero saved on a transient sidecar write error.
    try {
      await robotEditorRef.value?.saveSidecarIfDirty?.(editorContent.value)
    } catch { /* noop */ }
    await explorer.saveFile(selectedRepoId.value, explorer.selectedFile.path, editorContent.value)
    isDirty.value = false
    // Story REPO-1 — refresh the dirty-count badge after every save so
    // the user sees the "Save N changes" indicator update without a
    // page reload.
    repoStatus.refresh(selectedRepoId.value)
    // The .robot / .resource file we just wrote may have added or
    // removed `Library` / `Resource` lines — re-introspect so the
    // FlowEditor's keyword palette reflects the new imports without
    // a manual refresh. Cheap: re-uses the wildcard preload path.
    const path = explorer.selectedFile.path.toLowerCase()
    if (path.endsWith('.robot') || path.endsWith('.resource')) {
      explorer.refreshKeywords(selectedRepoId.value).catch(() => { /* non-critical */ })
    }
  } finally {
    saving.value = false
  }
}

function openCreateDialog(parentNode?: TreeNode) {
  const prefix = parentNode && parentNode.type === 'directory' ? parentNode.path + '/' : ''
  newFilePath.value = prefix
  showCreateDialog.value = true
}

async function handleCreate() {
  if (!selectedRepoId.value || !newFilePath.value) return
  const path = newFilePath.value
  await explorer.createFile(selectedRepoId.value, path)
  showCreateDialog.value = false
  newFilePath.value = ''
  // Expand parent directories so new file is visible
  const parts = path.split('/')
  for (let i = 1; i < parts.length; i++) {
    expandedPaths.value.add(parts.slice(0, i).join('/'))
  }
  // Open the newly created file
  ignoreContentUpdates.value = true
  isDirty.value = false
  await explorer.openFile(selectedRepoId.value, path)
  editorContent.value = explorer.selectedFile?.content || ''
  await nextTick()
  initEditor()
  setTimeout(() => { ignoreContentUpdates.value = false }, 0)
}

function openRenameDialog(node: TreeNode) {
  contextTarget.value = node
  renameNewName.value = node.name
  showRenameDialog.value = true
}

async function handleRename() {
  if (!selectedRepoId.value || !contextTarget.value || !renameNewName.value) return
  const oldPath = contextTarget.value.path
  const parts = oldPath.split('/')
  parts[parts.length - 1] = renameNewName.value
  const newPath = parts.join('/')
  await explorer.renameFileAction(selectedRepoId.value, oldPath, newPath)
  showRenameDialog.value = false
  contextTarget.value = null
}

function openDeleteConfirm(node: TreeNode) {
  contextTarget.value = node
  showDeleteConfirm.value = true
}

async function handleDelete() {
  if (!selectedRepoId.value || !contextTarget.value) return
  await explorer.deleteFileAction(selectedRepoId.value, contextTarget.value.path)
  showDeleteConfirm.value = false
  contextTarget.value = null
}

async function handleOpenInEditor(node: TreeNode) {
  if (!selectedRepoId.value) return
  await explorer.openInEditorAction(selectedRepoId.value, node.path)
}

async function handleOpenInFileBrowser(node: TreeNode) {
  if (!selectedRepoId.value) return
  await explorer.openInFileBrowserAction(selectedRepoId.value, node.path)
}

async function handleOpenRootFolder() {
  if (!selectedRepoId.value) return
  await explorer.openInFileBrowserAction(selectedRepoId.value, '.')
}

function handleRunRobot(node: TreeNode) {
  if (!selectedRepoId.value) return
  if (isDirty.value && explorer.selectedFile?.path === node.path) {
    pendingRunNode.value = node
    showSaveBeforeRunPrompt.value = true
    return
  }
  if (envs.environments.length === 0) {
    pendingRunNode.value = node
    showEnvPrompt.value = true
    return
  }
  checkAndRunRobot(node)
}

async function checkAndRunRobot(node: TreeNode) {
  if (!selectedRepoId.value) return
  const defaultEnv = envs.environments.find(e => e.is_default)
  const envForCheck = currentRepo.value?.environment_id
    ? envs.environments.find(e => e.id === currentRepo.value?.environment_id)
    : defaultEnv
  if (envForCheck) {
    try {
      const result = await checkLibraries(selectedRepoId.value, envForCheck.id)
      if (result.missing_count > 0) {
        missingLibraries.value = result.libraries.filter(l => l.status === 'missing')
        pendingRunNode.value = node
        showLibCheckPrompt.value = true
        return
      }
    } catch {
      // Library check failed — proceed anyway
    }
  }
  // Check if Docker image is stale
  if (envForCheck?.docker_image_stale && envForCheck.default_runner_type === 'docker') {
    pendingRunNode.value = node
    showDockerStalePrompt.value = true
    return
  }
  doRunRobot(node)
}

// Story W.9 — route to the v2 launcher with the current repo pre-selected.
function handleRecordV2() {
  if (!selectedRepoId.value) return
  router.push({ path: '/recordings/new', query: { repoId: String(selectedRepoId.value) } })
}

async function rebuildAndRun() {
  const defaultEnv = envs.environments.find(e => e.is_default)
  const envForRebuild = currentRepo.value?.environment_id
    ? envs.environments.find(e => e.id === currentRepo.value?.environment_id)
    : defaultEnv
  if (!envForRebuild) return
  rebuildingDocker.value = true
  try {
    await buildDockerImage(envForRebuild.id)
    await envs.fetchEnvironments()
  } catch {
    toast.error(t('common.error'))
  } finally {
    rebuildingDocker.value = false
  }
  showDockerStalePrompt.value = false
  const node = pendingRunNode.value
  pendingRunNode.value = null
  if (node) doRunRobot(node)
}

function skipRebuildAndRun() {
  showDockerStalePrompt.value = false
  const node = pendingRunNode.value
  pendingRunNode.value = null
  if (node) doRunRobot(node)
}

async function installAndRun() {
  if (!selectedRepoId.value) return
  installingLibs.value = true
  const defaultEnv = envs.environments.find(e => e.is_default)
  const envForInstall = currentRepo.value?.environment_id
    ? envs.environments.find(e => e.id === currentRepo.value?.environment_id)
    : defaultEnv
  if (envForInstall) {
    for (const lib of missingLibraries.value) {
      if (lib.pypi_package) {
        try {
          await installPackage(envForInstall.id, { package_name: lib.pypi_package })
        } catch {
          // Continue with remaining packages
        }
      }
    }
  }
  installingLibs.value = false
  showLibCheckPrompt.value = false
  const node = pendingRunNode.value
  pendingRunNode.value = null
  if (node) doRunRobot(node)
}

function skipLibCheckAndRun() {
  showLibCheckPrompt.value = false
  const node = pendingRunNode.value
  pendingRunNode.value = null
  if (node) doRunRobot(node)
}

async function doRunRobot(node: TreeNode) {
  if (!selectedRepoId.value) return
  runningFile.value = node.path
  runOverlay.value = { show: true, fileName: node.name, runId: null, error: null }
  try {
    const defaultEnv = envs.environments.find(e => e.is_default)
    const runPayload: RunCreateRequest = {
      repository_id: selectedRepoId.value,
      target_path: node.path,
    }
    if (defaultEnv) {
      runPayload.environment_id = defaultEnv.id
      runPayload.runner_type = defaultEnv.default_runner_type
    }
    const run = await createRun(runPayload)
    runOverlay.value.runId = run.id
  } catch (e: unknown) {
    // Prefer the FastAPI detail; fall back to the native Error
    // message when this is a non-axios path (network error, sync
    // throw). Helper only handles the response-shape — `e.message`
    // here is intentional.
    const detail = extractErrorDetail(e, '')
    runOverlay.value.error =
      detail || (e instanceof Error ? e.message : t('common.error'))
  } finally {
    runningFile.value = null
  }
}

async function setupDefaultFromExplorer() {
  settingUpDefaultEnv.value = true
  try {
    await envs.setupDefault()
    showEnvPrompt.value = false
    toast.success(t('environments.setupDefault.toastSuccess'))
    if (pendingRunNode.value) {
      checkAndRunRobot(pendingRunNode.value)
      pendingRunNode.value = null
    }
  } catch (e: unknown) {
    if (extractErrorStatus(e) === 409) {
      toast.error(t('environments.setupDefault.alreadyExists'))
    } else {
      toast.error(t('environments.setupDefault.toastError'))
    }
  } finally {
    settingUpDefaultEnv.value = false
  }
}

function skipEnvAndRun() {
  showEnvPrompt.value = false
  if (pendingRunNode.value) {
    checkAndRunRobot(pendingRunNode.value)
    pendingRunNode.value = null
  }
}

async function saveAndRun() {
  showSaveBeforeRunPrompt.value = false
  await handleSave()
  const node = pendingRunNode.value
  if (!node) return
  pendingRunNode.value = null
  if (envs.environments.length === 0) {
    pendingRunNode.value = node
    showEnvPrompt.value = true
    return
  }
  checkAndRunRobot(node)
}

function runWithoutSaving() {
  showSaveBeforeRunPrompt.value = false
  const node = pendingRunNode.value
  pendingRunNode.value = null
  if (!node) return
  if (envs.environments.length === 0) {
    pendingRunNode.value = node
    showEnvPrompt.value = true
    return
  }
  checkAndRunRobot(node)
}

function goToExecution() {
  const runId = runOverlay.value.runId
  runOverlay.value.show = false
  router.push({ path: '/runs', query: runId ? { run: String(runId) } : undefined })
}

function handleGenerate(node: TreeNode) {
  if (!selectedRepoId.value) return
  aiFilePath.value = node.path
  aiMode.value = 'generate'
  showGenerateModal.value = true
}

function handleExtractSpec(node: TreeNode) {
  if (!selectedRepoId.value) return
  aiFilePath.value = node.path
  aiMode.value = 'reverse'
  showGenerateModal.value = true
}

function handleGenerateFromEditor() {
  if (!selectedRepoId.value || !explorer.selectedFile) return
  aiFilePath.value = explorer.selectedFile.path
  aiMode.value = isRoboscope.value ? 'generate' : 'reverse'
  showGenerateModal.value = true
}

async function onAiAccepted(targetPath: string) {
  if (!selectedRepoId.value) return
  ignoreContentUpdates.value = true
  isDirty.value = false
  await explorer.fetchTree(selectedRepoId.value)
  await explorer.openFile(selectedRepoId.value, targetPath)
  editorContent.value = explorer.selectedFile?.content || ''
  await nextTick()
  initEditor()
  setTimeout(() => { ignoreContentUpdates.value = false }, 0)
}

async function handleSearch() {
  if (!selectedRepoId.value || !searchQuery.value) return
  await explorer.searchInRepo(selectedRepoId.value, searchQuery.value)
}

async function onSearchResultClick(filePath: string) {
  if (!selectedRepoId.value) return
  ignoreContentUpdates.value = true
  isDirty.value = false
  explorer.clearSelection()
  await explorer.openFile(selectedRepoId.value, filePath)
  editorContent.value = explorer.selectedFile?.content || ''
  await nextTick()
  initEditor()
  setTimeout(() => { ignoreContentUpdates.value = false }, 0)
}

function getFileIcon(node: TreeNode): string {
  if (node.type === 'directory') return isExpanded(node) ? '\uD83D\uDCC2' : '\uD83D\uDCC1'
  const ext = node.extension?.toLowerCase()
  if (ext === '.robot') return '\uD83E\uDD16'
  if (ext === '.resource') return '\uD83D\uDD27'
  if (ext === '.py') return '\uD83D\uDC0D'
  if (ext === '.roboscope') return '\uD83E\uDDE0'
  if (ext === '.yaml' || ext === '.yml') return '\uD83D\uDCDD'
  if (ext === '.json') return '{ }'
  if (ext === '.xml') return '\uD83D\uDCCB'
  if (ext === '.md' || ext === '.rst' || ext === '.txt') return '\uD83D\uDCC4'
  return '\uD83D\uDCC4'
}

function getNodeDepthStyle(depth: number) {
  return { paddingLeft: `${12 + depth * 16}px` }
}

// Flatten tree to list with depth for rendering
function flattenTree(node: TreeNode, depth: number = 0): { node: TreeNode; depth: number }[] {
  const result: { node: TreeNode; depth: number }[] = []
  if (node.children) {
    for (const child of node.children) {
      result.push({ node: child, depth })
      if (child.type === 'directory' && isExpanded(child) && child.children) {
        result.push(...flattenTree(child, depth + 1))
      }
    }
  }
  return result
}

const flatNodes = computed(() => {
  if (!explorer.tree) return []
  return flattenTree(explorer.tree)
})
</script>

<template>
  <div class="page-content explorer-page">
    <div class="page-header">
      <h1>{{ t('explorer.title') }}</h1>
      <div class="flex gap-2 items-center">
        <select v-model="selectedRepoId" class="form-select" style="width: 200px">
          <option v-for="repo in repos.repos" :key="repo.id" :value="repo.id">
            {{ repo.name }}
          </option>
        </select>
        <router-link
          v-if="assignedEnv"
          to="/environments"
          class="env-badge"
          :title="t('explorer.environmentLink')"
        >
          🧪 {{ assignedEnv.name }}
        </router-link>
        <router-link
          v-else-if="selectedRepoId"
          to="/environments"
          class="env-badge env-badge-none"
          :title="t('explorer.noEnvironmentShort')"
        >
          🧪 {{ t('explorer.noEnv') }}
        </router-link>
      </div>
    </div>

    <!-- Search -->
    <div class="card mb-4">
      <form @submit.prevent="handleSearch" class="flex gap-2">
        <input v-model="searchQuery" class="form-input" :placeholder="t('explorer.searchPlaceholder')" />
        <BaseButton type="submit" :disabled="!searchQuery">{{ t('common.search') }}</BaseButton>
      </form>
    </div>

    <!-- Keyword preloading indicator — deliberately subtle: a slim
         indeterminate line + a small muted label. Repo-scoped caching means
         this now only appears on first repo open, not on every file switch. -->
    <div
      v-if="explorer.keywordsLoading"
      class="keyword-loading"
      role="status"
      :aria-label="t('explorer.loadingKeywords')"
    >
      <span class="keyword-loading-track"><span class="keyword-loading-fill"></span></span>
      <span class="keyword-loading-text">{{ t('explorer.loadingKeywords') }}</span>
    </div>

    <div v-if="selectedRepoId" class="explorer-layout">
      <!-- File Tree -->
      <div class="card tree-panel">
        <div class="tree-header">
          <strong>{{ t('explorer.files') }}</strong>
          <div class="tree-header-actions">
            <span class="text-muted text-sm" v-if="explorer.tree">
              {{ explorer.tree.test_count || 0 }} {{ t('explorer.tests') }}
            </span>
            <button v-if="isLocalhost" class="icon-btn" @click="handleOpenRootFolder" :title="t('explorer.openRootFolder')">📂</button>
            <button class="icon-btn" @click="expandAll" :title="t('explorer.expandAll')">⊞</button>
            <button class="icon-btn" @click="collapseAll" :title="t('explorer.collapseAll')">⊟</button>
            <button v-if="canEdit" class="icon-btn" @click="openCreateDialog()" :title="t('explorer.newFile')">+</button>
          </div>
        </div>
        <!-- Story REPO-1: dirty-state badge → opens the publish modal.
             Lives on its OWN row below the icon controls so the
             label "n Änderungen speichern" doesn't push the icon
             buttons (📂 ⊞ ⊟ +) out of view in narrow tree-panels. -->
        <button
          v-if="canEdit && dirtyCount > 0"
          class="repo-save-btn repo-save-btn--row"
          data-testid="repo-save-btn"
          :title="t('repos.publish.badgeTitle', { n: dirtyCount })"
          @click="publishOpen = true"
        >
          💾 {{ t('repos.publish.badgeLabel', { n: dirtyCount }) }}
        </button>
        <div v-if="explorer.loading && !explorer.tree" class="tree-loading">
          <BaseSpinner />
        </div>
        <div class="tree-content" v-else-if="explorer.tree?.children">
          <div
            v-for="{ node, depth } in flatNodes"
            :key="node.path"
            class="tree-node"
            :class="{
              active: explorer.selectedFile?.path === node.path,
              directory: node.type === 'directory',
            }"
            :style="getNodeDepthStyle(depth)"
            @click="onNodeClick(node)"
          >
            <span class="node-icon">{{ getFileIcon(node) }}</span>
            <span class="node-name">{{ node.name }}</span>
            <span v-if="node.test_count" class="node-badge">{{ node.test_count }}</span>
            <!-- Action buttons on hover -->
            <span class="node-actions" @click.stop>
              <button
                v-if="canEdit && node.type === 'file' && node.extension === '.roboscope'"
                class="node-action-btn ai"
                @click="handleGenerate(node)"
                :title="t('ai.generateRobot')"
              >⚡</button>
              <button
                v-if="canEdit && node.type === 'file' && node.extension === '.robot'"
                class="node-action-btn ai"
                @click="handleExtractSpec(node)"
                :title="t('ai.extractSpec')"
              >🧠</button>
              <button
                v-if="node.type === 'file' && node.extension === '.robot'"
                class="node-action-btn run"
                @click="handleRunRobot(node)"
                :title="t('explorer.runTest')"
              >▶</button>
              <button
                v-if="node.type === 'directory' && isLocalhost"
                class="node-action-btn"
                @click="handleOpenInFileBrowser(node)"
                :title="t('explorer.openInFileBrowser')"
              >📂</button>
              <button
                v-if="canEdit && node.type === 'directory'"
                class="node-action-btn"
                @click="openCreateDialog(node)"
                :title="t('explorer.newFileHere')"
              >+</button>
              <button v-if="canEdit" class="node-action-btn" @click="openRenameDialog(node)" :title="t('explorer.rename')">✏️</button>
              <button
                v-if="node.type === 'file'"
                class="node-action-btn"
                @click="handleOpenInEditor(node)"
                :title="t('explorer.openInEditor')"
              >↗</button>
              <button v-if="canEdit" class="node-action-btn danger" @click="openDeleteConfirm(node)" :title="t('common.delete')">🗑</button>
            </span>
          </div>
        </div>
        <div v-else class="empty-state-sm">
          <p class="text-muted text-sm">{{ t('explorer.noRepoSelected') }}</p>
        </div>
      </div>

      <!-- Content / Preview -->
      <div class="card preview-panel">
        <!-- Search Results -->
        <template v-if="explorer.searchResults.length">
          <div class="preview-header">
            <strong>{{ t('explorer.searchResults', { count: explorer.searchResults.length }) }}</strong>
            <BaseButton variant="ghost" size="sm" @click="explorer.clearSelection()">{{ t('common.close') }}</BaseButton>
          </div>
          <div class="search-results">
            <div
              v-for="(result, i) in explorer.searchResults.slice(0, 50)"
              :key="i"
              class="search-item"
              @click="onSearchResultClick(result.file_path)"
            >
              <span class="result-type">{{ result.type }}</span>
              <span class="result-name">{{ result.name }}</span>
              <span class="text-muted text-sm">{{ result.file_path }}:{{ result.line_number }}</span>
            </div>
          </div>
        </template>

        <!-- File Editor -->
        <template v-else-if="explorer.selectedFile">
          <div class="preview-header">
            <div class="preview-header-left">
              <div class="preview-header-info">
                <div class="preview-header-top">
                  <nav class="breadcrumb">
                    <template v-for="(crumb, i) in breadcrumb" :key="crumb.path">
                      <span v-if="i > 0" class="breadcrumb-sep">/</span>
                      <span :class="{ 'breadcrumb-current': crumb.isLast }">{{ crumb.name }}</span>
                    </template>
                  </nav>
                  <span class="text-muted text-sm">{{ t('explorer.lines', { count: explorer.selectedFile.line_count }) }}</span>
                </div>
                <div v-if="absolutePath" class="absolute-path">
                  {{ t('explorer.absolutePath') }}: {{ absolutePath }}
                </div>
              </div>
            </div>
            <div class="preview-header-actions">
              <span v-if="isDirty" class="unsaved-badge">{{ t('explorer.unsaved') }}</span>
              <BaseButton
                v-if="canEdit && isEditable && isDirty"
                size="sm"
                @click="handleSave"
                :disabled="saving"
              >
                {{ saving ? t('explorer.saving') : t('common.save') }}
              </BaseButton>
              <button
                v-if="canEdit && (isRoboscope || isRobot)"
                class="action-btn ai-btn"
                @click="handleGenerateFromEditor"
                :title="isRoboscope ? t('ai.generateRobot') : t('ai.extractSpec')"
              >⚡ {{ isRoboscope ? t('ai.generate') : t('ai.extractSpecShort') }}</button>
              <button
                v-if="isRobot"
                class="action-btn run-btn"
                @click="handleRunRobot({ path: explorer.selectedFile.path, name: explorer.selectedFile.name, type: 'file', extension: explorer.selectedFile.extension, test_count: 0 } as TreeNode)"
                :disabled="!!runningFile"
                :title="t('explorer.runRobot')"
              >▶ {{ t('explorer.run') }}</button>
              <button
                v-if="canEdit"
                class="action-btn record-btn"
                @click="handleRecordV2"
                :disabled="!selectedRepoId"
                :title="t('explorer.recorderV2Title')"
              >⏺ {{ t('explorer.recorderV2') }}</button>
            </div>
          </div>
          <ReadOnlyBanner :role="role" />
          <!-- Binary file placeholder -->
          <div v-if="isBinary && !editorContent" class="binary-placeholder">
            <p class="binary-label">{{ t('explorer.binaryFile') }}</p>
            <BaseButton size="sm" variant="secondary" @click="openBinaryAnyway">
              {{ t('explorer.openAnyway') }}
            </BaseButton>
          </div>
          <!-- Missing library banner -->
          <div v-if="editorMissingLibs.length && isRobotOrResource" class="lib-banner">
            <span class="lib-banner-label">{{ t('explorer.missingLibraries.editorBanner') }}</span>
            <span v-for="lib in editorMissingLibs" :key="lib.library_name" class="lib-banner-chip">
              {{ lib.library_name }}
              <button
                v-if="lib.pypi_package"
                class="lib-install-btn"
                :disabled="editorLibInstalling.has(lib.library_name)"
                @click="installEditorLib(lib)"
              >{{ editorLibInstalling.has(lib.library_name) ? '...' : t('explorer.missingLibraries.install') }}</button>
            </span>
          </div>
          <!-- No environment banner -->
          <div v-if="isRobotOrResource && !currentRepo?.environment_id && !editorMissingLibs.length" class="lib-banner lib-banner-warn">
            <span>{{ t('explorer.noEnvironment') }}</span>
            <router-link to="/environments" class="lib-banner-link">{{ t('explorer.createEnvironment') }}</router-link>
          </div>
          <!-- Two-tab spec editor for .roboscope files (replaces CodeMirror) -->
          <SpecEditor
            v-if="isRoboscope"
            :content="editorContent"
            :file-path="explorer.selectedFile.path"
            :repo-id="selectedRepoId ?? undefined"
            :read-only="!canEdit"
            @save="handleSave"
            @update:content="onEditorContentUpdate($event)"
          />
          <!-- Visual editor for .robot / .resource files -->
          <RobotEditor
            v-else-if="isRobotOrResource"
            ref="robotEditorRef"
            :content="editorContent"
            :file-path="explorer.selectedFile.path"
            :repo-id="selectedRepoId ?? undefined"
            :read-only="!canEdit"
            @save="handleSave"
            @update:content="onEditorContentUpdate($event)"
          />
          <!-- CodeMirror editor for other editable files -->
          <div v-else-if="isEditable" ref="editorContainer" class="editor-container"></div>
          <!-- Fallback for non-editable files -->
          <pre v-else class="code-preview"><code>{{ explorer.selectedFile.content }}</code></pre>
        </template>

        <!-- Empty State -->
        <div v-else class="empty-state">
          <p class="text-muted">{{ t('explorer.selectFile') }}</p>
        </div>

      </div>
    </div>

    <!-- Create File Dialog -->
    <BaseModal v-model="showCreateDialog" :title="t('explorer.createDialog.title')" size="sm">
      <form @submit.prevent="handleCreate">
        <div class="form-group">
          <label class="form-label">{{ t('explorer.createDialog.pathLabel') }}</label>
          <input v-model="newFilePath" class="form-input" :placeholder="t('explorer.createDialog.pathPlaceholder')" required />
          <p class="text-muted text-sm" style="margin-top: 4px">{{ t('explorer.createDialog.pathHint') }}</p>
        </div>
      </form>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="showCreateDialog = false">{{ t('common.cancel') }}</BaseButton>
        <BaseButton size="sm" @click="handleCreate" :disabled="!newFilePath">{{ t('explorer.createDialog.create') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- Rename Dialog -->
    <BaseModal v-model="showRenameDialog" :title="t('explorer.renameDialog.title')" size="sm">
      <form @submit.prevent="handleRename">
        <div class="form-group">
          <label class="form-label">{{ t('explorer.renameDialog.newName') }}</label>
          <input v-model="renameNewName" class="form-input" required />
        </div>
      </form>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="showRenameDialog = false">{{ t('common.cancel') }}</BaseButton>
        <BaseButton size="sm" @click="handleRename" :disabled="!renameNewName">{{ t('explorer.rename') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- Delete Confirmation -->
    <BaseModal v-model="showDeleteConfirm" :title="t('explorer.deleteDialog.title')" size="sm">
      <p>{{ t('explorer.deleteDialog.message', { name: contextTarget?.name }) }}</p>
      <p class="text-muted text-sm" style="margin-top: 8px">{{ t('explorer.deleteDialog.warning') }}</p>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="showDeleteConfirm = false">{{ t('common.cancel') }}</BaseButton>
        <BaseButton variant="danger" size="sm" @click="handleDelete">{{ t('common.delete') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- Environment Setup Prompt -->
    <BaseModal v-model="showEnvPrompt" :title="t('execution.envPrompt.title')">
      <div class="env-prompt-body">
        <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="env-prompt-icon">
          <path d="M16.5 9.4l-9-5.19M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
          <polyline points="3.27 6.96 12 12.01 20.73 6.96"/>
          <line x1="12" y1="22.08" x2="12" y2="12"/>
        </svg>
        <p>{{ t('execution.envPrompt.message') }}</p>
        <div class="env-prompt-packages">
          <span class="env-prompt-tag">robotframework</span>
          <span class="env-prompt-tag">seleniumlibrary</span>
          <span class="env-prompt-tag">browser</span>
          <span class="env-prompt-tag">requests</span>
        </div>
      </div>
      <template #footer>
        <BaseButton variant="secondary" @click="skipEnvAndRun">{{ t('execution.envPrompt.skip') }}</BaseButton>
        <BaseButton :loading="settingUpDefaultEnv" @click="setupDefaultFromExplorer">{{ t('execution.envPrompt.setup') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- AI Generate/Reverse Modal -->
    <GenerateModal
      v-if="selectedRepoId"
      v-model="showGenerateModal"
      :repo-id="selectedRepoId"
      :file-path="aiFilePath"
      :mode="aiMode"
      :existing-content="explorer.selectedFile?.content"
      @accepted="onAiAccepted"
    />

    <!-- Save Before Run Prompt -->
    <BaseModal v-model="showSaveBeforeRunPrompt" :title="t('explorer.unsaved')" size="sm">
      <p>{{ t('explorer.saveBeforeRun') }}</p>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="runWithoutSaving">
          {{ t('explorer.runWithoutSaving') }}
        </BaseButton>
        <BaseButton size="sm" @click="saveAndRun">
          {{ t('explorer.saveAndRun') }}
        </BaseButton>
      </template>
    </BaseModal>

    <!-- Missing Libraries Prompt -->
    <BaseModal v-model="showLibCheckPrompt" :title="t('explorer.missingLibraries.title')" size="md">
      <p>{{ t('explorer.missingLibraries.message') }}</p>
      <div class="missing-lib-list">
        <div v-for="lib in missingLibraries" :key="lib.library_name" class="missing-lib-item">
          <strong>{{ lib.library_name }}</strong>
          <span v-if="lib.pypi_package" class="text-muted text-sm">&rarr; {{ lib.pypi_package }}</span>
        </div>
      </div>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="showLibCheckPrompt = false; pendingRunNode = null">
          {{ t('common.cancel') }}
        </BaseButton>
        <BaseButton variant="secondary" size="sm" @click="skipLibCheckAndRun">
          {{ t('explorer.missingLibraries.runAnyway') }}
        </BaseButton>
        <BaseButton size="sm" :loading="installingLibs" @click="installAndRun">
          {{ t('explorer.missingLibraries.installAndRun') }}
        </BaseButton>
      </template>
    </BaseModal>

    <!-- Docker Image Stale Prompt -->
    <BaseModal v-model="showDockerStalePrompt" :title="t('explorer.dockerStale.title')" size="md">
      <div class="docker-stale-body">
        <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        <p>{{ t('explorer.dockerStale.message') }}</p>
      </div>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="showDockerStalePrompt = false; pendingRunNode = null">
          {{ t('common.cancel') }}
        </BaseButton>
        <BaseButton variant="secondary" size="sm" @click="skipRebuildAndRun">
          {{ t('explorer.dockerStale.runAnyway') }}
        </BaseButton>
        <BaseButton size="sm" :loading="rebuildingDocker" @click="rebuildAndRun">
          {{ t('explorer.dockerStale.rebuildAndRun') }}
        </BaseButton>
      </template>
    </BaseModal>

    <!-- Run Overlay -->
    <BaseModal v-model="runOverlay.show" :title="runOverlay.error ? t('explorer.runOverlay.error') : t('explorer.runOverlay.started')" size="sm">
      <div v-if="runOverlay.error" class="run-overlay-error">
        <p>{{ runOverlay.error }}</p>
      </div>
      <div v-else class="run-overlay-success">
        <p>{{ t('explorer.runOverlay.running', { name: runOverlay.fileName }) }}</p>
        <p class="text-muted text-sm" style="margin-top: 8px">
          {{ t('explorer.runOverlay.runId') }} {{ runOverlay.runId }}
        </p>
      </div>
      <template #footer>
        <BaseButton variant="secondary" size="sm" @click="runOverlay.show = false">{{ t('common.close') }}</BaseButton>
        <BaseButton v-if="!runOverlay.error" size="sm" @click="goToExecution">{{ t('explorer.runOverlay.goToExecution') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- Story REPO-1: Save-to-repository modal -->
    <PublishModal
      v-if="selectedRepoId !== null"
      v-model="publishOpen"
      :repo-id="selectedRepoId"
      :status="currentStatus"
    />
  </div>
</template>

<style scoped>
.env-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 0.82rem;
  font-weight: 500;
  background: var(--color-primary-light, #e8f0fe);
  color: var(--color-primary);
  text-decoration: none;
  white-space: nowrap;
  transition: background 0.15s;
}
.env-badge:hover {
  background: var(--color-primary);
  color: #fff;
}
.env-badge-none {
  background: var(--color-warning-light, #fff3cd);
  color: var(--color-text-muted);
}
.env-badge-none:hover {
  background: var(--color-accent);
  color: #fff;
}

/* Page-level flex column so the inner explorer-layout can flex
   to fill the remaining height (header + search + repo-warning
   chrome above it have variable heights, so a fixed `100vh - 200px`
   left a permanent body scrollbar on shorter desktops). The page
   takes its full container height; the layout below grows. */
.page-content.explorer-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  /* Inner panels (tree-panel + preview-panel) already manage their
     own overflow, so the page itself never needs to scroll — block
     the body / main-content scrollbar from appearing. */
  overflow: hidden;
}

.explorer-layout {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 16px;
  flex: 1;
  /* min-height: 0 is the canonical fix for "flex-child with internal
     overflow scrolls the wrong layer" — without it grid + auto
     content makes this row push the page taller than its parent
     and the body / main-content scrollbar reappears. */
  min-height: 0;
}

/* --- Tree Panel --- */
.tree-panel {
  overflow-y: auto;
  padding: 0;
}

.tree-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 16px;
  border-bottom: 1px solid var(--color-border-light);
  position: sticky;
  top: 0;
  background: var(--color-bg-card);
  z-index: 2;
}

.tree-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon-btn {
  width: 24px;
  height: 24px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-bg);
  cursor: pointer;
  font-size: 16px;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-muted);
  transition: all 0.15s;
}

.icon-btn:hover {
  background: var(--color-primary);
  color: white;
  border-color: var(--color-primary);
}

/* Story REPO-1 — "Save N changes" badge */
.repo-save-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 4px;
  border: 1px solid var(--color-accent, #D4883E);
  background: rgba(212, 136, 62, 0.10);
  color: var(--color-accent, #D4883E);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.repo-save-btn:hover {
  background: var(--color-accent, #D4883E);
  color: #fff;
}
/* Row-style variant: lives below the icon controls, full-width.
   Prevents the dirty-count label from pushing the icon buttons
   out of view in a narrow file-tree panel. */
.repo-save-btn--row {
  display: flex;
  justify-content: center;
  margin: 0 16px 8px;
  padding: 6px 10px;
  font-size: 12px;
  white-space: normal;
}

.tree-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 0;
}
.tree-content {
  padding: 4px 0;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 8px;
  padding-right: 4px;
  cursor: pointer;
  font-size: 13px;
  position: relative;
  user-select: none;
}

.tree-node:hover { background: var(--color-border-light); }
.tree-node.active { background: rgba(60, 181, 161, 0.12); color: var(--color-primary); }
.tree-node.directory { font-weight: 500; }

.node-icon { font-size: 13px; flex-shrink: 0; width: 18px; text-align: center; }
.node-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.node-badge {
  font-size: 10px;
  background: var(--color-primary-light);
  color: var(--color-primary-dark);
  padding: 1px 5px;
  border-radius: 8px;
  flex-shrink: 0;
}

.node-actions {
  display: none;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.tree-node:hover .node-actions {
  display: flex;
}

.tree-node:hover .node-badge {
  display: none;
}

.node-action-btn {
  width: 22px;
  height: 22px;
  border: none;
  background: none;
  cursor: pointer;
  border-radius: 3px;
  font-size: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.1s;
  padding: 0;
}

.node-action-btn:hover { background: rgba(0, 0, 0, 0.08); }
.node-action-btn.danger:hover { background: rgba(220, 53, 69, 0.15); }
.node-action-btn.run { color: var(--color-primary); }
.node-action-btn.run:hover { background: rgba(60, 181, 161, 0.15); }
.node-action-btn.ai { color: #7c3aed; }
.node-action-btn.ai:hover { background: rgba(124, 58, 237, 0.12); }

.empty-state-sm {
  padding: 24px;
  text-align: center;
}

/* --- Preview Panel --- */
.preview-panel {
  overflow: hidden;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 16px;
  border-bottom: 1px solid var(--color-border-light);
  flex-shrink: 0;
  min-height: 42px;
}

.preview-header-left {
  display: flex;
  align-items: center;
  gap: 12px;
  overflow: hidden;
}

.preview-header-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow: hidden;
}

.preview-header-top {
  display: flex;
  align-items: center;
  gap: 12px;
}

.absolute-path {
  font-size: 11px;
  color: var(--color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0.7;
}

.preview-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 13px;
  color: var(--color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.breadcrumb-sep { color: var(--color-border); margin: 0 2px; }
.breadcrumb-current { color: var(--color-text); font-weight: 600; }

.unsaved-badge {
  font-size: 11px;
  color: var(--color-accent);
  font-weight: 600;
  padding: 2px 8px;
  background: rgba(223, 170, 64, 0.12);
  border-radius: 4px;
}

.action-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  border: none;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}

.run-btn {
  background: var(--color-primary);
  color: white;
}

.run-btn:hover { filter: brightness(0.9); }
.run-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.record-btn {
  background: #dc2626;
  color: white;
}
.record-btn:hover { filter: brightness(0.9); }
.record-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.ai-btn {
  background: #7c3aed;
  color: white;
}
.ai-btn:hover { filter: brightness(0.9); }

.editor-container {
  flex: 1;
  overflow: auto;
}

.editor-container :deep(.cm-editor) {
  height: 100%;
}

.code-preview {
  padding: 16px;
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre;
  overflow: auto;
  background: #fafafa;
  margin: 0;
  flex: 1;
}

.search-results { padding: 8px; overflow-y: auto; flex: 1; }
.search-item {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px;
  border-bottom: 1px solid var(--color-border-light);
  font-size: 13px;
  cursor: pointer;
}

.search-item:hover { background: var(--color-border-light); }

.result-type {
  font-size: 10px;
  text-transform: uppercase;
  padding: 1px 5px;
  background: var(--color-border-light);
  border-radius: 3px;
  font-weight: 600;
  flex-shrink: 0;
}

.result-name { flex: 1; }

.env-prompt-body {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 8px 0;
  gap: 12px;
}

.env-prompt-icon {
  color: var(--color-primary, #2D63B0);
}

.env-prompt-body p {
  color: var(--color-text-muted, #5C688C);
  font-size: 14px;
  max-width: 380px;
  line-height: 1.5;
}

.env-prompt-packages {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
}

.env-prompt-tag {
  display: inline-block;
  padding: 3px 10px;
  background: rgba(60, 181, 161, 0.1);
  color: var(--color-primary, #2D63B0);
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.docker-stale-body {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
  padding: 8px 0;
}

.docker-stale-body p {
  color: var(--color-text-muted, #5C688C);
  font-size: 14px;
  line-height: 1.5;
  max-width: 380px;
}

.missing-lib-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.missing-lib-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: var(--color-bg, #f4f7fa);
  border-radius: 6px;
  font-size: 14px;
}

.lib-banner {
  display: flex; align-items: center; flex-wrap: wrap; gap: 8px;
  padding: 8px 14px; background: #fef3cd; border-bottom: 1px solid #ffc107;
  font-size: 13px; color: #856404;
}
.lib-banner-warn { background: #f8d7da; border-color: #f5c6cb; color: #721c24; }
.lib-banner-label { font-weight: 600; margin-right: 4px; }
.lib-banner-chip {
  display: inline-flex; align-items: center; gap: 4px;
  background: #fff3cd; border: 1px solid #ffc107; border-radius: 4px; padding: 2px 8px;
}
.lib-install-btn {
  background: var(--color-primary); color: #fff; border: none; border-radius: 3px;
  padding: 1px 6px; font-size: 11px; cursor: pointer;
}
.lib-install-btn:disabled { opacity: 0.5; cursor: wait; }
.lib-banner-link { color: var(--color-primary); font-weight: 600; text-decoration: underline; }

.binary-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  flex: 1;
  padding: 32px;
}

.binary-label {
  color: var(--color-text-muted);
  font-size: 14px;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 200px;
}

/* Subtle keyword-loading indicator: a 2px indeterminate line + a small,
   muted caption. No card/border/fill block — it should read as a quiet
   background hint, not a banner. */
.keyword-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  padding: 0 2px;
}
.keyword-loading-track {
  flex: 1;
  height: 2px;
  border-radius: 2px;
  background: var(--color-border, #e2e8f0);
  position: relative;
  overflow: hidden;
}
.keyword-loading-fill {
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 30%;
  background: var(--color-primary, #2D63B0);
  opacity: 0.7;
  border-radius: 2px;
  animation: keyword-loading-slide 1.5s ease-in-out infinite;
}
@keyframes keyword-loading-slide {
  0% { left: -30%; }
  100% { left: 100%; }
}
.keyword-loading-text {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-text-muted);
  opacity: 0.8;
}
@media (prefers-reduced-motion: reduce) {
  .keyword-loading-fill { animation: none; width: 100%; opacity: 0.3; }
}
</style>
