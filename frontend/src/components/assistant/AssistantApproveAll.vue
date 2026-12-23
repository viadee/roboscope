<script setup lang="ts">
/**
 * One click for everything that waits in the conversation (ADR-0011): shown when
 * more than one thing does. It names what cannot be undone, since it approves that too.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import type { PendingAction } from '@/api/assistant.api'

const props = defineProps<{ actions: PendingAction[]; disabled?: boolean }>()
const emit = defineEmits<{ approve: [] }>()
const { t } = useI18n()
const waiting = computed(() => props.actions.filter((a) => a.state === 'pending'))
const forever = computed(() => waiting.value.filter((a) => a.classification === 'irreversible').length)
</script>

<template>
  <div v-if="waiting.length > 1" class="approve-all" data-testid="assistant-approve-all">
    <BaseButton
      type="button"
      size="sm"
      :disabled="disabled"
      data-testid="assistant-approve-all-button"
      @click="emit('approve')"
    >
      {{ t('assistant.approveAll.button', { n: waiting.length }) }}
    </BaseButton>
    <span v-if="forever" class="approve-all__forever" data-testid="assistant-approve-all-irreversible">
      {{ t('assistant.approveAll.irreversible', { n: forever }) }}
    </span>
  </div>
</template>

<style scoped>
.approve-all {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 10px;
  font-size: 13px;
}
.approve-all__forever {
  color: var(--color-danger, #c0392b);
  font-weight: 600;
}
</style>
