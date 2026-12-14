/**
 * A fresh administrator lands on the start page, follows the setup card's
 * steps through the UI (switch on, add a provider, allow it for the assistant)
 * and ends with the prompt. Each step's button deep-links into the settings.
 * Needs a database without AI providers other than the scripted one.
 */
import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { API } from '../helpers';
import { openStartPage } from '../fixtures/chat-setup';
import {
  PROVIDER_NAME,
  adminToken,
  bearer,
  removeScriptedProviders,
  setAssistantFlag,
  startScriptedModel,
  type ScriptedModel,
} from '../fixtures/scripted-model';

let model: ScriptedModel;
let token: string;

test.beforeAll(async ({ request }) => {
  model = await startScriptedModel();
  token = await adminToken(request);
  await setAssistantFlag(request, token, false);
  await removeScriptedProviders(request, token);
  const others = await (await request.get(`${API}/ai/providers`, { headers: bearer(token) })).json();
  expect(others, 'this spec needs a database without other AI providers').toEqual([]);
});

test.afterAll(async ({ request }) => {
  await removeScriptedProviders(request, token);
  await setAssistantFlag(request, token, false);
  await model.close();
});

/** No critical or serious WCAG 2 A/AA violation inside `selector`. */
async function expectAccessible(page: Page, selector: string) {
  const results = await new AxeBuilder({ page }).include(selector).withTags(['wcag2a', 'wcag2aa']).analyze();
  expect(results.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious')).toEqual([]);
}

const card = (page: Page) => page.getByTestId('assistant-setup');
const step = (page: Page, id: string) => page.getByTestId(`assistant-setup-step-${id}`);

async function backToStart(page: Page) {
  await page.goto('/dashboard');
  await expect(card(page)).toBeVisible();
}

// First: it needs the not-ready state the next test ends.
test('the card can be dismissed for good', async ({ page }) => {
  await openStartPage(page);
  await expect(card(page)).toBeVisible();
  await page.getByTestId('assistant-setup-dismiss').click();
  await expect(card(page)).toHaveCount(0);
  await page.reload();
  await expect(page.locator('.dashboard-grid')).toBeVisible();
  await expect(card(page)).toHaveCount(0);
});

test('fresh admin: follow the setup card to the prompt', async ({ page }) => {
  test.setTimeout(60_000);
  await openStartPage(page);
  await expect(card(page)).toBeVisible();
  for (const id of ['enable', 'provider', 'optIn']) {
    await expect(step(page, id)).toHaveAttribute('data-done', 'false');
  }
  await expect(page.locator('#assistant-input')).toHaveCount(0);
  await expect(page.locator('.dashboard-grid')).toBeVisible();
  await expectAccessible(page, '[data-testid="assistant-setup"]');

  // 1. Switch on: the deep link opens the tab, the switch has the focus.
  await page.getByTestId('assistant-setup-go-enable').click();
  await expect(page).toHaveURL(/\/settings\?tab=ai&focus=features\.assistant$/);
  const row = page.getByTestId('setting-features.assistant');
  await expect(row).toHaveClass(/setting-highlight/);
  const toggle = row.getByRole('switch', { name: 'Switch on the assistant' });
  await expect(toggle).toBeFocused();
  await expectAccessible(page, '.page-content');
  await page.keyboard.press('Space');
  await expect(toggle).toBeChecked();
  await page.getByTestId('unsaved-save').click();
  await expect(page.getByTestId('unsaved-bar')).toHaveCount(0);

  await backToStart(page);
  await expect(step(page, 'enable')).toHaveAttribute('data-done', 'true');
  await expect(step(page, 'provider')).toHaveAttribute('data-done', 'false');

  // 2. Add a provider (not yet allowed for the assistant).
  await page.getByTestId('assistant-setup-go-provider').click();
  await expect(page).toHaveURL(/\/settings\?tab=ai&focus=providers$/);
  const providers = page.getByTestId('settings-providers');
  await expect(providers).toHaveClass(/setting-highlight/);
  await providers.getByRole('button', { name: /Add Provider/i }).click();
  const dialog = page.locator('.modal').filter({ hasText: /Add Provider/i });
  await dialog.locator('select').first().selectOption('ollama');
  await dialog.locator('.form-group', { hasText: 'Name' }).locator('input').fill(PROVIDER_NAME);
  await dialog.locator('.form-group', { hasText: 'Model' }).first().locator('input').fill('scripted');
  await dialog.locator('.form-group', { hasText: 'Base URL' }).locator('input').fill(model.baseUrl);
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(providers.getByText(PROVIDER_NAME)).toBeVisible();

  await backToStart(page);
  await expect(step(page, 'provider')).toHaveAttribute('data-done', 'true');
  await expect(step(page, 'optIn')).toHaveAttribute('data-done', 'false');

  // 3. Allow it for the assistant.
  await page.getByTestId('assistant-setup-go-optIn').click();
  await expect(page).toHaveURL(/\/settings\?tab=ai&focus=providers$/);
  await page.getByTestId('settings-providers').getByTitle('Edit').click();
  const edit = page.locator('.modal').filter({ hasText: /Edit Provider/i });
  await edit.getByTestId('provider-opt-in').check();
  await edit.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByTestId('provider-assistant-opt-in')).toBeVisible();

  // Ready: no card, the prompt, and a permanent entry in the sidebar.
  await page.goto('/dashboard');
  await expect(page.locator('#assistant-input')).toBeVisible();
  await expect(card(page)).toHaveCount(0);
  const nav = page.locator('.sidebar-nav').getByRole('link', { name: 'Assistant' });
  await expect(nav).toBeVisible();
  await page.goto('/runs');
  await nav.click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.locator('#assistant-input')).toBeVisible();
});
