<script setup lang="ts">
/**
 * The start page's card while the assistant is not ready. An administrator sees
 * the missing steps, each a deep link to the exact setting; anyone else is told
 * to ask an administrator. Dismissible per user (localStorage).
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import BaseButton from '@/components/ui/BaseButton.vue'
import type { AssistantSetup } from '@/composables/useAssistant'
import { settingsLink } from '@/utils/settingsLayout'

const props = defineProps<{ setup: AssistantSetup; isAdmin: boolean; userId: number | string }>()

const { t } = useI18n()
const router = useRouter()

const storageKey = computed(() => `roboscope_assistant_setup_dismissed_${props.userId}`)
function readDismissed(): boolean {
  try {
    return localStorage.getItem(storageKey.value) === 'true'
  } catch {
    return false
  }
}
const dismissed = ref(readDismissed())
function dismiss() {
  dismissed.value = true
  try {
    localStorage.setItem(storageKey.value, 'true')
  } catch {
    /* private mode: hidden for this visit only */
  }
}

const steps = computed(() => [
  { id: 'enable', done: props.setup.enabled, focus: 'features.assistant' },
  { id: 'provider', done: props.setup.hasProvider, focus: 'providers' },
  { id: 'optIn', done: props.setup.optedIn, focus: 'providers' },
])
</script>

<template>
  <section
    v-if="!dismissed"
    class="assistant-setup"
    aria-labelledby="assistant-setup-title"
    data-testid="assistant-setup"
  >
    <h2 id="assistant-setup-title">{{ t('assistant.setup.title') }}</h2>
    <template v-if="isAdmin">
      <p class="text-muted">{{ t('assistant.setup.introAdmin') }}</p>
      <ol class="assistant-setup__steps">
        <li
          v-for="(step, i) in steps"
          :key="step.id"
          :class="{ done: step.done }"
          :data-testid="`assistant-setup-step-${step.id}`"
          :data-done="step.done"
        >
          <span class="assistant-setup__mark" aria-hidden="true">{{ step.done ? '✓' : i + 1 }}</span>
          <span class="assistant-setup__text">
            {{ t(`assistant.setup.steps.${step.id}`) }}
            <span class="sr-only">({{ step.done ? t('assistant.setup.done') : t('assistant.setup.open') }})</span>
          </span>
          <BaseButton
            size="sm"
            :variant="step.done ? 'ghost' : 'primary'"
            :data-testid="`assistant-setup-go-${step.id}`"
            @click="router.push(settingsLink(step.focus))"
          >
            {{ step.done ? t('assistant.setup.review') : t('assistant.setup.go') }}
          </BaseButton>
        </li>
      </ol>
    </template>
    <p v-else class="text-muted">{{ t('assistant.setup.askAdmin') }}</p>
    <BaseButton variant="ghost" size="sm" data-testid="assistant-setup-dismiss" @click="dismiss">
      {{ t('assistant.setup.dismiss') }}
    </BaseButton>
  </section>
</template>

<style scoped>
.assistant-setup {
  margin-bottom: 24px;
  padding: 16px 20px;
  border: 1px solid var(--color-border);
  border-left: 4px solid var(--color-accent);
  border-radius: var(--radius-sm);
  background: var(--color-bg-card);
}
.assistant-setup h2 {
  font-size: 17px;
  margin: 0 0 4px;
}
.assistant-setup p {
  margin: 0 0 12px;
  font-size: 14px;
}
.assistant-setup__steps {
  list-style: none;
  margin: 0 0 12px;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.assistant-setup__steps li {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 14px;
}
.assistant-setup__text {
  flex: 1;
}
.assistant-setup__mark {
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  border: 2px solid var(--color-primary);
  color: var(--color-primary);
}
.assistant-setup__steps li.done .assistant-setup__mark {
  background: var(--color-success);
  border-color: var(--color-success);
  color: #fff;
}
.assistant-setup__steps li.done .assistant-setup__text {
  color: var(--color-text-muted);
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
