/**
 * Pure helpers of RecordingLauncherView — kept out of the SFC so the unit
 * spec tests the real code.
 */

import type { RecordingTransport } from '@/types/recorder.types'

/** What the live view needs to know of the launch: the transport, and the program for a desktop one. */
export function stashLaunch(sessionId: number, transport: RecordingTransport, program = ''): void {
  sessionStorage.setItem(`recorder.transport.${sessionId}`, transport)
  if (program.trim()) sessionStorage.setItem(`recorder.program.${sessionId}`, program.trim())
}

export function stashedLaunch(sessionId: number): { transport: RecordingTransport; program?: string } {
  return {
    transport: (sessionStorage.getItem(`recorder.transport.${sessionId}`) as RecordingTransport | null)
      ?? 'web_playwright',
    program: sessionStorage.getItem(`recorder.program.${sessionId}`) ?? undefined,
  }
}

/** Scheme guard mirrored from the backend's `v2_start_browser`: http(s) only, empty = about:blank. */
export function isValidTargetUrl(raw: string): boolean {
  const v = raw.trim()
  return v === '' || v.startsWith('http://') || v.startsWith('https://')
}

/** Hand the trimmed target URL to the live view via sessionStorage; returns what was stashed. */
export function stashTargetUrl(sessionId: number, raw: string): string | null {
  const trimmed = raw.trim()
  if (!trimmed) return null
  sessionStorage.setItem(`recorder.url.${sessionId}`, trimmed)
  return trimmed
}
