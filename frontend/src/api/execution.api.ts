import apiClient from './client'
import type { RunCreateRequest, ScheduleCreateRequest } from '@/types/api.types'
import type { ExecutionRun, RunListResponse, Schedule } from '@/types/domain.types'

export async function createRun(data: RunCreateRequest): Promise<ExecutionRun> {
  const response = await apiClient.post<ExecutionRun>('/runs', data)
  return response.data
}

export async function getRuns(params: {
  page?: number
  page_size?: number
  repository_id?: number
  status?: string
} = {}): Promise<RunListResponse> {
  const response = await apiClient.get<RunListResponse>('/runs', { params })
  return response.data
}

export async function getRun(id: number): Promise<ExecutionRun> {
  const response = await apiClient.get<ExecutionRun>(`/runs/${id}`)
  return response.data
}

/** One cause of the failure digest: the tests that failed the same way. */
export interface FailureCause {
  count: number
  tests: string[]
  source: string | null
  line: number | null
  chain: { name: string; args: string[] }[]
  inherited: string | null
  locator: string | null
  message: string[]
  screenshots: string[]
}

/** The harness's failure digest of a run (`roboscope failures --json`). */
export interface FailureDigest {
  tests: number
  failed: number
  skipped: number
  /** Path of log.html on the server, when there is one. */
  log: string | null
  errors: string[]
  causes: FailureCause[]
  omitted: { causes: number; tests: number; errors: number }
  /** Heal suggestions of the run (not shown in the digest block). */
  heals: unknown
}

export async function getRunFailures(id: number): Promise<FailureDigest> {
  const response = await apiClient.get<FailureDigest>(`/runs/${id}/failures`)
  return response.data
}

export interface PendingBuildInfo {
  environment_id: number
  environment_name: string
  status: string | null
  log_tail: string
}

export interface PendingActivity {
  status: string
  queue_position: number | null
  ahead_count: number
  active_build: PendingBuildInfo | null
  effective_runner_type: string | null
}

export async function getRunPendingActivity(id: number): Promise<PendingActivity> {
  const response = await apiClient.get<PendingActivity>(`/runs/${id}/pending-activity`)
  return response.data
}

export interface SelectorCandidateSnippet {
  strategy: string
  value: string
  quality_score: number | null
}

export interface SelectorHealthHit {
  raw_locator: string
  candidates: SelectorCandidateSnippet[]
}

export interface SelectorHealth {
  has_sidecar: boolean
  sidecar_path: string | null
  failed_locators: SelectorHealthHit[]
}

export async function getRunSelectorHealth(id: number): Promise<SelectorHealth> {
  const response = await apiClient.get<SelectorHealth>(`/runs/${id}/selector-health`)
  return response.data
}

// Story SH-2 — runtime heal report.

export type HealOutcome = 'confirmed' | 'suspect' | 'skipped' | 'unknown'

export interface HealAuditEntry {
  timestamp: string
  test_name: string
  keyword: string
  original_selector: string
  healed_selector: string
  confidence: number
  source: string
  outcome: HealOutcome
  /**
   * RECORDER-IDMAP — id of the recorded command this heal applied
   * to (resolved at audit-write time by the heal library via
   * sidecar lookup on `original_selector`). The matching .robot
   * line carries the same id as a `# rbs:<id>` trailing comment,
   * so the UI can link a heal entry to a step in the test source.
   * Null for legacy runs (no sidecar / pre-IDMAP recordings).
   */
  command_id: string | null
}

export interface HealReport {
  total_heals: number
  confirmed: number
  suspect: number
  entries: HealAuditEntry[]
}

export async function getRunHealReport(id: number): Promise<HealReport> {
  const response = await apiClient.get<HealReport>(`/runs/${id}/heal-report`)
  return response.data
}

export interface HealPatchApplyResponse {
  file_path: string
  line_number: number
  applied: boolean
  reason?: string | null
}

export async function applyHealPatch(
  runId: number,
  healIndex: number,
): Promise<HealPatchApplyResponse> {
  const response = await apiClient.post<HealPatchApplyResponse>(
    `/runs/${runId}/heal-report/${healIndex}/apply`,
  )
  return response.data
}

export async function cancelRun(id: number): Promise<ExecutionRun> {
  const response = await apiClient.post<ExecutionRun>(`/runs/${id}/cancel`)
  return response.data
}

export async function retryRun(id: number): Promise<ExecutionRun> {
  const response = await apiClient.post<ExecutionRun>(`/runs/${id}/retry`)
  return response.data
}

export async function getRunOutput(id: number, stream: 'stdout' | 'stderr' = 'stdout'): Promise<string> {
  const response = await apiClient.get(`/runs/${id}/output`, { params: { stream } })
  return response.data
}

export async function getRunReport(id: number): Promise<{ report_id: number | null }> {
  const response = await apiClient.get(`/runs/${id}/report`)
  return response.data
}

// Schedules

export async function getSchedules(): Promise<Schedule[]> {
  const response = await apiClient.get<Schedule[]>('/schedules')
  return response.data
}

export async function createSchedule(data: ScheduleCreateRequest): Promise<Schedule> {
  const response = await apiClient.post<Schedule>('/schedules', data)
  return response.data
}

export async function updateSchedule(id: number, data: Partial<Schedule>): Promise<Schedule> {
  const response = await apiClient.patch<Schedule>(`/schedules/${id}`, data)
  return response.data
}

export async function deleteSchedule(id: number): Promise<void> {
  await apiClient.delete(`/schedules/${id}`)
}

export async function cancelAllRuns(): Promise<{ cancelled: number }> {
  const response = await apiClient.post<{ cancelled: number }>('/runs/cancel-all')
  return response.data
}

// V14.1: start a run from a schedule right away (next_run_at unchanged).
export async function runScheduleNow(id: number): Promise<ExecutionRun> {
  const response = await apiClient.post<ExecutionRun>(`/schedules/${id}/run`)
  return response.data
}

export async function toggleSchedule(id: number): Promise<Schedule> {
  const response = await apiClient.post<Schedule>(`/schedules/${id}/toggle`)
  return response.data
}

// EXEC.10/11: curated execution modifiers + listeners (vendor + org) for
// the run-dialog picker. 'listener' added for EXEC.11 (registry.py's
// LiveProgressListener etc. — see execution/modifiers/registry.py).
export interface RunModifier {
  key: string
  kind: 'prerun' | 'prerebot' | 'listener'
  label: string
  tier: 'vendor' | 'org'
  description: string
  args_schema: Array<{ name: string; label?: string; required?: boolean }>
}

export async function getRunModifiers(): Promise<RunModifier[]> {
  const response = await apiClient.get<RunModifier[]>('/modifiers')
  return response.data
}
