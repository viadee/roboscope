/**
 * Demo video of the assistant's chat (spec #89, stages C1 and C2), in German.
 *
 * The model is the scripted stand-in of the e2e tests (`fixtures/scripted-model.ts`):
 * every answer and every tool call below is written out here, no real model runs.
 * Everything else is real: the plan, the approvals, the files, the runs, the digest.
 *
 * Prerequisites: backend on :8000 with an empty database, frontend on :5173.
 * Run:    cd e2e && DEMO_VIDEO=1 npx playwright test tests/take-chat-demo-video.spec.ts
 * Output: e2e/demo-video/
 */
import fs from 'node:fs';
import path from 'node:path';
import { test, expect, type Locator, type Page } from '@playwright/test';
import { API, loginViaApi } from '../helpers';
import {
  addScriptedProvider,
  adminToken,
  bearer,
  setAssistantFlag,
  startScriptedModel,
} from '../fixtures/scripted-model';

const VIDEO_DIR = path.join(__dirname, '..', 'demo-video');
const SIZE = { width: 1440, height: 900 };

const BROKEN = `*** Test Cases ***
Warenkorb zeigt die Summe
    \${summe}=    Evaluate    round(19.99 + 5.00, 2)
    Should Be Equal As Numbers    \${summe}    24.99

Gutschein wird abgezogen
    \${summe}=    Evaluate    round(24.99 - 5.00, 2)
    Should Be Equal As Numbers    \${summe}    20.99
`;
const FIXED = BROKEN.replace('20.99', '19.99');

/** Words of an answer as stream pieces, so the text appears as it would from a model. */
const stream = (text: string) => ({ text: text.split(/(?<= )/), delayMs: 45 });

// A visible mouse pointer and captions: the recording shows neither on its own.
const CHROME = `
  #demo-cursor{position:fixed;z-index:100000;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;
    background:rgba(212,136,62,.85);border:2px solid #fff;box-shadow:0 1px 6px rgba(0,0,0,.4);pointer-events:none;
    transition:transform .12s ease}
  #demo-cursor.down{transform:scale(.6)}
  #demo-caption{position:fixed;z-index:99999;left:50%;bottom:28px;transform:translateX(-50%);
    background:rgba(26,45,80,.94);color:#fff;font:600 20px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
    padding:12px 28px;border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,.3);pointer-events:none;
    opacity:0;transition:opacity .4s ease;white-space:nowrap}
  #demo-caption.on{opacity:1}
  #demo-note{position:fixed;z-index:99999;right:16px;top:70px;background:#fff;color:#1A2D50;
    font:500 13px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;padding:6px 12px;border-radius:6px;
    border:1px solid #D4883E;pointer-events:none}
`;

async function chrome(page: Page) {
  await page.evaluate((css) => {
    if (document.getElementById('demo-cursor')) return;
    const style = document.createElement('style');
    style.textContent = css;
    document.head.appendChild(style);
    for (const id of ['demo-cursor', 'demo-caption', 'demo-note']) {
      const el = document.createElement('div');
      el.id = id;
      document.body.appendChild(el);
    }
    document.getElementById('demo-note')!.textContent = 'Demo: Antworten des Modells sind geskriptet';
    const cursor = document.getElementById('demo-cursor')!;
    document.addEventListener('mousemove', (e) => {
      cursor.style.left = `${e.clientX}px`;
      cursor.style.top = `${e.clientY}px`;
    });
    document.addEventListener('mousedown', () => cursor.classList.add('down'));
    document.addEventListener('mouseup', () => cursor.classList.remove('down'));
  }, CHROME);
}

async function caption(page: Page, text: string, ms = 2600) {
  await page.evaluate((text) => {
    const el = document.getElementById('demo-caption')!;
    el.textContent = text;
    el.classList.add('on');
  }, text);
  await page.waitForTimeout(ms);
  await page.evaluate(() => document.getElementById('demo-caption')!.classList.remove('on'));
  await page.waitForTimeout(400);
}

/** Bring the element into the middle of the window, move the pointer there, click. */
async function click(page: Page, target: Locator) {
  await target.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'smooth' }));
  await page.waitForTimeout(600);
  const box = (await target.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 25 });
  await page.waitForTimeout(350);
  await target.click();
  await page.waitForTimeout(500);
}

async function ask(page: Page, text: string) {
  const prompt = page.locator('#assistant-input');
  await click(page, prompt);
  await prompt.pressSequentially(text, { delay: 28 });
  await page.waitForTimeout(500);
  await prompt.press('Enter');
}

/** Keep the newest part of the conversation in view. */
async function follow(page: Page, target: Locator) {
  await target.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'smooth' }));
  await page.waitForTimeout(700);
}

test('Chat demo [DE]', async ({ browser, request }) => {
  test.setTimeout(600_000);
  const model = await startScriptedModel();
  const token = await adminToken(request);
  await setAssistantFlag(request, token, true);
  await addScriptedProvider(request, token, model);
  const dir = '/tmp/roboscope-demo/webshop-tests';
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });

  const context = await browser.newContext({
    viewport: SIZE,
    recordVideo: { dir: VIDEO_DIR, size: SIZE },
    locale: 'de-DE',
  });
  const page = await context.newPage();
  await loginViaApi(page);
  await page.evaluate(() => localStorage.setItem('lang', 'de'));
  await page.goto('/dashboard');
  await chrome(page);

  const log = page.getByTestId('assistant-chat').getByRole('log');
  const cards = page.getByTestId('assistant-action');
  const states = page.getByTestId('assistant-action-state');

  // --- 1. The start page -------------------------------------------------------
  await expect(page.locator('#assistant-input')).toBeVisible();
  await page.mouse.move(700, 300);
  await caption(page, 'RoboScope startet im Chat: Wunsch formulieren, RoboScope schlägt vor', 3800);
  await caption(page, 'Darunter bleiben Beispiele und das gewohnte Dashboard', 2800);

  // --- 2. A plan: project and first test ---------------------------------------
  model.script(
    {
      ...stream('Dafür sind zwei Schritte nötig. Ich lege das Projekt an und schreibe danach die erste Testdatei hinein. '),
      calls: [
        {
          name: 'propose_plan',
          arguments: {
            steps: [
              { name: 'POST /repos', params: { name: 'webshop', repo_type: 'local', local_path: dir } },
              {
                name: 'POST /explorer/{repo_id}/file',
                params: { repo_id: { from_step: 1, field: 'id' }, path: 'warenkorb.robot', content: BROKEN },
              },
            ],
          },
        },
      ],
    },
    stream('Das Projekt steht und enthält die Datei warenkorb.robot mit zwei Tests. Soll ich sie ausführen?'),
  );
  await ask(page, 'Lege ein Projekt für unsere Webshop-Tests an und schreibe einen ersten Test für den Warenkorb.');

  const plan = page.getByTestId('assistant-plan');
  const steps = plan.getByTestId('assistant-plan-step');
  await expect(steps).toHaveCount(2);
  await follow(page, plan);
  await caption(page, 'Ein Plan: noch ist nichts geschehen', 3000);

  // Edit a value before approving.
  await click(page, steps.nth(0).getByRole('button', { name: 'Bearbeiten' }));
  const name = steps.nth(0).getByLabel('Name');
  await name.press('ControlOrMeta+a');
  await name.pressSequentially('webshop-tests', { delay: 45 });
  await click(page, steps.nth(0).getByRole('button', { name: 'Speichern' }));
  await expect(steps.nth(0)).toContainText('webshop-tests');
  await caption(page, 'Jeder Wert lässt sich vor der Freigabe ändern', 2600);

  await click(page, plan.getByTestId('assistant-plan-approve'));
  await expect(plan.getByTestId('assistant-action-state')).toHaveText(['Erledigt.', 'Erledigt.']);
  await expect(log).toContainText('Soll ich sie ausführen?');
  await follow(page, log.locator('.assistant__msg--assistant').last());
  await caption(page, 'Erst nach der Freigabe handelt RoboScope, mit den Rechten des Nutzers', 3200);

  const repos = (await (await request.get(`${API}/repos`, { headers: bearer(token) })).json()) as {
    id: number;
    name: string;
  }[];
  const repoId = repos.find((r) => r.name === 'webshop-tests')!.id;
  const startRun = {
    calls: [
      {
        name: 'call_action',
        arguments: { name: 'POST /runs', params: { repository_id: repoId, target_path: 'warenkorb.robot' } },
      },
    ],
  };
  const newestRun = async () => {
    const body = await (await request.get(`${API}/runs`, { headers: bearer(token) })).json();
    const items = (body.items ?? body) as { id: number }[];
    return Math.max(0, ...items.map((r) => r.id));
  };

  // --- 3. A run that fails, explained from the digest --------------------------
  const before = await newestRun();
  model.script(startRun, stream('Der Lauf ist gestartet. Ich melde mich, sobald er endet.'));
  await ask(page, 'Ja, starte die Tests.');
  await expect(cards).toHaveCount(3);
  await follow(page, cards.nth(2));
  await click(page, cards.nth(2).getByRole('button', { name: 'Freigeben' }));

  await expect.poll(newestRun, { timeout: 30_000 }).toBeGreaterThan(before);
  const failedRun = await newestRun();
  model.script(
    { calls: [{ name: 'call_action', arguments: { name: 'GET /runs/{run_id}/failures', params: { run_id: failedRun } } }] },
    {
      ...stream(
        'Ein Test ist fehlgeschlagen: „Gutschein wird abgezogen“ erwartet 20.99, die Rechnung ergibt 19.99. ' +
          'Der erwartete Wert im Test ist falsch. Ich schlage vor, ihn zu korrigieren. ',
      ),
      calls: [
        {
          name: 'call_action',
          arguments: {
            name: 'PUT /explorer/{repo_id}/file',
            params: { repo_id: repoId, path: 'warenkorb.robot', content: FIXED },
          },
        },
      ],
    },
  );
  await caption(page, 'Der Lauf läuft auf dem Server, der Assistent macht danach von selbst weiter', 3200);
  await expect(cards).toHaveCount(4, { timeout: 90_000 });
  await follow(page, log.getByTestId('failure-digest').last());
  await caption(page, 'Die Fehlerübersicht kommt aus der Anwendung, nicht aus dem Modell', 3400);
  await follow(page, cards.nth(3));
  await caption(page, 'Auch die Korrektur ist nur ein Vorschlag', 2400);

  model.script(stream('Die Datei ist korrigiert. Soll ich die Tests erneut starten?'));
  await click(page, cards.nth(3).getByRole('button', { name: 'Freigeben' }));
  await expect(states.nth(3)).toHaveText('Erledigt.');
  await expect(log).toContainText('erneut starten?');

  // --- 4. The run again: passed ------------------------------------------------
  model.script(
    startRun,
    stream('Der zweite Lauf ist gestartet.'),
    stream('Beide Tests sind jetzt bestanden.'),
  );
  await ask(page, 'Ja, bitte.');
  await expect(cards).toHaveCount(5);
  await follow(page, cards.nth(4));
  await click(page, cards.nth(4).getByRole('button', { name: 'Freigeben' }));
  await expect(log).toContainText('Beide Tests sind jetzt bestanden.', { timeout: 90_000 });
  await follow(page, log.locator('.assistant__msg--assistant').last());
  await caption(page, 'Vom Wunsch zum grünen Lauf, jeder Schritt freigegeben', 3200);

  // --- 5. The views stay complete ----------------------------------------------
  await click(page, cards.nth(4).getByTestId('assistant-block-run').getByRole('link').first());
  await chrome(page);
  await caption(page, 'Jeder Baustein führt in die gewohnte Ansicht', 3000);

  await context.close();
  await model.close();
  fs.rmSync(dir, { recursive: true, force: true });
});
