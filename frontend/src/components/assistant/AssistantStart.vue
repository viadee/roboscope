<script setup lang="ts">
/**
 * Below the assistant's prompt on the start page: example wishes that fill
 * the prompt, and the user's recent conversations to reopen, rename or delete.
 */
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { getTestBuilding } from '@/api/assistant.api'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import { useAssistant } from '@/composables/useAssistant'
import { useToast } from '@/composables/useToast'

const { t } = useI18n()
const router = useRouter()
const toast = useToast()
const { conversations, busy, draft, rename, remove } = useAssistant()

// Curated examples of wishes the reading chat (C1) and the changing actions
// (C2) cover: runs and reports, projects, environments, starting a run; and,
// when the user may build tests (C3), building and repairing one.
const BASE = ['lastRunFailed', 'flakyTests', 'setUpProject', 'createEnvironment', 'startRun']
const building = ref(false)
const TILES = computed(() => (building.value ? [...BASE, 'buildTest', 'repairLastFailed'] : BASE))
onMounted(() => {
  getTestBuilding().then(
    (r) => (building.value = r.available),
    () => {}, // not offered: the server refuses the tools anyway
  )
})

function fill(text: string) {
  draft.value = text
  focus('assistant-input') // the prompt in AssistantChat
}

const renaming = ref<number | null>(null)
const title = ref('')

async function startRename(id: number, name: string) {
  renaming.value = id
  title.value = name
  await nextTick()
  document.getElementById(`conversation-title-${id}`)?.focus()
}

const focus = (id: string) => nextTick(() => document.getElementById(id)?.focus())

async function commitRename() {
  const id = renaming.value
  if (id === null) return // second call from the blur of the removed input
  renaming.value = null
  focus(`conversation-rename-${id}`)
  const text = title.value.trim()
  if (!text) return
  try {
    await rename(id, text)
  } catch {
    toast.error(t('common.error'), t('assistant.renameFailed'))
  }
}

function cancelRename() {
  const id = renaming.value
  renaming.value = null
  focus(`conversation-rename-${id}`)
}

async function confirmRemove(id: number, name: string) {
  if (!confirm(t('assistant.confirmDelete', { title: name || t('assistant.untitled') }))) return
  try {
    await remove(id)
    focus('assistant-input')
  } catch {
    toast.error(t('common.error'), t('assistant.deleteFailed'))
  }
}
</script>

<template>
  <section class="assistant-start">
    <h2 class="assistant-start__title">{{ t('assistant.examples') }}</h2>
    <ul class="assistant-start__tiles" data-testid="assistant-tiles">
      <li v-for="key in TILES" :key="key">
        <button type="button" class="assistant-start__tile" @click="fill(t(`assistant.tiles.${key}`))">
          {{ t(`assistant.tiles.${key}`) }}
        </button>
      </li>
    </ul>

    <template v-if="conversations.length">
      <h2 class="assistant-start__title">{{ t('assistant.recent') }}</h2>
      <ul class="assistant-start__recent" data-testid="assistant-recent">
        <li v-for="c in conversations" :key="c.id" class="assistant-start__row">
          <template v-if="renaming === c.id">
            <label :for="`conversation-title-${c.id}`" class="sr-only">{{ t('assistant.renameLabel') }}</label>
            <input
              :id="`conversation-title-${c.id}`"
              v-model="title"
              class="form-input"
              maxlength="200"
              :data-testid="`conversation-title-${c.id}`"
              @keydown.enter.prevent="commitRename"
              @keydown.esc.prevent="cancelRename"
              @blur="commitRename"
            />
          </template>
          <button
            v-else
            type="button"
            class="assistant-start__link"
            :disabled="busy"
            :data-testid="`conversation-open-${c.id}`"
            @click="router.push({ name: 'assistant-conversation', params: { id: c.id } })"
          >{{ c.title || t('assistant.untitled') }}</button>
          <BaseBadge
            v-if="c.repair_run_id"
            variant="info"
            :title="t('assistant.unattendedHelp')"
            :data-testid="`conversation-unattended-${c.id}`"
          >{{ t('assistant.unattended') }}</BaseBadge>
          <button
            :id="`conversation-rename-${c.id}`"
            type="button"
            class="assistant-start__action"
            :disabled="busy"
            :aria-label="`${t('assistant.rename')}: ${c.title || t('assistant.untitled')}`"
            :data-testid="`conversation-rename-${c.id}`"
            @click="startRename(c.id, c.title)"
          >
            {{ t('assistant.rename') }}
          </button>
          <button
            type="button"
            class="assistant-start__action"
            :disabled="busy"
            :aria-label="`${t('assistant.delete')}: ${c.title || t('assistant.untitled')}`"
            :data-testid="`conversation-delete-${c.id}`"
            @click="confirmRemove(c.id, c.title)"
          >
            {{ t('assistant.delete') }}
          </button>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.assistant-start {
  margin-bottom: 28px;
}
.assistant-start__title {
  font-size: 13px;
  font-weight: 600;
  margin: 0 0 8px;
  color: var(--color-text-muted, #5A6380);
}
.assistant-start__tiles {
  list-style: none;
  margin: 0 0 20px;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
.assistant-start__tile {
  width: 100%;
  height: 100%;
  padding: 12px 14px;
  text-align: left;
  font: inherit;
  font-size: 13px;
  line-height: 1.4;
  color: inherit;
  background: var(--color-bg-card, #fff);
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 10px;
  cursor: pointer;
}
.assistant-start__tile:hover {
  border-color: var(--color-primary, #2D63B0);
}
.assistant-start__tile:focus-visible,
.assistant-start__link:focus-visible,
.assistant-start__action:focus-visible {
  outline: 3px solid var(--color-primary, #2D63B0);
  outline-offset: 2px;
}
.assistant-start__recent {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.assistant-start__row {
  display: flex;
  align-items: center;
  gap: 12px;
}
.assistant-start__row .form-input {
  max-width: 360px;
}
.assistant-start__link,
.assistant-start__action {
  background: none;
  border: none;
  padding: 2px 0;
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}
.assistant-start__link {
  color: var(--color-primary, #2D63B0);
  text-align: left;
}
.assistant-start__action {
  font-size: 12px;
  color: var(--color-text-muted, #5A6380);
}
.assistant-start__action:hover {
  color: var(--color-navy, #1A2D50);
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
