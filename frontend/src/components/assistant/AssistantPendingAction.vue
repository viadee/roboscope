<script setup lang="ts">
/**
 * A changing action the assistant proposed, in plain words with its values.
 * It runs only when the user approves it here; the server enforces that.
 * While pending, the user can edit its values; the server checks them and
 * runs exactly what is stored when it is approved.
 */
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { PendingAction } from '@/api/assistant.api'
import { getRepo } from '@/api/repos.api'
import { getEnvironment } from '@/api/environments.api'
import AssistantBlock from './AssistantBlock.vue'
import type { Block, BlockKind } from './blocks'

const OPERATION_KINDS: BlockKind[] = ['run', 'environment', 'repo']

const props = defineProps<{
  action: PendingAction
  disabled?: boolean
  /** Stores edited values; rejects with the server's reason. */
  save?: (values: Record<string, unknown>) => Promise<void>
}>()
const emit = defineEmits<{ approve: []; decline: [] }>()
const { t, te } = useI18n()

/** Actions with a name in plain words; any other shows its API name. */
const NAMES: Record<string, string> = {
  'POST /runs': 'startRun',
  'POST /repos': 'addRepo',
  'POST /repos/{repo_id}/sync': 'syncRepo',
  'DELETE /repos/{repo_id}': 'deleteRepo',
  'POST /environments': 'createEnvironment',
}

/** Values that name an object: shown with its name, loaded with the user's own rights. */
const LOADERS: Record<string, (id: number) => Promise<{ name: string }>> = {
  repo_id: getRepo,
  repository_id: getRepo,
  env_id: getEnvironment,
  environment_id: getEnvironment,
}
const names = ref<Record<string, string>>({})

// Again after an edit, so a changed id never shows the old object's name.
watch(
  () => props.action.values,
  (values) => {
    names.value = {}
    for (const [name, value] of Object.entries(values)) {
      const load = LOADERS[name]
      if (load && Number.isInteger(value)) {
        load(value as number).then(
          (o) => {
            if (props.action.values[name] === value) names.value = { ...names.value, [name]: o.name }
          },
          () => {}, // gone or not visible to this user: the id alone
        )
      }
    }
  },
  { immediate: true },
)

const title = computed(() => {
  const key = NAMES[props.action.action]
  return key ? t(`assistant.action.names.${key}`) : props.action.action
})

/** The run, environment or repository the action started working on (#99). */
const operation = computed<Block | null>(() => {
  const [kind, id] = (props.action.operation ?? '').split(':')
  return kind && OPERATION_KINDS.includes(kind as BlockKind)
    ? { kind: kind as BlockKind, id: Number(id) }
    : null
})
/** A failed operation is not a refusal by the application. */
const stateKey = computed(() =>
  props.action.state === 'failed' && props.action.operation ? 'operationFailed' : props.action.state,
)

const label = (name: string) =>
  te(`assistant.action.fields.${name}`) ? t(`assistant.action.fields.${name}`) : name

/** A plan step's value taken from an earlier step's result. */
function reference(value: unknown): { from_step: number; field: string } | null {
  return value && typeof value === 'object' && 'from_step' in value
    ? (value as { from_step: number; field: string })
    : null
}

const asText = (value: unknown) => (typeof value === 'string' ? value : JSON.stringify(value))

const values = computed(() =>
  Object.entries(props.action.values).map(([name, value]) => {
    const from = reference(value)
    let text = from
      ? t('assistant.plan.fromStep', { step: from.from_step, field: from.field })
      : asText(value)
    if (names.value[name]) text = `${text} (${names.value[name]})`
    return { name, label: label(name), value: text }
  }),
)

// --- editing ---------------------------------------------------------------
const editing = ref(false)
const draft = ref<Record<string, string>>({})
const editError = ref('')
const saving = ref(false)

function startEdit() {
  draft.value = Object.fromEntries(
    Object.entries(props.action.values).map(([k, v]) => [k, asText(v)]),
  )
  editError.value = ''
  editing.value = true
  nextTick(() => form.value?.querySelector('input')?.focus())
}

const form = ref<HTMLFormElement | null>(null)
const editButton = ref<HTMLButtonElement | null>(null)

function stopEdit() {
  editing.value = false
  nextTick(() => editButton.value?.focus())
}

/** A value typed back: text stays text where it was text, anything else is JSON. */
function parsed(): Record<string, unknown> | null {
  const out: Record<string, unknown> = {}
  for (const [name, text] of Object.entries(draft.value)) {
    if (typeof props.action.values[name] === 'string') {
      out[name] = text
      continue
    }
    try {
      out[name] = JSON.parse(text)
    } catch {
      editError.value = t('assistant.action.invalidValue', { name: label(name) })
      return null
    }
  }
  return out
}

async function saveEdit() {
  const out = parsed()
  if (!out || !props.save) return
  saving.value = true
  try {
    await props.save(out)
    stopEdit()
  } catch (e) {
    editError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div
    class="pending-action"
    :class="`pending-action--${action.state}`"
    role="group"
    :aria-label="title"
    data-testid="assistant-action"
  >
    <p class="pending-action__title">
      {{ title }}
      <span v-if="action.classification === 'irreversible'" class="pending-action__irreversible">
        {{ t('assistant.action.irreversible') }}
      </span>
    </p>
    <form v-if="editing" ref="form" class="pending-action__values" @submit.prevent="saveEdit">
      <template v-for="v in values" :key="v.name">
        <label :for="`action-${action.id}-${v.name}`">{{ v.label }}</label>
        <input :id="`action-${action.id}-${v.name}`" v-model="draft[v.name]" type="text" />
      </template>
      <p v-if="editError" class="pending-action__error" role="alert">{{ editError }}</p>
      <div class="pending-action__buttons">
        <button type="submit" class="btn btn-primary btn-sm" :disabled="saving || disabled">
          {{ t('assistant.action.save') }}
        </button>
        <button type="button" class="btn btn-secondary btn-sm" @click="stopEdit">
          {{ t('assistant.action.cancel') }}
        </button>
      </div>
    </form>
    <dl v-else-if="values.length" class="pending-action__values">
      <template v-for="v in values" :key="v.name">
        <dt>{{ v.label }}</dt>
        <dd>{{ v.value }}</dd>
      </template>
    </dl>
    <p class="pending-action__state" data-testid="assistant-action-state">
      {{ t(`assistant.action.state.${stateKey}`) }}
    </p>
    <!-- Keyed by state: loaded again, with the result, when the operation ends. -->
    <AssistantBlock v-if="operation" :key="`${action.id}-${action.state}`" :block="operation" />
    <details v-if="action.outcome" class="pending-action__outcome">
      <summary>{{ t('assistant.action.outcome') }}</summary>
      <pre>{{ action.outcome }}</pre>
    </details>
    <div v-if="action.state === 'pending' && !editing" class="pending-action__buttons">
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
      <button
        v-if="save && values.length"
        ref="editButton"
        type="button"
        class="btn btn-secondary btn-sm"
        :disabled="disabled"
        @click="startEdit"
      >
        {{ t('assistant.action.edit') }}
      </button>
    </div>
    <div v-else-if="action.state === 'accepted'" class="pending-action__buttons">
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
.pending-action--declined,
.pending-action--skipped {
  border-color: var(--color-border, #e2e8f0);
}
.pending-action__title {
  font-weight: 600;
  margin: 0 0 6px;
}
.pending-action__irreversible {
  margin-left: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-danger, #c0392b);
}
.pending-action__values {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 2px 12px;
  margin: 0 0 6px;
  font-size: 13px;
}
.pending-action__values dt,
.pending-action__values label {
  color: var(--color-text-muted, #5A6380);
}
.pending-action__values dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.pending-action__values input {
  font: inherit;
  padding: 2px 6px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 4px;
}
.pending-action__values .pending-action__error,
.pending-action__values .pending-action__buttons {
  grid-column: 1 / -1;
}
.pending-action__error {
  color: var(--color-danger, #c0392b);
  margin: 0;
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
