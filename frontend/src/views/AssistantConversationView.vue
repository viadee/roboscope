<script setup lang="ts">
/**
 * A conversation with the assistant on a page of its own (#103): the log at the
 * height of the window, the conversation's id in the address. The start page
 * opens it when the first message is sent or a recent conversation is chosen.
 */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AssistantChat from '@/components/assistant/AssistantChat.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import { useAssistant } from '@/composables/useAssistant'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { current, busy, init, open } = useAssistant()
const id = computed(() => Number(route.params.id))
const missing = ref(false)

onMounted(init) // the provider's name and the recent list, after a reload

watch(
  id,
  async (n) => {
    if (!Number.isInteger(n)) return // leaving the page
    // ponytail: while an answer streams, the page stays on its conversation (the
    // recent list is disabled then too); a second stream needs per-conversation state.
    if (busy.value && current.value && current.value.id !== n) {
      router.replace({ name: 'assistant-conversation', params: { id: current.value.id } })
      return
    }
    missing.value = false
    // Arriving from the start page mid-answer: the stream goes on, no reload.
    if (current.value?.id !== n) {
      try {
        await open(n)
      } catch {
        missing.value = true
        return
      }
    }
    await nextTick()
    document.getElementById('assistant-input')?.focus()
  },
  { immediate: true },
)
</script>

<template>
  <div class="page-content conversation-page">
    <p v-if="missing" role="alert" data-testid="assistant-missing">
      {{ t('assistant.missing') }}
      <RouterLink to="/dashboard">{{ t('assistant.newConversation') }}</RouterLink>
    </p>
    <template v-else-if="current?.id === id">
      <div class="page-header">
        <h1>{{ current.title || t('assistant.untitled') }}</h1>
        <BaseBadge
          v-if="current.repair_run_id"
          variant="info"
          :title="t('assistant.unattendedHelp')"
          data-testid="assistant-unattended"
        >{{ t('assistant.unattended') }}</BaseBadge>
        <RouterLink to="/dashboard" data-testid="assistant-new">{{ t('assistant.newConversation') }}</RouterLink>
      </div>
      <AssistantChat page />
    </template>
  </div>
</template>

<style scoped>
.conversation-page {
  display: flex;
  flex-direction: column;
  /* ponytail: 41px is the layout's one-line footer, so the prompt stays in view;
     a footer that wraps (narrow screens) scrolls the page by its extra lines. */
  height: calc(100dvh - var(--header-height) - 41px);
}
.conversation-page .page-header {
  margin-bottom: 16px;
}
</style>
