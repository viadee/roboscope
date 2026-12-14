<script setup lang="ts">
/**
 * Autonomous building of one conversation (ADR-0010): the switch while it is off,
 * a permanent notice with one-click "Switch off" while it is on. The server
 * decides whether it may be switched on and runs only its allow-list without a click.
 */
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'

const props = defineProps<{
  on: boolean
  /** The user may switch it on now; switching off is always offered. */
  available: boolean
  /** Rejects with the server's reason. */
  toggle: (on: boolean) => Promise<void>
}>()
const { t } = useI18n()
const failure = ref('')
const saving = ref(false)

async function set(on: boolean) {
  failure.value = ''
  saving.value = true
  try {
    await props.toggle(on)
  } catch (e) {
    failure.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div v-if="on" class="autonomous autonomous--on" role="status" data-testid="assistant-autonomous">
    <span>{{ t('assistant.autonomous.on') }}</span>
    <BaseButton
      type="button"
      variant="secondary"
      size="sm"
      :disabled="saving"
      data-testid="assistant-autonomous-off"
      @click="set(false)"
    >
      {{ t('assistant.autonomous.off') }}
    </BaseButton>
  </div>
  <div v-else-if="available" class="autonomous">
    <label>
      <input
        type="checkbox"
        :checked="false"
        :disabled="saving"
        data-testid="assistant-autonomous-switch"
        @change="set(true)"
      />
      {{ t('assistant.autonomous.label') }}
    </label>
    <span class="text-muted text-sm">{{ t('assistant.autonomous.help') }}</span>
  </div>
  <p v-if="failure" class="autonomous__error" role="alert">{{ failure }}</p>
</template>

<style scoped>
.autonomous {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 10px;
  font-size: 13px;
}
.autonomous--on {
  padding: 8px 12px;
  border: 1px solid var(--color-accent, #D4883E);
  border-radius: 8px;
  background: color-mix(in srgb, var(--color-accent, #D4883E) 12%, var(--color-bg-card, #fff));
  font-weight: 600;
}
.autonomous label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}
.autonomous__error {
  color: var(--color-danger, #c0392b);
  font-size: 13px;
  margin: 0 0 10px;
}
</style>
