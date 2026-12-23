/**
 * The Settings page's one ordered definition: which tab and group each setting
 * lives in, in which order, and the stable i18n id of its label and description.
 *
 * Order follows meaning, not key spelling: a feature switch first, then what
 * depends on it (its role floor, its limits), related numbers together,
 * dangerous or rarely used things last. A setting the backend seeds but this
 * file does not know lands in the "other" group at the end, sorted by key.
 *
 * i18n ids are camelCase (`settings.labels.<id>` / `settings.descriptions.<id>`)
 * so dotted keys like `features.packageManagement.role.install` do not nest
 * into vue-i18n paths.
 */

export type SettingsTab = 'general' | 'ai' | 'users' | 'tokens' | 'webhooks' | 'docker' | 'audit'

/** Tab order on the page. */
export const SETTINGS_TABS: SettingsTab[] = ['general', 'ai', 'users', 'tokens', 'webhooks', 'docker', 'audit']

export interface SettingsGroup {
  id: string
  tab: 'general' | 'ai'
  keys: string[]
}

export const SETTINGS_GROUPS: SettingsGroup[] = [
  { id: 'general', tab: 'general', keys: ['enable_notifications', 'log_level'] },
  { id: 'execution', tab: 'general', keys: ['default_runner', 'default_timeout'] },
  { id: 'git', tab: 'general', keys: ['git_sync_interval'] },
  { id: 'retention', tab: 'general', keys: ['report_retention_days', 'log_retention_days'] },
  { id: 'docker', tab: 'general', keys: ['docker_default_image', 'docker_memory_limit'] },
  {
    id: 'packageManagement',
    tab: 'general',
    keys: [
      'features.packageManagement',
      'features.packageManagement.role.install',
      'features.packageManagement.role.upgrade',
      'features.packageManagement.role.uninstall',
      'features.packageManagement.role.docker_build',
      'features.packageManagement.role.rfbrowser_init',
    ],
  },
  {
    id: 'signIn',
    tab: 'general',
    keys: [
      'admin_contact_email',
      'hide_local_login_form',
      'deprovision_retention_days',
      'sso_emergency_bypass',
      'sso_emergency_bypass_expires_at',
    ],
  },
  {
    // Code-loading levers: the most dangerous switches, last.
    id: 'advancedExecution',
    tab: 'general',
    keys: [
      'features.executionAdvancedArgs',
      'features.executionDataDriver',
      'features.executionPythonPath',
      'features.executionVariableFile',
      'features.executionPreRunModifierUserCode',
      'features.executionCustomListenerUserCode',
    ],
  },
  // The AI & Assistant tab: the switch, then (outside the groups) the
  // providers, then what the assistant may do, then its budgets, rf-mcp last.
  { id: 'assistant', tab: 'ai', keys: ['features.assistant', 'features.assistant.role'] },
  {
    id: 'assistantTestBuilding',
    tab: 'ai',
    keys: [
      'features.assistantTestBuilding',
      'features.assistantTestBuilding.role',
      'assistant_sessions_max',
      'assistant_session_idle_minutes',
      'features.assistantAutonomousBuilding',
      'features.assistantAutonomousBuilding.role',
      'features.assistantDesktop',
    ],
  },
  { id: 'assistantWebhooks', tab: 'ai', keys: ['features.assistantWebhooks', 'features.assistantWebhooks.role'] },
  {
    id: 'assistantRepair',
    tab: 'ai',
    keys: [
      'features.assistantUnattendedRepair',
      'assistant_repairs_per_repo_day',
      'assistant_repair_tokens',
      'assistant_repair_minutes',
    ],
  },
  {
    id: 'assistantLimits',
    tab: 'ai',
    keys: ['assistant_tokens_per_conversation', 'assistant_tokens_per_user_day', 'assistant_steps_per_answer'],
  },
  { id: 'rfMcp', tab: 'ai', keys: ['rf_mcp_auto_start', 'rf_mcp_environment_id', 'rf_mcp_port'] },
]

/** Setting key -> i18n id of its label and description. */
export const SETTING_IDS: Record<string, string> = {
  default_runner: 'defaultRunner',
  default_timeout: 'defaultTimeout',
  git_sync_interval: 'gitSyncInterval',
  report_retention_days: 'reportRetentionDays',
  log_retention_days: 'logRetentionDays',
  log_level: 'logLevel',
  enable_notifications: 'enableNotifications',
  docker_default_image: 'dockerDefaultImage',
  docker_memory_limit: 'dockerMemoryLimit',
  rf_mcp_auto_start: 'rfMcpAutoStart',
  rf_mcp_environment_id: 'rfMcpEnvironmentId',
  rf_mcp_port: 'rfMcpPort',
  sso_emergency_bypass: 'ssoEmergencyBypass',
  sso_emergency_bypass_expires_at: 'ssoEmergencyBypassExpiresAt',
  deprovision_retention_days: 'deprovisionRetentionDays',
  admin_contact_email: 'adminContactEmail',
  hide_local_login_form: 'hideLocalLoginForm',
  'features.packageManagement': 'packageManagement',
  'features.packageManagement.role.install': 'roleInstall',
  'features.packageManagement.role.uninstall': 'roleUninstall',
  'features.packageManagement.role.upgrade': 'roleUpgrade',
  'features.packageManagement.role.docker_build': 'roleDockerBuild',
  'features.packageManagement.role.rfbrowser_init': 'roleRfbrowserInit',
  'features.executionAdvancedArgs': 'execAdvancedArgs',
  'features.executionPreRunModifierUserCode': 'execPreRunModifierUserCode',
  'features.executionCustomListenerUserCode': 'execCustomListenerUserCode',
  'features.executionPythonPath': 'execPythonPath',
  'features.executionVariableFile': 'execVariableFile',
  'features.executionDataDriver': 'execDataDriver',
  'features.assistant': 'assistant',
  'features.assistant.role': 'assistantRole',
  'features.assistantWebhooks': 'assistantWebhooks',
  'features.assistantWebhooks.role': 'assistantWebhooksRole',
  'features.assistantTestBuilding': 'assistantTestBuilding',
  'features.assistantTestBuilding.role': 'assistantTestBuildingRole',
  'features.assistantAutonomousBuilding': 'assistantAutonomousBuilding',
  'features.assistantAutonomousBuilding.role': 'assistantAutonomousBuildingRole',
  'features.assistantDesktop': 'assistantDesktop',
  'features.assistantUnattendedRepair': 'assistantUnattendedRepair',
  assistant_repair_tokens: 'assistantRepairTokens',
  assistant_repairs_per_repo_day: 'assistantRepairsPerRepoDay',
  assistant_repair_minutes: 'assistantRepairMinutes',
  assistant_sessions_max: 'assistantSessionsMax',
  assistant_session_idle_minutes: 'assistantSessionIdleMinutes',
  assistant_tokens_per_conversation: 'assistantTokensPerConversation',
  assistant_tokens_per_user_day: 'assistantTokensPerUserDay',
  assistant_steps_per_answer: 'assistantStepsPerAnswer',
}

/** A readable label for a key nobody translated yet:
 *  `features.fooBar.role` -> "Foo bar role", `my_new-key` -> "My new key". */
export function humanizeKey(key: string): string {
  const words = key
    .replace(/^features\./, '')
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .split(/[._\-\s]+/)
    .filter(Boolean)
    .map((w) => w.toLowerCase())
  const text = words.join(' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** A feature switch (`features.<flag>`, not one of its sub-settings). */
export function isFeatureSwitch(key: string): boolean {
  return /^features\.[^.]+$/.test(key)
}

/** A minimum-role setting: rendered as a role picker. */
export function isRoleFloor(key: string): boolean {
  return key.startsWith('features.') && /\.role(\.|$)/.test(key)
}

/** ROBOSCOPE_FEATURE_<UPPER_SNAKE>, the environment override of a feature
 *  switch (mirrors `governance/flags.py::env_key`). */
export function featureEnvVar(key: string): string {
  const flag = key.replace(/^features\./, '')
  return 'ROBOSCOPE_FEATURE_' + flag.replace(/([A-Z])/g, '_$1').toUpperCase().replace(/^_/, '')
}

export interface LaidOutGroup<T> {
  id: string
  items: T[]
}

/** The groups of one tab, in order, each with its settings in order (a group
 *  may be empty: the AI tab hangs its own cards off group ids). Settings no
 *  group lists go to a trailing "other" group on the General tab, by key. */
export function layoutSettings<T extends { key: string }>(settings: T[], tab: 'general' | 'ai'): LaidOutGroup<T>[] {
  const byKey = new Map(settings.map((s) => [s.key, s]))
  const known = new Set(SETTINGS_GROUPS.flatMap((g) => g.keys))
  const groups: LaidOutGroup<T>[] = SETTINGS_GROUPS.filter((g) => g.tab === tab).map((g) => ({
    id: g.id,
    items: g.keys.map((k) => byKey.get(k)).filter((s): s is T => !!s),
  }))
  const other = settings.filter((s) => !known.has(s.key)).sort((a, b) => a.key.localeCompare(b.key))
  if (tab === 'general' && other.length) groups.push({ id: 'other', items: other })
  return groups
}

/** The route of a deep link into the settings, scrolled to and highlighting
 *  `focus`: a setting key, or `providers` for the AI provider list. */
export function settingsLink(focus: string): { path: string; query: { tab: SettingsTab; focus: string } } {
  const group = SETTINGS_GROUPS.find((g) => g.keys.includes(focus))
  const tab: SettingsTab = focus === 'providers' ? 'ai' : (group?.tab ?? 'general')
  return { path: '/settings', query: { tab, focus } }
}
