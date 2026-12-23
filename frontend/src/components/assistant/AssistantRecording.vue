<script setup lang="ts">
/**
 * A recording the assistant offered (`offer_recording`, ADR-0011): the user starts it
 * here, does the flow, sees its steps arrive, and saves it into the conversation's
 * workspace, where the assistant goes on. It uses the recorder's own endpoints as the
 * user; the assistant itself cannot start a recording.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import {
  abortV2Session,
  createV2Session,
  getV2Capabilities,
  startV2Browser,
} from '@/api/recording-v2.api'
import { saveChatRecording } from '@/api/assistant.api'
import { RECORDER_SCHEMA_VERSION, type RecordedCommand } from '@/types/recorder.types'
import { effectiveSelector } from '@/utils/effectiveSelector'
import { extractErrorDetail } from '@/utils/errors'
import { isValidTargetUrl } from '@/utils/recorderLaunch'

const props = defineProps<{
  conversationId: number
  /** The arguments of the assistant's call. */
  offer: { repo_id?: number; kind?: string; open?: string; path?: string }
  /** The offer is the latest word of the conversation, and nothing runs. */
  open: boolean
}>()
const emit = defineEmits<{ saved: [path: string] }>()
const { t } = useI18n()

const desktop = computed(() => props.offer.kind === 'desktop')
const transport = computed(() => (desktop.value ? 'desktop_windows' : 'web_playwright'))
const target = ref(props.offer.open ?? '')
const path = ref(props.offer.path || 'flows/recording.robot')
const phase = ref<'idle' | 'starting' | 'recording' | 'saving' | 'saved'>('idle')
/** null: not asked yet; false: this computer cannot record it. */
const viable = ref<boolean | null>(null)
const failure = ref('')
const commands = ref<RecordedCommand[]>([])
const active = computed(() => ['starting', 'recording', 'saving'].includes(phase.value))
const startable = computed(
  () =>
    props.open &&
    viable.value !== false &&
    (desktop.value ? !!target.value.trim() : isValidTargetUrl(target.value)),
)
let session = 0
let source: EventSource | null = null

onMounted(async () => {
  if (!props.open) return
  try {
    const can = await getV2Capabilities()
    viable.value = desktop.value ? can.desktop_windows_viable : can.web_playwright_viable
  } catch {
    viable.value = null // the start says why
  }
})

function listen() {
  const token = encodeURIComponent(localStorage.getItem('access_token') || '')
  source = new EventSource(`/api/v1/recordings/sessions/${session}/commands?token=${token}`)
  const live = () => phase.value === 'starting' && (phase.value = 'recording')
  // On `open`, not on the first step: the user must always be able to stop.
  source.addEventListener('open', live)
  source.addEventListener('command', (e) => {
    live()
    try {
      commands.value.push(JSON.parse((e as MessageEvent).data))
    } catch {
      // the recorder is the source of truth, not this list
    }
  })
  source.addEventListener('lifecycle', (e) => {
    try {
      const data = JSON.parse((e as MessageEvent).data)
      if (data.phase === 'browser_crashed') {
        failure.value = data.message || t('recorder.live.streamError')
      }
    } catch {
      // not ours to judge
    }
  })
  source.addEventListener('end', () => close())
}
function close() {
  source?.close()
  source = null
}
async function abort() {
  close()
  const id = session
  session = 0
  if (id) await abortV2Session(id).catch(() => {}) // over already
}

async function start() {
  failure.value = ''
  commands.value = []
  phase.value = 'starting'
  try {
    session = (await createV2Session(transport.value, Number(props.offer.repo_id))).session_id
    const what = target.value.trim() || undefined
    await startV2Browser(session, {
      transport: transport.value,
      ...(desktop.value ? { program: what } : { targetUrl: what }),
    })
    listen()
  } catch (e) {
    failure.value = extractErrorDetail(e, t('recorder.live.startFailed'))
    await abort()
    phase.value = 'idle'
  }
}

async function save() {
  failure.value = ''
  phase.value = 'saving'
  try {
    // The click on this button ends the last desktop step: let it arrive.
    if (desktop.value && source) await new Promise((r) => setTimeout(r, 800))
    const id = session || 0
    await abort()
    const saved = await saveChatRecording(props.conversationId, {
      repo_id: Number(props.offer.repo_id),
      path: path.value,
      flow: {
        schema_version: RECORDER_SCHEMA_VERSION,
        transport: transport.value,
        session_id: String(id),
        name: null,
        commands: commands.value,
      },
    })
    phase.value = 'saved'
    emit('saved', saved.path)
  } catch (e) {
    failure.value = extractErrorDetail(e, t('recorder.live.saveFailed'))
    phase.value = 'recording' // the steps are kept: change the path, save again
  }
}

async function discard() {
  await abort()
  commands.value = []
  failure.value = ''
  phase.value = 'idle'
}

onBeforeUnmount(() => void abort())
</script>

<template>
  <section
    class="recording"
    :aria-label="t('assistant.recording.title')"
    data-testid="assistant-recording"
    :data-phase="phase"
  >
    <p class="recording__title">
      {{ t(desktop ? 'assistant.recording.desktop' : 'assistant.recording.web') }}
    </p>
    <p v-if="!open && !active" class="text-muted text-sm">
      {{ t(phase === 'saved' ? 'assistant.recording.saved' : 'assistant.recording.over') }}
    </p>
    <template v-else>
      <template v-if="!active">
        <label class="recording__field">
          {{ t(desktop ? 'assistant.recording.program' : 'assistant.recording.url') }}
          <input v-model="target" type="text" class="form-input" data-testid="assistant-recording-target" />
        </label>
        <p v-if="viable === false" class="recording__error" data-testid="assistant-recording-unviable">
          {{ t(desktop ? 'assistant.recording.noDesktop' : 'assistant.recording.noWeb') }}
        </p>
        <BaseButton
          type="button"
          size="sm"
          :disabled="!startable"
          data-testid="assistant-recording-start"
          @click="start"
        >
          {{ t('assistant.recording.start') }}
        </BaseButton>
      </template>
      <template v-else>
        <p role="status" class="text-sm">
          {{
            phase === 'starting'
              ? t('assistant.recording.starting')
              : t('assistant.recording.running', { n: commands.length })
          }}
        </p>
        <ol v-if="commands.length" class="recording__steps" data-testid="assistant-recording-steps">
          <li v-for="(c, i) in commands" :key="i">
            <span>{{ c.keyword }}</span>
            <code>{{ effectiveSelector(c) }}</code>
            <button
              type="button"
              class="recording__drop"
              :disabled="phase === 'saving'"
              :aria-label="t('assistant.recording.drop', { n: i + 1 })"
              :title="t('assistant.recording.drop', { n: i + 1 })"
              @click="commands.splice(i, 1)"
            >
              ×
            </button>
          </li>
        </ol>
        <label class="recording__field">
          {{ t('assistant.recording.path') }}
          <input v-model="path" type="text" class="form-input" data-testid="assistant-recording-path" />
        </label>
        <div class="recording__buttons">
          <BaseButton
            type="button"
            size="sm"
            :disabled="phase === 'saving' || !commands.length"
            data-testid="assistant-recording-save"
            @click="save"
          >
            {{ t('assistant.recording.save') }}
          </BaseButton>
          <BaseButton
            type="button"
            size="sm"
            variant="secondary"
            :disabled="phase === 'saving'"
            data-testid="assistant-recording-discard"
            @click="discard"
          >
            {{ t('assistant.recording.discard') }}
          </BaseButton>
        </div>
      </template>
    </template>
    <p v-if="failure" class="recording__error" role="alert">{{ failure }}</p>
  </section>
</template>

<style scoped>
.recording {
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 8px;
  background: var(--color-bg-card, #fff);
  white-space: normal;
}
.recording p {
  margin: 0 0 8px;
}
.recording__title {
  font-weight: 600;
}
.recording__field {
  display: block;
  margin-bottom: 8px;
  font-size: 13px;
}
.recording__steps {
  max-height: 240px;
  overflow-y: auto;
  margin: 0 0 8px;
  padding-left: 26px;
  font-size: 13px;
}
.recording__steps li {
  margin-bottom: 2px;
}
.recording__steps code {
  margin-left: 6px;
  overflow-wrap: anywhere;
  font-size: 12px;
}
.recording__drop {
  border: 0;
  background: none;
  cursor: pointer;
  color: var(--color-text-muted, #5A6380);
}
.recording__buttons {
  display: flex;
  gap: 8px;
}
.recording__error {
  color: var(--color-danger, #c0392b);
  font-size: 13px;
}
</style>
