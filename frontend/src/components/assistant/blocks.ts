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

export type BlockKind = 'run' | 'repo' | 'environment' | 'workspace' | 'screenshot'

export interface Block {
  kind: BlockKind
  /** The object's id; for a screenshot the id of the observing call. */
  id: number | string
}

/** An action path whose leading segments name one object, e.g. `GET /runs/{run_id}/failures`. */
const SOURCES: [RegExp, BlockKind, string][] = [
  [/^GET \/runs\/\{run_id\}/, 'run', 'run_id'],
  [/^GET \/(repos|explorer)\/\{repo_id\}/, 'repo', 'repo_id'],
  [/^GET \/environments\/\{env_id\}/, 'environment', 'env_id'],
]

/** The assistant's workspace tools whose call shows the workspace's diff (#112):
 *  the block of the repository in `repo_id`, in this conversation (a proposed
 *  accept shows it on its card). */
const WORKSPACE_TOOLS = ['write_workspace_file', 'show_workspace_diff']

/** An observation of the page in a session on the server (#113): the screenshot
 *  the server stored under the call's id (none for a database target). */
const SCREENSHOT_TOOL = 'observe_session'

/** The server's words for an action the chat may not do, with the view to open
 *  (`actions.unavailable` and `find_action` in the backend). Only these exact
 *  shapes of these tools' results count: the route comes from the server, never
 *  from text the model wrote or an application result. */
const ROUTE = String.raw`(\/[a-z][a-z0-9\-/]*)`
const VIEW_SOURCES: Record<string, RegExp> = {
  find_action: new RegExp(String.raw`^\S+: .*; not available in the chat; open ${ROUTE}$`, 'gm'),
  describe_action: new RegExp(String.raw`^Error: [A-Z]+ \/\S* is not available in the chat(?: \([^)]*\))?; open ${ROUTE}$`, 'g'),
}
VIEW_SOURCES.call_action = VIEW_SOURCES.describe_action

/** The views to open of each message, aligned with `messages`, each once per answer. */
export function viewsOf(messages: AssistantMessage[]): string[][] {
  let seen: string[] = []
  return messages.map((message) => {
    if (message.role === 'user') seen = []
    const out: string[] = []
    for (const call of message.tool_calls ?? []) {
      const pattern = VIEW_SOURCES[call.name]
      const result = messages.find((m) => m.role === 'tool' && m.tool_call_id === call.id)
      for (const [, route] of pattern && result ? result.content.matchAll(pattern) : []) {
        if (seen.includes(route)) continue
        out.push(route)
        seen.push(route)
      }
    }
    return out
  })
}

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
    const add = (kind: BlockKind, id: number | string) => {
      const valid = typeof id === 'string' ? id !== '' : Number.isInteger(id)
      if (valid && !seen.some((b) => b.kind === kind && b.id === id)) {
        seen.push({ kind, id })
        out.push({ kind, id })
      }
    }
    for (const call of message.tool_calls ?? []) {
      const result = messages.find((m) => m.role === 'tool' && m.tool_call_id === call.id)
      if (!result || result.content.startsWith('Error:')) continue
      if (WORKSPACE_TOOLS.includes(call.name)) add('workspace', Number(call.arguments.repo_id))
      if (call.name === SCREENSHOT_TOOL && !call.arguments.target) add('screenshot', call.id)
      if (call.name !== 'call_action') continue
      const action = String(call.arguments.name ?? '').trim()
      const params = (call.arguments.params ?? {}) as Record<string, unknown>
      for (const [pattern, kind, param] of SOURCES) {
        if (pattern.test(action)) add(kind, Number(params[param]))
      }
    }
    return out
  })
}
