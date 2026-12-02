<script setup lang="ts">
/**
 * A conversation with the assistant on a page of its own (#103): the log at the
 * height of the window, the conversation's id in the address. The start page
 * opens it when the first message is sent or a recent conversation is chosen.
 */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import AssistantChat from '@/components/assistant/AssistantChat.vue'
import { useAssistant } from '@/composables/useAssistant'

const { t } = useI18n()
const route = useRoute()
const { current, init, open } = useAssistant()
const id = computed(() => Number(route.params.id))
const missing = ref(false)

onMounted(init) // the provider's name and the recent list, after a reload

watch(
  id,
  async (n) => {
    if (!Number.isInteger(n)) return // leaving the page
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
  height: calc(100dvh - var(--header-height));
}
.conversation-page .page-header {
  margin-bottom: 16px;
}
</style>
