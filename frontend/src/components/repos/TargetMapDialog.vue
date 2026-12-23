<script setup lang="ts">
/**
 * The target map (`targets.toml`) of a repository as a form (#111). The server
 * validates the whole map with the harness's loader and writes it only when it
 * is valid; its reason is shown here. Secrets are environment variable NAMES:
 * no field here takes a secret value.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { getTargetMap, replaceTargetMap, type Target } from '@/api/repos.api'
import { useCanEdit } from '@/composables/useCanEdit'

const props = defineProps<{ modelValue: boolean; repoId: number }>()
const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()
const { t } = useI18n()
// Writes need EDITOR on this repository (#104), not the global role.
const { canEdit } = useCanEdit(computed(() => props.repoId))

/** A target as the form edits it: lists as one entry per line. */
interface Row {
  name: string
  technology: string
  access: string
  library: string
  addresses: string
  programs: string
  secrets: string
  writes: boolean
}

const rows = ref<Row[]>([])
const exists = ref(false)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
/** The map on disk could not be read: saving replaces its content. */
const broken = ref(false)
/** The file has comments the form cannot keep: saving drops them. */
const hasComments = ref(false)

const toRow = (name: string, x: Target): Row => ({
  name,
  technology: x.technology ?? '',
  access: x.access ?? '',
  library: x.library ?? '',
  addresses: (x.addresses ?? []).join('\n'),
  programs: (x.programs ?? []).join('\n'),
  secrets: (x.secrets ?? []).join('\n'),
  writes: x.writes ?? false,
})

const lines = (text: string) => text.split('\n').map((s) => s.trim()).filter(Boolean)

function toTarget(r: Row): Target {
  const x: Target = {}
  for (const k of ['technology', 'access', 'library'] as const) if (r[k].trim()) x[k] = r[k].trim()
  if (lines(r.addresses).length) x.addresses = lines(r.addresses)
  if (lines(r.programs).length) x.programs = lines(r.programs)
  if (lines(r.secrets).length) x.secrets = lines(r.secrets)
  if (r.writes) x.writes = true
  return x
}

/** The server's reason: the loader's sentence, or FastAPI's field errors. */
function reason(e: unknown): string {
  const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
      .join('\n')
  }
  return t('repos.targetMap.saveError')
}

async function load() {
  loading.value = true
  error.value = ''
  broken.value = false
  hasComments.value = false
  rows.value = []
  try {
    const map = await getTargetMap(props.repoId)
    exists.value = map.exists
    hasComments.value = !!map.has_comments
    rows.value = Object.entries(map.targets).map(([n, x]) => toRow(n, x))
  } catch (e) {
    error.value = reason(e) // a broken map: saving the form replaces it
    broken.value = true
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.modelValue, props.repoId],
  () => props.modelValue && load(),
  { immediate: true },
)

function add() {
  rows.value.push(toRow('', {}))
}

async function save() {
  const names = rows.value.map((r) => r.name.trim())
  const twice = names.find((n, i) => names.indexOf(n) !== i)
  if (twice !== undefined) {
    error.value = t('repos.targetMap.duplicate', { name: twice })
    return
  }
  if (broken.value && !window.confirm(t('repos.targetMap.replaceBroken'))) return
  if (hasComments.value && !window.confirm(t('repos.targetMap.dropsComments'))) return
  saving.value = true
  error.value = ''
  try {
    const map = await replaceTargetMap(
      props.repoId,
      Object.fromEntries(rows.value.map((r) => [r.name.trim(), toTarget(r)])),
    )
    exists.value = map.exists
    broken.value = false
    hasComments.value = false
    rows.value = Object.entries(map.targets).map(([n, x]) => toRow(n, x))
  } catch (e) {
    error.value = reason(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal
    :model-value="modelValue"
    :title="t('repos.targetMap.title')"
    size="lg"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div data-testid="target-map-form">
      <p class="text-sm text-muted">{{ t('repos.targetMap.intro') }}</p>
      <p class="text-sm tm-guard" data-testid="target-map-guard-note">{{ t('repos.targetMap.guardNote') }}</p>
      <p v-if="hasComments && canEdit" class="text-sm tm-guard" data-testid="target-map-comments-note">
        {{ t('repos.targetMap.commentsNote') }}
      </p>
      <p v-if="loading" class="text-muted">{{ t('common.loading') }}</p>
      <p v-else-if="!exists && !rows.length && !error" class="text-muted" data-testid="target-map-none">
        {{ t('repos.targetMap.none') }}
      </p>

      <fieldset
        v-for="(row, i) in rows"
        :key="i"
        class="tm-target"
        :disabled="!canEdit"
        data-testid="target-map-target"
      >
        <div class="tm-grid">
          <label class="form-group">
            <span class="form-label">{{ t('repos.targetMap.name') }}</span>
            <input v-model="row.name" class="form-input" data-testid="target-map-name" />
          </label>
          <label class="form-group">
            <span class="form-label">{{ t('repos.targetMap.technology') }}</span>
            <input v-model="row.technology" class="form-input" list="tm-technologies" data-testid="target-map-technology" />
          </label>
          <label class="form-group">
            <span class="form-label">{{ t('repos.targetMap.library') }}</span>
            <input v-model="row.library" class="form-input" data-testid="target-map-library" />
          </label>
          <label class="form-group">
            <span class="form-label">{{ t('repos.targetMap.access') }}</span>
            <input v-model="row.access" class="form-input" data-testid="target-map-access" />
          </label>
        </div>
        <label class="form-group">
          <span class="form-label">{{ t('repos.targetMap.addresses') }}</span>
          <textarea v-model="row.addresses" class="form-textarea" rows="3" data-testid="target-map-addresses" />
          <span class="text-sm text-muted">{{ t('repos.targetMap.addressesHint') }}</span>
        </label>
        <label class="form-group">
          <span class="form-label">{{ t('repos.targetMap.programs') }}</span>
          <textarea v-model="row.programs" class="form-textarea" rows="2" data-testid="target-map-programs" />
          <span class="text-sm text-muted">{{ t('repos.targetMap.programsHint') }}</span>
        </label>
        <label class="form-group">
          <span class="form-label">{{ t('repos.targetMap.secrets') }}</span>
          <textarea v-model="row.secrets" class="form-textarea" rows="2" data-testid="target-map-secrets" />
          <span class="text-sm text-muted">{{ t('repos.targetMap.secretsHint') }}</span>
        </label>
        <label class="tm-check">
          <input v-model="row.writes" type="checkbox" data-testid="target-map-writes" />
          {{ t('repos.targetMap.writes') }}
        </label>
        <BaseButton
          v-if="canEdit"
          variant="danger"
          size="sm"
          data-testid="target-map-remove"
          @click="rows.splice(i, 1)"
        >{{ t('repos.targetMap.remove') }}</BaseButton>
      </fieldset>
      <datalist id="tm-technologies">
        <option value="web" />
        <option value="database" />
        <option value="api" />
      </datalist>

      <p v-if="error" class="text-danger tm-error" role="alert" data-testid="target-map-error">{{ error }}</p>
    </div>

    <template #footer>
      <BaseButton v-if="canEdit" variant="secondary" data-testid="target-map-add" @click="add">
        {{ t('repos.targetMap.add') }}
      </BaseButton>
      <BaseButton variant="secondary" @click="emit('update:modelValue', false)">{{ t('common.close') }}</BaseButton>
      <BaseButton v-if="canEdit" :loading="saving" data-testid="target-map-save" @click="save">
        {{ t('common.save') }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<style scoped>
.tm-target {
  border: 1px solid var(--color-border);
  border-radius: 6px;
  padding: 12px;
  margin: 12px 0;
}
.tm-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0 12px;
}
.tm-check {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-bottom: 8px;
}
.tm-guard {
  border-left: 3px solid var(--color-accent);
  padding-left: 8px;
}
.tm-error {
  white-space: pre-line;
}
</style>
