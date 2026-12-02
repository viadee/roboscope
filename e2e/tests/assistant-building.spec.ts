/**
 * Building a test in the chat (#112, #113, #120), against the scripted stand-in
 * model. The assistant writes a test in its workspace, the diff shows as a
 * building block, the user approves the accept, and the file is in the project.
 *
 * The session part needs the harness's stand-in engine in the backend
 * (`ROBOSCOPE_ENGINE=standin_engine`, `PYTHONPATH=cli/tests`,
 * `STANDIN_PAGE=e2e/fixtures/standin-page.json`) and is skipped unless the
 * test run says so with `E2E_STANDIN_ENGINE=1`: a real engine would open a browser.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { API } from '../helpers';
import { bearer } from '../fixtures/scripted-model';
import { openStartPage, setUpChat, tearDownChat, type Chat } from '../fixtures/chat-setup';

test.describe.configure({ mode: 'serial' });

let chat: Chat;

test.beforeAll(async ({ request }) => {
  chat = await setUpChat(request);
});

test.afterAll(async ({ request }) => {
  await tearDownChat(request, chat);
});

test.beforeEach(async ({ page }) => {
  await openStartPage(page);
});

const prompt = (page: Page) => page.locator('#assistant-input');
const log = (page: Page) => page.getByTestId('assistant-chat').getByRole('log');

const TEST = '*** Test Cases ***\nLogin Works\n    Log    the login page opens\n';

test('the assistant writes a test in its workspace; the user approves the diff; the file is in the project', async ({
  page,
}) => {
  const { model, repo } = chat;
  model.script(
    {
      text: 'I write the test in my workspace.',
      calls: [{ name: 'write_workspace_file', arguments: { repo_id: repo.id, path: 'login.robot', content: TEST } }],
    },
    {
      text: 'Here is the change for you to accept.',
      calls: [{ name: 'propose_workspace_accept', arguments: { repo_id: repo.id } }],
    },
    { text: 'login.robot is now in the project.' },
  );
  await prompt(page).fill(`Build a test for project ${repo.id} that checks the login page`);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page).toHaveURL(/\/assistant\/\d+$/);

  // The diff as a building block, before anything reaches the project.
  const card = page.getByTestId('assistant-action');
  await expect(card).toContainText("Accept the assistant's changes");
  await expect(card.getByTestId('assistant-action-state')).toHaveText(/Waiting for your approval/);
  const diff = log(page).getByTestId('assistant-block-workspace').first();
  await expect(diff).toContainText(`Workspace of repository ${repo.id}`);
  await expect(diff).toContainText('+Login Works');
  expect(fs.existsSync(path.join(repo.dir, 'login.robot'))).toBe(false);

  await card.getByRole('button', { name: 'Approve' }).click();
  await expect(card.getByTestId('assistant-action-state')).toHaveText('Done.');
  await expect(log(page)).toContainText('login.robot is now in the project.');
  expect(fs.readFileSync(path.join(repo.dir, 'login.robot'), 'utf-8')).toBe(TEST);
  expect(model.left()).toBe(0);
});

test('a code file is refused in the workspace', async ({ page }) => {
  const { model, repo } = chat;
  model.script(
    { calls: [{ name: 'write_workspace_file', arguments: { repo_id: repo.id, path: 'helper.py', content: 'x = 1\n' } }] },
    { text: 'I may not write Python files.' },
  );
  await prompt(page).fill('Write a helper library');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(log(page)).toContainText('I may not write Python files.');
  // The refusal is what the model was told; nothing reaches the project.
  const result = model.requests.at(-1)!.messages.at(-1)!.content ?? '';
  expect(result).toMatch(/^Error:/);
  expect(fs.existsSync(path.join(repo.dir, 'helper.py'))).toBe(false);
});

// --- a session on the server with the stand-in engine --------------------------

async function setSetting(request: APIRequestContext, key: string, value: string) {
  const res = await request.patch(`${API}/settings`, {
    headers: bearer(chat.token),
    data: { settings: [{ key, value }] },
  });
  if (!res.ok()) throw new Error(`${key}: ${res.status()} ${await res.text()}`);
}

test.describe('with a session on the server', () => {
  test.skip(!process.env.E2E_STANDIN_ENGINE, 'needs the backend started with the stand-in engine');

  let envId: number;
  let shop: { id: number; dir: string };

  test.beforeAll(async ({ request }) => {
    await setSetting(request, 'features.assistantTestBuilding', 'true');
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
    // Switching test building off ends every session; the repository goes with the chat's teardown.
    await setSetting(request, 'features.assistantTestBuilding', 'false');
    await request.delete(`${API}/environments/${envId}`, { headers: bearer(chat.token) });
    fs.rmSync(shop.dir, { recursive: true, force: true });
  });

  test('the user approves a session on a mapped target and sees the screenshot of what the assistant observed', async ({
    page,
    request,
  }) => {
    const { model } = chat;
    model.script(
      {
        text: 'I need to look at the shop first.',
        calls: [{ name: 'propose_session_start', arguments: { repo_id: shop.id, target: 'shop' } }],
      },
      { calls: [{ name: 'observe_session', arguments: {} }] },
      { text: 'I see the login page with a Log in button.' },
    );
    await prompt(page).fill(`Look at the shop of project ${shop.id}`);
    await page.getByRole('button', { name: 'Send' }).click();

    const card = page.getByTestId('assistant-action');
    await expect(card).toContainText('Start a session on the server');
    await expect(card).toContainText('shop');
    await card.getByRole('button', { name: 'Approve' }).click();
    await expect(card.getByTestId('assistant-action-state')).toHaveText('Done.');

    await expect(log(page)).toContainText('I see the login page with a Log in button.');
    const shot = log(page).getByTestId('assistant-block-screenshot');
    await expect(shot).toContainText('Screenshot of the session');
    await expect(shot.getByTestId('assistant-screenshot')).toHaveAttribute('src', /^blob:/);
    // The model got the page's digest with its verified locator, never the image.
    const observed = model.requests.at(-1)!.messages.at(-1)!.content ?? '';
    expect(observed).toContain('button "Log in"  role=button[name="Log in"]');
    expect(observed).toContain('shown to the user (not to you)');

    const id = Number(page.url().split('/').pop());
    const state = await request.get(`${API}/sessions/${id}`, { headers: bearer(chat.token) });
    expect((await state.json())?.target).toBe('shop');
    await request.delete(`${API}/sessions/${id}`, { headers: bearer(chat.token) });
  });
});
