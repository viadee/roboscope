<script setup lang="ts">
/**
 * One building block in the conversation: the object an action was about,
 * loaded with the user's own rights when the block is shown (its state at that
 * moment, not when the assistant asked) and linked into its view. A deleted
 * object, or one the user may no longer see, is said so instead.
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import FailureDigest from '@/components/execution/FailureDigest.vue'
import { getRun, getRunFailures, type FailureDigest as Digest } from '@/api/execution.api'
import { getRepo } from '@/api/repos.api'
import { getEnvironment } from '@/api/environments.api'
import { discardWorkspace, getScreenshot, getWorkspace, type WorkspaceState } from '@/api/assistant.api'
import BaseButton from '@/components/ui/BaseButton.vue'
import { formatDuration } from '@/utils/formatDuration'
import { extractErrorStatus } from '@/utils/errors'
import type { Environment, ExecutionRun, Repository } from '@/types/domain.types'
import type { Block } from './blocks'

const props = defineProps<{
  block: Block
  /** A workspace or screenshot block: the conversation it belongs to. */
  conversationId?: number
  /** A workspace block on an accept's card: the digest of the diff proposed. */
  expect?: string
}>()
const { t } = useI18n()

const run = ref<ExecutionRun | null>(null)
const repo = ref<Repository | null>(null)
const env = ref<Environment | null>(null)
const workspace = ref<WorkspaceState | null>(null)
/** A screenshot block: the image, as an object URL of the loaded file. */
const image = ref<string | null>(null)
const digest = ref<Digest | null>(null)
/** Why the digest of a failed run could not be loaded: 'gone' (no output.xml), 'denied', 'failed'. */
const digestState = ref<'gone' | 'denied' | 'failed' | null>(null)
const state = ref<'loading' | 'ok' | 'gone' | 'denied' | 'failed'>('loading')

const FAILED = ['failed', 'error', 'timeout']

function refusal(e: unknown): 'gone' | 'denied' | 'failed' {
  const status = extractErrorStatus(e)
  return status === 404 ? 'gone' : status === 403 ? 'denied' : 'failed'
}

onMounted(async () => {
  const { kind } = props.block
  const id = Number(props.block.id)
  try {
    if (kind === 'run') run.value = await getRun(id)
    else if (kind === 'repo') repo.value = await getRepo(id)
    else if (kind === 'workspace') workspace.value = await getWorkspace(props.conversationId!, id)
    else if (kind === 'screenshot')
      image.value = URL.createObjectURL(await getScreenshot(props.conversationId!, String(props.block.id)))
    else env.value = await getEnvironment(id)
    state.value = 'ok'
  } catch (e) {
    state.value = refusal(e)
    return
  }
  if (run.value && FAILED.includes(run.value.status)) {
    try {
      digest.value = await getRunFailures(id)
    } catch (e) {
      digestState.value = refusal(e)
    }
  }
})

onUnmounted(() => {
  if (image.value) URL.revokeObjectURL(image.value)
})

/** The diff's lines, each marked as added, removed or context: shown as text. */
const diffLines = computed(() =>
  (workspace.value?.diff ?? '').split('\n').map((text) => ({
    text,
    kind: /^(\+\+\+|---) /.test(text) ? 'file' : text[0] === '+' ? 'add' : text[0] === '-' ? 'del' : '',
  })),
)

const discarding = ref(false)
async function discard() {
  discarding.value = true
  try {
    await discardWorkspace(props.conversationId!, Number(props.block.id))
    workspace.value = null
    state.value = 'gone'
  } catch (e) {
    state.value = refusal(e)
  } finally {
    discarding.value = false
  }
}
</script>

<template>
  <div class="block" :data-testid="`assistant-block-${block.kind}`" :aria-busy="state === 'loading'">
    <p v-if="state === 'loading'" class="text-muted">{{ t('assistant.blocks.loading') }}</p>
    <p v-else-if="state !== 'ok'" class="text-muted">
      {{ t(`assistant.blocks.${block.kind}`, { id: block.id }) }}:
      {{ t(`assistant.blocks.${state}`) }}
    </p>

    <template v-else-if="run">
      <div class="block__head">
        <router-link :to="{ path: '/runs', query: { run: String(run.id) } }" class="block__link">
          {{ t('assistant.blocks.run', { id: run.id }) }}
        </router-link>
        <BaseBadge :status="run.status" />
        <span class="text-muted">{{ formatDuration(run.duration_seconds) }}</span>
      </div>
      <div class="text-muted">{{ run.target_path }} · {{ run.branch }}</div>
      <FailureDigest v-if="digest" :digest="digest" class="block__digest" />
      <p v-else-if="digestState === 'gone'" class="text-muted">{{ t('assistant.blocks.noDigest') }}</p>
      <p v-else-if="digestState" class="text-muted">
        {{ t('assistant.blocks.digest') }}: {{ t(`assistant.blocks.${digestState}`) }}
      </p>
    </template>

    <template v-else-if="repo">
      <div class="block__head">
        <router-link :to="`/explorer/${repo.id}`" class="block__link">{{ repo.name }}</router-link>
        <span class="text-muted">{{ repo.default_branch }}</span>
      </div>
      <div class="text-muted">{{ repo.git_url ?? t('assistant.blocks.localRepo') }}</div>
    </template>

    <template v-else-if="workspace">
      <div class="block__head">
        <span class="block__link">{{ t('assistant.blocks.workspace', { id: block.id }) }}</span>
        <span class="text-muted">{{ workspace.branch ?? t('assistant.blocks.workspaceCopy') }}</span>
      </div>
      <p v-if="expect && expect !== workspace.digest" class="block__warn" role="alert" data-testid="assistant-workspace-changed">
        {{ t('assistant.blocks.workspaceChanged') }}
      </p>
      <p v-if="!workspace.diff" class="text-muted">{{ t('assistant.blocks.workspaceUnchanged') }}</p>
      <pre v-else class="block__diff"><span
        v-for="(l, i) in diffLines"
        :key="i"
        :class="l.kind && `block__diff-${l.kind}`"
      >{{ l.text }}
</span></pre>
      <BaseButton
        v-if="!expect"
        type="button"
        variant="secondary"
        size="sm"
        :disabled="discarding"
        data-testid="assistant-workspace-discard"
        @click="discard"
      >
        {{ t('assistant.blocks.workspaceDiscard') }}
      </BaseButton>
    </template>

    <template v-else-if="image">
      <div class="block__head">
        <span class="block__link">{{ t('assistant.blocks.screenshot') }}</span>
      </div>
      <img :src="image" :alt="t('assistant.blocks.screenshotAlt')" class="block__image" data-testid="assistant-screenshot" />
    </template>

    <template v-else-if="env">
      <div class="block__head">
        <router-link :to="{ path: '/environments', query: { env: String(env.id) } }" class="block__link">{{ env.name }}</router-link>
        <span class="text-muted">Python {{ env.python_version }}</span>
        <BaseBadge v-if="env.is_default" variant="info">{{ t('assistant.blocks.default') }}</BaseBadge>
      </div>
      <div v-if="env.description" class="text-muted">{{ env.description }}</div>
    </template>
  </div>
</template>

<style scoped>
.block {
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-bg-card);
  font-size: 13px;
  white-space: normal;
}
.block p {
  margin: 0;
}
.block__head {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.block__link {
  font-weight: 600;
  color: var(--color-primary);
}
.block__digest {
  margin-top: 8px;
}
.block__diff {
  margin: 8px 0;
  max-height: 360px;
  overflow: auto;
  font-size: 12px;
  white-space: pre;
}
.block__diff-add {
  color: var(--color-success, #2e7d32);
}
.block__diff-del {
  color: var(--color-danger, #c0392b);
}
.block__diff-file {
  font-weight: 600;
}
.block__image {
  display: block;
  margin-top: 8px;
  max-width: 100%;
  border: 1px solid var(--color-border);
  border-radius: 4px;
}
.block__warn {
  color: var(--color-danger, #c0392b);
}
</style>
