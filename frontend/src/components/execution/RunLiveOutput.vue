<script setup lang="ts">
/**
 * Live output of a pending/running run: the lines the backend sends on
 * /ws/runs/{id} (masked before they leave the server). Follows the tail
 * unless the user scrolled up.
 */
import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRunWebSocket } from '@/composables/useWebSocket'

const props = defineProps<{ runId: number; status: string }>()
const { t } = useI18n()

const active = computed(() => props.status === 'pending' || props.status === 'running')
const pane = ref<HTMLElement | null>(null)
const socket = shallowRef<ReturnType<typeof useRunWebSocket> | null>(null)
// Kept after the run ends, until another run is shown.
const lines = computed(() => socket.value?.outputLines.value ?? [])
let atBottom = true

// The socket stays open when the run ends: the last lines can arrive after
// the status change. It closes when another run is shown or on unmount.
watch(
  [() => props.runId, active],
  ([runId, isActive], old) => {
    const otherRun = !old || old[0] !== runId
    if (otherRun) {
      socket.value?.disconnect()
      socket.value = null
    }
    if (isActive && !socket.value) {
      socket.value = useRunWebSocket(runId)
      socket.value.connect()
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => socket.value?.disconnect())

function onScroll() {
  const el = pane.value
  if (el) atBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 4
}

watch(
  () => lines.value.length,
  async () => {
    if (!atBottom) return
    await nextTick()
    if (pane.value) pane.value.scrollTop = pane.value.scrollHeight
  },
)
</script>

<template>
  <div v-if="active || lines.length" class="run-live-output">
    <div class="run-live-output__title">{{ t('execution.liveOutput') }}</div>
    <pre ref="pane" class="run-live-output__pane" data-testid="run-live-output" @scroll="onScroll">{{ lines.join('\n') }}</pre>
  </div>
</template>

<style scoped>
.run-live-output {
  margin: 12px 0;
}
.run-live-output__title {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-muted);
  margin-bottom: 4px;
}
.run-live-output__pane {
  max-height: 320px;
  min-height: 60px;
  overflow: auto;
  margin: 0;
  padding: 8px 10px;
  background: var(--color-navy);
  color: #e6e6e6;
  border-radius: 4px;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
