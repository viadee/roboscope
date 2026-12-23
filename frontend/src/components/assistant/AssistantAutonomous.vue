<script setup lang="ts">
/**
 * Autonomous building of one conversation (ADR-0010): the switch while it is off,
 * a permanent notice with one-click "Switch off" while it is on. The server
 * decides whether it may be switched on and runs only its allow-list without a click.
 */
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth.store'
import { settingsLink } from '@/utils/settingsLayout'

const props = defineProps<{
  on: boolean
  /** The user may switch it on now; switching off is always offered. */
  available: boolean
  /** Rejects with the server's reason. */
  toggle: (on: boolean) => Promise<void>
  /** A change whose run passed goes into the project without a click (ADR-0011). */
  accept: boolean
  setAccept: (accept: boolean) => Promise<void>
}>()
const { t } = useI18n()
const auth = useAuthStore()
const failure = ref('')
const saving = ref(false)

const set = (on: boolean) => save(() => props.toggle(on))
async function setAccept(e: Event) {
  const box = e.target as HTMLInputElement
  await save(() => props.setAccept(box.checked))
  box.checked = props.accept // refused: show what holds
}
async function save(change: () => Promise<void>) {
  failure.value = ''
  saving.value = true
  try {
    await change()
  } catch (e) {
    failure.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div v-if="on" class="autonomous autonomous--on" role="status" data-testid="assistant-autonomous">
    <span>{{ t(accept ? 'assistant.autoAccept.on' : 'assistant.autonomous.on') }}</span>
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
    <label class="autonomous__accept" :title="t('assistant.autoAccept.help')">
      <input
        type="checkbox"
        :checked="accept"
        :disabled="saving"
        data-testid="assistant-auto-accept"
        @change="setAccept"
      />
      {{ t('assistant.autoAccept.label') }}
    </label>
    <span class="text-muted text-sm autonomous__help">{{ t('assistant.autoAccept.help') }}</span>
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
  <!-- Not available: an administrator can change that; everyone else sees nothing. -->
  <div v-else-if="auth.hasMinRole('admin')" class="autonomous" data-testid="assistant-autonomous-setup">
    <span class="text-muted text-sm">{{ t('assistant.autonomous.unavailable') }}</span>
    <RouterLink :to="settingsLink('features.assistantAutonomousBuilding')">
      {{ t('assistant.setup.go') }}
    </RouterLink>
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
.autonomous__help {
  font-weight: 400;
}
.autonomous__error {
  color: var(--color-danger, #c0392b);
  font-size: 13px;
  margin: 0 0 10px;
}
</style>
