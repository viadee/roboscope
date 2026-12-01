/**
 * Building blocks of the conversation (#94), derived from the stored tool calls.
 *
 * A block is only a kind and an id: which object an action the assistant
 * called was about. AssistantBlock loads the object fresh through the normal
 * API with the user's own rights, so a block shows the current state, never
 * text the model wrote, and needs no storage of its own.
 *
 * A new block type: add a kind with the path parameter that names its object
 * below, and its loading and rendering in AssistantBlock.vue.
 */
import type { AssistantMessage } from '@/api/assistant.api'

export type BlockKind = 'run' | 'repo' | 'environment'

export interface Block {
  kind: BlockKind
  id: number
}

/** An action path whose leading segments name one object, e.g. `GET /runs/{run_id}/failures`. */
const SOURCES: [RegExp, BlockKind, string][] = [
  [/^GET \/runs\/\{run_id\}/, 'run', 'run_id'],
  [/^GET \/(repos|explorer)\/\{repo_id\}/, 'repo', 'repo_id'],
  [/^GET \/environments\/\{env_id\}/, 'environment', 'env_id'],
]

/**
 * The blocks of each message, aligned with `messages`: one per object the
 * assistant's calls were about, in call order, each object once per answer
 * (the messages between two questions). A call that failed at the time (its
 * result starts with `Error:`, or it has none yet) gave nothing to show.
 */
export function blocksOf(messages: AssistantMessage[]): Block[][] {
  let seen: Block[] = []
  return messages.map((message) => {
    if (message.role === 'user') seen = []
    const out: Block[] = []
    for (const call of message.tool_calls ?? []) {
      if (call.name !== 'call_action') continue
      const result = messages.find((m) => m.role === 'tool' && m.tool_call_id === call.id)
      if (!result || result.content.startsWith('Error:')) continue
      const action = String(call.arguments.name ?? '').trim()
      const params = (call.arguments.params ?? {}) as Record<string, unknown>
      for (const [pattern, kind, param] of SOURCES) {
        const id = Number(params[param])
        if (pattern.test(action) && Number.isInteger(id) && !seen.some((b) => b.kind === kind && b.id === id)) {
          seen.push({ kind, id })
          out.push({ kind, id })
        }
      }
    }
    return out
  })
}
