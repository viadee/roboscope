/**
 * Accessibility gate (Gate 4) for the assistant's chat (#101): the start page
 * with the prompt, and a conversation with pending actions and a plan, have no
 * critical or serious WCAG 2.1 A/AA violations. Run against the scripted model
 * (`fixtures/scripted-model.ts`).
 */
import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { seedConversation } from '../fixtures/scripted-model';
import { openStartPage, setUpChat, tearDownChat, type Chat } from '../fixtures/chat-setup';

test.describe.configure({ mode: 'serial' });

let chat: Chat;
let reading: number;
let pending: number;

test.beforeAll(async ({ request }) => {
  chat = await setUpChat(request);
  const { model, token, repo } = chat;
  const file = (path: string) => ({
    name: 'call_action',
    arguments: { name: 'POST /explorer/{repo_id}/file', params: { repo_id: repo.id, path, content: '' } },
  });
  reading = await seedConversation(request, token, model, 'Which projects are there?', {
    text: 'There is one project.',
  });
  pending = await seedConversation(
    request,
    token,
    model,
    'Create two files, then set up a project',
    {
      calls: [{ name: 'call_action', arguments: { name: 'GET /repos/{repo_id}', params: { repo_id: repo.id } } }],
    },
    {
      text: 'Two files, and a plan for the project.',
      calls: [
        file('a.robot'),
        file('b.robot'),
        {
          name: 'propose_plan',
          arguments: {
            steps: [
              { name: 'POST /repos', params: { name: 'chat-e2e-a11y', repo_type: 'local', local_path: repo.dir } },
              { name: 'POST /repos/{repo_id}/sync', params: { repo_id: { from_step: 1, field: 'id' } } },
            ],
          },
        },
      ],
    },
  );
});

test.afterAll(async ({ request }) => {
  await tearDownChat(request, chat);
});

async function expectNoBlockingViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
  const blocking = results.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious');
  expect(blocking, JSON.stringify(blocking, null, 2)).toHaveLength(0);
}

test('the start page with the prompt has no critical / serious violations', async ({ page }) => {
  await openStartPage(page);
  await expect(page.locator('#assistant-input')).toBeVisible();
  await expect(page.getByTestId(`conversation-open-${reading}`)).toBeVisible();
  await expect(page.getByTestId(`conversation-open-${pending}`)).toBeVisible();
  await expectNoBlockingViolations(page);
  // Headings in order: the page's h1 before the chat's h2s.
  const levels = await page.locator('main h1, main h2, .page-content h1, .page-content h2').evaluateAll(
    (els) => els.map((e) => e.tagName),
  );
  expect(levels[0]).toBe('H1');
});

test('a conversation with pending actions has no critical / serious violations', async ({ page }) => {
  await openStartPage(page);
  await page.getByTestId(`conversation-open-${pending}`).click();
  await expect(page.getByTestId('assistant-action')).toHaveCount(4); // two single, two plan steps
  await expect(page.getByTestId('assistant-plan')).toBeVisible();
  await expect(page.getByTestId('assistant-block-repo').getByRole('link')).toBeVisible();
  await expectNoBlockingViolations(page);

  // And with a card's values open for editing.
  await page.getByTestId('assistant-action').first().getByRole('button', { name: 'Edit' }).click();
  await expectNoBlockingViolations(page);
});
