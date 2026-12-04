<script setup lang="ts">
/**
 * A plan the assistant proposed: its steps in order, each with its state and
 * outcome. Approve plan runs the steps in order; an irreversible step waits
 * for its own Approve. Each step can be approved, declined (which ends the
 * plan) or, while pending, edited. The server enforces all of it.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import type { PendingAction } from '@/api/assistant.api'
import AssistantPendingAction from './AssistantPendingAction.vue'

const props = defineProps<{
  steps: PendingAction[]
  disabled?: boolean
  save: (step: PendingAction, values: Record<string, unknown>) => Promise<void>
}>()
const emit = defineEmits<{
  approvePlan: []
  approve: [step: PendingAction]
  decline: [step: PendingAction]
}>()
const { t } = useI18n()

const ordered = computed(() => [...props.steps].sort((a, b) => (a.step ?? 0) - (b.step ?? 0)))
/** Approve plan has something to accept: a pending step that is not irreversible. */
const approvable = computed(() =>
  props.steps.some((s) => s.state === 'pending' && s.classification !== 'irreversible'),
)
</script>

<template>
  <section class="plan" :aria-label="t('assistant.plan.title')" data-testid="assistant-plan">
    <p class="plan__title">{{ t('assistant.plan.title') }}</p>
    <ol class="plan__steps">
      <li v-for="s in ordered" :key="s.id" data-testid="assistant-plan-step">
        <AssistantPendingAction
          :action="s"
          :disabled="disabled"
          :save="(values) => save(s, values)"
          @approve="emit('approve', s)"
          @decline="emit('decline', s)"
        />
      </li>
    </ol>
    <BaseButton
      v-if="approvable"
      type="button"
      variant="primary"
      size="sm"
      :disabled="disabled"
      data-testid="assistant-plan-approve"
      @click="emit('approvePlan')"
    >
      {{ t('assistant.plan.approve') }}
    </BaseButton>
  </section>
</template>

<style scoped>
.plan {
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 8px;
  white-space: normal;
}
.plan__title {
  font-weight: 600;
  margin: 0;
}
.plan__steps {
  margin: 0 0 8px;
  padding-left: 20px;
}
</style>
