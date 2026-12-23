<script setup lang="ts">
/**
 * The assistant's prompt; with `page`, the open conversation above it, at the
 * height of the window (#103). Tiles and recent conversations are in AssistantStart.
 */
import { renderMarkdown } from '@/utils/renderMarkdown'
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAssistant } from '@/composables/useAssistant'
import type { AssistantMessage, PendingAction } from '@/api/assistant.api'
import AssistantApproveAll from './AssistantApproveAll.vue'
import AssistantAutonomous from './AssistantAutonomous.vue'
import AssistantBlock from './AssistantBlock.vue'
import AssistantBrowserSession from './AssistantBrowserSession.vue'
import AssistantDesktopSession from './AssistantDesktopSession.vue'
import AssistantPendingAction from './AssistantPendingAction.vue'
import AssistantPlan from './AssistantPlan.vue'
import AssistantRecording from './AssistantRecording.vue'
import { blocksOf, viewsOf } from './blocks'

const props = defineProps<{ page?: boolean }>()
const { t } = useI18n()
const {
  current,
  provider,
  streamState,
  busy,
  continuing,
  error,
  draft,
  send,
  startNew,
  stop,
  approve,
  approveWholePlan,
  approveEverything,
  decline,
  edit,
  setAutonomous,
  autonomousAvailable,
  autonomousNext,
  acceptNext,
  setAutoAccept,
} = useAssistant()
/** Auto mode, of the open conversation or, on the start page, of the one the
 *  next message begins. */
const auto = computed(() => (props.page ? !!current.value?.autonomous : autonomousNext.value))
const autoAvailable = computed(() =>
  props.page ? !!current.value?.autonomous_available : autonomousAvailable.value,
)
async function toggleAuto(on: boolean) {
  if (props.page) await setAutonomous(on)
  else autonomousNext.value = on
}
const accept = computed(() => (props.page ? !!current.value?.auto_accept : acceptNext.value))
/** The start page has no conversation yet: only the choice is kept. */
const toggleAccept = (on: boolean) => setAutoAccept(on, props.page && !!current.value)
/** A recording can start only as the conversation's latest word: no later message
 *  of the user, and no answer on its way. */
const lastUser = computed(() =>
  (current.value?.messages ?? []).reduce((last, m, i) => (m.role === 'user' ? i : last), -1),
)
const recorded = (path: string) => send(t('assistant.recording.savedMessage', { path }))
const blocks = computed(() => blocksOf(current.value?.messages ?? []))
const views = computed(() => viewsOf(current.value?.messages ?? []))

/** The log scrolls by itself, so the newest answer and its cards are in view:
 *  to the end when a conversation opens, and while new content arrives, unless
 *  the user has scrolled up to read. */
const log = ref<HTMLElement | null>(null)
let atEnd = true
const onScroll = (e: Event) => {
  const el = e.target as HTMLElement
  atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < 40
}
const toEnd = () => nextTick(() => log.value && (log.value.scrollTop = log.value.scrollHeight))
watch(() => current.value?.id, () => {
  atEnd = true
  toEnd()
})
watch(
  () => {
    const messages = current.value?.messages ?? []
    return [messages.length, messages[messages.length - 1]?.content, current.value?.actions?.length]
  },
  () => atEnd && toEnd(),
)

/** The latest approved start of a session in the user's browser, or on this computer's
 *  desktop: its hint follows it. */
const startedIn = (where: string) =>
  [...(current.value?.actions ?? [])].reverse().find(
    (a) =>
      a.action === 'POST /sessions/{conversation_id}/{repo_id}' &&
      a.values.runs_in === where &&
      a.state === 'executed',
  )?.id ?? 0
const browserStart = computed(() => startedIn('browser'))
const desktopStart = computed(() => startedIn('desktop'))

const actionsOf = (callId: string) =>
  (current.value?.actions ?? []).filter((a) => a.tool_call_id === callId)
/** The plans a call proposed, each with its steps. */
function plansOf(callId: string): [number, PendingAction[]][] {
  const plans = new Map<number, PendingAction[]>()
  for (const a of actionsOf(callId)) {
    if (a.plan_id !== null) plans.set(a.plan_id, [...(plans.get(a.plan_id) ?? []), a])
  }
  return [...plans]
}
/** The record of an approval or decline, stored by the server under the call
 *  id `action-<id>` (`approval._record`): its card already shows the outcome. */
const isDecisionRecord = (m: AssistantMessage) =>
  !m.content && !!m.tool_calls?.length && m.tool_calls.every((c) => c.id.startsWith('action-'))

async function submit() {
  const text = draft.value.trim()
  if (!text || busy.value || continuing.value) return
  draft.value = ''
  // The start page always begins a new conversation, even when an answer of the
  // previous one ended while the user was back there.
  if (!props.page) startNew()
  await send(text)
}

/** A decision or Stop removes the button that had the focus: the focus goes to
 *  the prompt, not to the page, and the outcome is announced by the log. */
const toPrompt = () => document.getElementById('assistant-input')?.focus()

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    submit()
  }
}
</script>

<template>
  <section
    class="assistant"
    :class="{ 'assistant--page': page }"
    :aria-label="t('assistant.title')"
    data-testid="assistant-chat"
  >
    <div
      v-if="page && current?.messages.length"
      ref="log"
      class="assistant__log"
      role="log"
      aria-live="polite"
      @scroll="onScroll"
    >
      <!-- Keyed by place, not id: the stored conversation that replaces the
           streamed one keeps its elements, so the live region does not read
           the answer out a second time. Messages are only ever appended. -->
      <template v-for="(m, i) in current.messages" :key="i">
        <div
          v-if="m.role !== 'tool' && !isDecisionRecord(m)"
          class="assistant__msg"
          :class="`assistant__msg--${m.role}`"
        >
          <span class="sr-only">{{ m.role === 'user' ? t('assistant.you') : t('assistant.title') }}:</span>
          <!-- The model's text as markdown (escaped first, see renderMarkdown);
               the user's own text stays as typed. -->
          <div
            v-if="m.content && m.role === 'assistant'"
            class="assistant__text assistant__md"
            v-html="renderMarkdown(m.content)"
          ></div>
          <span v-else-if="m.content" class="assistant__text">{{ m.content }}</span>
          <template v-for="c in m.tool_calls ?? []" :key="c.id">
            <span class="assistant__tool">{{ t('assistant.usedTool', { name: c.name }) }}</span>
            <AssistantPendingAction
              v-for="a in actionsOf(c.id).filter((x) => x.plan_id === null)"
              :key="a.id"
              :action="a"
              :disabled="busy || continuing"
              :save="(values) => edit(a, values)"
              @approve="toPrompt(); approve(a)"
              @decline="toPrompt(); decline(a)"
            />
            <AssistantPlan
              v-for="[planId, steps] in plansOf(c.id)"
              :key="`plan-${planId}`"
              :steps="steps"
              :disabled="busy || continuing"
              :save="edit"
              @approve-plan="toPrompt(); approveWholePlan(planId)"
              @approve="(s) => (toPrompt(), approve(s))"
              @decline="(s) => (toPrompt(), decline(s))"
            />
            <AssistantRecording
              v-if="c.name === 'offer_recording'"
              :conversation-id="current.id"
              :offer="c.arguments"
              :open="i > lastUser && !busy && !continuing"
              @saved="recorded"
            />
          </template>
          <AssistantBlock
            v-for="b in blocks[i]"
            :key="`${b.kind}-${b.id}`"
            :block="b"
            :conversation-id="current.id"
          />
          <RouterLink
            v-for="route in views[i]"
            :key="route"
            :to="route"
            class="assistant__view"
            data-testid="assistant-view-link"
          >
            {{ t('assistant.openView', { route }) }}
          </RouterLink>

        </div>
      </template>
    </div>
    <AssistantBrowserSession
      v-if="page && current && browserStart"
      :conversation-id="current.id"
      :started="browserStart"
    />
    <AssistantDesktopSession
      v-if="page && current && desktopStart"
      :conversation-id="current.id"
      :started="desktopStart"
    />
    <p v-if="current?.tokens_used" class="text-muted text-sm" data-testid="assistant-usage">
      {{
        t(current.tokens_estimated ? 'assistant.tokensEstimated' : 'assistant.tokensUsed', {
          n: current.tokens_used.toLocaleString(),
        })
      }}
    </p>
    <p v-if="streamState === 'connecting'" class="text-muted text-sm" role="status">
      {{ t('assistant.connecting') }}
    </p>
    <p v-if="continuing" class="text-muted text-sm" role="status" data-testid="assistant-continuing">
      {{ t('assistant.continuing') }}
    </p>
    <p v-if="streamState === 'error'" class="assistant__error" role="alert">
      {{ error || t('assistant.failed') }}
    </p>

    <AssistantApproveAll
      v-if="page && current"
      :actions="current.actions ?? []"
      :disabled="busy || continuing"
      @approve="toPrompt(); approveEverything()"
    />
    <AssistantAutonomous
      :on="auto"
      :available="autoAvailable"
      :toggle="toggleAuto"
      :accept="accept"
      :set-accept="toggleAccept"
    />
    <p v-if="provider" class="text-muted text-sm" data-testid="assistant-provider">
      {{ t('assistant.providerInUse', { name: provider.name, model: provider.model_name }) }}
    </p>
    <form class="assistant__prompt" @submit.prevent="submit">
      <label for="assistant-input" class="sr-only">{{ t('assistant.promptLabel') }}</label>
      <textarea
        id="assistant-input"
        v-model="draft"
        rows="2"
        :placeholder="t('assistant.placeholder')"
        @keydown="onKeydown"
      />
      <BaseButton v-if="busy || continuing" type="button" variant="secondary" @click="toPrompt(); stop()">
        {{ t('assistant.stop') }}
      </BaseButton>
      <BaseButton v-else type="submit" :disabled="!draft.trim()">
        {{ t('assistant.send') }}
      </BaseButton>
    </form>
  </section>
</template>

<style scoped>
.assistant {
  margin-bottom: 28px;
  padding: 20px;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 12px;
  background: var(--color-bg-card, #fff);
}
/* The conversation page: the log takes what the window leaves, the prompt stays below. */
.assistant--page {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  margin-bottom: 0;
}
.assistant__log {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow-y: auto;
  margin-bottom: 12px;
}
.assistant__msg {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.5;
}
.assistant__text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.assistant__md {
  white-space: normal;
}
.assistant__md :deep(p) {
  margin: 0 0 8px;
  white-space: pre-wrap;
}
.assistant__md :deep(> :last-child) {
  margin-bottom: 0;
}
.assistant__md :deep(h1),
.assistant__md :deep(h2),
.assistant__md :deep(h3),
.assistant__md :deep(h4) {
  margin: 12px 0 6px;
  font-size: 1em;
  font-weight: 600;
}
.assistant__md :deep(> :first-child) {
  margin-top: 0;
}
.assistant__md :deep(ul),
.assistant__md :deep(ol) {
  margin: 0 0 8px;
  padding-left: 22px;
}
.assistant__md :deep(code) {
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 0.92em;
  padding: 1px 4px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--color-text, #1a2d50) 8%, transparent);
}
.assistant__md :deep(pre) {
  margin: 0 0 8px;
  padding: 10px 12px;
  border-radius: 6px;
  overflow-x: auto;
  background: color-mix(in srgb, var(--color-text, #1a2d50) 8%, transparent);
}
.assistant__md :deep(pre code) {
  padding: 0;
  background: none;
  white-space: pre;
}
.assistant__md :deep(table) {
  display: block;
  max-width: 100%;
  overflow-x: auto;
  margin: 0 0 8px;
  border-collapse: collapse;
}
.assistant__md :deep(th),
.assistant__md :deep(td) {
  padding: 4px 10px;
  border: 1px solid var(--color-border, #d9dee7);
  text-align: left;
}
.assistant__msg--user {
  align-self: flex-end;
  background: color-mix(in srgb, var(--color-primary, #2D63B0) 12%, var(--color-bg-card, #fff));
}
.assistant__msg--assistant {
  align-self: flex-start;
  background: var(--color-bg, #f5f7fb);
}
.assistant__view {
  display: block;
  margin-top: 4px;
  font-size: 13px;
}
.assistant__tool {
  display: block;
  font-size: 12px;
  color: var(--color-text-muted, #5A6380);
}
.assistant__prompt {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}
.assistant__prompt textarea {
  flex: 1;
  resize: vertical;
  padding: 10px 12px;
  font: inherit;
  border: 1px solid var(--color-border, #e2e8f0);
  border-radius: 8px;
}
.assistant__error {
  color: var(--color-danger, #c0392b);
  font-size: 13px;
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
