/**
 * Shared setup of the assistant's e2e specs: the scripted model as the opted-in
 * provider, the flag on, a local-folder repository with one passing test (no
 * network anywhere), and an English interface.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { APIRequestContext, Locator, Page } from '@playwright/test';
import { API, loginViaApi } from '../helpers';
import {
  addScriptedProvider,
  adminToken,
  bearer,
  conversationIds,
  deleteConversations,
  removeScriptedProviders,
  setAssistantFlag,
  startScriptedModel,
  type ScriptedModel,
} from './scripted-model';

export interface Chat {
  model: ScriptedModel;
  token: string;
  providerId: number;
  repo: { id: number; name: string; dir: string };
  /** Conversations that existed before the spec: left alone. */
  before: number[];
}

export async function setUpChat(request: APIRequestContext): Promise<Chat> {
  const model = await startScriptedModel();
  const token = await adminToken(request);
  await setAssistantFlag(request, token, true);
  const before = await conversationIds(request, token);
  const providerId = await addScriptedProvider(request, token, model);

  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'roboscope-chat-'));
  fs.writeFileSync(
    path.join(dir, 'suite.robot'),
    '*** Test Cases ***\nPasses\n    Log    hello\n',
  );
  const name = `chat-e2e-${Date.now()}`;
  const res = await request.post(`${API}/repos`, {
    headers: bearer(token),
    data: { name, repo_type: 'local', local_path: dir },
  });
  if (!res.ok()) throw new Error(`repo: ${res.status()} ${await res.text()}`);
  return { model, token, providerId, repo: { id: (await res.json()).id, name, dir }, before };
}

export async function tearDownChat(request: APIRequestContext, chat: Chat): Promise<void> {
  await deleteConversations(request, chat.token, chat.before);
  await removeScriptedProviders(request, chat.token);
  await setAssistantFlag(request, chat.token, false);
  const repos = (await (await request.get(`${API}/repos`, { headers: bearer(chat.token) })).json()) as {
    id: number;
    name: string;
  }[];
  for (const r of repos.filter((r) => r.name.startsWith('chat-e2e-'))) {
    await request.delete(`${API}/repos/${r.id}`, { headers: bearer(chat.token) });
  }
  fs.rmSync(chat.repo.dir, { recursive: true, force: true });
  await chat.model.close();
}

/** Logged in as the admin, interface in English, on the start page. */
export async function openStartPage(page: Page): Promise<void> {
  await loginViaApi(page);
  await page.evaluate(() => localStorage.setItem('lang', 'en'));
  await page.goto('/dashboard');
}

/** Press Tab (or `key`, e.g. Shift+Tab) until `target` has the focus: proves
 *  it is reachable by keyboard. */
export async function tabTo(page: Page, target: Locator, key = 'Tab', max = 60): Promise<void> {
  for (let i = 0; i < max; i++) {
    await page.keyboard.press(key);
    if (await target.evaluate((el) => el === document.activeElement)) return;
  }
  throw new Error(`${target} not reached by Tab`);
}
