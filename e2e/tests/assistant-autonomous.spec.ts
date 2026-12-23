/**
 * Autonomous building (ADR-0010), against the scripted stand-in model: with the
 * switch on, a scripted build (session, observation, a file, a dry run, a run of
 * the workspace) goes through without one approval click, until the accept card
 * asks. Nothing reaches the project before that click.
 *
 * Needs the harness's stand-in engine in the backend, like the session part of
 * `assistant-building.spec.ts` (`ROBOSCOPE_ENGINE=standin_engine`,
 * `PYTHONPATH=cli/tests`, `STANDIN_PAGE=e2e/fixtures/standin-page.json`), and is
 * skipped unless the test run says so with `E2E_STANDIN_ENGINE=1`. The run of the
 * workspace is real: Robot Framework on the environment's interpreter.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { API } from '../helpers';
import { bearer } from '../fixtures/scripted-model';
import { openStartPage, setUpChat, tearDownChat, type Chat } from '../fixtures/chat-setup';

test.describe.configure({ mode: 'serial' });
test.skip(!process.env.E2E_STANDIN_ENGINE, 'needs the backend started with the stand-in engine');

let chat: Chat;
let envId: number;
let shop: { id: number; dir: string };

const FLAGS = ['features.assistantTestBuilding', 'features.assistantAutonomousBuilding'];
const TEST = '*** Test Cases ***\nLogin Works\n    Should Be Equal    shop    shop\n';

async function setSetting(request: APIRequestContext, key: string, value: string) {
  const res = await request.patch(`${API}/settings`, {
    headers: bearer(chat.token),
    data: { settings: [{ key, value }] },
  });
  if (!res.ok()) throw new Error(`${key}: ${res.status()} ${await res.text()}`);
}

test.beforeAll(async ({ request }) => {
  chat = await setUpChat(request);
  for (const key of FLAGS) await setSetting(request, key, 'true');
  const headers = bearer(chat.token);
  const env = await request.post(`${API}/environments`, {
    headers,
    data: { name: `chat-e2e-env-${Date.now()}`, venv_mode: 'system' },
  });
  if (!env.ok()) throw new Error(`environment: ${env.status()} ${await env.text()}`);
  envId = (await env.json()).id;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'roboscope-shop-'));
  fs.writeFileSync(path.join(dir, 'targets.toml'), '[shop]\ntechnology = "web"\naddresses = ["shop.test"]\n');
  const res = await request.post(`${API}/repos`, {
    headers,
    data: { name: `chat-e2e-shop-${Date.now()}`, repo_type: 'local', local_path: dir, environment_id: envId },
  });
  if (!res.ok()) throw new Error(`repo: ${res.status()} ${await res.text()}`);
  shop = { id: (await res.json()).id, dir };
});

test.afterAll(async ({ request }) => {
  for (const key of [...FLAGS].reverse()) await setSetting(request, key, 'false');
  await tearDownChat(request, chat);
  await request.delete(`${API}/environments/${envId}`, { headers: bearer(chat.token) });
  fs.rmSync(shop.dir, { recursive: true, force: true });
});

test.beforeEach(async ({ page }) => {
  await openStartPage(page);
});

const prompt = (page: Page) => page.locator('#assistant-input');
const log = (page: Page) => page.getByTestId('assistant-chat').getByRole('log');

test('with autonomous building on, a scripted build runs through without a click until the accept asks', async ({
  page,
}) => {
  test.setTimeout(90_000);
  const { model } = chat;
  const repo = shop.id;
  model.script(
    { text: 'Switch on autonomous building and tell me to go.' },
    { calls: [{ name: 'propose_session_start', arguments: { repo_id: repo, target: 'shop' } }] },
    { calls: [{ name: 'observe_session', arguments: {} }] },
    {
      calls: [
        { name: 'write_workspace_file', arguments: { repo_id: repo, path: 'login.robot', content: TEST } },
        { name: 'dry_run_workspace', arguments: { repo_id: repo, path: 'login.robot' } },
      ],
    },
    { calls: [{ name: 'stop_session', arguments: {} }, { name: 'propose_workspace_run', arguments: { repo_id: repo, path: 'login.robot' } }] },
    // The run has ended: the conversation goes on by itself.
    {
      text: 'The test passed. Here is the change for you to accept.',
      calls: [{ name: 'propose_workspace_accept', arguments: { repo_id: repo } }],
    },
  );
  await prompt(page).fill(`Build a login test for project ${repo}`);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page).toHaveURL(/\/assistant\/\d+$/);
  await expect(log(page)).toContainText('Switch on autonomous building');

  // Off by default; one click switches it on, and the notice stays.
  await expect(page.getByTestId('assistant-autonomous')).toHaveCount(0);
  await page.getByTestId('assistant-autonomous-switch').check();
  const notice = page.getByTestId('assistant-autonomous');
  await expect(notice).toContainText('Auto mode is on');

  await prompt(page).fill('Go');
  await page.getByRole('button', { name: 'Send' }).click();

  // The session start and the run: done automatically, compact, never a card to click.
  const automatic = log(page).getByTestId('assistant-action-automatic');
  await expect(automatic.filter({ hasText: 'Start a session on the server' })).toContainText(
    'Done automatically', { timeout: 30_000 }
  );
  await expect(automatic.filter({ hasText: "Run the assistant's changes" })).toBeVisible();

  // Only the accept asks: the first card waiting for a click.
  const card = log(page).getByTestId('assistant-action');
  await expect(card).toHaveCount(1, { timeout: 45_000 });
  await expect(card).toContainText("Accept the assistant's changes");
  await expect(card.getByTestId('assistant-action-state')).toHaveText(/Waiting for your approval/);
  await expect(log(page)).toContainText('The test passed.');
  expect(fs.existsSync(path.join(shop.dir, 'login.robot'))).toBe(false);
  expect(model.left()).toBe(0);

  // The dry run and the run passed: what the model was told.
  const told = model.requests.map((r) => r.messages.at(-1)?.content ?? '').join('\n');
  expect(told).toContain('no syntax or keyword errors');
  expect(told).toContain('The run passed');

  // One click switches it off again.
  await page.getByTestId('assistant-autonomous-off').click();
  await expect(notice).toHaveCount(0);
  await expect(page.getByTestId('assistant-autonomous-switch')).toBeVisible();
});

test('a recording offered in the chat is started and saved by the user, and the assistant goes on with it', async ({
  page,
}) => {
  test.setTimeout(60_000);
  const { model } = chat;
  const repo = shop.id;
  // The recorder's own part (a browser window on the server) is stood in for; what the
  // chat does with the recording is real.
  const step = {
    index: 0, timestamp_ms: 0, keyword: 'Go To', args: { url: 'https://shop.test' },
    selector_candidates: [], active_candidate_index: 0,
  };
  let recordings = 0;
  await page.route('**/api/v1/recordings/sessions**', async (route) => {
    const url = route.request().url();
    if (url.includes('/capabilities')) {
      return route.fulfill({ json: { web_playwright_viable: true, desktop_windows_viable: false, desktop_macos_viable: false } });
    }
    if (url.includes('/commands')) {
      return route.fulfill({
        contentType: 'text/event-stream',
        body: `event: command\ndata: ${JSON.stringify(step)}\n\nevent: end\ndata: {}\n\n`,
      });
    }
    if (url.endsWith('/sessions')) recordings++;
    return route.fulfill({ json: { session_id: 5, transport: 'web_playwright', status: 'recording', task_id: 't' } });
  });
  model.script(
    {
      text: 'You can start.',
      calls: [
        {
          name: 'offer_recording',
          arguments: { repo_id: repo, kind: 'web', open: 'https://shop.test', path: 'flows/order' },
        },
      ],
    },
    { text: 'Start it on the card.' },
    { calls: [{ name: 'read_workspace_file', arguments: { repo_id: repo, path: 'flows/order.robot' } }] },
    { text: 'I have your recording.' },
  );
  await prompt(page).fill('Record a test');
  await page.getByRole('button', { name: 'Send' }).click();
  const start = page.getByTestId('assistant-recording-start');
  await expect(start).toBeEnabled({ timeout: 15_000 });
  expect(recordings).toBe(0); // the assistant started nothing
  await start.click();
  await expect(page.getByTestId('assistant-recording-steps')).toContainText('Go To');
  await page.getByTestId('assistant-recording-save').click();

  await expect(log(page)).toContainText('The recording is saved: flows/order.robot');
  await expect(log(page)).toContainText('I have your recording.', { timeout: 20_000 });
  await expect(start).toHaveCount(0); // the offer is used up
  expect(model.requests.at(-1)?.messages.at(-1)?.content).toContain('https://shop.test');
  expect(fs.existsSync(path.join(shop.dir, 'flows'))).toBe(false);
});

test('with passed changes always accepted, the test reaches the project without a click', async ({ page }) => {
  test.setTimeout(90_000);
  const { model } = chat;
  const repo = shop.id;
  model.script(
    { calls: [{ name: 'write_workspace_file', arguments: { repo_id: repo, path: 'login.robot', content: TEST } }] },
    { calls: [{ name: 'propose_workspace_run', arguments: { repo_id: repo, path: 'login.robot' } }] },
    { calls: [{ name: 'propose_workspace_accept', arguments: { repo_id: repo } }] },
    { text: 'The change is in the project.' },
  );
  await page.getByTestId('assistant-autonomous-switch').click();
  await page.getByTestId('assistant-auto-accept').check();
  await expect(page.getByTestId('assistant-autonomous')).toContainText('straight into the project');
  await prompt(page).fill(`Build a login test for project ${repo}`);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(log(page)).toContainText('The change is in the project.', { timeout: 60_000 });
  await expect(page.getByTestId('assistant-auto-accept')).toBeChecked();
  await expect(log(page).getByTestId('assistant-action')).toHaveCount(0);
  expect(fs.readFileSync(path.join(shop.dir, 'login.robot'), 'utf8')).toContain('Login Works');
});

test('one click approves everything that waits', async ({ page, request }) => {
  test.setTimeout(60_000);
  const { model } = chat;
  const add = (name: string) => ({
    name: 'POST /repos',
    params: { name, repo_type: 'local', local_path: shop.dir },
  });
  const names = [`chat-e2e-all-a-${Date.now()}`, `chat-e2e-all-b-${Date.now()}`];
  model.script(
    { calls: names.map((n) => ({ name: 'call_action', arguments: add(n) })) },
    { text: 'Both are done.' },
  );
  await prompt(page).fill('Add two projects');
  await page.getByRole('button', { name: 'Send' }).click();
  await page.getByTestId('assistant-approve-all-button').click({ timeout: 15_000 });
  await expect(log(page)).toContainText('Both are done.', { timeout: 30_000 });
  await expect(page.getByTestId('assistant-approve-all')).toHaveCount(0);
  const repos = await (await request.get(`${API}/repos`, { headers: bearer(chat.token) })).json();
  expect(repos.map((r: { name: string }) => r.name)).toEqual(expect.arrayContaining(names));
});
