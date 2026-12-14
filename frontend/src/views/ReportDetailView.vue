<script setup lang="ts">
import { onMounted, onUnmounted, computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useReportsStore } from '@/stores/reports.store'
import { useAiStore } from '@/stores/ai.store'
import { getReportHtmlBlobUrl, getReportZipBlobUrl, getMissingLibraries, exportReportResults, reportExportFilename, type ReportExportFormat } from '@/api/reports.api'
import { useCanEdit } from '@/composables/useCanEdit'
import { useToast } from '@/composables/useToast'
import { downloadBlob } from '@/utils/download'
import { installPackage } from '@/api/environments.api'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseSpinner from '@/components/ui/BaseSpinner.vue'
import ReportXmlView from '@/components/report/ReportXmlView.vue'
import RunDiagnosticBanner from '@/components/reports/RunDiagnosticBanner.vue'
import AnalysisPatches from '@/components/ai/AnalysisPatches.vue'
import { formatDuration } from '@/utils/formatDuration'
import { renderMarkdown } from '@/utils/renderMarkdown'
import { extractErrorDetail } from '@/utils/errors'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const reports = useReportsStore()
const aiStore = useAiStore()
const { t, locale } = useI18n()

const reportId = computed(() => Number(route.params.id))
// Effective role on the report's repository; the global role for uploads.
const { canEdit } = useCanEdit(computed(() => reports.activeReport?.repository_id))
const activeTab = ref<'summary' | 'html'>('summary')

onMounted(async () => {
  if (reportId.value) {
    reports.fetchReport(reportId.value)
    fetchMissingLibraries()
    loadHtmlReport()
  }
  if (!aiStore.hasProviders) aiStore.fetchProviders()
})

onUnmounted(() => {
  aiStore.clearAnalysis()
  if (htmlReportUrl.value) URL.revokeObjectURL(htmlReportUrl.value)
})

// Navigating between report routes reuses this component instance, so a
// param change must reload the report AND discard the previous report's
// analysis (otherwise it lingers against the newly-opened one).
watch(reportId, (id, prev) => {
  if (id === prev) return
  aiStore.clearAnalysis()
  analysisError.value = ''
  if (id) {
    reports.fetchReport(id)
    fetchMissingLibraries()
    loadHtmlReport()
  }
})

const failedTests = computed(() =>
  reports.activeReport?.test_results.filter(t => t.status === 'FAIL') || []
)

const passedTests = computed(() =>
  reports.activeReport?.test_results.filter(t => t.status === 'PASS') || []
)

const hasFailures = computed(() => failedTests.value.length > 0)

const htmlReportUrl = ref('')
const iframeKey = ref(0)

async function loadHtmlReport() {
  if (htmlReportUrl.value) URL.revokeObjectURL(htmlReportUrl.value)
  htmlReportUrl.value = await getReportHtmlBlobUrl(reportId.value)
}

async function reloadIframe() {
  iframeKey.value++
  await loadHtmlReport()
}

async function downloadZip() {
  const blobUrl = await getReportZipBlobUrl(reportId.value)
  const a = document.createElement('a')
  a.href = blobUrl
  a.download = `report_${reportId.value}.zip`
  a.click()
  URL.revokeObjectURL(blobUrl)
}

async function exportResults(format: ReportExportFormat) {
  const id = reportId.value
  try {
    downloadBlob(await exportReportResults(id, format), reportExportFilename(id, format))
  } catch (e) {
    toast.error(t('reportDetail.exportFailed'), extractErrorDetail(e, t('common.error')))
  }
}

const deletingReport = ref(false)

async function deleteThisReport() {
  if (!confirm(t('reports.deleteReportConfirm', { id: reportId.value }))) return
  deletingReport.value = true
  try {
    await reports.deleteReport(reportId.value)
    toast.success(t('reports.deleted'))
    // The reports list lives on the Execution page (/reports is not a route).
    router.push('/runs')
  } catch (e: unknown) {
    toast.error(t('common.error'), extractErrorDetail(e, t('reports.toasts.deleteError')))
  } finally {
    deletingReport.value = false
  }
}

// --- Missing Libraries ---

interface MissingLib {
  library_name: string
  pypi_package: string
  installStatus: 'pending' | 'installing' | 'installed' | 'failed'
}

const missingLibs = ref<MissingLib[]>([])
const missingLibEnvId = ref<number | null>(null)
const missingLibEnvName = ref<string | null>(null)
const missingLibsLoading = ref(false)

async function fetchMissingLibraries() {
  if (!reportId.value) return
  missingLibsLoading.value = true
  try {
    const data = await getMissingLibraries(reportId.value)
    missingLibEnvId.value = data.environment_id
    missingLibEnvName.value = data.environment_name
    missingLibs.value = data.libraries.map(lib => ({
      ...lib,
      installStatus: 'pending' as const,
    }))
  } catch {
    // Silently fail — card just won't show
  } finally {
    missingLibsLoading.value = false
  }
}

async function installMissingLib(lib: MissingLib) {
  if (!missingLibEnvId.value) return
  lib.installStatus = 'installing'
  try {
    await installPackage(missingLibEnvId.value, { package_name: lib.pypi_package })
    lib.installStatus = 'installed'
  } catch {
    lib.installStatus = 'failed'
  }
}

async function installAllMissingLibs() {
  for (const lib of missingLibs.value) {
    if (lib.installStatus === 'pending' || lib.installStatus === 'failed') {
      await installMissingLib(lib)
    }
  }
}

const hasMissingLibs = computed(() => missingLibs.value.length > 0)
const allInstalled = computed(() =>
  missingLibs.value.length > 0 && missingLibs.value.every(l => l.installStatus === 'installed')
)

// --- AI Failure Analysis ---

const analysisError = ref('')
const verbosity = ref<'concise' | 'standard' | 'detailed'>('standard')

// Scope the shared store analysis to THIS report. The store holds a single
// `analysisJob`; the guard stops an analysis generated for another report
// (e.g. before navigating here) from rendering against this one.
const analysis = computed(() =>
  aiStore.analysisJob && aiStore.analysisJob.report_id === reportId.value
    ? aiStore.analysisJob
    : null,
)

async function startAnalysis() {
  analysisError.value = ''
  try {
    await aiStore.analyzeFailures(reportId.value, undefined, locale.value, verbosity.value)
  } catch (e: unknown) {
    analysisError.value = extractErrorDetail(e, 'Analysis failed')
  }
}


</script>

<template>
  <div class="page-content">
    <div class="page-header">
      <h1>{{ t('reportDetail.title', { id: reportId }) }}</h1>
      <div class="header-actions">
        <BaseButton variant="secondary" @click="downloadZip" class="zip-btn">
          &#128230; {{ t('reportDetail.downloadZip') }}
        </BaseButton>
        <BaseButton variant="secondary" data-testid="export-csv" @click="exportResults('csv')">
          {{ t('reportDetail.exportCsv') }}
        </BaseButton>
        <BaseButton variant="secondary" data-testid="export-json" @click="exportResults('json')">
          {{ t('reportDetail.exportJson') }}
        </BaseButton>
        <BaseButton variant="secondary" data-testid="export-junit" @click="exportResults('junit')">
          {{ t('reportDetail.exportJunit') }}
        </BaseButton>
        <BaseButton
          v-if="canEdit"
          variant="danger"
          data-testid="delete-report"
          :loading="deletingReport"
          @click="deleteThisReport"
        >
          {{ t('reports.deleteReport') }}
        </BaseButton>
        <router-link to="/reports">
          <BaseButton variant="secondary">&larr; {{ t('common.back') }}</BaseButton>
        </router-link>
      </div>
    </div>

    <BaseSpinner v-if="reports.loading" />

    <template v-else-if="reports.activeReport">
      <!-- Tab Navigation. The previous separate "Detailbericht" tab
           used to host the keyword XML tree; it's now folded into the
           summary tab below the AI analysis section so users can scan
           top-line KPIs and step into the keyword call tree without
           switching context. HTML Report stays separate because the
           iframe is the only one that wants its own viewport. -->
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

      <!-- Diagnostic banner — surfaced ABOVE all tabs so it's
           visible regardless of which view the user is on. The
           backend's `detect_report_diagnostic` produces this; null
           means "no known actionable failure mode" and the
           component renders nothing. -->
      <RunDiagnosticBanner
        v-if="reports.activeReport.diagnostic"
        :diagnostic="reports.activeReport.diagnostic"
      />

      <!-- Summary Tab -->
      <div v-show="activeTab === 'summary'" class="tab-content">
        <div class="grid grid-4 mb-4">
          <div class="card kpi-card">
            <div class="kpi-value">{{ reports.activeReport.report.total_tests }}</div>
            <div class="kpi-label">{{ t('reportDetail.total') }}</div>
          </div>
          <div class="card kpi-card">
            <div class="kpi-value text-success">{{ reports.activeReport.report.passed_tests }}</div>
            <div class="kpi-label">{{ t('reportDetail.passed') }}</div>
          </div>
          <div class="card kpi-card">
            <div class="kpi-value text-danger">{{ reports.activeReport.report.failed_tests }}</div>
            <div class="kpi-label">{{ t('reportDetail.failed') }}</div>
          </div>
          <div class="card kpi-card">
            <div class="kpi-value">{{ formatDuration(reports.activeReport.report.total_duration_seconds) }}</div>
            <div class="kpi-label">{{ t('common.duration') }}</div>
          </div>
        </div>

        <!-- Failed Tests -->
        <div v-if="failedTests.length" class="card mb-4">
          <div class="card-header">
            <h3 style="color: var(--color-danger)">{{ t('reportDetail.failedTests', { count: failedTests.length }) }}</h3>
          </div>
          <div class="table-responsive">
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
                <td><router-link :to="{ path: '/test-history', query: { test: test.test_name, suite: test.suite_name } }" class="test-link" :title="test.long_name || (test.suite_name ? test.suite_name + '.' + test.test_name : test.test_name)"><strong>{{ test.test_name }}</strong></router-link></td>
                <td class="text-muted text-sm">{{ test.suite_name }}</td>
                <td>{{ formatDuration(test.duration_seconds) }}</td>
                <td class="text-sm error-cell">{{ test.error_message || '-' }}</td>
              </tr>
            </tbody>
          </table>
          </div>
        </div>

        <!-- Missing Libraries -->
        <div v-if="hasMissingLibs" class="card mb-4 missing-libs-card">
          <div class="card-header missing-libs-header">
            <h3>{{ t('reportDetail.missingLibraries.title', { count: missingLibs.length }) }}</h3>
            <BaseButton
              v-if="missingLibEnvId && !allInstalled"
              variant="primary"
              size="sm"
              @click="installAllMissingLibs"
            >
              {{ t('reportDetail.missingLibraries.installAll') }}
            </BaseButton>
          </div>
          <div v-if="!missingLibEnvId" class="missing-libs-hint">
            <p class="text-muted">{{ t('reportDetail.missingLibraries.noEnvironment') }}</p>
          </div>
          <div v-else class="table-responsive">
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ t('reportDetail.missingLibraries.library') }}</th>
                  <th>{{ t('reportDetail.missingLibraries.package') }}</th>
                  <th>{{ t('reportDetail.missingLibraries.environment') }}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="lib in missingLibs" :key="lib.library_name">
                  <td><strong>{{ lib.library_name }}</strong></td>
                  <td class="text-muted text-sm">{{ lib.pypi_package }}</td>
                  <td class="text-muted text-sm">{{ missingLibEnvName }}</td>
                  <td class="text-right">
                    <BaseBadge v-if="lib.installStatus === 'installed'" status="passed" />
                    <BaseSpinner v-else-if="lib.installStatus === 'installing'" />
                    <span v-else-if="lib.installStatus === 'failed'" class="text-danger text-sm">{{ t('common.failed') }}</span>
                    <BaseButton
                      v-if="lib.installStatus === 'pending' || lib.installStatus === 'failed'"
                      variant="primary"
                      size="sm"
                      @click="installMissingLib(lib)"
                    >
                      {{ t('reportDetail.missingLibraries.install') }}
                    </BaseButton>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- All Tests -->
        <div class="card mb-4">
          <div class="card-header">
            <h3>{{ t('reportDetail.allTests', { count: reports.activeReport.test_results.length }) }}</h3>
          </div>
          <div class="table-responsive">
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
                <td><router-link :to="{ path: '/test-history', query: { test: test.test_name, suite: test.suite_name } }" class="test-link" :title="test.long_name || (test.suite_name ? test.suite_name + '.' + test.test_name : test.test_name)">{{ test.test_name }}</router-link></td>
                <td class="text-muted text-sm">{{ test.suite_name }}</td>
                <td>{{ formatDuration(test.duration_seconds) }}</td>
                <td class="text-sm text-muted">{{ test.tags || '-' }}</td>
              </tr>
            </tbody>
          </table>
          </div>
        </div>

        <!-- AI Failure Analysis -->
        <div v-if="hasFailures" class="card analysis-card">
          <div class="card-header analysis-header">
            <h3>{{ t('reportDetail.analysis.title') }}</h3>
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

              <!-- Story AI-2 — suggested patches with copy + auto-apply. -->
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
                <select v-model="verbosity" class="form-select" style="width: 160px; display: inline-block">
                  <option value="concise">{{ t('reportDetail.analysis.verbosity.concise') }}</option>
                  <option value="standard">{{ t('reportDetail.analysis.verbosity.standard') }}</option>
                  <option value="detailed">{{ t('reportDetail.analysis.verbosity.detailed') }}</option>
                </select>
              </label>
              <BaseButton variant="primary" @click="startAnalysis">
                {{ t('reportDetail.analysis.analyzeButton') }}
              </BaseButton>
            </div>
          </div>
        </div>

        <!-- Detailed Keyword Tree (formerly its own tab — folded into
             the summary so the deep view is one scroll away). -->
        <div class="card xml-view-card">
          <div class="card-header">
            <h3>{{ t('reportDetail.tabs.detailedReport') }}</h3>
          </div>
          <ReportXmlView :report-id="reportId" />
        </div>
      </div>

      <!-- HTML Report Tab -->
      <div v-show="activeTab === 'html'" class="tab-content">
        <div class="iframe-toolbar">
          <BaseButton variant="secondary" size="sm" @click="activeTab = 'summary'">
            &larr; {{ t('reportDetail.tabs.summary') }}
          </BaseButton>
          <BaseButton variant="ghost" size="sm" @click="reloadIframe">
            &#8635; {{ t('reportDetail.reloadReport') }}
          </BaseButton>
        </div>
        <div class="card html-report-card">
          <iframe
            :key="iframeKey"
            :src="htmlReportUrl"
            class="html-report-iframe"
            sandbox="allow-scripts allow-same-origin"
            referrerpolicy="no-referrer"
          ></iframe>
        </div>
      </div>

    </template>
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.zip-btn {
  white-space: nowrap;
}

.kpi-card { text-align: center; padding: 20px 16px; }
.kpi-value { font-size: 28px; font-weight: 700; }
.kpi-value.text-success { color: var(--color-success); }
.kpi-value.text-danger { color: var(--color-danger); }
.kpi-label { font-size: 12px; color: var(--color-text-muted); margin-top: 4px; text-transform: uppercase; }
.error-cell { max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--color-danger); }
.test-link { color: var(--color-text); text-decoration: none; }
.test-link:hover { color: var(--color-primary); }

/* Tabs */
.tab-nav {
  display: flex;
  gap: 0;
  border-bottom: 2px solid var(--color-border, #e2e8f0);
  margin-bottom: 20px;
}

.tab-btn {
  padding: 10px 20px;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
  cursor: pointer;
  font-size: 14px;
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
  min-height: 300px;
}

/* HTML Report toolbar */
.iframe-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

/* HTML Report iframe */
.html-report-card {
  padding: 0;
  overflow: hidden;
}

.html-report-iframe {
  width: 100%;
  height: calc(100vh - 250px);
  min-height: 500px;
  border: none;
  display: block;
}

/* XML View */
.xml-view-card {
  padding: 16px;
  max-height: calc(100vh - 250px);
  overflow-y: auto;
}

/* Missing Libraries Card */
.missing-libs-card {
  border-left: 4px solid var(--color-accent, #D4883E);
}

.missing-libs-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.missing-libs-header h3 {
  color: var(--color-accent, #D4883E);
}

.missing-libs-hint {
  padding: 12px 20px;
}

.text-right {
  text-align: right;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

/* AI Analysis Card */
.analysis-card {
  border-left: 4px solid var(--color-primary, #2D63B0);
}

.analysis-header h3 {
  color: var(--color-primary, #2D63B0);
}

.analysis-body {
  padding: 16px 20px;
}

.analysis-hint {
  padding: 12px 0;
}

.analysis-loading {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 0;
}

.analysis-error {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
}

.analysis-initial {
  padding: 8px 0;
}

.analysis-result {
  padding: 4px 0;
}

.analysis-content {
  line-height: 1.7;
  font-size: 14px;
}

.analysis-content :deep(h1),
.analysis-content :deep(h2),
.analysis-content :deep(h3),
.analysis-content :deep(h4) {
  margin-top: 16px;
  margin-bottom: 8px;
  font-weight: 600;
}

.analysis-content :deep(h2) { font-size: 18px; }
.analysis-content :deep(h3) { font-size: 16px; }
.analysis-content :deep(h4) { font-size: 14px; }

.analysis-content :deep(pre) {
  background: var(--color-bg, #f4f7fa);
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 6px;
  padding: 12px;
  overflow-x: auto;
  margin: 8px 0;
}

.analysis-content :deep(code) {
  font-family: 'Fira Code', 'Cascadia Code', monospace;
  font-size: 13px;
}

.analysis-content :deep(ul) {
  padding-left: 20px;
  margin: 8px 0;
}

.analysis-content :deep(li) {
  margin-bottom: 4px;
}

.analysis-content :deep(strong) {
  font-weight: 600;
}

.analysis-patches {
  margin: 16px 0 8px;
  padding: 12px 14px;
  background: #eff6ff;
  border: 1px solid #93c5fd;
  border-radius: 6px;
}

.analysis-patches__heading {
  margin: 0 0 4px;
  font-size: 14px;
  color: #1e3a8a;
}

.analysis-patches__hint {
  margin: 0 0 10px;
  font-size: 12px;
  color: #1e40af;
  font-style: italic;
}

.analysis-patch {
  background: white;
  border: 1px solid #c7d2fe;
  border-radius: 4px;
  padding: 8px 10px;
  margin-bottom: 8px;
}

.analysis-patch:last-child { margin-bottom: 0; }

.analysis-patch__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.analysis-patch__file {
  font-family: var(--font-mono, monospace);
  font-size: 12px;
  color: #1e3a8a;
  background: #e0e7ff;
  padding: 2px 6px;
  border-radius: 3px;
  overflow-wrap: anywhere;
}

.analysis-patch__copy {
  padding: 3px 10px;
  background: white;
  border: 1px solid #93c5fd;
  color: #1d4ed8;
  border-radius: 3px;
  cursor: pointer;
  font-size: 12px;
}

.analysis-patch__copy:hover {
  background: #1d4ed8;
  color: white;
}

.analysis-patch__diff {
  margin: 0;
  padding: 8px 10px;
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 3px;
  font-family: var(--font-mono, monospace);
  font-size: 12px;
  line-height: 1.45;
  overflow-x: auto;
  white-space: pre;
}

.analysis-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border, #e2e8f0);
}
</style>
