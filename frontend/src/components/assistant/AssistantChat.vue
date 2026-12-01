<script setup lang="ts">
/**
 * The assistant's prompt on the start page: the open conversation, the
 * prompt, and the user's recent conversations to reopen.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAssistant } from '@/composables/useAssistant'

const { t } = useI18n()
const { conversations, current, streamState, error, open, startNew, send } = useAssistant()

const draft = ref('')
const busy = computed(() => streamState.value === 'connecting' || streamState.value === 'live')

async function submit() {
  const text = draft.value.trim()
  if (!text || busy.value) return
  draft.value = ''
  await send(text)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    submit()
  }
}
</script>

<template>
  <section class="assistant" :aria-label="t('assistant.title')" data-testid="assistant-chat">
    <div v-if="current?.messages.length" class="assistant__log" role="log" aria-live="polite">
      <div
        v-for="(m, i) in current.messages"
        :key="m.id ?? `local-${i}`"
        class="assistant__msg"
        :class="`assistant__msg--${m.role}`"
      >
        <span class="sr-only">{{ m.role === 'user' ? t('assistant.you') : t('assistant.title') }}:</span>
        {{ m.content }}
      </div>
    </div>
    <p v-if="streamState === 'connecting'" class="text-muted text-sm" role="status">
      {{ t('assistant.connecting') }}
    </p>
    <p v-if="streamState === 'error'" class="assistant__error" role="alert">
      {{ error || t('assistant.failed') }}
    </p>

    <form class="assistant__prompt" @submit.prevent="submit">
      <label for="assistant-input" class="sr-only">{{ t('assistant.promptLabel') }}</label>
      <textarea
        id="assistant-input"
        v-model="draft"
        rows="2"
        :placeholder="t('assistant.placeholder')"
        @keydown="onKeydown"
      />
      <button type="submit" class="btn btn-primary" :disabled="busy || !draft.trim()">
        {{ t('assistant.send') }}
      </button>
    </form>

    <div v-if="conversations.length" class="assistant__recent">
      <h2 class="assistant__recent-title">{{ t('assistant.recent') }}</h2>
      <ul>
        <li v-if="current">
          <button type="button" class="btn-link" :disabled="busy" @click="startNew">
            {{ t('assistant.newConversation') }}
          </button>
        </li>
        <li v-for="c in conversations" :key="c.id">
          <button
            type="button"
            class="btn-link"
            :disabled="busy"
            :aria-current="current?.id === c.id ? 'true' : undefined"
            @click="open(c.id)"
          >
            {{ c.title || t('assistant.untitled') }}
          </button>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.assistant {
  margin-bottom: 28px;
  padding: 20px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 12px;
  background: var(--color-bg-card, #fff);
}
.assistant__log {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
  margin-bottom: 12px;
}
.assistant__msg {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 10px;
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.5;
}
.assistant__msg--user {
  align-self: flex-end;
  background: color-mix(in srgb, var(--color-primary, #2D63B0) 12%, var(--color-bg-card, #fff));
}
.assistant__msg--assistant {
  align-self: flex-start;
  background: var(--color-bg, #f5f7fb);
}
.assistant__prompt {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}
.assistant__prompt textarea {
  flex: 1;
  resize: vertical;
  padding: 10px 12px;
  font: inherit;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 8px;
}
.assistant__error {
  color: var(--color-danger, #c0392b);
  font-size: 13px;
}
.assistant__recent {
  margin-top: 16px;
}
.assistant__recent-title {
  font-size: 13px;
  font-weight: 600;
  margin: 0 0 6px;
  color: var(--color-text-muted, #5A6380);
}
.assistant__recent ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
}
.btn-link {
  background: none;
  border: none;
  padding: 0;
  font: inherit;
  font-size: 13px;
  color: var(--color-primary, #2D63B0);
  cursor: pointer;
}
.btn-link[aria-current='true'] {
  font-weight: 700;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
