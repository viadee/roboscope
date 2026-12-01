<script setup lang="ts">
/**
 * A changing action the assistant proposed, in plain words with its values.
 * It runs only when the user approves it here; the server enforces that.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { PendingAction } from '@/api/assistant.api'

const props = defineProps<{ action: PendingAction; disabled?: boolean }>()
const emit = defineEmits<{ approve: []; decline: [] }>()
const { t, te } = useI18n()

/** Actions with a name in plain words; any other shows its API name. */
const NAMES: Record<string, string> = { 'POST /runs': 'startRun' }

const title = computed(() => {
  const key = NAMES[props.action.action]
  return key ? t(`assistant.action.names.${key}`) : props.action.action
})

const values = computed(() =>
  Object.entries(props.action.values).map(([name, value]) => ({
    name,
    label: te(`assistant.action.fields.${name}`) ? t(`assistant.action.fields.${name}`) : name,
    value: typeof value === 'string' ? value : JSON.stringify(value),
  })),
)
</script>

<template>
  <div
    class="pending-action"
    :class="`pending-action--${action.state}`"
    role="group"
    :aria-label="title"
    data-testid="assistant-action"
  >
    <p class="pending-action__title">{{ title }}</p>
    <dl v-if="values.length" class="pending-action__values">
      <template v-for="v in values" :key="v.name">
        <dt>{{ v.label }}</dt>
        <dd>{{ v.value }}</dd>
      </template>
    </dl>
    <p class="pending-action__state" data-testid="assistant-action-state">
      {{ t(`assistant.action.state.${action.state}`) }}
    </p>
    <details v-if="action.outcome" class="pending-action__outcome">
      <summary>{{ t('assistant.action.outcome') }}</summary>
      <pre>{{ action.outcome }}</pre>
    </details>
    <div v-if="action.state === 'pending'" class="pending-action__buttons">
      <button
        type="button"
        class="btn btn-primary btn-sm"
        :disabled="disabled"
        @click="emit('approve')"
      >
        {{ t('assistant.action.approve') }}
      </button>
      <button
        type="button"
        class="btn btn-secondary btn-sm"
        :disabled="disabled"
        @click="emit('decline')"
      >
        {{ t('assistant.action.decline') }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.pending-action {
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-accent, #D4883E);
  border-radius: 8px;
  background: var(--color-bg-card, #fff);
  white-space: normal;
}
.pending-action--executed {
  border-color: var(--color-success, #2e7d32);
}
.pending-action--failed,
.pending-action--declined {
  border-color: var(--color-border, #e2e8f0);
}
.pending-action__title {
  font-weight: 600;
  margin: 0 0 6px;
}
.pending-action__values {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 2px 12px;
  margin: 0 0 6px;
  font-size: 13px;
}
.pending-action__values dt {
  color: var(--color-text-muted, #5A6380);
}
.pending-action__values dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.pending-action__state {
  margin: 0 0 6px;
  font-size: 13px;
}
.pending-action__outcome pre {
  max-height: 160px;
  overflow: auto;
  font-size: 12px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.pending-action__buttons {
  display: flex;
  gap: 8px;
}
</style>
