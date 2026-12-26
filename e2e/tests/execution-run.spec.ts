import { test, expect, type Page } from '@playwright/test';
import { loginAndGoToDashboard } from '../helpers';

const API = 'http://localhost:8000/api/v1';
const EMAIL = 'admin@roboscope.local';
const PASSWORD = 'admin123';

async function getAuthToken(page: Page): Promise<string> {
  const res = await page.request.post(`${API}/auth/login`, {
    data: { email: EMAIL, password: PASSWORD },
  });
  const body = await res.json();
  return body.access_token;
}

/**
 * Helper: find the Examples repo ID (or the first available repo).
 */
async function getExamplesRepoId(page: Page, token: string): Promise<number> {
  const res = await page.request.get(`${API}/repos`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const repos = await res.json();
  const examples = repos.find((r: any) => r.name === 'Examples');
  return examples?.id ?? repos[0]?.id;
}

/**
 * Helper: cancel all running/pending runs and wait for the executor to drain.
 */
async function cancelAllRuns(page: Page, token: string): Promise<void> {
  await page.request.post(`${API}/runs/cancel-all`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  // Give the executor a moment to process cancellations
  await page.waitForTimeout(2000);
}

/**
 * Helper: poll a run until it reaches a terminal state.
 * Returns the run detail object.
 */
async function pollRunToCompletion(
  page: Page,
  token: string,
  runId: number,
  // 110 × 2 s = 220 s. RoboScope runs background tasks through a single
  // ThreadPoolExecutor(max_workers=1), so under a full suite a fresh run can
  // sit queued behind other specs' tasks well past 2 min before it executes.
  // The run itself completes fine (no hang — the H4 reaper guarantees that);
  // the poll just has to out-wait the global queue.
  maxIterations = 110,
): Promise<any> {
  let detail: any;
  for (let i = 0; i < maxIterations; i++) {
    await page.waitForTimeout(2000);
    const res = await page.request.get(`${API}/runs/${runId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    detail = await res.json();
    if (['passed', 'failed', 'error', 'timeout', 'cancelled'].includes(detail.status)) {
      return detail;
    }
  }
  return detail;
}

/**
 * Dismiss a single intermediate dialog that may appear before the run overlay.
 * Returns true if a dialog was found and dismissed, false otherwise.
 */
async function dismissRunDialog(page: Page): Promise<boolean> {
  // Wait briefly for any dialog to appear
  await page.waitForTimeout(1500);

  // Environment setup dialog
  const envBtn = page.getByRole('button', { name: 'Nein, ohne starten' });
  if (await envBtn.isVisible({ timeout: 500 }).catch(() => false)) {
    await envBtn.click();
    return true;
  }

  // Missing libraries dialog — "Trotzdem ausführen" (run anyway)
  const libBtn = page.getByRole('button', { name: 'Trotzdem ausführen' });
  if (await libBtn.isVisible({ timeout: 500 }).catch(() => false)) {
    await libBtn.click();
    return true;
  }

  // Docker image stale dialog — "Trotzdem starten" (run anyway)
  const dockerBtn = page.getByRole('button', { name: 'Trotzdem starten' });
  if (await dockerBtn.isVisible({ timeout: 500 }).catch(() => false)) {
    await dockerBtn.click();
    return true;
  }

  return false;
}

// ─── API Tests (serial — share a single run to avoid executor queue buildup) ──

test.describe.serial('Execution Run — API Tests', () => {
  let token: string;
  let repoId: number;
  let runId: number;
  let completedDetail: any;

  test('POST /runs should start a test run', async ({ page }) => {
    test.setTimeout(260_000);  // poll window (220 s) + setup headroom
    token = await getAuthToken(page);
    repoId = await getExamplesRepoId(page, token);

    // Cancel any leftover runs from previous specs
    await cancelAllRuns(page, token);

    const res = await page.request.post(`${API}/runs`, {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        repository_id: repoId,
        target_path: 'calculator/basic_math.robot',
      },
    });
    expect(res.status()).toBe(201);
    const run = await res.json();
    expect(['pending', 'running']).toContain(run.status);
    expect(run.target_path).toBe('calculator/basic_math.robot');
    expect(run.id).toBeTruthy();
    runId = run.id;

    // Poll until the run completes (shared across subsequent tests)
    completedDetail = await pollRunToCompletion(page, token, runId);
    expect(['passed', 'failed']).toContain(completedDetail.status);
  });

  test('GET /runs/{id} should return run details after completion', async ({ page }) => {
    // Re-fetch to prove the endpoint works (run already completed above)
    const res = await page.request.get(`${API}/runs/${runId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const detail = await res.json();

    expect(detail.id).toBe(runId);
    expect(['passed', 'failed']).toContain(detail.status);
    expect(detail.duration_seconds).toBeGreaterThan(0);
  });

  test('GET /runs/{id}/output should return stdout', async ({ page }) => {
    const res = await page.request.get(`${API}/runs/${runId}/output`, {
      headers: { Authorization: `Bearer ${token}` },
      params: { stream: 'stdout' },
    });
    expect(res.status()).toBe(200);
    const text = await res.text();
    expect(text).toContain('Basic Math');
  });

  test('GET /runs/{id}/report should return report ID', async ({ page }) => {
    // Give extra time for report parsing
    await page.waitForTimeout(3000);

    const res = await page.request.get(`${API}/runs/${runId}/report`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(data.report_id).toBeTruthy();
  });
});

// ─── UI Tests ─────────────────────────────────────────────────────────────────

test.describe('Execution Run — UI Tests', () => {
  let token: string;
  let repoId: number;

  test.beforeEach(async ({ page }) => {
    token = await getAuthToken(page);
    repoId = await getExamplesRepoId(page, token);
    await loginAndGoToDashboard(page);
  });

  test('UI: can start a run from the execution page', async ({ page }) => {
    await page.goto('/runs');
    await expect(page.locator('h1', { hasText: 'Ausführung' })).toBeVisible({ timeout: 10_000 });

    // Open run dialog
    await page.getByRole('button', { name: /Neuer Run/ }).click();
    await expect(page.getByText('Neuen Run starten')).toBeVisible();

    // Fill form
    await page.locator('select').first().selectOption({ index: 1 }); // first repo
    await page.getByPlaceholder('tests/ oder tests/login.robot').fill('calculator/basic_math.robot');

    // Start run
    await page.getByRole('button', { name: 'Starten', exact: true }).click();

    // Handle environment setup dialog if it appears
    const envDialog = page.getByText('Umgebung einrichten?');
    if (await envDialog.isVisible({ timeout: 2000 }).catch(() => false)) {
      await page.getByRole('button', { name: 'Nein, ohne starten' }).click();
    }

    await page.waitForTimeout(2000);

    // Dialog should close
    await expect(page.getByText('Neuen Run starten')).not.toBeVisible({ timeout: 5000 });

    // The runs table should show the new run. `.first()` — the page can
    // legitimately render a second .data-table (the schedules table) when
    // schedules exist in the DB; the runs table is the first one.
    await page.waitForTimeout(1000);
    await expect(page.locator('.data-table').first()).toBeVisible();
  });

  test('UI: can start a run from explorer and see overlay', async ({ page }) => {
    // Navigate to explorer with the Examples repo
    await page.goto(`/explorer/${repoId}`);
    await expect(page.locator('h1', { hasText: 'Explorer' })).toBeVisible({ timeout: 10_000 });

    // Wait for tree to load
    await expect(page.locator('.tree-content')).toBeVisible({ timeout: 10_000 });

    // Expand calculator directory
    const calcDir = page.locator('.tree-node .node-name', { hasText: /^calculator$/ });
    await calcDir.click();

    // Wait for children to appear
    const robotFile = page.locator('.tree-node', { hasText: 'basic_math.robot' });
    await expect(robotFile).toBeVisible({ timeout: 5000 });

    // Hover over basic_math.robot to see action buttons, then click ▶
    await robotFile.hover();
    const runBtn = robotFile.locator('.node-action-btn.run');
    await expect(runBtn).toBeVisible({ timeout: 3000 });
    await runBtn.click();

    // Dismiss any intermediate dialogs that may appear before the run overlay.
    // Possible dialogs: env setup, missing libraries, Docker image stale.
    // We loop because they can appear in sequence.
    for (let i = 0; i < 3; i++) {
      const dismissed = await dismissRunDialog(page);
      if (!dismissed) break;
    }

    // Wait for the PERSISTENT success overlay rather than the transient
    // "Testlauf gestartet" toast — the toast auto-dismisses, which made this
    // assertion flaky on a cold run (dialog handling + POST latency could
    // push the toast out of view before it was polled). The overlay is the
    // real, durable success signal the test is about ("see overlay").
    await expect(page.locator('.run-overlay-success')).toBeVisible({ timeout: 30_000 });
    // File name appears in the run overlay text
    await expect(page.locator('.run-overlay-success')).toContainText('basic_math.robot');

    // Should have "Zur Ausführung" button
    await expect(page.getByRole('button', { name: 'Zur Ausführung' })).toBeVisible();

    // Close overlay — scope to the run-overlay BaseModal (which
    // contains `.run-overlay-success`) so we don't also match the
    // default-password banner's `× Schließen` dismiss button.
    // The close button lives in BaseModal's footer slot, NOT
    // inside `.run-overlay-success`, so target the modal as a
    // whole via `:has()`.
    await page.locator('.modal:has(.run-overlay-success)')
      .getByRole('button', { name: 'Schließen' })
      .click();
  });

  test('UI: execution page shows Output button for completed runs', async ({ page }) => {
    test.setTimeout(180_000);

    // Cancel any queued runs to free the executor
    await cancelAllRuns(page, token);

    // Create a run and poll until it completes
    const createRes = await page.request.post(`${API}/runs`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { repository_id: repoId, target_path: 'calculator/basic_math.robot' },
    });
    const run = await createRes.json();
    await pollRunToCompletion(page, token, run.id);

    // Go to execution page
    await page.goto('/runs');
    await expect(page.locator('h1', { hasText: 'Ausführung' })).toBeVisible({ timeout: 10_000 });
    await page.waitForTimeout(2000);

    // Click on the first (completed) run row to open the detail panel
    const firstRow = page.locator('.data-table tbody tr').first();
    await expect(firstRow).toBeVisible({ timeout: 5000 });
    await firstRow.click();
    await page.waitForTimeout(1000);

    // The Output button is in the RunDetailPanel (appears after clicking a row)
    const outputBtn = page.getByRole('button', { name: 'Output' }).first();
    await expect(outputBtn).toBeVisible({ timeout: 5000 });

    // Click it
    await outputBtn.click();
    await page.waitForTimeout(500);

    // Output modal should appear
    await expect(page.getByText(/Output — Run/)).toBeVisible();
    await expect(page.getByRole('button', { name: 'stdout' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'stderr' })).toBeVisible();
  });
});

// ─── V15.3: automatic retries on failure ──────────────────────────────────────

test.describe.serial('Execution Run — auto-retry (V15.3)', () => {
  let token: string;
  let repoId: number;
  const stamp = Date.now();

  test.beforeAll(async ({ browser }) => {
    const page = await browser.newPage();
    token = await getAuthToken(page);
    const res = await page.request.post(`${API}/repos`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { name: `retry-e2e-${stamp}`, repo_type: 'local', local_path: `/tmp/roboscope-retry-${stamp}` },
    });
    expect(res.status()).toBe(201);
    repoId = (await res.json()).id as number;
    const fr = await page.request.post(`${API}/explorer/${repoId}/file`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { path: 'tests/always_fails.robot', content: '*** Test Cases ***\nAlways Fails\n    Fail    boom\n' },
    });
    expect(fr.status()).toBeLessThan(300);
    await page.close();
  });

  test.afterAll(async ({ browser }) => {
    const page = await browser.newPage();
    const t = await getAuthToken(page);
    await cancelAllRuns(page, t);
    await page.request.delete(`${API}/repos/${repoId}`, { headers: { Authorization: `Bearer ${t}` } });
    await page.close();
  });

  test('a failing run with retries = 1 is re-run exactly once', async ({ page }) => {
    test.setTimeout(480_000); // two runs through the single-worker queue
    await loginAndGoToDashboard(page);
    await page.goto('/runs');
    await expect(page.locator('h1', { hasText: 'Ausführung' })).toBeVisible({ timeout: 10_000 });

    await page.getByRole('button', { name: /Neuer Run/ }).click();
    await expect(page.getByText('Neuen Run starten')).toBeVisible();
    await page.locator('.modal select').first().selectOption(String(repoId));
    await page.getByPlaceholder('tests/ oder tests/login.robot').fill('tests/always_fails.robot');
    await page.getByTestId('run-max-retries').selectOption('1');
    await page.getByRole('button', { name: 'Starten', exact: true }).click();
    await dismissRunDialog(page);
    await expect(page.getByText('Neuen Run starten')).not.toBeVisible({ timeout: 5000 });

    const listRuns = async () => {
      const res = await page.request.get(`${API}/runs?repository_id=${repoId}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      return (await res.json()).items as any[];
    };

    // Poll until the retry exists (the first attempt runs behind the global queue).
    let runs: any[] = [];
    for (let i = 0; i < 110 && runs.length < 2; i++) {
      await page.waitForTimeout(2000);
      runs = await listRuns();
    }
    expect(runs).toHaveLength(2);
    const retry = runs.find((r) => r.retry_count === 1);
    expect(retry).toBeTruthy();
    expect(retry.max_retries).toBe(1);
    const done = await pollRunToCompletion(page, token, retry.id);
    expect(['failed', 'error']).toContain(done.status);

    // The chain ends at retry_count == max_retries: no third run appears.
    await page.waitForTimeout(5000);
    expect(await listRuns()).toHaveLength(2);

    await page.reload();
    const row = page.locator('.data-table').first().locator('tr', { hasText: `#${retry.id}` });
    await expect(row.getByTestId('run-attempt')).toHaveText('Versuch 2 von 2', { timeout: 10_000 });
  });
});
