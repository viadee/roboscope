<script setup lang="ts">
/**
 * A session of the conversation in the user's own browser (#117): while it waits
 * for a tab or runs in one, what the user does (attach a tab in the RoboScope
 * extension) and its state. Polled: the extension, not this page, attaches.
 */
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { getSession, type SessionState } from '@/api/assistant.api'

/** `started`: the approved start it follows; a new one starts polling again. */
const props = defineProps<{ conversationId: number; started: number }>()
const { t } = useI18n()
const POLL_MS = 4000
const state = ref<SessionState | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

async function poll() {
  clearTimeout(timer)
  try {
    state.value = await getSession(props.conversationId)
  } catch {
    state.value = null
  }
  if (state.value?.runs_in === 'browser') timer = setTimeout(poll, POLL_MS)
}
watch(() => [props.conversationId, props.started], poll, { immediate: true })
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <p
    v-if="state?.runs_in === 'browser' && (state.status === 'waiting' || state.status === 'attached')"
    class="browser-session"
    :class="`browser-session--${state.status}`"
    role="status"
    data-testid="assistant-browser-session"
    :data-status="state.status"
  >
    <strong>
      {{ t('assistant.browserSession.title') }} · {{ t(`assistant.browserSession.state.${state.status}`) }}
    </strong>
    {{ t(`assistant.browserSession.${state.status}`, { target: state.target }) }}
  </p>
</template>

<style scoped>
.browser-session {
  margin: 0 0 12px;
  padding: 10px 14px;
  border-left: 4px solid var(--color-accent, #D4883E);
  border-radius: 8px;
  background: color-mix(in srgb, var(--color-accent, #D4883E) 10%, var(--color-bg-card, #fff));
  font-size: 14px;
}
.browser-session strong {
  display: block;
}
</style>
