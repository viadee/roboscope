<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { useEnvironmentsStore } from '@/stores/environments.store'
import { useToast } from '@/composables/useToast'
import { useFeatureFlags } from '@/composables/useFeatureFlags'
import { useAuthStore } from '@/stores/auth.store'
import { extractErrorDetail, extractErrorStatus } from '@/utils/errors'
import * as envsApi from '@/api/environments.api'
import type { Environment, EnvironmentPackage, EnvironmentVariable } from '@/types/domain.types'
import { parseBackendDate } from '@/utils/formatDate'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSpinner from '@/components/ui/BaseSpinner.vue'

const envs = useEnvironmentsStore()
const toast = useToast()
const { t } = useI18n()

// Epic GOV — when package management is disabled for this deployment, all
// mutating controls are hidden and a read-only notice is shown. The server
// also enforces (403); this is the matching UX.
const { isEnabled } = useFeatureFlags()
const pkgMgmt = computed(() => isEnabled('packageManagement'))
const isAdmin = computed(() => useAuthStore().hasMinRole('admin'))

const showAddDialog = ref(false)
const defaultEnvName = () => {
  const existing = envs.environments.map(e => e.name)
  let name = 'my-environment'
  let i = 2
  while (existing.includes(name)) {
    name = `my-environment-${i}`
    i++
  }
  return name
}
const newEnv = ref({ name: '', python_version: '3.12', docker_image: '', description: '', index_url: '', extra_index_url: '', venv_mode: 'managed' as 'managed' | 'system' | 'existing', venv_path: '' })
const adding = ref(false)
const selectedEnvId = ref<number | null>(null)
const route = useRoute() as ReturnType<typeof useRoute> | undefined // undefined when mounted without a router

// Package install dialog
const showInstallDialog = ref(false)
const installEnvId = ref<number>(0)
const installMode = ref<'search' | 'popular'>('popular')
const searchQuery = ref('')
const searchResults = ref<{ name: string; version: string; summary: string; author: string }[]>([])
const popularPackages = ref<{ name: string; description: string; group?: string; variant?: string; shipped_with_roboscope?: boolean }[]>([])
const searching = ref(false)
const installing = ref<string | null>(null)
const installVersion = ref('')

// Docker image build
const dockerfilePreview = ref<Record<number, string>>({})


// Pip list
const settingUp = ref(false)

const pipInstalled = ref<Record<number, { name: string; version: string }[]>>({})

let searchTimeout: ReturnType<typeof setTimeout> | null = null

// Docker build status is now fully driven by WebSocket (docker_build_log with done=true
// triggers fetchEnvironments), so no polling needed during builds.

onMounted(async () => {
  await envs.fetchEnvironments()
  // A link into one environment, e.g. from the assistant: /environments?env=4
  const envParam = Number(route?.query.env)
  if (envs.environments.some(e => e.id === envParam)) toggleDetails(envParam)
  try {
    popularPackages.value = await envsApi.getPopularPackages()
  } catch { /* ignore */ }
})

async function addEnvironment() {
  adding.value = true
  try {
    const env = await envs.addEnvironment({
      name: newEnv.value.name,
      python_version: newEnv.value.python_version,
      docker_image: newEnv.value.docker_image || undefined,
      description: newEnv.value.description || undefined,
      index_url: newEnv.value.index_url || undefined,
      extra_index_url: newEnv.value.extra_index_url || undefined,
      venv_mode: newEnv.value.venv_mode,
      venv_path: newEnv.value.venv_mode === 'existing' ? newEnv.value.venv_path : undefined,
    })
    toast.success(t('environments.toasts.created'))
    if (env.python_version_warning) {
      toast.warning(t('environments.toasts.pythonVersionWarning'), env.python_version_warning)
    }
    showAddDialog.value = false
    newEnv.value = { name: defaultEnvName(), python_version: '3.12', docker_image: '', description: '', index_url: '', extra_index_url: '', venv_mode: 'managed', venv_path: '' }
  } catch (e: unknown) {
    // FastAPI returns Pydantic validation errors as an ARRAY at
    // `response.data.detail` rather than the conventional string.
    // The shared `extractErrorDetail` only handles the string +
    // `{message}` shapes; this site keeps the bespoke array path
    // because the field-specific localisation
    // (`nameRequired` translation when the failing field is `name`)
    // is unique to this form.
    const detail = (e && typeof e === 'object' && 'response' in e
      ? (e as { response?: { data?: { detail?: unknown } } }).response?.data?.detail
      : null) as unknown
    let msg: string
    if (Array.isArray(detail)) {
      msg = (detail as Array<{ loc?: unknown[]; type?: string; msg?: string }>)
        .map((err) => {
          const field = err.loc?.slice(-1)[0] ?? ''
          if (field === 'name' && err.type?.includes('missing')) {
            return t('environments.toasts.nameRequired')
          }
          if (field === 'name' && err.type?.includes('string_too_short')) {
            return t('environments.toasts.nameRequired')
          }
          return err.msg || String(err)
        })
        .join('; ')
    } else {
      msg = extractErrorDetail(e, t('environments.toasts.createError'))
    }
    toast.error(t('common.error'), msg)
  } finally {
    adding.value = false
  }
}

async function cloneEnv(id: number, name: string) {
  const newName = prompt(t('environments.toasts.clonePrompt', { name }))
  if (!newName) return
  try {
    await envs.cloneEnvironment(id, newName)
    toast.success(t('environments.toasts.cloned'))
  } catch {
    toast.error(t('environments.toasts.cloneFailed'))
  }
}

async function removeEnv(id: number, name: string) {
  if (!confirm(t('environments.toasts.confirmDelete', { name }))) return
  try {
    await envs.removeEnvironment(id)
    toast.success(t('environments.toasts.deleted'))
  } catch {
    toast.error(t('environments.toasts.deleteFailed'))
  }
}

async function toggleDetails(envId: number) {
  if (selectedEnvId.value === envId) {
    selectedEnvId.value = null
  } else {
    selectedEnvId.value = envId
    await Promise.all([
      envs.fetchPackages(envId),
      envs.fetchVariables(envId),
      loadPipInstalled(envId),
    ])
  }
}

// Environment variables (V14.2) — injected into runs, read as %{NAME}.
const canEditVars = computed(() => useAuthStore().hasMinRole('editor'))
const varForm = ref<{ envId: number; id: number | null; key: string; value: string; is_secret: boolean } | null>(null)
const savingVar = ref(false)

function startAddVar(envId: number) {
  varForm.value = { envId, id: null, key: '', value: '', is_secret: false }
}

function startEditVar(envId: number, v: EnvironmentVariable) {
  // A secret is never echoed: empty value means "keep the stored one".
  varForm.value = { envId, id: v.id, key: v.key, value: v.is_secret ? '' : v.value, is_secret: v.is_secret }
}

async function saveVar() {
  const f = varForm.value
  if (!f) return
  savingVar.value = true
  try {
    const data = { key: f.key.trim(), value: f.value, is_secret: f.is_secret }
    if (f.id === null) await envs.createVariable(f.envId, data)
    else await envs.updateVariable(f.envId, f.id, data)
    varForm.value = null
    toast.success(t('environments.varSaved'))
  } catch (e: unknown) {
    const status = extractErrorStatus(e)
    const detail = JSON.stringify((e as { response?: { data?: unknown } })?.response?.data ?? '')
    const msg = status === 409 ? t('environments.duplicateVarKey')
      : status === 422 ? t(detail.includes('reserved') ? 'environments.reservedVarKey' : 'environments.invalidVarKey')
      : extractErrorDetail(e, t('environments.varSaveFailed'))
    toast.error(t('environments.varSaveFailed'), msg)
  } finally {
    savingVar.value = false
  }
}

async function removeVar(envId: number, v: EnvironmentVariable) {
  if (!confirm(t('environments.deleteVariableConfirm', { key: v.key }))) return
  try {
    await envs.deleteVariable(envId, v.id)
    toast.success(t('environments.varDeleted'))
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('common.error')))
  }
}

async function loadPipInstalled(envId: number) {
  try {
    pipInstalled.value[envId] = await envsApi.getInstalledPackages(envId)
  } catch {
    pipInstalled.value[envId] = []
  }
}

// Package install dialog
function openInstallDialog(envId: number) {
  installEnvId.value = envId
  installMode.value = 'popular'
  searchQuery.value = ''
  searchResults.value = []
  installVersion.value = ''
  showInstallDialog.value = true
}

watch(searchQuery, (q) => {
  if (searchTimeout) clearTimeout(searchTimeout)
  if (q.length < 2) {
    searchResults.value = []
    return
  }
  searching.value = true
  searchTimeout = setTimeout(async () => {
    try {
      searchResults.value = await envsApi.searchPyPI(q)
    } catch {
      searchResults.value = []
    } finally {
      searching.value = false
    }
  }, 400)
})

async function installPkg(packageName: string, version?: string) {
  installing.value = packageName
  try {
    await envs.installPackage(installEnvId.value, {
      package_name: packageName,
      version: version || undefined,
    })
    toast.success(t('environments.toasts.pkgInstalling'), t('environments.toasts.pkgInstallingMsg', { name: packageName }))
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('environments.toasts.installFailed')))
  } finally {
    installing.value = null
  }
}

async function retryInstall(envId: number, pkg: EnvironmentPackage) {
  try {
    await envsApi.retryPackageInstall(envId, pkg.package_name)
    toast.success(t('environments.toasts.pkgInstalling'), t('environments.toasts.pkgInstallingMsg', { name: pkg.package_name }))
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('environments.toasts.installFailed')))
  }
}

async function upgradePkg(envId: number, packageName: string) {
  try {
    await envsApi.upgradePackage(envId, packageName)
    toast.success(t('environments.toasts.upgradeStarted'), t('environments.toasts.upgradeMsg', { name: packageName }))
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('environments.toasts.upgradeFailed')))
  }
}

async function triggerRfbrowserInit(envId: number) {
  try {
    await envsApi.runRfbrowserInit(envId)
    toast.success(t('environments.toasts.rfbrowserInitStarted'))
    // Refresh packages after a delay to pick up status changes
    setTimeout(() => envs.fetchPackages(envId), 5000)
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, 'rfbrowser init failed'))
  }
}

async function removePkg(envId: number, packageName: string) {
  if (!confirm(t('environments.toasts.confirmRemovePkg', { name: packageName }))) return
  try {
    await envs.uninstallPackage(envId, packageName)
    toast.success(t('environments.toasts.pkgRemoved'), t('environments.toasts.pkgRemovedMsg', { name: packageName }))
    setTimeout(() => loadPipInstalled(envId), 2000)
  } catch {
    toast.error(t('environments.toasts.uninstallFailed'))
  }
}

async function loadDockerfile(envId: number, force = false) {
  if (!force && dockerfilePreview.value[envId] !== undefined) return
  try {
    dockerfilePreview.value[envId] = await envsApi.getDockerfile(envId)
  } catch {
    // 400 = no packages and no saved Dockerfile yet: start from an empty editor.
    dockerfilePreview.value[envId] = ''
  }
}

// Story V15.5 — user-edited/imported Dockerfile + user-provided image.
const canEditDocker = computed(() => pkgMgmt.value && canEditVars.value)
const customImageInput = ref<Record<number, string>>({})

function mergeEnv(updated: Partial<Environment> & { id: number }) {
  const idx = envs.environments.findIndex(e => e.id === updated.id)
  if (idx !== -1) Object.assign(envs.environments[idx], updated)
}

async function saveDockerfile(envId: number, content: string | null) {
  try {
    mergeEnv(await envsApi.saveDockerfile(envId, content))
    if (content === null) {
      await loadDockerfile(envId, true)
      toast.success(t('environments.docker.dockerfileResetDone'))
    } else {
      toast.success(t('environments.docker.dockerfileSaved'))
    }
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('common.error')))
  }
}

async function importDockerfile(envId: number, event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  dockerfilePreview.value[envId] = await file.text() // saved only on Save
  input.value = ''
}

async function setCustomImage(envId: number, image: string | null) {
  try {
    mergeEnv(await envsApi.updateEnvironment(envId, { docker_image: image, docker_image_custom: image !== null }))
    toast.success(t(image === null ? 'environments.docker.managedImageSet' : 'environments.docker.customImageSet'))
    if (image !== null) customImageInput.value[envId] = ''
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('common.error')))
  }
}

async function buildDockerImg(envId: number) {
  envs.clearBuildLogs(envId)
  try {
    await envsApi.buildDockerImage(envId)
    await envs.fetchEnvironments()
  } catch (e: unknown) {
    toast.error(t('environments.docker.buildFailed'), extractErrorDetail(e, ''))
  }
}

const buildLogExpanded = ref<Record<number, boolean>>({})

// Auto-scroll terminal when new log lines arrive
watch(() => envs.buildLogs, () => {
  nextTick(() => {
    const terminals = document.querySelectorAll('.docker-build-terminal')
    terminals.forEach(el => {
      el.scrollTop = el.scrollHeight
    })
  })
}, { deep: true })

async function dismissDockerError(envId: number) {
  try {
    await envsApi.dismissDockerBuildError(envId)
    await envs.fetchEnvironments()
  } catch { /* ignore */ }
}

async function setupDefaultEnv() {
  settingUp.value = true
  try {
    await envs.setupDefault()
    toast.success(t('environments.setupDefault.toastSuccess'))
  } catch (e: unknown) {
    if (extractErrorStatus(e) === 409) {
      toast.error(t('environments.setupDefault.alreadyExists'))
    } else {
      toast.error(t('environments.setupDefault.toastError'))
    }
  } finally {
    settingUp.value = false
  }
}

async function updateEnvField(envId: number, field: string, value: string | number) {
  try {
    await envsApi.updateEnvironment(envId, { [field]: value })
    const idx = envs.environments.findIndex(e => e.id === envId)
    if (idx !== -1) {
      Object.assign(envs.environments[idx], { [field]: value })
    }
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('common.error')))
  }
}

function isInstalled(envId: number, packageName: string): boolean {
  return envs.packages[envId]?.some(p => p.package_name === packageName && p.install_status === 'installed') || false
}

function isInstalling(envId: number, packageName: string): boolean {
  return envs.packages[envId]?.some(p => p.package_name === packageName && (p.install_status === 'pending' || p.install_status === 'installing')) || false
}

const BROWSER_VARIANTS = ['robotframework-browser', 'robotframework-browser-batteries']

function isBrowserConflict(pkg: { name: string; group?: string }): boolean {
  if (pkg.group !== 'browser') return false
  // If the OTHER browser variant is installed, this one is conflicting
  const otherVariant = BROWSER_VARIANTS.find(v => v !== pkg.name)
  if (!otherVariant) return false
  return isInstalled(installEnvId.value, otherVariant) || isInstalling(installEnvId.value, otherVariant)
}
</script>

<template>
  <div class="page-content">
    <div class="page-header">
      <h1>{{ t('environments.title') }}</h1>
      <BaseButton @click="newEnv.name = defaultEnvName(); showAddDialog = true">{{ t('environments.newEnv') }}</BaseButton>
    </div>

    <BaseSpinner v-if="envs.loading" />

    <div v-else class="env-list">
      <div v-for="env in envs.environments" :key="env.id" class="card mb-4">
        <div class="card-header" style="cursor: pointer" @click="toggleDetails(env.id)">
          <div>
            <h3>{{ env.name }} <BaseBadge v-if="env.is_default" variant="info">{{ t('environments.default') }}</BaseBadge>
              <BaseBadge v-if="env.venv_kind === 'system'" variant="warning" data-testid="env-kind-system">{{ t('environments.addDialog.kindSystem') }}</BaseBadge>
              <BaseBadge v-else-if="env.venv_kind === 'external'" variant="default" data-testid="env-kind-external">{{ t('environments.addDialog.kindExternal') }}</BaseBadge></h3>
            <p class="text-muted text-sm">Python {{ env.python_version }} {{ env.docker_image ? `| Docker: ${env.docker_image}` : '' }}</p>
          </div>
          <span>{{ selectedEnvId === env.id ? '▲' : '▼' }}</span>
        </div>

        <div v-if="env.description" class="text-muted text-sm p-2" style="padding: 0 20px;">
          {{ env.description }}
        </div>

        <!-- Details Panel -->
        <div v-if="selectedEnvId === env.id" class="env-details">
          <p v-if="env.venv_kind === 'system'" class="form-hint" data-testid="env-system-notice">{{ t('environments.addDialog.systemNotice') }}</p>
          <p v-if="env.venv_kind && env.venv_kind !== 'managed' && env.venv_path" class="text-muted text-sm" data-testid="env-venv-path-info">{{ env.venv_path }}</p>
          <!-- Packages -->
          <div class="detail-section">
            <div class="section-header">
              <h4>{{ t('environments.packages') }}</h4>
              <BaseButton v-if="pkgMgmt" size="sm" @click="openInstallDialog(env.id)">{{ t('environments.installPkg') }}</BaseButton>
            </div>
            <div v-if="!pkgMgmt" class="pkg-managed-notice">
              🔒 {{ t('environments.managedByAdmin') }}
            </div>
            <div v-if="envs.packages[env.id]?.length" class="pkg-list">
              <div v-for="pkg in envs.packages[env.id]" :key="pkg.id" class="pkg-item">
                <div class="pkg-info">
                  <strong>{{ pkg.package_name }}</strong>
                  <span v-if="pkg.install_status === 'failed'" class="pkg-error">
                    {{ t('environments.installError') }}
                    <span class="pkg-error-detail" :title="pkg.install_error || ''">{{ pkg.install_error }}</span>
                  </span>
                  <span v-else-if="pkg.install_status === 'initializing'" class="text-muted text-sm">
                    <span class="pkg-spinner"></span> {{ t('environments.initializingBrowser') }}
                  </span>
                  <span v-else-if="pkg.install_status === 'installing' || pkg.install_status === 'pending'" class="text-muted text-sm">
                    <span class="pkg-spinner"></span> {{ t('environments.installing') }}
                  </span>
                  <span v-else class="text-muted text-sm">{{ pkg.installed_version || pkg.version }}</span>
                  <span v-if="pkg.rfbrowser_status === 'ok'" class="rfbrowser-ok">
                    ✅ {{ t('environments.rfbrowserInitOk') }}
                  </span>
                  <span v-else-if="pkg.rfbrowser_status === 'needed'" class="rfbrowser-warn">
                    ⚠️ {{ t('environments.rfbrowserInitNeeded') }}
                  </span>
                </div>
                <div v-if="pkgMgmt" class="pkg-actions">
                  <BaseButton v-if="pkg.rfbrowser_status === 'needed'" variant="secondary" size="sm" @click="triggerRfbrowserInit(env.id)">
                    {{ t('environments.rfbrowserInit') }}
                  </BaseButton>
                  <BaseButton v-if="pkg.install_status === 'failed'" variant="ghost" size="sm" @click="retryInstall(env.id, pkg)">
                    {{ t('common.retry') }}
                  </BaseButton>
                  <BaseButton v-else-if="!pkg.needs_rfbrowser_init" variant="ghost" size="sm" @click="upgradePkg(env.id, pkg.package_name)">{{ t('common.upgrade') }}</BaseButton>
                  <BaseButton variant="ghost" size="sm" @click="removePkg(env.id, pkg.package_name)">{{ t('common.remove') }}</BaseButton>
                </div>
              </div>
            </div>
            <p v-else class="text-muted text-sm">{{ t('environments.noPackages') }}</p>

            <!-- Show all pip-installed packages (collapsible) -->
            <details v-if="pipInstalled[env.id]?.length" class="pip-details">
              <summary class="text-muted text-sm">{{ t('environments.showAllPip', { count: pipInstalled[env.id]?.length || 0 }) }}</summary>
              <div class="pip-list">
                <div v-for="pkg in pipInstalled[env.id]" :key="pkg.name" class="pip-item">
                  <span>{{ pkg.name }}</span>
                  <span class="text-muted text-sm">{{ pkg.version }}</span>
                </div>
              </div>
            </details>
          </div>

          <!-- Variables -->
          <div class="detail-section">
            <div class="section-header">
              <h4>{{ t('environments.variables') }}</h4>
              <BaseButton v-if="canEditVars" size="sm" data-testid="env-var-add" @click="startAddVar(env.id)">{{ t('environments.addVariable') }}</BaseButton>
            </div>
            <p class="form-hint">{{ t('environments.variablesHint') }}</p>
            <form v-if="varForm && varForm.envId === env.id" class="var-form" data-testid="env-var-form" @submit.prevent="saveVar">
              <input v-model="varForm.key" class="form-input form-input-sm" :placeholder="t('environments.varKey')" :aria-label="t('environments.varKey')" required data-testid="env-var-key" />
              <input
                v-model="varForm.value"
                :type="varForm.is_secret ? 'password' : 'text'"
                class="form-input form-input-sm"
                :placeholder="varForm.is_secret && varForm.id !== null ? t('environments.secretUnchanged') : t('environments.varValue')"
                :aria-label="t('environments.varValue')"
                autocomplete="off"
                data-testid="env-var-value"
              />
              <label class="text-sm"><input v-model="varForm.is_secret" type="checkbox" data-testid="env-var-secret" /> {{ t('environments.secret') }}</label>
              <BaseButton type="submit" size="sm" :loading="savingVar" data-testid="env-var-save">{{ t('common.save') }}</BaseButton>
              <BaseButton type="button" variant="ghost" size="sm" @click="varForm = null">{{ t('common.cancel') }}</BaseButton>
            </form>
            <div v-if="envs.variables[env.id]?.length">
              <div v-for="v in envs.variables[env.id]" :key="v.id" class="pkg-item" data-testid="env-var-row">
                <span><code>{{ v.key }}</code></span>
                <span class="text-muted text-sm">{{ v.is_secret ? '********' : v.value }}</span>
                <div v-if="canEditVars" class="pkg-actions">
                  <BaseButton variant="ghost" size="sm" :aria-label="t('environments.editVariable')" data-testid="env-var-edit" @click="startEditVar(env.id, v)">{{ t('common.edit') }}</BaseButton>
                  <BaseButton variant="ghost" size="sm" data-testid="env-var-delete" @click="removeVar(env.id, v)">{{ t('common.delete') }}</BaseButton>
                </div>
              </div>
            </div>
            <p v-else class="text-muted text-sm">{{ t('environments.noVariables') }}</p>
          </div>

          <!-- Docker Image -->
          <div class="detail-section" data-testid="env-docker-section">
            <h4>
              {{ t('environments.docker.dockerImage') }}
              <BaseBadge v-if="env.docker_image_custom" variant="info" data-testid="docker-custom-image-badge">{{ t('environments.docker.customImageBadge') }}</BaseBadge>
              <BaseBadge v-if="env.dockerfile_customized" variant="info" data-testid="docker-custom-dockerfile-badge">{{ t('environments.docker.customDockerfileBadge') }}</BaseBadge>
            </h4>
            <div v-if="env.docker_image" class="docker-current">
              <span class="text-sm">{{ t('environments.docker.currentImage') }}:</span>
              <code class="docker-tag">{{ env.docker_image }}</code>
              <BaseButton
                v-if="env.docker_image_custom && canEditDocker"
                variant="ghost"
                size="sm"
                data-testid="docker-managed-image"
                @click="setCustomImage(env.id, null)"
              >{{ t('environments.docker.backToManaged') }}</BaseButton>
              <span v-if="env.docker_image_built_at && !env.docker_image_custom" class="text-muted text-sm">
                {{ t('environments.docker.builtAt', { date: parseBackendDate(env.docker_image_built_at).toLocaleString() }) }}
              </span>
            </div>
            <div class="docker-settings">
              <div class="docker-setting-row">
                <label class="text-sm">{{ t('environments.docker.defaultRunner') }}</label>
                <select
                  class="form-select form-select-sm"
                  :value="env.default_runner_type"
                  @change="updateEnvField(env.id, 'default_runner_type', ($event.target as HTMLSelectElement).value)"
                >
                  <option value="subprocess">{{ t('environments.docker.runnerSubprocess') }}</option>
                  <option value="docker">{{ t('environments.docker.runnerDocker') }}</option>
                </select>
              </div>
              <div class="docker-setting-row">
                <label class="text-sm">{{ t('environments.docker.maxContainers') }}</label>
                <input
                  type="number"
                  class="form-input form-input-sm"
                  min="1"
                  max="10"
                  :value="env.max_docker_containers"
                  @change="updateEnvField(env.id, 'max_docker_containers', Number(($event.target as HTMLInputElement).value))"
                  style="width: 80px"
                />
                <span class="text-muted text-sm">{{ t('environments.docker.maxContainersHint') }}</span>
              </div>
            </div>
            <form v-if="canEditDocker" class="docker-own-image" data-testid="docker-own-image-form" @submit.prevent="customImageInput[env.id]?.trim() && setCustomImage(env.id, customImageInput[env.id].trim())">
              <label class="text-sm" :for="`docker-own-image-${env.id}`">{{ t('environments.docker.ownImageLabel') }}</label>
              <input
                :id="`docker-own-image-${env.id}`"
                v-model="customImageInput[env.id]"
                class="form-input form-input-sm"
                data-testid="docker-own-image-input"
                :placeholder="t('environments.docker.ownImagePlaceholder')"
              />
              <BaseButton type="submit" size="sm" variant="secondary" :disabled="!customImageInput[env.id]?.trim()">{{ t('environments.docker.ownImageApply') }}</BaseButton>
              <p class="text-muted text-sm docker-own-image-hint">{{ t('environments.docker.ownImageHint') }}</p>
            </form>
            <details class="docker-preview" data-testid="dockerfile-details" @toggle="($event.target as HTMLDetailsElement).open && loadDockerfile(env.id)">
              <summary class="text-muted text-sm">{{ t('environments.docker.editDockerfile') }}</summary>
              <template v-if="dockerfilePreview[env.id] !== undefined">
                <textarea
                  v-model="dockerfilePreview[env.id]"
                  class="dockerfile-code dockerfile-editor"
                  data-testid="dockerfile-editor"
                  rows="14"
                  spellcheck="false"
                  :readonly="!canEditDocker"
                  :aria-label="t('environments.docker.editDockerfile')"
                ></textarea>
                <div v-if="canEditDocker" class="dockerfile-actions">
                  <BaseButton size="sm" data-testid="dockerfile-save" :disabled="!dockerfilePreview[env.id]?.trim()" @click="saveDockerfile(env.id, dockerfilePreview[env.id])">{{ t('environments.docker.saveDockerfile') }}</BaseButton>
                  <BaseButton v-if="env.dockerfile_customized" size="sm" variant="secondary" data-testid="dockerfile-reset" @click="saveDockerfile(env.id, null)">{{ t('environments.docker.resetDockerfile') }}</BaseButton>
                  <label class="dockerfile-import">
                    {{ t('environments.docker.importDockerfile') }}
                    <input type="file" accept=".dockerfile,Dockerfile,text/plain,*" data-testid="dockerfile-import" hidden @change="importDockerfile(env.id, $event)" />
                  </label>
                  <span class="text-muted text-sm">{{ t('environments.docker.dockerfileHint') }}</span>
                </div>
              </template>
              <BaseSpinner v-else />
            </details>
            <!-- Docker build status banners -->
            <div v-if="env.docker_build_status === 'building'" class="docker-build-banner docker-build-building">
              <div class="docker-build-building-header">
                <span class="docker-build-dot"></span>
                <span>{{ t('environments.docker.buildInProgress') }}</span>
                <button
                  class="docker-build-toggle"
                  @click="buildLogExpanded[env.id] = !buildLogExpanded[env.id]"
                >
                  {{ buildLogExpanded[env.id] === false ? t('environments.docker.showLog') : t('environments.docker.hideLog') }}
                </button>
              </div>
              <div
                v-if="buildLogExpanded[env.id] !== false"
                class="docker-build-terminal"
              >
                <div v-for="(line, i) in (envs.buildLogs[env.id] || [])" :key="i" class="terminal-line">{{ line }}</div>
                <div v-if="!envs.buildLogs[env.id]?.length" class="terminal-line terminal-waiting">{{ t('environments.docker.waitingForOutput') }}</div>
              </div>
            </div>
            <div v-else-if="env.docker_build_status === 'error'" class="docker-build-banner docker-build-error">
              <div class="docker-build-error-content">
                <strong>{{ t('environments.docker.buildError') }}</strong>
                <p class="docker-build-error-detail">{{ env.docker_build_error }}</p>
              </div>
              <button class="docker-build-dismiss" @click="dismissDockerError(env.id)" :title="t('environments.docker.buildDismiss')">&#10005;</button>
            </div>
            <!-- Show stored build log for success/error if available -->
            <details v-if="env.docker_build_status !== 'building' && (env.docker_build_log || envs.buildLogs[env.id]?.length)" class="docker-log-details">
              <summary class="text-muted text-sm">{{ t('environments.docker.buildLog') }}</summary>
              <div class="docker-build-terminal">
                <div v-for="(line, i) in (envs.buildLogs[env.id] || env.docker_build_log?.split('\n') || [])" :key="i" class="terminal-line">{{ line }}</div>
              </div>
            </details>

            <div v-if="pkgMgmt && (envs.packages[env.id]?.length || env.dockerfile_customized)" class="docker-build-action">
              <BaseButton
                size="sm"
                :loading="env.docker_build_status === 'building'"
                :disabled="env.docker_build_status === 'building'"
                @click="buildDockerImg(env.id)"
              >
                {{ env.docker_build_status === 'building' ? t('environments.docker.building') : t('environments.docker.buildImage') }}
              </BaseButton>
            </div>
          </div>

          <!-- Actions -->
          <div class="env-actions">
            <BaseButton variant="secondary" size="sm" @click="cloneEnv(env.id, env.name)">{{ t('common.clone') }}</BaseButton>
            <BaseButton variant="danger" size="sm" @click="removeEnv(env.id, env.name)">{{ t('common.delete') }}</BaseButton>
          </div>
        </div>
      </div>

      <div v-if="!envs.environments.length" class="setup-default-card">
        <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="setup-icon">
          <path d="M16.5 9.4l-9-5.19M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
          <polyline points="3.27 6.96 12 12.01 20.73 6.96"/>
          <line x1="12" y1="22.08" x2="12" y2="12"/>
        </svg>
        <h3 class="setup-title">{{ t('environments.setupDefault.title') }}</h3>
        <p class="setup-description">{{ t('environments.setupDefault.description') }}</p>
        <div class="setup-packages">
          <span class="setup-pkg-tag">robotframework</span>
          <span class="setup-pkg-tag">seleniumlibrary</span>
          <span class="setup-pkg-tag">browser</span>
          <span class="setup-pkg-tag">requests</span>
        </div>
        <BaseButton :loading="settingUp" @click="setupDefaultEnv">
          {{ t('environments.setupDefault.button') }}
        </BaseButton>
        <p class="setup-hint">{{ t('environments.setupDefault.hint') }}</p>
      </div>
    </div>

    <!-- Add Environment Dialog -->
    <BaseModal v-model="showAddDialog" :title="t('environments.addDialog.title')">
      <form @submit.prevent="addEnvironment">
        <div class="form-group">
          <label class="form-label">{{ t('common.name') }}</label>
          <input v-model="newEnv.name" class="form-input" placeholder="production" required />
        </div>
        <div class="form-group">
          <label class="form-label">{{ t('environments.addDialog.venvMode') }}</label>
          <select v-model="newEnv.venv_mode" class="form-select" data-testid="env-venv-mode">
            <option value="managed">{{ t('environments.addDialog.venvModeManaged') }}</option>
            <option value="system" :disabled="!isAdmin">{{ t('environments.addDialog.venvModeSystem') }}</option>
            <option value="existing" :disabled="!isAdmin">{{ t('environments.addDialog.venvModeExisting') }}</option>
          </select>
          <span v-if="!isAdmin" class="form-hint">{{ t('environments.addDialog.adminOnly') }}</span>
          <span v-else-if="newEnv.venv_mode === 'system'" class="form-hint">{{ t('environments.addDialog.systemHint') }}</span>
        </div>
        <div v-if="newEnv.venv_mode === 'existing'" class="form-group">
          <label class="form-label">{{ t('environments.addDialog.venvPath') }}</label>
          <input v-model="newEnv.venv_path" class="form-input" placeholder="/opt/venvs/robot" required data-testid="env-venv-path" />
          <span class="form-hint">{{ t('environments.addDialog.venvPathHint') }}</span>
        </div>
        <div v-if="newEnv.venv_mode === 'managed'" class="form-group">
          <label class="form-label">{{ t('environments.addDialog.pythonVersion') }}</label>
          <input v-model="newEnv.python_version" class="form-input" placeholder="3.12" />
        </div>
        <div class="form-group">
          <label class="form-label">{{ t('environments.addDialog.dockerImage') }}</label>
          <input v-model="newEnv.docker_image" class="form-input" placeholder="python:3.12-slim" />
        </div>
        <div class="form-group">
          <label class="form-label">{{ t('environments.addDialog.description') }}</label>
          <textarea v-model="newEnv.description" class="form-textarea" rows="2"></textarea>
        </div>
        <details class="registry-details">
          <summary class="text-muted text-sm">{{ t('environments.addDialog.registrySettings') }}</summary>
          <div class="form-group">
            <label class="form-label">{{ t('environments.addDialog.indexUrl') }}</label>
            <input v-model="newEnv.index_url" class="form-input" placeholder="https://pypi.org/simple/" />
            <span class="form-hint">{{ t('environments.addDialog.indexUrlHint') }}</span>
          </div>
          <div class="form-group">
            <label class="form-label">{{ t('environments.addDialog.extraIndexUrl') }}</label>
            <input v-model="newEnv.extra_index_url" class="form-input" placeholder="https://my-registry.example.com/simple/" />
            <span class="form-hint">{{ t('environments.addDialog.extraIndexUrlHint') }}</span>
          </div>
        </details>
      </form>
      <template #footer>
        <BaseButton variant="secondary" @click="showAddDialog = false">{{ t('common.cancel') }}</BaseButton>
        <BaseButton :loading="adding" @click="addEnvironment">{{ t('common.create') }}</BaseButton>
      </template>
    </BaseModal>

    <!-- Install Package Dialog -->
    <BaseModal v-model="showInstallDialog" :title="t('environments.installDialog.title')" size="lg">
      <div class="install-tabs">
        <button class="tab" :class="{ active: installMode === 'popular' }" @click="installMode = 'popular'">
          {{ t('environments.installDialog.popularLibs') }}
        </button>
        <button class="tab" :class="{ active: installMode === 'search' }" @click="installMode = 'search'">
          {{ t('environments.installDialog.searchPyPI') }}
        </button>
      </div>

      <!-- Popular packages -->
      <div v-if="installMode === 'popular'" class="install-list">
        <div v-for="pkg in popularPackages" :key="pkg.name" class="install-item" :class="{ 'browser-variant': pkg.group === 'browser' }">
          <div class="install-info">
            <strong>{{ pkg.name }}</strong>
            <span v-if="pkg.variant === 'batteries'" class="variant-badge recommended">{{ t('environments.recommended') }}</span>
            <span v-if="pkg.variant === 'standard'" class="variant-badge standard">{{ t('environments.requiresNodeJs') }}</span>
            <span v-if="pkg.shipped_with_roboscope" class="variant-badge shipped" :title="t('environments.shippedWithRoboscopeTitle')">{{ t('environments.shippedWithRoboscope') }}</span>
            <span class="text-muted text-sm">{{ pkg.description }}</span>
          </div>
          <BaseButton
            v-if="!isInstalled(installEnvId, pkg.name) && !isInstalling(installEnvId, pkg.name) && !isBrowserConflict(pkg)"
            size="sm"
            :loading="installing === pkg.name"
            @click="installPkg(pkg.name)"
          >
            {{ t('common.install') }}
          </BaseButton>
          <BaseBadge v-else-if="isInstalling(installEnvId, pkg.name)" variant="warning">
            <span class="pkg-spinner"></span> {{ t('environments.installing') }}
          </BaseBadge>
          <BaseBadge v-else-if="isBrowserConflict(pkg)" variant="default">
            {{ t('environments.conflictInstalled') }}
          </BaseBadge>
          <BaseBadge v-else variant="success">{{ t('common.installed') }}</BaseBadge>
        </div>
      </div>

      <!-- Search PyPI -->
      <div v-if="installMode === 'search'">
        <div class="form-group">
          <input
            v-model="searchQuery"
            class="form-input"
            :placeholder="t('environments.installDialog.searchPlaceholder')"
            autofocus
          />
        </div>

        <BaseSpinner v-if="searching" />

        <div v-else-if="searchResults.length" class="install-list">
          <div v-for="pkg in searchResults" :key="pkg.name" class="install-item">
            <div class="install-info">
              <strong>{{ pkg.name }}</strong>
              <span v-if="pkg.version" class="text-muted text-sm">v{{ pkg.version }}</span>
              <span v-if="pkg.summary" class="text-muted text-sm">{{ pkg.summary }}</span>
            </div>
            <BaseButton
              v-if="!isInstalled(installEnvId, pkg.name)"
              size="sm"
              :loading="installing === pkg.name"
              @click="installPkg(pkg.name)"
            >
              {{ t('common.install') }}
            </BaseButton>
            <BaseBadge v-else variant="success">{{ t('common.installed') }}</BaseBadge>
          </div>
        </div>

        <p v-else-if="searchQuery.length >= 2" class="text-muted text-sm text-center">
          {{ t('environments.installDialog.noResults') }}
        </p>
        <p v-else class="text-muted text-sm text-center">
          {{ t('environments.installDialog.minChars') }}
        </p>
      </div>

      <template #footer>
        <BaseButton variant="secondary" @click="showInstallDialog = false">{{ t('common.close') }}</BaseButton>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.registry-details {
  margin-top: 8px;
  border: 1px solid var(--color-border-light);
  border-radius: 6px;
  padding: 0;
}

.registry-details summary {
  cursor: pointer;
  padding: 8px 12px;
  font-size: 13px;
}

.registry-details[open] summary {
  border-bottom: 1px solid var(--color-border-light);
  margin-bottom: 8px;
}

.registry-details .form-group {
  padding: 0 12px 8px;
}

.form-hint {
  display: block;
  font-size: 12px;
  color: var(--color-text-muted);
  margin-top: 2px;
}

.env-details {
  padding: 16px 20px;
  border-top: 1px solid var(--color-border-light);
}

.detail-section {
  margin-bottom: 16px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.var-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}

.detail-section h4 {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 0;
  color: var(--color-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.pkg-list {
  display: flex;
  flex-direction: column;
}

.pkg-managed-notice {
  margin: 4px 0 10px;
  padding: 8px 12px;
  font-size: 13px;
  color: var(--color-text-muted);
  background: var(--color-bg, #F4F7FA);
  border: 1px dashed var(--color-border, #cbd5e1);
  border-radius: 6px;
}

.pkg-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 0;
  font-size: 13px;
  border-bottom: 1px solid var(--color-border-light);
}

.pkg-info {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.pkg-actions {
  display: flex;
  gap: 4px;
}

.pkg-spinner {
  display: inline-block;
  width: 12px;
  height: 12px;
  border: 2px solid var(--color-border);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  vertical-align: middle;
  margin-right: 4px;
}

@keyframes spin { to { transform: rotate(360deg); } }

.pkg-error {
  color: var(--color-danger, #e53e3e);
  font-size: 12px;
}

.pkg-error-detail {
  display: block;
  font-size: 11px;
  color: var(--color-text-muted);
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rfbrowser-warn {
  display: block;
  font-size: 12px;
  color: var(--color-accent, #D4883E);
}

.rfbrowser-ok {
  display: block;
  font-size: 12px;
  color: var(--color-success, #38a169);
}

.pip-details {
  margin-top: 8px;
}

.pip-details summary {
  cursor: pointer;
  padding: 4px 0;
}

.pip-list {
  max-height: 200px;
  overflow-y: auto;
  margin-top: 4px;
}

.pip-item {
  display: flex;
  justify-content: space-between;
  padding: 3px 0;
  font-size: 12px;
  border-bottom: 1px solid var(--color-border-light);
}

.env-actions {
  display: flex;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border-light);
}

/* Docker image section */
.docker-current {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.docker-tag {
  display: inline-block;
  padding: 2px 8px;
  background: rgba(60, 181, 161, 0.1);
  color: var(--color-primary, #2D63B0);
  border-radius: 4px;
  font-size: 12px;
  font-family: monospace;
}

.docker-settings {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
}

.docker-setting-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.docker-setting-row label {
  min-width: 120px;
  font-weight: 500;
}

.form-select-sm,
.form-input-sm {
  padding: 4px 8px;
  font-size: 12px;
  border: 1px solid var(--color-border, #d0d5dd);
  border-radius: var(--radius-sm, 6px);
  background: var(--color-bg-card, #fff);
}

.docker-preview {
  margin-bottom: 8px;
}

.docker-preview summary {
  cursor: pointer;
  padding: 4px 0;
}

.dockerfile-code {
  background: var(--color-navy-dark, #0F1A30);
  color: #e0e6f0;
  padding: 12px;
  border-radius: 6px;
  font-size: 12px;
  font-family: monospace;
  overflow-x: auto;
  margin-top: 4px;
  white-space: pre;
}

.docker-build-action {
  margin-top: 4px;
}

/* Story V15.5 — custom image / editable Dockerfile */
.docker-own-image {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 8px 0;
}
.docker-own-image .form-input {
  flex: 1 1 240px;
  max-width: 420px;
}
.docker-own-image-hint {
  flex-basis: 100%;
  margin: 0;
}
.dockerfile-editor {
  display: block;
  width: 100%;
  box-sizing: border-box;
  resize: vertical;
  border: 1px solid var(--color-border);
}
.dockerfile-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.dockerfile-import {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  font-size: 12px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: var(--color-bg-card, white);
  color: var(--color-text);
  cursor: pointer;
}
.dockerfile-import:hover {
  border-color: var(--color-primary-light);
  color: var(--color-primary-dark);
}

.docker-build-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 6px;
  font-size: 13px;
  margin-top: 8px;
}

.docker-build-building {
  background: rgba(45, 99, 176, 0.08);
  border: 1px solid rgba(45, 99, 176, 0.25);
  color: var(--color-primary, #2D63B0);
  flex-direction: column;
}

.docker-build-error {
  background: rgba(239, 68, 68, 0.06);
  border: 1px solid rgba(239, 68, 68, 0.25);
  color: #b91c1c;
  justify-content: space-between;
}

.docker-build-error-content {
  flex: 1;
  min-width: 0;
}

.docker-build-error-detail {
  margin: 4px 0 0;
  font-size: 12px;
  color: #7f1d1d;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 80px;
  overflow-y: auto;
}

.docker-build-dismiss {
  background: none;
  border: none;
  color: #b91c1c;
  cursor: pointer;
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 4px;
  flex-shrink: 0;
}

.docker-build-dismiss:hover {
  background: rgba(239, 68, 68, 0.1);
}

.docker-build-building-header {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}

.docker-build-toggle {
  margin-left: auto;
  background: none;
  border: 1px solid rgba(45, 99, 176, 0.3);
  color: var(--color-primary, #2D63B0);
  cursor: pointer;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
}

.docker-build-toggle:hover {
  background: rgba(45, 99, 176, 0.08);
}

.docker-build-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-primary, #2D63B0);
  animation: pulse-dot 1.5s ease-in-out infinite;
  flex-shrink: 0;
}

@keyframes pulse-dot {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.docker-build-terminal {
  background: var(--color-navy-dark, #0F1A30);
  color: #c8d0e0;
  padding: 10px 12px;
  border-radius: 6px;
  font-size: 11px;
  font-family: 'SF Mono', 'Fira Code', 'Consolas', monospace;
  min-height: 80px;
  max-height: 300px;
  overflow-y: auto;
  margin-top: 8px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
  width: 100%;
  box-sizing: border-box;
}

.terminal-line {
  min-height: 1em;
}

.terminal-waiting {
  color: #5a6380;
  font-style: italic;
}

.docker-log-details {
  margin-top: 8px;
}

.docker-log-details summary {
  cursor: pointer;
  padding: 4px 0;
}



/* Install dialog */
.install-tabs {
  display: flex;
  gap: 4px;
  border-bottom: 2px solid var(--color-border);
  margin-bottom: 16px;
}

.tab {
  padding: 8px 16px;
  border: none;
  background: none;
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-muted);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
}

.tab.active {
  color: var(--color-primary);
  border-bottom-color: var(--color-primary);
}

.install-list {
  max-height: 400px;
  overflow-y: auto;
}

.install-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid var(--color-border-light);
}

.install-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1;
  min-width: 0;
}

.install-info span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.install-item.browser-variant {
  background: var(--color-bg, #f4f7fa);
  padding: 10px 12px;
  border-radius: 8px;
  margin: 2px 0;
}

.variant-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 4px;
  margin-left: 8px;
  vertical-align: middle;
}
.variant-badge.recommended {
  background: #d1fae5;
  color: #065f46;
}
.variant-badge.standard {
  background: #fef3c7;
  color: #92400e;
}
/* `shipped_with_roboscope: true` packages — RoboScope ships a
   vendored copy and auto-installs it into every project venv.
   Clicking "install" resolves to the vendor path, not PyPI. */
.variant-badge.shipped {
  background: #dbeafe;
  color: #1e40af;
}

/* Setup default card */
.setup-default-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 40px 24px;
  border: 2px dashed var(--color-border, #d0d5dd);
  border-radius: var(--radius-md, 10px);
  background: var(--color-bg-card, #ffffff);
}

.setup-icon {
  color: var(--color-primary, #2D63B0);
  margin-bottom: 16px;
}

.setup-title {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 8px;
}

.setup-description {
  color: var(--color-text-muted, #5C688C);
  font-size: 14px;
  max-width: 400px;
  margin-bottom: 16px;
}

.setup-packages {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  margin-bottom: 20px;
}

.setup-pkg-tag {
  display: inline-block;
  padding: 4px 12px;
  background: rgba(60, 181, 161, 0.1);
  color: var(--color-primary, #2D63B0);
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.setup-hint {
  color: var(--color-text-muted, #5C688C);
  font-size: 12px;
  margin-top: 12px;
}
</style>
