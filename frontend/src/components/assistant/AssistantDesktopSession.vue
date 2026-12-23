<script setup lang="ts">
/**
 * The assistant drives a Windows program on this computer (ADR-0011): said as long as
 * the session lives, with a button that ends it at once. The mouse is the user's own.
 */
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import { getSession, stopSession, type SessionState } from '@/api/assistant.api'
import { extractErrorDetail } from '@/utils/errors'

/** `started`: the approved start it follows; a new one starts polling again. */
const props = defineProps<{ conversationId: number; started: number }>()
const { t } = useI18n()
const POLL_MS = 4000
const state = ref<SessionState | null>(null)
const failure = ref('')
let timer: ReturnType<typeof setTimeout> | undefined

async function poll() {
  clearTimeout(timer)
  try {
    state.value = await getSession(props.conversationId)
  } catch {
    state.value = null
  }
  if (state.value?.runs_in === 'desktop') timer = setTimeout(poll, POLL_MS)
}
async function end() {
  failure.value = ''
  try {
    await stopSession(props.conversationId)
  } catch (e) {
    failure.value = extractErrorDetail(e, t('assistant.failed'))
  }
  await poll()
}
watch(() => [props.conversationId, props.started], poll, { immediate: true })
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div
    v-if="state?.runs_in === 'desktop'"
    class="desktop-session"
    role="status"
    data-testid="assistant-desktop-session"
  >
    <span>{{ t('assistant.desktopSession.running', { target: state.target }) }}</span>
    <BaseButton type="button" variant="secondary" size="sm" data-testid="assistant-desktop-end" @click="end">
      {{ t('assistant.desktopSession.end') }}
    </BaseButton>
    <span v-if="failure" role="alert">{{ failure }}</span>
  </div>
</template>

<style scoped>
.desktop-session {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin: 0 0 12px;
  padding: 10px 14px;
  border-left: 4px solid var(--color-accent, #D4883E);
  border-radius: 8px;
  background: color-mix(in srgb, var(--color-accent, #D4883E) 10%, var(--color-bg-card, #fff));
  font-size: 14px;
}
</style>
