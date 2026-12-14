/**
 * The Settings page's labels and order. Reads the backend's seeded settings and
 * registered feature flags from source, so a new setting cannot ship showing
 * its raw key or landing in "Other settings".
 */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import en from '@/i18n/locales/en'
import de from '@/i18n/locales/de'
import fr from '@/i18n/locales/fr'
import es from '@/i18n/locales/es'
import {
  SETTINGS_GROUPS,
  SETTING_IDS,
  featureEnvVar,
  humanizeKey,
  isRoleFloor,
  layoutSettings,
  settingsLink,
} from '@/utils/settingsLayout'

// vitest runs in frontend/; the backend sits next to it.
const backend = (rel: string) => readFileSync(resolve(process.cwd(), '../backend/src', rel), 'utf8')

const seeded = [...backend('settings/service.py').matchAll(/"key":\s*"([^"]+)"/g)].map((m) => m[1])
const registry = backend('governance/flags.py')
const flagBlock = registry.slice(registry.indexOf('FEATURE_FLAGS: dict[str, bool] = {'), registry.indexOf('\n}\n'))
const flags = [...flagBlock.matchAll(/^\s*"(\w+)":\s*(True|False)/gm)].map((m) => `features.${m[1]}`)
const all = [...new Set([...seeded, ...flags])]

const locales = { en, de, fr, es } as Record<string, any>

describe('settings labels', () => {
  it('reads the backend lists', () => {
    expect(seeded.length).toBeGreaterThan(30)
    expect(flags).toContain('features.assistant')
    expect(flags).toContain('features.packageManagement')
  })

  it.each(Object.keys(locales))('%s: every seeded setting and feature flag has a label and a description', (l) => {
    const missing = all.filter((key) => {
      const id = SETTING_IDS[key]
      return !id || !locales[l].settings.labels[id] || !locales[l].settings.descriptions[id]
    })
    expect(missing).toEqual([])
  })

  it.each(Object.keys(locales))('%s: every group has a heading', (l) => {
    for (const g of [...SETTINGS_GROUPS.map((g) => g.id), 'other']) expect(locales[l].settings.groups[g]).toBeTruthy()
  })

  it('derives a readable label for a key nobody translated', () => {
    expect(humanizeKey('features.someNewThing.role')).toBe('Some new thing role')
    expect(humanizeKey('my_new-setting')).toBe('My new setting')
  })

  it('names the environment override of a feature switch like the backend', () => {
    expect(featureEnvVar('features.assistantTestBuilding')).toBe('ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING')
    expect(featureEnvVar('features.packageManagement')).toBe('ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT')
  })

  it('renders role floors as role pickers', () => {
    expect(isRoleFloor('features.assistant.role')).toBe(true)
    expect(isRoleFloor('features.packageManagement.role.install')).toBe(true)
    expect(isRoleFloor('features.assistant')).toBe(false)
    expect(isRoleFloor('default_runner')).toBe(false)
  })
})

describe('settings order', () => {
  const rows = (keys: string[]) => keys.map((key) => ({ key }))
  const flat = (tab: 'general' | 'ai') => layoutSettings(rows(all), tab).flatMap((g) => g.items.map((s) => s.key))

  it('places every seeded setting and flag in exactly one group, none in "other"', () => {
    const listed = SETTINGS_GROUPS.flatMap((g) => g.keys)
    expect(new Set(listed).size).toBe(listed.length)
    expect(all.filter((k) => !listed.includes(k))).toEqual([])
  })

  it('puts a feature switch first in its group, its role floor and limits under it', () => {
    const ai = flat('ai')
    expect(ai.slice(0, 2)).toEqual(['features.assistant', 'features.assistant.role'])
    expect(ai.indexOf('features.assistantTestBuilding.role')).toBe(ai.indexOf('features.assistantTestBuilding') + 1)
    expect(ai.indexOf('features.assistantWebhooks.role')).toBe(ai.indexOf('features.assistantWebhooks') + 1)
    const general = flat('general')
    expect(general.indexOf('features.packageManagement.role.install')).toBe(general.indexOf('features.packageManagement') + 1)
  })

  it('orders the groups of each tab by meaning, dangerous last', () => {
    expect(layoutSettings(rows(all), 'ai').map((g) => g.id)).toEqual([
      'assistant',
      'assistantTestBuilding',
      'assistantWebhooks',
      'assistantRepair',
      'assistantLimits',
      'rfMcp',
    ])
    const general = layoutSettings(rows(all), 'general').map((g) => g.id)
    expect(general[0]).toBe('general')
    expect(general.at(-1)).toBe('advancedExecution')
  })

  it('appends unknown settings at the end of General, sorted by key, whatever the input order', () => {
    const groups = layoutSettings(rows(['zeta_new', 'log_level', 'alpha_new', 'features.assistant']), 'general')
    expect(groups.at(-1)!.id).toBe('other')
    expect(groups.at(-1)!.items.map((s) => s.key)).toEqual(['alpha_new', 'zeta_new'])
    expect(groups.find((g) => g.id === 'general')!.items.map((s) => s.key)).toEqual(['log_level'])
    // The AI tab keeps its groups even when empty (its cards hang off them).
    expect(layoutSettings(rows(['zeta_new']), 'ai').every((g) => g.items.length === 0)).toBe(true)
  })
})

describe('settings deep link', () => {
  it('opens the tab of the setting', () => {
    expect(settingsLink('features.assistant')).toEqual({ path: '/settings', query: { tab: 'ai', focus: 'features.assistant' } })
    expect(settingsLink('providers').query.tab).toBe('ai')
    expect(settingsLink('log_level').query.tab).toBe('general')
  })
})
