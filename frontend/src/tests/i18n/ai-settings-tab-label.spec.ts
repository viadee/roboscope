/**
 * The generation went in #115; the AI settings tab now holds the
 * assistant usage, the keyword knowledge and the LLM providers.
 */
import { describe, it, expect } from 'vitest'
import en from '@/i18n/locales/en'
import de from '@/i18n/locales/de'
import fr from '@/i18n/locales/fr'
import es from '@/i18n/locales/es'
import zh from '@/i18n/locales/zh'

const locales = { en, de, fr, es, zh } as Record<string, any>

describe('AI settings tab label', () => {
  it.each(Object.keys(locales))('%s: tab and title no longer mention generation', (l) => {
    for (const s of [locales[l].ai.settingsTab, locales[l].ai.settingsTitle]) {
      expect(s).toBeTruthy()
      expect(s).not.toMatch(/generat|generier|génér|genera|生成/i)
    }
  })
})
