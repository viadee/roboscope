<script setup lang="ts">
/**
 * One building block in the conversation: the object an action was about,
 * loaded with the user's own rights when the block is shown (its state at that
 * moment, not when the assistant asked) and linked into its view. A deleted
 * object, or one the user may no longer see, is said so instead.
 */
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import FailureDigest from '@/components/execution/FailureDigest.vue'
import { getRun, getRunFailures, type FailureDigest as Digest } from '@/api/execution.api'
import { getRepo } from '@/api/repos.api'
import { getEnvironment } from '@/api/environments.api'
import { formatDuration } from '@/utils/formatDuration'
import { extractErrorStatus } from '@/utils/errors'
import type { Environment, ExecutionRun, Repository } from '@/types/domain.types'
import type { Block } from './blocks'

const props = defineProps<{ block: Block }>()
const { t } = useI18n()

const run = ref<ExecutionRun | null>(null)
const repo = ref<Repository | null>(null)
const env = ref<Environment | null>(null)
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
  const { kind, id } = props.block
  try {
    if (kind === 'run') run.value = await getRun(id)
    else if (kind === 'repo') repo.value = await getRepo(id)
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
</style>
