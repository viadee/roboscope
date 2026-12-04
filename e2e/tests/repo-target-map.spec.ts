/**
 * The target map form of a repository (#111): a target added in the form is
 * saved as the repository's targets.toml and is there again after a reload; a
 * map the harness's loader refuses shows the server's reason and is not written.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { API, loginViaApi } from '../helpers';
import { adminToken, bearer } from '../fixtures/scripted-model';

test.describe.configure({ mode: 'serial' }); // the second test reads the map the first wrote

let token: string;
let repo: { id: number; name: string; dir: string };

test.beforeAll(async ({ request }) => {
  token = await adminToken(request);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'roboscope-map-'));
  fs.writeFileSync(path.join(dir, 'suite.robot'), '*** Test Cases ***\nPasses\n    Log    hello\n');
  const name = `map-e2e-${Date.now()}`;
  const res = await request.post(`${API}/repos`, {
    headers: bearer(token),
    data: { name, repo_type: 'local', local_path: dir },
  });
  if (!res.ok()) throw new Error(`repo: ${res.status()} ${await res.text()}`);
  repo = { id: (await res.json()).id, name, dir };
});

test.afterAll(async ({ request }) => {
  await request.delete(`${API}/repos/${repo.id}`, { headers: bearer(token) });
  fs.rmSync(repo.dir, { recursive: true, force: true });
});

async function openForm(page: Page) {
  const card = page
    .locator('.card')
    .filter({ hasText: repo.name })
    .filter({ has: page.getByTestId('target-map-open') });
  await card.getByTestId('target-map-open').click();
  await expect(page.getByTestId('target-map-form')).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await loginViaApi(page);
  await page.evaluate(() => localStorage.setItem('lang', 'en'));
  await page.goto('/repos');
});

test('a target added in the form is saved as targets.toml and shown again after a reload', async ({
  page,
}) => {
  await openForm(page);
  await expect(page.getByTestId('target-map-none')).toBeVisible();
  await expect(page.getByTestId('target-map-guard-note')).toBeVisible();

  await page.getByTestId('target-map-add').click();
  const target = page.getByTestId('target-map-target');
  await target.getByTestId('target-map-name').fill('shop');
  await target.getByTestId('target-map-technology').fill('web');
  await target.getByTestId('target-map-library').fill('Browser');
  await target.getByTestId('target-map-addresses').fill('shop.test\n*.shop.test:8443');
  await target.getByTestId('target-map-secrets').fill('SHOP_PASSWORD');
  const saved = page.waitForResponse((r) => r.url().endsWith(`/repos/${repo.id}/targets`) && r.request().method() === 'PUT');
  await page.getByTestId('target-map-save').click();
  expect((await saved).status()).toBe(200);
  await expect(page.getByTestId('target-map-error')).toHaveCount(0);

  const file = fs.readFileSync(path.join(repo.dir, 'targets.toml'), 'utf-8');
  expect(file).toContain('[shop]');
  expect(file).toContain('"*.shop.test:8443"');

  await page.reload();
  await openForm(page);
  const again = page.getByTestId('target-map-target');
  await expect(again).toHaveCount(1);
  await expect(again.getByTestId('target-map-name')).toHaveValue('shop');
  await expect(again.getByTestId('target-map-technology')).toHaveValue('web');
  await expect(again.getByTestId('target-map-addresses')).toHaveValue('shop.test\n*.shop.test:8443');
  await expect(again.getByTestId('target-map-secrets')).toHaveValue('SHOP_PASSWORD');
});

test('an address the harness cannot read shows the server reason and nothing is written', async ({
  page,
}) => {
  const before = fs.readFileSync(path.join(repo.dir, 'targets.toml'), 'utf-8');
  await openForm(page);
  const target = page.getByTestId('target-map-target').first();
  await target.getByTestId('target-map-addresses').fill('shop.test\nhttp://');
  await page.getByTestId('target-map-save').click();

  await expect(page.getByTestId('target-map-error')).toContainText("shop.addresses: 'http://' is not an address");
  expect(fs.readFileSync(path.join(repo.dir, 'targets.toml'), 'utf-8')).toBe(before);
});
