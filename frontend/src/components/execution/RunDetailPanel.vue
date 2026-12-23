<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { useReportsStore } from '@/stores/reports.store'
import { useAiStore } from '@/stores/ai.store'
import { useAuthStore } from '@/stores/auth.store'
import { useDebugStore } from '@/stores/debug.store'
import { getRunReport } from '@/api/execution.api'
import { getReportHtmlBlobUrl, getReportZipBlobUrl, exportReportResults, reportExportFilename, type ReportExportFormat } from '@/api/reports.api'
import { useAssistant } from '@/composables/useAssistant'
import { useToast } from '@/composables/useToast'
import { downloadBlob } from '@/utils/download'
import { extractErrorDetail } from '@/utils/errors'
import { useEnvironmentsStore } from '@/stores/environments.store'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseSpinner from '@/components/ui/BaseSpinner.vue'
import ReportXmlView from '@/components/report/ReportXmlView.vue'
import RunPendingActivity from '@/components/execution/RunPendingActivity.vue'
import RunLiveOutput from '@/components/execution/RunLiveOutput.vue'
import RunSelectorHealth from '@/components/execution/RunSelectorHealth.vue'
import RunHealReport from '@/components/execution/RunHealReport.vue'
import AnalysisPatches from '@/components/ai/AnalysisPatches.vue'
import DebugPanel from '@/components/debug/DebugPanel.vue'
import DebugPrereqDialog from '@/components/debug/DebugPrereqDialog.vue'
import { formatDuration } from '@/utils/formatDuration'
import { formatDateTime } from '@/utils/formatDate'
import { renderMarkdown } from '@/utils/renderMarkdown'
import type { ExecutionRun } from '@/types/domain.types'

const props = defineProps<{ run: ExecutionRun; repoName?: string }>()
const emit = defineEmits<{
  cancel: [id: number]
  retry: [id: number]
  'view-output': [id: number]
}>()

const { t, locale } = useI18n()
const reports = useReportsStore()
const aiStore = useAiStore()
const envs = useEnvironmentsStore()
const auth = useAuthStore()
const debug = useDebugStore()

const showDebug = ref(false)
const debugError = ref<string | null>(null)
const canDebug = computed(() =>
  props.run.status === 'failed' && auth.hasMinRole('runner'),
)
const debugAttachedToThisRun = computed(
  () => debug.isActive && (showDebug.value || false),
)

async function startDebug(): Promise<void> {
  debugError.value = null
  try {
    const resp = await debug.startFromRun(props.run.id)
    if (resp !== null) {
      showDebug.value = true
    }
    // resp === null means RobotCode is missing — the prereq dialog
    // will surface (open below). After install + retry succeeds,
    // `onPrereqInstall` flips `showDebug`.
  } catch (e: unknown) {
    debugError.value = extractErrorDetail(e, t('debug.error.startFailed'))
  }
}

const showPrereqDialog = computed(() => debug.prereqMissing !== null)

async function onPrereqInstall(): Promise<void> {
  const ok = await debug.installPrereqAndRetry()
  if (ok && debug.isActive) {
    showDebug.value = true
  }
}

function onPrereqCancel(): void {
  debug.cancelPrereq()
}

function closeDebug(): void {
  showDebug.value = false
}

watch(() => props.run.id, () => {
  // Switching runs hides the panel — the user explicitly re-opens
  // it on the new run if they want to debug there too. We don't
  // touch the store: the session is keyed by (user, run_id) on the
  // backend and stays alive until terminated.
  showDebug.value = false
  debugError.value = null
})

function isDockerError(msg: string): boolean {
  return msg.includes('DOCKER_NOT_AVAILABLE') || msg.includes('DOCKER_IMAGE_NOT_FOUND:')
}

function formatRunError(msg: string): string {
  if (msg.includes('DOCKER_NOT_AVAILABLE')) return t('execution.errors.dockerNotAvailable')
  const imgMatch = msg.match(/DOCKER_IMAGE_NOT_FOUND:(.+)/)
  if (imgMatch) return t('execution.errors.dockerImageNotFound', { image: imgMatch[1] })
  return msg
}

const envName = computed(() => {
  if (!props.run.environment_id) return t('execution.runDialog.noEnv')
  const env = envs.environments.find(e => e.id === props.run.environment_id)
  return env?.name || '-'
})

const router = useRouter()

/** Repair by the assistant, in a conversation of its own: in auto mode it looks,
 *  changes, runs again until the test passes, and asks for the accept only then. */
const assistant = useAssistant()
onMounted(assistant.init)
const canRepair = computed(
  () => props.run.status === 'failed' && assistant.available.value && assistant.building.value,
)
let repairAsked = false
function repairWithAssistant() {
  repairAsked = true
  assistant.begin(t('execution.repair.request', { id: props.run.id, path: props.run.target_path }))
}
watch(
  () => assistant.current.value?.id,
  (id) => {
    if (repairAsked && id) router.push({ name: 'assistant-conversation', params: { id } })
  },
)
// Refused before a conversation began: say why.
watch(assistant.streamState, (state) => {
  if (!repairAsked || state !== 'error' || assistant.current.value) return
  repairAsked = false
  repairError.value = assistant.error.value
})
const repairError = ref('')
const reportId = ref<number | null>(null)
const loadingReport = ref(false)
const activeTab = ref<'summary' | 'html'>('summary')

/** Open the keyword-tree pop-out — `/reports/<id>/detailed` — in a
 *  new tab. The route uses MinimalLayout (no sidebar / header) and
 *  renders ONLY the keyword tree so the user gets exactly the
 *  one component they wanted to inspect, full-width. */
function openReportInNewTab() {
  if (reportId.value == null) return
  const href = router.resolve({
    name: 'report-detailed',
    params: { id: reportId.value },
  }).href
  window.open(href, '_blank', 'noopener,noreferrer')
}

/** Open the Robot HTML report in a new tab. The blob URL stays
 *  alive for the lifetime of this panel; once the panel unmounts
 *  the URL is revoked and the popup window goes blank. Acceptable
 *  trade-off — users typically open the popup, scan it, and close. */
function openHtmlReportInNewTab() {
  if (!htmlReportUrl.value) return
  window.open(htmlReportUrl.value, '_blank', 'noopener,noreferrer')
}

const hasReport = computed(() => reportId.value !== null)
const isRunFinished = computed(() =>
  ['passed', 'failed', 'error', 'cancelled', 'timeout'].includes(props.run.status)
)
const canHaveReport = computed(() =>
  ['passed', 'failed'].includes(props.run.status)
)

const failedTests = computed(() =>
  reports.activeReport?.test_results.filter(t => t.status === 'FAIL') || []
)

const htmlReportUrl = ref('')

async function loadHtmlReport() {
  if (!reportId.value) return
  if (htmlReportUrl.value) URL.revokeObjectURL(htmlReportUrl.value)
  htmlReportUrl.value = await getReportHtmlBlobUrl(reportId.value)
}

async function downloadZip() {
  if (!reportId.value) return
  const blobUrl = await getReportZipBlobUrl(reportId.value)
  const a = document.createElement('a')
  a.href = blobUrl
  a.download = `report_${reportId.value}.zip`
  a.click()
  URL.revokeObjectURL(blobUrl)
}

async function exportResults(format: ReportExportFormat) {
  if (!reportId.value) return
  const id = reportId.value
  try {
    downloadBlob(await exportReportResults(id, format), reportExportFilename(id, format))
  } catch (e) {
    toast.error(t('reportDetail.exportFailed'), extractErrorDetail(e, t('common.error')))
  }
}

const toast = useToast()
const deletingReport = ref(false)

async function deleteReport() {
  const id = reportId.value
  if (!id || !confirm(t('reports.deleteReportConfirm', { id }))) return
  deletingReport.value = true
  try {
    await reports.deleteReport(id)
    reportId.value = null
    toast.success(t('reports.deleted'))
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('reports.toasts.deleteError')))
  } finally {
    deletingReport.value = false
  }
}

async function fetchReport(retries = 5) {
  if (!canHaveReport.value) return
  loadingReport.value = true
  try {
    const data = await getRunReport(props.run.id)
    reportId.value = data.report_id
    if (reportId.value) {
      await reports.fetchReport(reportId.value)
      loadHtmlReport()
    } else if (retries > 0) {
      // Report may not be parsed yet (race condition: WebSocket fires before parse_report completes)
      await new Promise(resolve => setTimeout(resolve, 2000))
      loadingReport.value = false
      return fetchReport(retries - 1)
    }
  } catch {
    reportId.value = null
  } finally {
    loadingReport.value = false
  }
}

onMounted(() => {
  fetchReport()
  if (!aiStore.hasProviders) aiStore.fetchProviders()
})

onUnmounted(() => {
  aiStore.clearAnalysis()
  if (htmlReportUrl.value) URL.revokeObjectURL(htmlReportUrl.value)
})

// --- AI Failure Analysis ---

const analysisError = ref('')
const verbosity = ref<'concise' | 'standard' | 'detailed'>('standard')

// Scope the shared store analysis to THIS run's report. The store holds a
// single `analysisJob`; without this guard an analysis produced for another
// execution would render here after the user switched runs.
const analysis = computed(() =>
  aiStore.analysisJob && aiStore.analysisJob.report_id === reportId.value
    ? aiStore.analysisJob
    : null,
)

async function startAnalysis() {
  if (!reportId.value) return
  analysisError.value = ''
  try {
    await aiStore.analyzeFailures(reportId.value, undefined, locale.value, verbosity.value)
  } catch (e: unknown) {
    analysisError.value = extractErrorDetail(e, 'Analysis failed')
  }
}

watch(() => props.run.id, () => {
  reportId.value = null
  activeTab.value = 'summary'
  reports.activeReport = null
  // Discard any analysis from the run we're leaving (and stop its poll).
  analysisError.value = ''
  aiStore.clearAnalysis()
  fetchReport()
})

watch(() => props.run.status, (newStatus, oldStatus) => {
  if (newStatus !== oldStatus && canHaveReport.value && !reportId.value) {
    fetchReport()
  }
})
</script>

<template>
  <div class="run-detail-panel">
    <!-- Run Header -->
    <div class="detail-header">
      <h3>Run #{{ run.id }} — {{ run.target_path }}</h3>
    </div>

    <!-- Run Info Section -->
    <div class="detail-section">
      <div class="section-title">{{ t('execution.detail.runInfo') }}</div>
      <div class="info-grid">
        <div class="info-item">
          <span class="info-label">{{ t('execution.runDialog.repository') }}</span>
          <span class="info-value">{{ repoName || '-' }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('common.status') }}</span>
          <span class="info-value">
            <BaseBadge :status="run.status" />
            <span v-if="run.max_retries > 0 || run.retry_count > 0" class="text-muted text-sm" data-testid="run-detail-attempt">
              {{ t('execution.attemptOf', { n: run.retry_count + 1, m: Math.max(run.max_retries, run.retry_count) + 1 }) }}
            </span>
          </span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.branch') }}</span>
          <span class="info-value">{{ run.branch }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.runDialog.environment') }}</span>
          <span class="info-value">{{ envName }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.runner') }}</span>
          <span class="info-value">{{ run.runner_type }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.detail.timeout') }}</span>
          <span class="info-value">{{ run.timeout_seconds }}s</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.detail.started') }}</span>
          <span class="info-value">{{ formatDateTime(run.started_at) }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('execution.detail.finished') }}</span>
          <span class="info-value">{{ formatDateTime(run.finished_at) }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">{{ t('common.duration') }}</span>
          <span class="info-value">{{ formatDuration(run.duration_seconds) }}</span>
        </div>
      </div>

      <!-- Pending-activity panel (Story EXEC-1) -->
      <RunPendingActivity :run-id="run.id" :status="run.status" />

      <!-- Live output of an active run (masked server-side) -->
      <RunLiveOutput :run-id="run.id" :status="run.status" />

      <!-- Selector-health diagnosis for failed runs (Story SH-1) -->
      <RunSelectorHealth :run-id="run.id" :status="run.status" />

      <!-- Runtime heal report (Story SH-2) -->
      <RunHealReport :run-id="run.id" :status="run.status" />

      <!-- DEBUG-2: live interactive debug panel. Opens when the user
           clicks the 🐞 button on a failed run; survives panel-close
           (gesture is "minimize") until they hit Stop. -->
      <div v-if="debugError" class="run-error-banner">
        <span class="run-error-icon">🐞</span>
        <div class="run-error-content">
          <strong>{{ t('debug.error.title') }}</strong>
          <span>{{ debugError }}</span>
        </div>
      </div>
      <DebugPanel
        v-if="showDebug && debug.isActive"
        :run-id="run.id"
        @closed="closeDebug"
      />

      <!-- DEBUG-4: RobotCode-not-installed prereq dialog. -->
      <DebugPrereqDialog
        :open="showPrereqDialog"
        :package-name="debug.prereqMissing?.packageName ?? 'robotcode'"
        :installing="debug.installing"
        :install-error="debug.installError"
        @install="onPrereqInstall"
        @cancel="onPrereqCancel"
      />

      <!-- Error banner -->
      <div v-if="run.error_message" class="run-error-banner" :class="{ 'docker-error': isDockerError(run.error_message) }">
        <span class="run-error-icon">{{ isDockerError(run.error_message) ? '🐳' : '⚠' }}</span>
        <div class="run-error-content">
          <strong>{{ t('execution.detail.error') }}</strong>
          <span>{{ formatRunError(run.error_message) }}</span>
        </div>
      </div>

      <p v-if="repairError" class="run-error-banner" role="alert">{{ repairError }}</p>

      <!-- Action Buttons -->
      <div class="detail-actions">
        <BaseButton
          v-if="run.status === 'pending' || run.status === 'running'"
          variant="danger" size="sm"
          @click="emit('cancel', run.id)"
        >
          {{ t('common.cancel') }}
        </BaseButton>
        <BaseButton
          v-if="run.status === 'failed' || run.status === 'error'"
          variant="secondary" size="sm"
          @click="emit('retry', run.id)"
        >
          {{ t('common.retry') }}
        </BaseButton>
        <BaseButton
          v-if="canRepair"
          size="sm"
          :title="t('execution.repair.help')"
          :disabled="assistant.busy.value"
          data-testid="repair-btn"
          @click="repairWithAssistant"
        >
          {{ t('execution.repair.label') }}
        </BaseButton>
        <BaseButton
          v-if="canDebug"
          variant="secondary" size="sm"
          :title="t('debug.btn.tooltip')"
          data-testid="debug-btn"
          @click="startDebug"
        >
          🐞 {{ t('debug.btn.label') }}
        </BaseButton>
        <BaseButton
          v-if="isRunFinished"
          variant="ghost" size="sm"
          @click="emit('view-output', run.id)"
        >
          Output
        </BaseButton>
        <BaseButton
          v-if="hasReport"
          variant="ghost" size="sm"
          @click="downloadZip"
        >
          {{ t('reportDetail.downloadZip') }}
        </BaseButton>
        <BaseButton v-if="hasReport" variant="ghost" size="sm" data-testid="export-csv" @click="exportResults('csv')">
          {{ t('reportDetail.exportCsv') }}
        </BaseButton>
        <BaseButton v-if="hasReport" variant="ghost" size="sm" data-testid="export-json" @click="exportResults('json')">
          {{ t('reportDetail.exportJson') }}
        </BaseButton>
        <BaseButton v-if="hasReport" variant="ghost" size="sm" data-testid="export-junit" @click="exportResults('junit')">
          {{ t('reportDetail.exportJunit') }}
        </BaseButton>
        <BaseButton
          v-if="hasReport && auth.hasMinRole('editor')"
          variant="danger" size="sm"
          data-testid="delete-report"
          :loading="deletingReport"
          @click="deleteReport"
        >
          {{ t('reports.deleteReport') }}
        </BaseButton>
      </div>
    </div>

    <!-- Report Section -->
    <div class="detail-section">
      <div class="section-title">{{ t('execution.detail.reportTitle') }}</div>

      <BaseSpinner v-if="loadingReport" />

      <template v-else-if="hasReport && reports.activeReport">
        <!-- Tab Navigation. Mirrors ReportDetailView: the standalone
             "Detailbericht" tab is folded into the summary so the
             keyword tree is one scroll away rather than a tab click;
             HTML Report keeps its own tab because the iframe wants
             its own viewport. -->
        <div class="tab-nav">
          <button
            class="tab-btn"
            :class="{ active: activeTab === 'summary' }"
            @click="activeTab = 'summary'"
          >
            {{ t('reportDetail.tabs.summary') }}
          </button>
          <button
            class="tab-btn"
            :class="{ active: activeTab === 'html' }"
            @click="activeTab = 'html'"
          >
            {{ t('reportDetail.tabs.htmlReport') }}
          </button>
        </div>

        <!-- Summary Tab -->
        <div v-show="activeTab === 'summary'" class="tab-content">
          <div class="kpi-row">
            <div class="kpi-card">
              <div class="kpi-value">{{ reports.activeReport.report.total_tests }}</div>
              <div class="kpi-label">{{ t('reportDetail.total') }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-value text-success">{{ reports.activeReport.report.passed_tests }}</div>
              <div class="kpi-label">{{ t('reportDetail.passed') }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-value text-danger">{{ reports.activeReport.report.failed_tests }}</div>
              <div class="kpi-label">{{ t('reportDetail.failed') }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-value">{{ formatDuration(reports.activeReport.report.total_duration_seconds) }}</div>
              <div class="kpi-label">{{ t('common.duration') }}</div>
            </div>
          </div>

          <!-- Failed Tests -->
          <div v-if="failedTests.length" class="failed-tests-section">
            <h4 style="color: var(--color-danger)">{{ t('reportDetail.failedTests', { count: failedTests.length }) }}</h4>
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ t('reportDetail.test') }}</th>
                  <th>{{ t('reportDetail.suite') }}</th>
                  <th>{{ t('common.duration') }}</th>
                  <th>{{ t('reportDetail.errorCol') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="test in failedTests" :key="test.id">
                  <td><strong>{{ test.test_name }}</strong></td>
                  <td class="text-muted text-sm">{{ test.suite_name }}</td>
                  <td>{{ formatDuration(test.duration_seconds) }}</td>
                  <td class="text-sm error-cell">{{ test.error_message || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- All Tests -->
          <div class="all-tests-section">
            <h4>{{ t('reportDetail.allTests', { count: reports.activeReport.test_results.length }) }}</h4>
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ t('common.status') }}</th>
                  <th>{{ t('reportDetail.test') }}</th>
                  <th>{{ t('reportDetail.suite') }}</th>
                  <th>{{ t('common.duration') }}</th>
                  <th>{{ t('reportDetail.tags') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="test in reports.activeReport.test_results" :key="test.id">
                  <td><BaseBadge :status="test.status" /></td>
                  <td>{{ test.test_name }}</td>
                  <td class="text-muted text-sm">{{ test.suite_name }}</td>
                  <td>{{ formatDuration(test.duration_seconds) }}</td>
                  <td class="text-sm text-muted">{{ test.tags || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- AI Failure Analysis -->
          <div v-if="failedTests.length" class="analysis-card">
            <div class="analysis-header">
              <h4>{{ t('reportDetail.analysis.title') }}</h4>
            </div>
            <div class="analysis-body">
              <!-- No provider configured -->
              <div v-if="!aiStore.hasProviders" class="analysis-hint">
                <p class="text-muted">{{ t('reportDetail.analysis.noProvider') }}</p>
              </div>

              <!-- Error state -->
              <div v-else-if="analysisError" class="analysis-error">
                <p class="text-danger"><strong>{{ t('reportDetail.analysis.failed') }}:</strong> {{ analysisError }}</p>
                <BaseButton variant="secondary" size="sm" @click="startAnalysis">{{ t('common.retry') }}</BaseButton>
              </div>

              <!-- Loading state -->
              <div v-else-if="analysis && (analysis.status === 'pending' || analysis.status === 'running')" class="analysis-loading">
                <BaseSpinner />
                <p class="text-muted">{{ t('reportDetail.analysis.analyzing') }}</p>
              </div>

              <!-- Failed job -->
              <div v-else-if="analysis && analysis.status === 'failed'" class="analysis-error">
                <p class="text-danger"><strong>{{ t('reportDetail.analysis.failed') }}:</strong> {{ analysis.error_message }}</p>
                <BaseButton variant="secondary" size="sm" @click="startAnalysis">{{ t('common.retry') }}</BaseButton>
              </div>

              <!-- Result state -->
              <div v-else-if="analysis && analysis.status === 'completed' && analysis.result_preview" class="analysis-result">
                <div class="analysis-content" v-html="renderMarkdown(analysis.result_preview)"></div>
                <AnalysisPatches
                  v-if="analysis.suggested_patches && analysis.suggested_patches.length"
                  :patches="analysis.suggested_patches"
                  :repository-id="analysis.repository_id"
                />
                <div class="analysis-footer">
                  <span v-if="analysis.token_usage" class="text-muted text-sm">
                    {{ t('reportDetail.analysis.tokensUsed', { tokens: analysis.token_usage }) }}
                  </span>
                  <BaseButton variant="ghost" size="sm" @click="startAnalysis">{{ t('reportDetail.analysis.reanalyze') }}</BaseButton>
                </div>
              </div>

              <!-- Initial state — show button -->
              <div v-else class="analysis-initial">
                <label class="analysis-verbosity">
                  {{ t('reportDetail.analysis.verbosity.label') }}
                  <select v-model="verbosity" class="form-select" style="width: 150px; display: inline-block">
                    <option value="concise">{{ t('reportDetail.analysis.verbosity.concise') }}</option>
                    <option value="standard">{{ t('reportDetail.analysis.verbosity.standard') }}</option>
                    <option value="detailed">{{ t('reportDetail.analysis.verbosity.detailed') }}</option>
                  </select>
                </label>
                <BaseButton variant="primary" size="sm" @click="startAnalysis">
                  {{ t('reportDetail.analysis.analyzeButton') }}
                </BaseButton>
              </div>
            </div>
          </div>

          <!-- Detailed Keyword Tree (formerly its own tab — folded
               into the summary so the deep view is one scroll away). -->
          <div class="xml-view-card">
            <div class="xml-view-header">
              <h4 class="xml-view-heading">{{ t('reportDetail.tabs.detailedReport') }}</h4>
              <BaseButton
                variant="ghost"
                size="sm"
                :title="t('reportDetail.openInNewTab')"
                @click="openReportInNewTab"
              >
                ↗ {{ t('reportDetail.openInNewTab') }}
              </BaseButton>
            </div>
            <ReportXmlView :report-id="reportId!" />
          </div>
        </div>

        <!-- HTML Report Tab -->
        <div v-show="activeTab === 'html'" class="tab-content">
          <div class="html-report-toolbar">
            <BaseButton
              variant="ghost"
              size="sm"
              :title="t('reportDetail.openInNewTab')"
              @click="openHtmlReportInNewTab"
            >
              ↗ {{ t('reportDetail.openInNewTab') }}
            </BaseButton>
          </div>
          <div class="html-report-card">
            <iframe
              :src="htmlReportUrl"
              class="html-report-iframe"
              sandbox="allow-scripts allow-same-origin"
              referrerpolicy="no-referrer"
            ></iframe>
          </div>
        </div>
      </template>

      <p v-else-if="!loadingReport" class="text-muted no-report-msg">
        {{ t('execution.detail.noReport') }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.run-detail-panel {
  padding: 20px;
  border-top: 2px solid var(--color-primary, #2D63B0);
  background: var(--color-bg-card, #ffffff);
}

.detail-header h3 {
  margin: 0 0 16px 0;
  font-size: 16px;
  font-weight: 600;
}

.detail-section {
  margin-bottom: 20px;
}

.section-title {
  font-size: 13px;
  font-weight: 600;
  text-transform: uppercase;
  color: var(--color-text-muted);
  margin-bottom: 12px;
  letter-spacing: 0.5px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 10px 20px;
  margin-bottom: 12px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.info-label {
  font-size: 11px;
  color: var(--color-text-muted);
  font-weight: 500;
  text-transform: uppercase;
}

.info-value {
  font-size: 13px;
  font-weight: 500;
}

.detail-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

/* Report tabs */
.tab-nav {
  display: flex;
  gap: 0;
  border-bottom: 2px solid var(--color-border, #e2e8f0);
  margin-bottom: 16px;
}

.tab-btn {
  padding: 8px 16px;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text-muted);
  transition: all 0.2s;
}

.tab-btn:hover {
  color: var(--color-text);
  background: var(--color-bg-hover, #f8fafc);
}

.tab-btn.active {
  color: var(--color-primary, #2D63B0);
  border-bottom-color: var(--color-primary, #2D63B0);
}

.tab-content {
  min-height: 200px;
}

/* KPI row */
.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.kpi-card {
  text-align: center;
  padding: 14px 10px;
  background: var(--color-bg, #f4f7fa);
  border-radius: var(--radius-sm, 6px);
}

.kpi-value {
  font-size: 24px;
  font-weight: 700;
}

.kpi-value.text-success { color: var(--color-success); }
.kpi-value.text-danger { color: var(--color-danger); }

.kpi-label {
  font-size: 11px;
  color: var(--color-text-muted);
  margin-top: 2px;
  text-transform: uppercase;
}

.error-cell {
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--color-danger);
}

.failed-tests-section,
.all-tests-section {
  margin-bottom: 16px;
}

.failed-tests-section h4,
.all-tests-section h4 {
  margin: 0 0 8px 0;
  font-size: 14px;
}

/* HTML Report iframe */
.html-report-card {
  overflow: hidden;
  border-radius: var(--radius-sm, 6px);
  border: 1px solid var(--color-border, #e2e8f0);
}

.html-report-iframe {
  width: 100%;
  height: 500px;
  border: none;
  display: block;
}

/* XML View — sits at the bottom of the summary tab below the AI
   analysis section. Inner scroll cap lets the keyword tree be tall
   without pushing every other section off-screen. */
.xml-view-card {
  margin-top: 16px;
  max-height: 500px;
  overflow-y: auto;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: var(--radius-sm, 6px);
  padding: 12px;
}
.xml-view-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.xml-view-heading {
  margin: 0;
  font-size: 13px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-text-muted, #5A6380);
}
/* Toolbar above the HTML iframe — gives the open-in-new-tab
   affordance somewhere to live without overlapping the iframe. */
.html-report-toolbar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 8px;
}

.no-report-msg {
  padding: 20px;
  text-align: center;
  font-style: italic;
}

.text-danger { color: var(--color-danger); }

/* Run error banner */
.run-error-banner {
  display: flex; align-items: flex-start; gap: 10px;
  margin-top: 12px; padding: 12px 16px;
  background: #fef2f2; border: 1px solid #fecaca; border-left: 4px solid var(--color-danger);
  border-radius: 6px; font-size: 13px; color: #991b1b; line-height: 1.5;
}
.run-error-banner.docker-error {
  background: #eff6ff; border-color: #bfdbfe; border-left-color: #3b82f6; color: #1e3a5f;
}
.run-error-icon { font-size: 20px; flex-shrink: 0; margin-top: 1px; }
.run-error-content { display: flex; flex-direction: column; gap: 2px; }
.run-error-content strong { font-size: 12px; text-transform: uppercase; letter-spacing: 0.5px; }

/* AI Analysis Card */
.analysis-card {
  margin-top: 16px;
  padding: 16px;
  border-left: 4px solid var(--color-primary, #2D63B0);
  background: var(--color-bg, #f4f7fa);
  border-radius: var(--radius-sm, 6px);
}

.analysis-header h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: var(--color-primary, #2D63B0);
}

.analysis-body { padding: 0; }
.analysis-hint { padding: 4px 0; }

.analysis-loading {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
}

.analysis-error {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
}

.analysis-initial { padding: 4px 0; }
.analysis-result { padding: 4px 0; }

.analysis-content {
  line-height: 1.7;
  font-size: 13px;
}

.analysis-content :deep(h1),
.analysis-content :deep(h2),
.analysis-content :deep(h3),
.analysis-content :deep(h4) {
  margin-top: 12px;
  margin-bottom: 6px;
  font-weight: 600;
}

.analysis-content :deep(h2) { font-size: 16px; }
.analysis-content :deep(h3) { font-size: 14px; }
.analysis-content :deep(h4) { font-size: 13px; }

.analysis-content :deep(pre) {
  background: var(--color-bg-card, #ffffff);
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 6px;
  padding: 10px;
  overflow-x: auto;
  margin: 6px 0;
}

.analysis-content :deep(code) {
  font-family: 'Fira Code', 'Cascadia Code', monospace;
  font-size: 12px;
}

.analysis-content :deep(ul) {
  padding-left: 20px;
  margin: 6px 0;
}

.analysis-content :deep(li) { margin-bottom: 3px; }
.analysis-content :deep(strong) { font-weight: 600; }

.analysis-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--color-border, #e2e8f0);
}
</style>
