/**
 * A scripted stand-in model for the assistant's e2e tests.
 *
 * A tiny HTTP server in the test process that speaks the OpenAI-compatible
 * streaming format (`POST /v1/chat/completions`, `data:` chunks). The running
 * backend reaches it as an ordinary Ollama provider on a local address,
 * configured and opted in through the admin API: production code has no test
 * hook, and the real wire format and the "local provider" path are exercised.
 *
 * Every request the backend sends takes the next reply from the script, in
 * order. A scenario scripts one reply per model call, e.g. for a question
 * answered after one reading action:
 *
 *   model.script(
 *     { calls: [{ name: 'call_action', arguments: { name: 'GET /repos/{repo_id}', params: { repo_id: 3 } } }] },
 *     { text: ['The project ', 'is called demo.'] },
 *   )
 *
 * Text pieces stream one chunk each (`delayMs` apart); tool calls follow the
 * text. A request with an empty script gets a fixed answer, so a missing reply
 * shows in the conversation instead of hanging the backend.
 */
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import type { APIRequestContext } from '@playwright/test';
import { API } from '../helpers';

export interface ToolCall {
  name: string;
  arguments: Record<string, unknown>;
}

export interface Reply {
  text?: string | string[];
  calls?: ToolCall[];
  /** Pause before each text piece, to keep an answer streaming for a while. */
  delayMs?: number;
}

export const UNSCRIPTED = 'No scripted reply left.';
export const PROVIDER_NAME = 'Scripted e2e model';

let nextCall = 1;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export interface ScriptedModel {
  /** The OpenAI-compatible base URL to configure as the provider's address. */
  baseUrl: string;
  script(...replies: Reply[]): void;
  /** The request bodies the backend sent, oldest first. */
  requests: { messages: { role: string; content: string | null }[] }[];
  /** Replies scripted and not yet asked for. */
  left(): number;
  close(): Promise<void>;
}

export async function startScriptedModel(): Promise<ScriptedModel> {
  const queue: Reply[] = [];
  const requests: ScriptedModel['requests'] = [];

  const server = http.createServer(async (req, res) => {
    if (req.method !== 'POST' || !req.url?.endsWith('/chat/completions')) {
      res.writeHead(404).end();
      return;
    }
    let body = '';
    for await (const chunk of req) body += chunk;
    requests.push(JSON.parse(body));
    const reply = queue.shift() ?? { text: UNSCRIPTED };

    res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' });
    const send = (data: unknown) => res.write(`data: ${JSON.stringify(data)}\n\n`);
    const pieces = typeof reply.text === 'string' ? [reply.text] : (reply.text ?? []);
    for (const content of pieces) {
      if (reply.delayMs) await sleep(reply.delayMs);
      send({ choices: [{ index: 0, delta: { content } }] });
    }
    (reply.calls ?? []).forEach((call, index) =>
      send({
        choices: [
          {
            index: 0,
            delta: {
              tool_calls: [
                {
                  index,
                  id: `call_e2e_${Date.now()}_${nextCall++}`,
                  type: 'function',
                  function: { name: call.name, arguments: JSON.stringify(call.arguments) },
                },
              ],
            },
          },
        ],
      }),
    );
    send({
      choices: [{ index: 0, delta: {}, finish_reason: reply.calls?.length ? 'tool_calls' : 'stop' }],
      usage: { total_tokens: 100 },
    });
    res.end('data: [DONE]\n\n');
  });

  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;
  return {
    baseUrl: `http://127.0.0.1:${port}/v1`,
    script: (...replies) => queue.push(...replies),
    requests,
    left: () => queue.length,
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

// --- setting the chat up through the admin API ----------------------------------

export async function adminToken(request: APIRequestContext): Promise<string> {
  const res = await request.post(`${API}/auth/login`, {
    data: { email: 'admin@roboscope.local', password: 'admin123' },
  });
  return (await res.json()).access_token;
}

export const bearer = (token: string) => ({ Authorization: `Bearer ${token}` });

export async function setAssistantFlag(request: APIRequestContext, token: string, on: boolean) {
  const res = await request.patch(`${API}/settings`, {
    headers: bearer(token),
    data: { settings: [{ key: 'features.assistant', value: on ? 'true' : 'false' }] },
  });
  if (!res.ok()) throw new Error(`flag: ${res.status()} ${await res.text()}`);
}

/** Configure the stand-in as an opted-in Ollama provider; returns its id.
 *  Providers left by an earlier, aborted run are removed first. */
export async function addScriptedProvider(
  request: APIRequestContext,
  token: string,
  model: ScriptedModel,
): Promise<number> {
  await removeScriptedProviders(request, token);
  const res = await request.post(`${API}/ai/providers`, {
    headers: bearer(token),
    data: {
      name: PROVIDER_NAME,
      provider_type: 'ollama',
      api_base_url: model.baseUrl,
      model_name: 'scripted',
      supports_tools: true,
      assistant_opt_in: true,
    },
  });
  if (!res.ok()) throw new Error(`provider: ${res.status()} ${await res.text()}`);
  return (await res.json()).id;
}

export async function setOptIn(request: APIRequestContext, token: string, id: number, on: boolean) {
  const res = await request.patch(`${API}/ai/providers/${id}`, {
    headers: bearer(token),
    data: { assistant_opt_in: on },
  });
  if (!res.ok()) throw new Error(`opt-in: ${res.status()} ${await res.text()}`);
}

export async function removeScriptedProviders(request: APIRequestContext, token: string) {
  const list = await (await request.get(`${API}/ai/providers`, { headers: bearer(token) })).json();
  for (const p of list as { id: number; name: string }[]) {
    if (p.name === PROVIDER_NAME) {
      await request.delete(`${API}/ai/providers/${p.id}`, { headers: bearer(token) });
    }
  }
}

/** A conversation with one question asked, its answer scripted: the turn runs
 *  through the real backend before the browser opens it. */
export async function seedConversation(
  request: APIRequestContext,
  token: string,
  model: ScriptedModel,
  question: string,
  ...replies: Reply[]
): Promise<number> {
  const conv = await (
    await request.post(`${API}/assistant/conversations`, { headers: bearer(token) })
  ).json();
  model.script(...replies);
  const res = await request.post(`${API}/assistant/conversations/${conv.id}/messages`, {
    headers: bearer(token),
    data: { content: question, locale: 'en' },
  });
  const events = await res.text(); // the whole stream: the turn has ended
  if (!events.includes('event: done')) throw new Error(`seeding failed: ${events}`);
  return conv.id;
}

export async function conversationIds(request: APIRequestContext, token: string): Promise<number[]> {
  const list = await (
    await request.get(`${API}/assistant/conversations`, { headers: bearer(token) })
  ).json();
  return (list as { id: number }[]).map((c) => c.id);
}

/** Delete the admin's conversations except `keep`: those that existed before
 *  the spec, e.g. a developer's own on a local database. */
export async function deleteConversations(request: APIRequestContext, token: string, keep: number[]) {
  for (const id of await conversationIds(request, token)) {
    if (!keep.includes(id)) {
      await request.delete(`${API}/assistant/conversations/${id}`, { headers: bearer(token) });
    }
  }
}
