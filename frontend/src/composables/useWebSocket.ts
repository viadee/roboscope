import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useExecutionStore } from '@/stores/execution.store'
import { useEnvironmentsStore } from '@/stores/environments.store'
import { useRecorderStore } from '@/stores/recorder.store'
import { useUiStore } from '@/stores/ui.store'
import { useDebugStore } from '@/stores/debug.store'
import { useAssistant } from '@/composables/useAssistant'

export function useWebSocket() {
  const connected = ref(false)
  let ws: WebSocket | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  // Capture composables during setup (must not be called inside callbacks)
  const { t } = useI18n()
  const execution = useExecutionStore()
  const envStore = useEnvironmentsStore()
  const recorder = useRecorderStore()
  const ui = useUiStore()
  const debug = useDebugStore()
  const assistant = useAssistant()

  function connect() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const token = localStorage.getItem('access_token') || ''
    ws = new WebSocket(`${protocol}//${host}/ws/notifications?token=${encodeURIComponent(token)}`)

    ws.onopen = () => {
      connected.value = true
      startPing()
    }

    ws.onmessage = (event) => {
      if (typeof event.data !== 'string' || event.data === 'pong') return
      let data: any
      try {
        data = JSON.parse(event.data)
      } catch {
        return // ignore non-JSON messages
      }
      handleMessage(data)
    }

    ws.onclose = () => {
      connected.value = false
      reconnectTimer = setTimeout(connect, 3000)
    }

    ws.onerror = () => {
      ws?.close()
    }
  }

  function disconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    if (pingTimer) clearInterval(pingTimer)
    ws?.close()
    ws = null
    connected.value = false
  }

  let pingTimer: ReturnType<typeof setInterval> | null = null

  function startPing() {
    if (pingTimer) clearInterval(pingTimer)
    pingTimer = setInterval(() => {
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send('ping')
      }
    }, 30000)
  }

  function handleMessage(data: any) {
    switch (data.type) {
      case 'run_status_changed':
        execution.updateRunFromWs(data.run_id, data.status)
        if (data.status === 'passed') {
          ui.success(t('websocket.runPassed'), t('websocket.runPassedMsg', { id: data.run_id }))
          ui.sendBrowserNotification(
            t('websocket.runPassed'),
            t('websocket.runPassedMsg', { id: data.run_id }),
            `run-${data.run_id}`,
          )
        } else if (data.status === 'failed') {
          ui.warning(t('websocket.runFailed'), t('websocket.runFailedMsg', { id: data.run_id }))
          ui.sendBrowserNotification(
            t('websocket.runFailed'),
            t('websocket.runFailedMsg', { id: data.run_id }),
            `run-${data.run_id}`,
          )
        } else if (data.status === 'error') {
          ui.error(t('websocket.runError'), t('websocket.runErrorMsg', { id: data.run_id }))
          ui.sendBrowserNotification(
            t('websocket.runError'),
            t('websocket.runErrorMsg', { id: data.run_id }),
            `run-${data.run_id}`,
          )
        }
        break

      case 'package_status_changed': {
        envStore.updatePackageFromWs(data.environment_id, data.package_name, data.status, data)
        if (data.status === 'installed') {
          ui.success(t('environments.toasts.pkgInstalled'), t('environments.toasts.pkgInstalledMsg', { name: data.package_name }))
        } else if (data.status === 'failed') {
          ui.error(t('environments.toasts.installFailed'), data.error || t('environments.toasts.installFailedGeneric'))
        }
        break
      }

      case 'assistant_conversation':
        assistant.changed(data.conversation_id, data.state)
        break

      case 'repair_finished': // an unattended repair of the user's ended (#119)
        ui.info(t('assistant.repairFinished'), t(`assistant.repairOutcome.${data.outcome}`))
        break

      case 'docker_build_log':
        envStore.appendBuildLog(data.environment_id, data.line, data.done)
        break

      case 'recording_status_changed':
        recorder.handleRecordingStatusChanged(data.recording_id, data.status)
        if (data.status === 'completed') {
          ui.success(t('recorder.completed'), t('recorder.completedMsg'))
        } else if (data.status === 'failed') {
          ui.error(t('recorder.failed'), t('recorder.failedMsg'))
        }
        break

      case 'recording_event':
        recorder.handleRecordingEvent(data.recording_id, data.event)
        break

      case 'notification':
        ui.addToast(data.title, data.message, data.level || 'info')
        break

      case 'debug_event':
        // DEBUG-2: forward to the debug store; topic-routing happens
        // inside `handleWsEvent` (it's a no-op for non-matching session ids).
        debug.handleWsEvent({ topic: data.topic, kind: data.kind, body: data.body || {} })
        break
    }
  }

  return { connected, connect, disconnect }
}

export function useRunWebSocket(runId: number) {
  const outputLines = ref<string[]>([])
  const connected = ref(false)
  let ws: WebSocket | null = null

  function connect() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const token = localStorage.getItem('access_token') || ''
    ws = new WebSocket(`${protocol}//${host}/ws/runs/${runId}?token=${encodeURIComponent(token)}`)

    ws.onopen = () => {
      connected.value = true
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'run_output') {
          outputLines.value.push(data.line)
        }
      } catch {
        // ignore
      }
    }

    ws.onclose = () => {
      connected.value = false
    }
  }

  function disconnect() {
    ws?.close()
    ws = null
    connected.value = false
  }

  return { outputLines, connected, connect, disconnect }
}
