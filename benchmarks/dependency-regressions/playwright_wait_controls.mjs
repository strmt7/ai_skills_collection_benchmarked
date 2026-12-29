/** Local deterministic scheduling controls; no live sites or agent scores. */
import { createHash } from 'node:crypto';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { resolve, dirname } from 'node:path';
import { parseArgs } from 'node:util';
import { fileURLToPath } from 'node:url';

const { values } = parseArgs({ options: {
  'package-root': { type: 'string' },
  'browser-cache': { type: 'string' },
  output: { type: 'string' },
}});
if (!values['package-root'] || !values['browser-cache'] || !values.output)
  throw new Error('Explicit package root, browser cache and new output path required');
process.env.PLAYWRIGHT_BROWSERS_PATH = resolve(values['browser-cache']);
const require = createRequire(resolve(values['package-root'], 'package.json'));
const { chromium, expect, errors } = require('@playwright/test');
const packageVersion = require('@playwright/test/package.json').version;
const html = `<!doctype html><label>Search<input aria-label="Search"></label>
<ul aria-label="Search results"></ul><output></output><script>
document.querySelector('input').addEventListener('input', async event => {
  const response = await fetch('/api/search?q=' + encodeURIComponent(event.target.value));
  if (!response.ok) {
    document.querySelector('ul').replaceChildren();
    document.querySelector('output').textContent = 'Search failed';
    return;
  }
  const data = await response.json();
  document.querySelector('ul').replaceChildren(...data.map(text => {
    const row = document.createElement('li'); row.textContent = text; return row;
  }));
});
window.pollTimer = setInterval(() => fetch('/poll').catch(() => {}), 100);
</script>`;
// Hold the result until the test has taken the initial snapshot.
const slow = Promise.withResolvers();
const server = createServer((request, response) => {
  const url = new URL(request.url, 'http://fixture.invalid');
  if (url.pathname === '/api/search') {
    const query = url.searchParams.get('q');
    const rows = query === 'slow' ? ['slow one', 'slow two', 'slow three'] : [query + ' result'];
    const send = () => {
      response.writeHead(query === 'unavailable' ? 503 : 200, { 'content-type': 'application/json' });
      response.end(JSON.stringify(rows));
    };
    if (query === 'slow') slow.promise.then(send);
    else send();
  } else if (url.pathname === '/poll') {
    setTimeout(() => response.end('poll'), 350);
  } else {
    response.writeHead(200, { 'content-type': 'text/html' });
    response.end(html);
  }
});
await new Promise((done, reject) => {
  server.once('error', reject); server.listen(0, '127.0.0.1', done);
});
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
let report;
try {
  browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  let blockedExternalRequests = 0;
  await context.route('**/*', async route => {
    if (new URL(route.request().url()).origin === origin) await route.continue();
    else { blockedExternalRequests++; await route.abort(); }
  });
  const page = await context.newPage();
  await page.goto(origin);
  const input = page.getByRole('textbox', { name: 'Search' });
  const results = page.getByRole('list', { name: 'Search results' });
  await input.fill('first');
  await expect(results).toHaveText('first result');
  let lateWaitTimedOut = false;
  try {
    await page.waitForResponse(response => new URL(response.url()).pathname === '/api/search', { timeout: 100 });
  } catch (error) {
    if (!(error instanceof errors.TimeoutError)) throw error;
    lateWaitTimedOut = true;
  }
  async function search(query) {
    const [response] = await Promise.all([
      page.waitForResponse(reply => {
        const url = new URL(reply.url());
        return url.origin === origin && url.pathname === '/api/search'
          && url.searchParams.get('q') === query && reply.request().method() === 'GET';
      }, { timeout: 5000 }),
      input.fill(query),
    ]);
    return response.status();
  }
  expect(await search('second')).toBe(200);
  const items = results.getByRole('listitem');
  await expect(items).toHaveText(['second result']);
  await expect(items).toBeVisible();
  await input.fill('slow');
  const immediateCount = await items.count();
  slow.resolve();
  await expect(results.getByRole('listitem')).toHaveCount(3, { timeout: 3000 });
  let networkIdleTimedOut = false;
  try { await page.waitForLoadState('networkidle', { timeout: 1500 }); }
  catch (error) {
    if (!(error instanceof errors.TimeoutError)) throw error;
    networkIdleTimedOut = true;
  }
  await expect(items).toHaveText(['slow one', 'slow two', 'slow three']);
  expect(await search('unavailable')).toBe(503);
  await expect(page.getByRole('status')).toHaveText('Search failed');
  await expect(items).toHaveCount(0);
  await page.evaluate(() => clearInterval(window.pollTimer));
  const checks = {
    late_subscription_misses_completed_response: lateWaitTimedOut,
    prearmed_query_matched_response_and_ui: true,
    failed_query_reaches_error_state: true,
    immediate_count_is_stale: immediateCount === 1,
    web_assertion_waits_for_complete_results: true,
    network_idle_fails_while_ui_ready: networkIdleTimedOut,
    no_external_requests: blockedExternalRequests === 0,
  };
  report = {
    schema_version: 1, evidence_class: 'local-playwright-scheduling-controls',
    node_version: process.version, playwright_version: packageVersion,
    browser_version: browser.version(), checks, all_controls_passed: Object.values(checks).every(Boolean),
    reproducer_sha256: createHash('sha256').update(await readFile(fileURLToPath(import.meta.url))).digest('hex'),
    scope: 'Actual headless Chromium and localhost scheduling controls. Late subscription is tested after known response completion; it demonstrates a valid missed-event schedule, not universal failure of every fill-then-wait sequence. No production operations, browser benchmark or agent efficacy score.',
  };
  await context.close();
} finally {
  slow.resolve();
  try {
    if (browser) await browser.close();
  } finally {
    await new Promise(done => { server.close(done); server.closeAllConnections(); });
  }
}
await mkdir(dirname(resolve(values.output)), { recursive: true });
await writeFile(values.output, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
process.stdout.write(JSON.stringify({ all_controls_passed: report.all_controls_passed, checks: report.checks }) + '\n');
if (!report.all_controls_passed) process.exitCode = 1;
