<script setup lang="ts">
/**
 * A changing action the assistant proposed, in plain words with its values.
 * It runs only when the user approves it here; the server enforces that.
 * While pending, the user can edit its values; the server checks them and
 * runs exactly what is stored when it is approved.
 */
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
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

const ACCEPT_WORKSPACE = 'POST /workspaces/{conversation_id}/{repo_id}/accept'
const PUBLISH_WORKSPACE = 'POST /workspaces/{conversation_id}/{repo_id}/publish'
const RUN_WORKSPACE = 'POST /workspaces/{conversation_id}/{repo_id}/runs'
/** An accept, publish or run of the assistant's workspace: the diff it takes, loaded
 *  fresh, told apart from the one it was proposed for (the server refuses that one). */
const workspace = computed<{ block: Block; conversationId: number; expect: string } | null>(() => {
  const v = props.action.values
  return [ACCEPT_WORKSPACE, PUBLISH_WORKSPACE, RUN_WORKSPACE].includes(props.action.action) &&
    props.action.state === 'pending'
    ? {
        block: { kind: 'workspace', id: Number(v.repo_id) },
        conversationId: Number(v.conversation_id),
        expect: String(v.diff_sha256),
      }
    : null
})

/** Actions with a name in plain words; any other shows the summary from the
 *  API schema, with its API name. */
const NAMES: Record<string, string> = {
  'POST /runs': 'startRun',
  'POST /repos': 'addRepo',
  'POST /repos/{repo_id}/sync': 'syncRepo',
  'DELETE /repos/{repo_id}': 'deleteRepo',
  'POST /environments': 'createEnvironment',
  'POST /repos/{repo_id}/checkout': 'checkoutBranch',
  'POST /environments/{env_id}/packages': 'installPackage',
  'DELETE /environments/{env_id}/packages/{package_name}': 'uninstallPackage',
  'DELETE /environments/{env_id}': 'deleteEnvironment',
  'POST /schedules': 'createSchedule',
  'POST /webhooks/hooks': 'createWebhook',
  'POST /runs/{run_id}/cancel': 'cancelRun',
  'POST /runs/{run_id}/retry': 'retryRun',
  'POST /explorer/{repo_id}/file': 'createFile',
  'PUT /explorer/{repo_id}/file': 'saveFile',
  'DELETE /explorer/{repo_id}/file': 'deleteFile',
  'PUT /repos/{repo_id}/targets': 'replaceTargetMap',
  [ACCEPT_WORKSPACE]: 'acceptWorkspace',
  [RUN_WORKSPACE]: 'runWorkspace',
  'POST /sessions/{conversation_id}/{repo_id}': 'startSession',
  [PUBLISH_WORKSPACE]: 'publishWorkspace',
}

/** The pull request (or compare page) a publish answered with: the server builds it
 *  from the repository's own host; only an http(s) link is ever rendered. */
const link = computed(() => {
  const url = props.action.link
  return url && /^https?:\/\//i.test(url) ? url : null
})

/** Values that name an object: shown with its name, loaded with the user's own rights. */
const LOADERS: Record<string, (id: number) => Promise<{ name: string }>> = {
  repo_id: getRepo,
  repository_id: getRepo,
  env_id: getEnvironment,
  environment_id: getEnvironment,
}
const names = ref<Record<string, string>>({})

/** The values as they will be taken: a reference to an earlier step that has
 *  run is replaced by the value the server resolved (never by model text). */
const effective = computed<Record<string, unknown>>(() => ({
  ...props.action.values,
  ...(props.action.resolved ?? {}),
}))

// Again after an edit, so a changed id never shows the old object's name.
watch(
  effective,
  (values) => {
    names.value = {}
    for (const [name, value] of Object.entries(values)) {
      const load = LOADERS[name]
      if (load && Number.isInteger(value)) {
        load(value as number).then(
          (o) => {
            if (effective.value[name] === value) names.value = { ...names.value, [name]: o.name }
          },
          () => {}, // gone or not visible to this user: the id alone
        )
      }
    }
  },
  { immediate: true },
)

/** A session start names where it runs: the user's own browser is said in the title. */
const named = computed(() =>
  NAMES[props.action.action] === 'startSession' && props.action.values.runs_in === 'browser'
    ? 'startBrowserSession'
    : NAMES[props.action.action],
)
const title = computed(() =>
  named.value
    ? t(`assistant.action.names.${named.value}`)
    : props.action.summary || props.action.action,
)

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

/** A field in plain words; else its title from the API schema; else its name. */
const label = (name: string) =>
  te(`assistant.action.fields.${name}`)
    ? t(`assistant.action.fields.${name}`)
    : props.action.labels?.[name] || name

/** A plan step's value taken from an earlier step's result. */
function reference(value: unknown): { from_step: number; field: string } | null {
  return value && typeof value === 'object' && 'from_step' in value
    ? (value as { from_step: number; field: string })
    : null
}

const asText = (value: unknown) => (typeof value === 'string' ? value : JSON.stringify(value))

/** Longer than a line or over several: shown as a block, nested values indented. */
const SHORT = 80
const isLong = (value: unknown) => {
  const text = asText(value) ?? ''
  return text.length > SHORT || text.includes('\n')
}
const asBlock = (value: unknown) =>
  typeof value === 'string' ? value : JSON.stringify(value, null, 2)

/** An irreversible step whose target is not known yet: the earlier step it
 *  waits for (the server refuses its approval until then), else null. */
const waitsFor = computed<number | null>(() => {
  if (props.action.state !== 'pending' || props.action.classification !== 'irreversible') return null
  const open = Object.values(effective.value).map(reference).filter((r) => r !== null)
  return open.length ? Math.min(...open.map((r) => r.from_step)) : null
})

const values = computed(() =>
  Object.entries(effective.value).map(([name, value]) => {
    const from = reference(value)
    const long = !from && isLong(value)
    let text = from
      ? t('assistant.plan.fromStep', { step: from.from_step, field: from.field })
      : long
        ? asBlock(value)
        : asText(value)
    if (names.value[name]) text = `${text} (${names.value[name]})`
    return { name, label: label(name), value: text, long }
  }),
)

// --- editing ---------------------------------------------------------------
const editing = ref(false)
const draft = ref<Record<string, string>>({})
const editError = ref('')
const saving = ref(false)

function startEdit() {
  draft.value = Object.fromEntries(
    Object.entries(props.action.values).map(([k, v]) => [k, isLong(v) ? asBlock(v) : asText(v)]),
  )
  editError.value = ''
  editing.value = true
  nextTick(() => form.value?.querySelector<HTMLElement>('input, textarea')?.focus())
}

const form = ref<HTMLFormElement | null>(null)
const editButton = ref<InstanceType<typeof BaseButton> | null>(null)

function stopEdit() {
  editing.value = false
  nextTick(() => (editButton.value?.$el as HTMLElement | undefined)?.focus())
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
  <!-- Run without a click by autonomous building: one compact line, never a card that waits. -->
  <div
    v-if="action.automatic"
    class="pending-action pending-action--automatic"
    :class="`pending-action--${action.state}`"
    role="group"
    :aria-label="title"
    data-testid="assistant-action-automatic"
  >
    <p class="pending-action__title">
      {{ title }}
      <code v-if="!named" class="pending-action__api">{{ action.action }}</code>
    </p>
    <p class="pending-action__state" data-testid="assistant-action-state">
      {{ t('assistant.action.automatic') }} {{ t(`assistant.action.state.${stateKey}`) }}
    </p>
    <AssistantBlock v-if="operation" :key="`${action.id}-${action.state}`" :block="operation" />
    <details v-if="action.outcome" class="pending-action__outcome">
      <summary>{{ t('assistant.action.outcome') }}</summary>
      <pre>{{ action.outcome }}</pre>
    </details>
    <!-- A plan step waiting for the steps before it can still be stopped. -->
    <BaseButton
      v-if="action.state === 'accepted'"
      type="button"
      variant="secondary"
      size="sm"
      :disabled="disabled"
      @click="emit('decline')"
    >
      {{ t('assistant.action.decline') }}
    </BaseButton>
  </div>
  <div
    v-else
    class="pending-action"
    :class="`pending-action--${action.state}`"
    role="group"
    :aria-label="title"
    data-testid="assistant-action"
  >
    <p class="pending-action__title">
      {{ title }}
      <code v-if="!named" class="pending-action__api">{{ action.action }}</code>
      <span v-if="action.classification === 'irreversible'" class="pending-action__irreversible">
        {{ t('assistant.action.irreversible') }}
      </span>
    </p>
    <!-- The assistant never sets a webhook's secret (WITHHELD): say what that means. -->
    <p v-if="action.action === 'POST /webhooks/hooks'" class="pending-action__note">
      {{ t('assistant.action.unsignedWebhook') }}
    </p>
    <form v-if="editing" ref="form" class="pending-action__values" @submit.prevent="saveEdit">
      <template v-for="v in values" :key="v.name">
        <label :for="`action-${action.id}-${v.name}`">{{ v.label }}</label>
        <textarea
          v-if="v.long"
          :id="`action-${action.id}-${v.name}`"
          v-model="draft[v.name]"
          rows="6"
        />
        <input v-else :id="`action-${action.id}-${v.name}`" v-model="draft[v.name]" type="text" />
      </template>
      <p v-if="editError" class="pending-action__error" role="alert">{{ editError }}</p>
      <div class="pending-action__buttons">
        <BaseButton variant="primary" size="sm" type="submit" :disabled="saving || disabled">
          {{ t('assistant.action.save') }}
        </BaseButton>
        <BaseButton type="button" variant="secondary" size="sm" @click="stopEdit">
          {{ t('assistant.action.cancel') }}
        </BaseButton>
      </div>
    </form>
    <dl v-else-if="values.length" class="pending-action__values">
      <template v-for="v in values" :key="v.name">
        <dt>{{ v.label }}</dt>
        <dd>
          <pre v-if="v.long" class="pending-action__long">{{ v.value }}</pre>
          <template v-else>{{ v.value }}</template>
        </dd>
      </template>
    </dl>
    <p class="pending-action__state" data-testid="assistant-action-state">
      {{ t(`assistant.action.state.${stateKey}`) }}
    </p>
    <AssistantBlock
      v-if="workspace"
      :block="workspace.block"
      :conversation-id="workspace.conversationId"
      :expect="workspace.expect"
    />
    <!-- Keyed by state: loaded again, with the result, when the operation ends. -->
    <AssistantBlock v-if="operation" :key="`${action.id}-${action.state}`" :block="operation" />
    <p v-if="link" class="pending-action__state">
      <a :href="link" target="_blank" rel="noopener noreferrer" data-testid="assistant-action-link">
        {{ t('assistant.action.openLink') }}: {{ link }}
      </a>
    </p>
    <!-- Pending with a note: why autonomous building asks for this one after all. -->
    <p
      v-if="action.state === 'pending' && action.outcome"
      class="pending-action__note"
      data-testid="assistant-action-note"
    >
      {{ action.outcome }}
    </p>
    <details v-else-if="action.outcome" class="pending-action__outcome">
      <summary>{{ t('assistant.action.outcome') }}</summary>
      <pre>{{ action.outcome }}</pre>
    </details>
    <p v-if="waitsFor !== null" class="pending-action__note" data-testid="assistant-action-waits">
      {{ t('assistant.action.waitsForTarget', { step: waitsFor }) }}
    </p>
    <div v-if="action.state === 'pending' && !editing" class="pending-action__buttons">
      <BaseButton
        type="button"
        variant="primary"
        size="sm"
        :disabled="disabled || waitsFor !== null"
        @click="emit('approve')"
      >
        {{ t('assistant.action.approve') }}
      </BaseButton>
      <BaseButton
        type="button"
        variant="secondary"
        size="sm"
        :disabled="disabled"
        @click="emit('decline')"
      >
        {{ t('assistant.action.decline') }}
      </BaseButton>
      <BaseButton
        v-if="save && values.length"
        ref="editButton"
        type="button"
        variant="secondary"
        size="sm"
        :disabled="disabled"
        @click="startEdit"
      >
        {{ t('assistant.action.edit') }}
      </BaseButton>
    </div>
    <div v-else-if="action.state === 'accepted'" class="pending-action__buttons">
      <BaseButton
        type="button"
        variant="secondary"
        size="sm"
        :disabled="disabled"
        @click="emit('decline')"
      >
        {{ t('assistant.action.decline') }}
      </BaseButton>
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
.pending-action--automatic {
  padding: 6px 10px;
  border-style: dashed;
}
.pending-action--automatic .pending-action__title {
  margin-bottom: 2px;
  font-size: 13px;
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
.pending-action__note {
  margin: 0 0 6px;
  font-size: 13px;
  color: var(--color-text-muted, #5A6380);
}
.pending-action__values {
  display: grid;
  grid-template-columns: fit-content(40%) minmax(0, 1fr);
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
.pending-action__api {
  margin-left: 6px;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-text-muted, #5A6380);
  overflow-wrap: anywhere;
}
.pending-action__long {
  margin: 0;
  max-height: 160px;
  overflow: auto;
  font-size: 12px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.pending-action__values textarea {
  font: inherit;
  font-size: 12px;
  padding: 2px 6px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 4px;
  resize: vertical;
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
