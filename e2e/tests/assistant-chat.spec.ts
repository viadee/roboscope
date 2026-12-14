/**
 * The assistant's chat in the browser (#101), against the scripted stand-in
 * model (`fixtures/scripted-model.ts`), which the running backend reaches as an
 * opted-in Ollama provider. Every action used needs no network: a local-folder
 * repository, explorer files, a run of one passing test.
 */
import fs from 'node:fs';
import path from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { API } from '../helpers';
import { bearer, seedConversation, setAssistantFlag, setOptIn } from '../fixtures/scripted-model';
import { openStartPage, setUpChat, tabTo, tearDownChat, type Chat } from '../fixtures/chat-setup';

test.describe.configure({ mode: 'serial' });

let chat: Chat;
/** Seeded: a conversation with two pending actions, and a reading one. */
let twoPending: number;
let reading: number;

const createFile = (repoId: number, file: string) => ({
  name: 'call_action',
  arguments: {
    name: 'POST /explorer/{repo_id}/file',
    params: { repo_id: repoId, path: file, content: '*** Test Cases ***\nNew\n    Log    new\n' },
  },
});

test.beforeAll(async ({ request }) => {
  chat = await setUpChat(request);
  const { model, token, repo } = chat;
  twoPending = await seedConversation(request, token, model, 'Create two test files', {
    text: 'I will create both files.',
    calls: [createFile(repo.id, 'one.robot'), createFile(repo.id, 'two.robot')],
  });
  reading = await seedConversation(
    request,
    token,
    model,
    'Which projects are there?',
    { calls: [{ name: 'call_action', arguments: { name: 'GET /repos', params: {} } }] },
    { text: `There is the project ${repo.name}.` },
  );
});

test.afterAll(async ({ request }) => {
  await tearDownChat(request, chat);
});

test.beforeEach(async ({ page }) => {
  await openStartPage(page);
});

const prompt = (page: Page) => page.locator('#assistant-input');
const log = (page: Page) => page.getByTestId('assistant-chat').getByRole('log');

/** From the start page's recent list onto the conversation's own page (#103). */
async function openConversation(page: Page, id: number) {
  await page.getByTestId(`conversation-open-${id}`).click();
  await expect(page).toHaveURL(new RegExp(`/assistant/${id}$`));
  await expect(log(page)).toBeVisible();
}

test('without a provider the start page shows the setup card, not the prompt', async ({
  page,
  request,
}) => {
  await setOptIn(request, chat.token, chat.providerId, false);
  try {
    await page.reload();
    const setup = page.getByTestId('assistant-setup');
    await expect(setup).toBeVisible();
    await expect(page.getByTestId('assistant-setup-step-optIn')).toHaveAttribute('data-done', 'false');
    await expect(prompt(page)).toHaveCount(0);
    await expect(page.locator('h1')).toHaveText('Dashboard');
    await expect(page.locator('.dashboard-grid')).toBeVisible();

    await setAssistantFlag(request, chat.token, false);
    await page.reload();
    await expect(page.getByTestId('assistant-setup-step-enable')).toHaveAttribute('data-done', 'false');
    await expect(page.locator('.dashboard-grid')).toBeVisible();
    await expect(prompt(page)).toHaveCount(0);
  } finally {
    await setAssistantFlag(request, chat.token, true);
    await setOptIn(request, chat.token, chat.providerId, true);
  }
});

test('with a provider: prompt, tiles, recent conversations and the dashboard', async ({ page }) => {
  await expect(prompt(page)).toBeVisible();
  await expect(page.getByTestId('assistant-provider')).toContainText('Scripted e2e model');
  await expect(page.getByTestId('assistant-tiles').getByRole('button')).toHaveCount(5);
  const recent = page.getByTestId('assistant-recent');
  await expect(recent.getByTestId(`conversation-open-${twoPending}`)).toHaveText('Create two test files');
  await expect(recent.getByTestId(`conversation-open-${reading}`)).toHaveText('Which projects are there?');
  await expect(page.locator('h1')).toHaveText('Dashboard');
  await expect(page.locator('.dashboard-grid')).toBeVisible();

  // A tile fills the prompt and does not send.
  const tile = page.getByTestId('assistant-tiles').getByRole('button').first();
  await tile.click();
  await expect(prompt(page)).toHaveValue((await tile.textContent())!.trim());
  await expect(prompt(page)).toBeFocused();
  await expect(log(page)).toHaveCount(0);
});

test('a reading question ends in an answer with a linked building block', async ({ page }) => {
  const { model, repo } = chat;
  model.script(
    { calls: [{ name: 'find_action', arguments: { query: 'repository' } }] },
    { calls: [{ name: 'call_action', arguments: { name: 'GET /repos/{repo_id}', params: { repo_id: repo.id } } }] },
    { text: ['The project ', `${repo.name} is a local folder.`] },
  );
  await prompt(page).fill(`Tell me about project ${repo.id}`);
  await page.getByRole('button', { name: 'Send' }).click();

  // The first message opens the conversation's own page; the answer streams there.
  await expect(page).toHaveURL(/\/assistant\/\d+$/);
  await expect(page.getByTestId('assistant-tiles')).toHaveCount(0);
  await expect(log(page)).toContainText(`${repo.name} is a local folder.`);
  await expect(page.locator('h1')).toHaveText(`Tell me about project ${repo.id}`);
  const block = log(page).getByTestId('assistant-block-repo');
  await expect(block).toContainText('Local folder');
  await block.getByRole('link', { name: repo.name }).click();
  await expect(page).toHaveURL(new RegExp(`/explorer/${repo.id}$`));
  expect(model.left()).toBe(0);
});

test('a plan: edit a value, approve the plan, see the outcome', async ({ page, request }) => {
  const { model, token } = chat;
  const dir = fs.mkdtempSync(path.join(chat.repo.dir, 'plan-'));
  model.script(
    {
      text: 'Here is the plan.',
      calls: [
        {
          name: 'propose_plan',
          arguments: {
            steps: [
              { name: 'POST /repos', params: { name: 'chat-e2e-typo', repo_type: 'local', local_path: dir } },
              {
                name: 'POST /explorer/{repo_id}/file',
                params: {
                  repo_id: { from_step: 1, field: 'id' },
                  path: 'first.robot',
                  content: '*** Test Cases ***\nFirst\n    Log    first\n',
                },
              },
            ],
          },
        },
      ],
    },
    { text: 'The project is set up with its first test.' },
  );
  await prompt(page).fill('Set up a project in a local folder with a first test');
  await prompt(page).press('Enter');

  const plan = page.getByTestId('assistant-plan');
  await expect(plan.getByTestId('assistant-plan-step')).toHaveCount(2);
  const first = plan.getByTestId('assistant-plan-step').nth(0);
  await expect(first).toContainText('Add a repository');
  await expect(plan.getByTestId('assistant-plan-step').nth(1)).toContainText('the result of step 1: id');

  await first.getByRole('button', { name: 'Edit' }).click();
  const nameInput = first.getByLabel('Name');
  await expect(nameInput).toBeFocused();
  await nameInput.fill('chat-e2e-planned');
  await first.getByRole('button', { name: 'Save' }).click();
  await expect(first).toContainText('chat-e2e-planned');

  await plan.getByTestId('assistant-plan-approve').click();
  await expect(plan.getByTestId('assistant-action-state')).toHaveText(['Done.', 'Done.']);
  await expect(log(page)).toContainText('The project is set up with its first test.');

  const repos = await (await request.get(`${API}/repos`, { headers: bearer(token) })).json();
  expect(repos.map((r: { name: string }) => r.name)).toContain('chat-e2e-planned');
  expect(fs.existsSync(path.join(dir, 'first.robot'))).toBe(true);
});

test('pending actions survive a reload and can still be approved and declined', async ({ page }) => {
  const { model, repo } = chat;
  await openConversation(page, twoPending);
  await expect(page.getByTestId('assistant-action-state')).toHaveText([
    /Waiting for your approval/,
    /Waiting for your approval/,
  ]);

  // The page has the window's height, not a fixed box: the chat ends at the
  // bottom of the window, the prompt in view.
  const view = page.viewportSize()!;
  const chatBox = (await page.getByTestId('assistant-chat').boundingBox())!;
  expect(chatBox.y + chatBox.height).toBeGreaterThan(view.height - 80);
  expect(chatBox.y + chatBox.height).toBeLessThanOrEqual(view.height);
  expect(await log(page).evaluate((el) => getComputedStyle(el).maxHeight)).toBe('none');

  // Reload, back and forward keep the conversation: its id is in the address.
  await page.reload();
  await expect(page).toHaveURL(new RegExp(`/assistant/${twoPending}$`));
  await expect(page.locator('h1')).toHaveText('Create two test files');
  await page.goBack();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(log(page)).toHaveCount(0);
  await page.goForward();
  await expect(page).toHaveURL(new RegExp(`/assistant/${twoPending}$`));
  const cards = page.getByTestId('assistant-action');
  await expect(cards).toHaveCount(2);

  model.script({ text: 'one.robot is created.' });
  await cards.nth(0).getByRole('button', { name: 'Approve' }).click();
  await expect(cards.nth(0).getByTestId('assistant-action-state')).toHaveText('Done.');
  await expect(log(page)).toContainText('one.robot is created.');

  await cards.nth(1).getByRole('button', { name: 'Decline' }).click();
  await expect(cards.nth(1).getByTestId('assistant-action-state')).toHaveText(/Declined/);

  expect(fs.existsSync(path.join(repo.dir, 'one.robot'))).toBe(true);
  expect(fs.existsSync(path.join(repo.dir, 'two.robot'))).toBe(false);
});

test('a run goes on in the conversation when it ends', async ({ page }) => {
  test.setTimeout(90_000);
  const frames: string[] = [];
  page.on('websocket', (ws) => ws.on('framereceived', (f) => frames.push(String(f.payload))));
  await page.reload();
  const { model, repo } = chat;
  model.script(
    {
      calls: [
        {
          name: 'call_action',
          arguments: { name: 'POST /runs', params: { repository_id: repo.id, target_path: 'suite.robot' } },
        },
      ],
    },
    { text: 'The run has started.' },
    { text: 'The run passed.' },
  );
  await prompt(page).fill('Run the tests');
  await prompt(page).press('Enter');
  const card = page.getByTestId('assistant-action');
  await expect(card).toContainText('Start a run');
  await card.getByRole('button', { name: 'Approve' }).click();

  // The run ends on the server; the notification socket brings the rest.
  await expect(log(page)).toContainText('The run passed.', { timeout: 60_000 });
  await expect(card.getByTestId('assistant-action-state')).toHaveText('Done.');
  await expect(card.getByTestId('assistant-block-run')).toContainText('Run #');
  await expect(page.getByTestId('assistant-continuing')).toHaveCount(0);
  // Brought by the socket, not by the fallback poll.
  expect(frames.some((f) => f.includes('assistant_conversation') && f.includes('"idle"'))).toBe(true);
});

test('a browser that misses the end of the run still shows the outcome', async ({ page }) => {
  test.setTimeout(90_000);
  // The notification socket drops every `idle`: only the fallback can update the page.
  await page.routeWebSocket('**/ws/notifications**', (ws) => {
    const server = ws.connectToServer();
    server.onMessage((m) => {
      if (!String(m).includes('"idle"')) ws.send(m);
    });
  });
  await page.reload();
  const { model, repo } = chat;
  model.script(
    {
      calls: [
        {
          name: 'call_action',
          arguments: { name: 'POST /runs', params: { repository_id: repo.id, target_path: 'suite.robot' } },
        },
      ],
    },
    { text: 'Started again.', delayMs: 1500 },
    { text: 'The second run passed.', delayMs: 1500 },
  );
  await prompt(page).fill('Run the tests again');
  await prompt(page).press('Enter');
  const card = page.getByTestId('assistant-action');
  await card.getByRole('button', { name: 'Approve' }).click();

  await expect(log(page)).toContainText('The second run passed.', { timeout: 60_000 });
  await expect(card.getByTestId('assistant-action-state')).toHaveText('Done.');
  await expect(page.getByTestId('assistant-continuing')).toHaveCount(0);
});

test('keyboard only: tile, send, stop, edit, approve, decline, link; focus stays in the prompt', async ({
  page,
}) => {
  const { model, repo } = chat;
  // A tile, by keyboard: it fills the prompt and moves the focus there.
  await expect(prompt(page)).toBeVisible();
  await tabTo(page, page.getByTestId('assistant-tiles').getByRole('button').first());
  await page.keyboard.press('Enter');
  await expect(prompt(page)).toBeFocused();

  // Send with Enter; the answer streams into the live region, the focus stays.
  model.script({ text: Array.from({ length: 30 }, (_, i) => `word${i} `), delayMs: 150 });
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type('Tell me a long story');
  await page.keyboard.press('Enter');
  await expect(log(page)).toHaveAttribute('aria-live', 'polite');
  await expect(log(page)).toContainText('word3');
  await expect(prompt(page)).toBeFocused();
  // Marked, to see that the end of the stream keeps this element: a re-inserted
  // answer would be read out a second time.
  await log(page)
    .locator('.assistant__msg--assistant')
    .last()
    .evaluate((el) => (el.dataset.streamed = 'yes'));

  // Stop, by keyboard.
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Stop' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Send' })).toBeVisible();
  await expect(log(page)).not.toContainText('word29');
  await expect(prompt(page)).toBeFocused();
  await expect(log(page).locator('[data-streamed="yes"]')).toContainText('word3');

  // Two pending actions: edit and approve one, decline the other. They are
  // above the prompt, so Shift+Tab reaches them.
  model.script(
    { calls: [createFile(repo.id, 'kb-one.robot'), createFile(repo.id, 'kb-two.robot')] },
    { text: 'Done with the keyboard.' },
  );
  await prompt(page).focus();
  await page.keyboard.type('Create two more files');
  await page.keyboard.press('Enter');
  const cards = page.getByTestId('assistant-action');
  await expect(cards).toHaveCount(2);

  await tabTo(page, cards.nth(0).getByRole('button', { name: 'Edit' }), 'Shift+Tab');
  await page.keyboard.press('Enter');
  // The first value has the focus; the file name is the next one.
  await expect(cards.nth(0).getByLabel('Repository (ID)')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(cards.nth(0).getByLabel('File')).toBeFocused();
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type('kb-edited.robot');
  await page.keyboard.press('Enter'); // submits the edit form
  await expect(cards.nth(0)).toContainText('kb-edited.robot');
  await expect(cards.nth(0).getByRole('button', { name: 'Edit' })).toBeFocused();

  await tabTo(page, cards.nth(0).getByRole('button', { name: 'Approve' }), 'Shift+Tab');
  await page.keyboard.press('Enter');
  await expect(log(page)).toContainText('Done with the keyboard.');
  await expect(cards.nth(0).getByTestId('assistant-action-state')).toHaveText('Done.');
  // The decided card loses its buttons: the focus goes back to the prompt, not to the page.
  await expect(prompt(page)).toBeFocused();

  await tabTo(page, cards.nth(1).getByRole('button', { name: 'Decline' }), 'Shift+Tab');
  await page.keyboard.press('Enter');
  await expect(cards.nth(1).getByTestId('assistant-action-state')).toHaveText(/Declined/);
  await expect(prompt(page)).toBeFocused();
  expect(fs.existsSync(path.join(repo.dir, 'kb-edited.robot'))).toBe(true);

  // A building block's link, by keyboard.
  model.script(
    { calls: [{ name: 'call_action', arguments: { name: 'GET /repos/{repo_id}', params: { repo_id: repo.id } } }] },
    { text: 'Here it is.' },
  );
  await prompt(page).focus();
  await page.keyboard.type('Show the project');
  await page.keyboard.press('Enter');
  await expect(log(page)).toContainText('Here it is.');
  const link = log(page).getByTestId('assistant-block-repo').last().getByRole('link');
  await expect(link).toBeVisible(); // the block loads its repository first
  await tabTo(page, link, 'Shift+Tab');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(new RegExp(`/explorer/${repo.id}$`));
});
