/**
 * Flow Editor — [Template] data-driven rows table (Story FE-TPL).
 * A data-driven test renders its rows as an editable table node; adding a row
 * round-trips into the .robot via the Code tab.
 */
import { test, expect, type Page } from '@playwright/test';
import { API, loginAndGoToDashboard } from '../helpers';

const EMAIL = 'admin@roboscope.local';
const PASSWORD = 'admin123';

const SEED_ROBOT = `*** Test Cases ***
Addition
    [Template]    Add Should Be
    1    2    3
    5    7    12

Second Addition
    [Template]    Add Should Be
    2    2    4
`;

async function getAuthToken(page: Page): Promise<string> {
  const res = await page.request.post(`${API}/auth/login`, { data: { email: EMAIL, password: PASSWORD } });
  return (await res.json()).access_token as string;
}

async function createSeedRepo(page: Page, token: string): Promise<number> {
  const repoName = `flow-tpl-e2e-${Date.now()}`;
  const localPath = `/tmp/roboscope-flow-tpl-${Date.now()}`;
  const res = await page.request.post(`${API}/repos`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { name: repoName, repo_type: 'local', local_path: localPath },
  });
  expect(res.status()).toBe(201);
  const repoId = (await res.json()).id as number;
  await page.request.post(`${API}/explorer/${repoId}/file`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { path: 'tests/tpl.robot', content: SEED_ROBOT },
  });
  return repoId;
}

async function openFlow(page: Page, repoId: number) {
  await page.goto(`/explorer/${repoId}`);
  await expect(page.locator('h1', { hasText: 'Explorer' })).toBeVisible({ timeout: 10_000 });
  const testsFolder = page.locator('text=/^tests$/').first();
  await expect(testsFolder).toBeVisible({ timeout: 10_000 });
  const fileRow = page.locator('text=tpl.robot').first();
  if (!(await fileRow.isVisible().catch(() => false))) await testsFolder.click();
  await expect(fileRow).toBeVisible({ timeout: 8_000 });
  await fileRow.click();
  const flowTab = page.locator('button', { hasText: /^Flow$/ }).first();
  await expect(flowTab).toBeVisible({ timeout: 8_000 });
  await flowTab.click();
  await expect(page.locator('.vue-flow__node[data-id$="-start"]').first()).toBeVisible({ timeout: 8_000 });
}

test.describe('Flow Editor — [Template] data table', () => {
  let token: string;
  let repoId: number;

  test.beforeAll(async ({ browser }) => {
    const ctx = await browser.newPage();
    token = await getAuthToken(ctx);
    repoId = await createSeedRepo(ctx, token);
    await ctx.close();
  });

  test.afterAll(async ({ browser }) => {
    const ctx = await browser.newPage();
    const t = await getAuthToken(ctx);
    await ctx.request.delete(`${API}/repos/${repoId}`, { headers: { Authorization: `Bearer ${t}` } });
    await ctx.close();
  });

  test.beforeEach(async ({ page }) => {
    await loginAndGoToDashboard(page);
  });

  test('renders the data table and adds a row that round-trips to code', async ({ page }) => {
    await openFlow(page, repoId);

    const table = page.getByTestId('flow-template-table');
    await expect(table).toBeVisible({ timeout: 8_000 });
    await expect(table.locator('tr')).toHaveCount(2);

    // Add a row. The controls live inside a vue-flow node on a transformed
    // canvas; dispatch the DOM click directly so the pane can't intercept it.
    await page.getByTestId('flow-template-add-row').dispatchEvent('click');
    await expect(table.locator('tr')).toHaveCount(3);
    const newRowCells = table.locator('tr').nth(2).getByTestId('flow-template-cell');
    await newRowCells.nth(0).fill('9');
    await newRowCells.nth(1).fill('1');
    await newRowCells.nth(2).fill('10');
    await newRowCells.nth(2).blur();

    // Round-trip via Code tab.
    const codeTab = page.locator('button', { hasText: /^Code$/ }).first();
    await codeTab.click();
    const code = page.locator('.cm-content');
    await expect(code).toBeVisible({ timeout: 8_000 });
    const text = await code.innerText();
    expect(text).toContain('[Template]    Add Should Be');
    expect(text).toContain('9');
    expect(text).toContain('10');
  });

  test('a cell being typed survives a graph rebuild that lands before its blur', async ({ page }) => {
    // The flake behind "the 9 is missing": the keyword signatures load in the
    // background and rebuild the graph when they arrive. A rebuild re-renders
    // the table, and Vue resets every cell input to the committed value, so a
    // cell typed but not yet blurred lost its text (and its change event).
    // Hold the keyword requests and release them while a cell is being typed.
    let release!: () => void;
    const gate = new Promise<void>((r) => { release = r; });
    const held: Promise<void>[] = [];
    const hold = (body: object) => (route: import('@playwright/test').Route) => {
      held.push(gate.then(() => route.fulfill({ json: body })));
    };
    const kw = { name: 'Add Should Be', library: 'Tpl', args: ['a', 'b', 'expected'] };
    await page.route('**/api/v1/environments/*/keywords*', hold({ status: 'ready', keywords: [{ ...kw, shortdoc: '' }] }));
    await page.route('**/api/v1/ai/rf-knowledge/keywords*', hold({ results: [{ ...kw, doc: '' }] }));

    await openFlow(page, repoId);
    const table = page.getByTestId('flow-template-table');
    await expect(table).toBeVisible({ timeout: 8_000 });
    await page.getByTestId('flow-template-add-row').dispatchEvent('click');
    const cells = table.locator('tr').nth(2).getByTestId('flow-template-cell');
    await cells.nth(0).fill('9');

    await expect.poll(() => held.length).toBeGreaterThan(0);
    release();
    await Promise.all(held);
    await expect(cells.nth(0)).toHaveValue('9');

    await cells.nth(1).fill('1');
    await cells.nth(2).fill('10');
    await cells.nth(2).blur();
    await page.locator('button', { hasText: /^Code$/ }).first().click();
    const code = page.locator('.cm-content');
    await expect(code).toBeVisible({ timeout: 8_000 });
    // CodeMirror renders the separator as NBSPs.
    expect((await code.innerText()).replace(/\u00a0/g, ' ')).toContain('9    1    10');
  });

  test('editing the SECOND test case does not reset the active item to the first (regression: deep form-watcher reset)', async ({ page }) => {
    // Fixtures with a single test case can't catch a reset-to-index-0
    // regression (item 0 is the only item, so a reset is invisible).
    // This test deliberately activates test case #2 first, mutates its
    // table, and asserts the UI is STILL anchored on #2 afterward.
    await openFlow(page, repoId);

    const secondTab = page.locator('.flow-item-tab', { hasText: 'Second Addition' });
    await expect(secondTab).toBeVisible({ timeout: 8_000 });
    await secondTab.click();
    await expect(secondTab).toHaveClass(/active/);

    const table = page.getByTestId('flow-template-table');
    await expect(table).toBeVisible({ timeout: 8_000 });
    await expect(table.locator('tr')).toHaveCount(1);

    await page.getByTestId('flow-template-add-row').dispatchEvent('click');
    await expect(table.locator('tr')).toHaveCount(2);
    const newRowCells = table.locator('tr').nth(1).getByTestId('flow-template-cell');
    await newRowCells.nth(0).fill('3');
    await newRowCells.nth(1).fill('3');
    await newRowCells.nth(2).fill('6');
    await newRowCells.nth(2).blur();

    // If the deep form-watcher regressed and reset activeItemIndex to 0,
    // this tab would no longer be `.active` (the canvas would have
    // silently jumped back to "Addition").
    await expect(secondTab).toHaveClass(/active/);

    // Round-trip: the new row must land under "Second Addition", and
    // the first test case's original rows must be untouched. Avoid
    // matching multi-space runs directly — CodeMirror renders
    // indentation as NBSP, not plain spaces.
    const codeTab = page.locator('button', { hasText: /^Code$/ }).first();
    await codeTab.click();
    const code = page.locator('.cm-content');
    await expect(code).toBeVisible({ timeout: 8_000 });
    const text = await code.innerText();
    expect(text).toContain('Second Addition');
    expect(text.match(/\b6\b/)).toBeTruthy();
    // Original rows from BOTH test cases survive untouched.
    expect(text).toContain('12');
    expect(text).toContain('Addition');
  });
});
