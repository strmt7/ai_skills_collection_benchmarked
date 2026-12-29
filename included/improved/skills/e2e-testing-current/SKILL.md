---
name: e2e-testing-current
description: Build or repair Playwright end-to-end tests, page objects, readiness checks and CI diagnostics. Use for browser journeys and flaky test investigation; preserve the application's real contracts and existing runner.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Reliable browser journeys

## Review a supplied wait (`review-wait`)

Identify the user action, the event it should cause and the visible change.
Could the assertion already pass before the action? Could the right text
exist only in a hidden element? Could the expected request fail while a
background request succeeds? Use the supplied snippet to identify a
specific false pass or missed event. Stop at a proposed correction.

## Trace the journey (`trace-journey`)

Inspect the actual journey, expected outcomes, existing runner, lockfile, browser
matrix and test data. Cover the important successful path and a meaningful
failure or empty state. Derive expected results from product requirements or
independent fixtures. A screenshot, HTTP success or nonzero result count alone
does not establish that the intended behavior occurred.

Find the event handler and follow the result to the rendered state. Check
where setup puts the application before each test. Report the first point
where a stale result could satisfy the assertion. This inspection needs
neither an edit nor a browser run.

## Write the journey (`write-journey`)

Keep the project's runner and browser matrix. Use an owned fixture with
distinct starting and expected results. Include a failure case that
would expose the defect. Without execution access, report the test as
written and unrun.

- Assert the relevant UI state with awaited, retrying locator assertions.
  Prefer roles and accessible names when they identify the intended control;
  use stable test IDs where those are the application's contract. Match list
  content or counts with `toHaveText` or `toHaveCount` when they can change;
  an immediate `count()` observation does not retry an assertion.
- Treat navigation completion and business readiness separately. Polling can
  prevent network idleness while the page is usable. Wait for the actual
  heading, results, enabled control or application readiness signal. Neither
  `networkidle` nor an arbitrary sleep is a general test-readiness contract.
- Register a necessary event wait before its triggering action. Match request
  identity precisely enough to exclude background traffic: origin, path,
  method and relevant query/body correlation. Observe the matching response,
  then assert its status and the resulting UI. Filtering the waiter to status
  200 can turn an actual HTTP error into an unhelpful timeout.
- Keep page objects small. Centralize repeated selectors and interactions while
  leaving the test's business expectations visible. Do not add a page-object
  framework or extra waits around every auto-waiting action.
- For search, filters and other replaceable requests, test whether a late
  response can overwrite the latest selection. See [out-of-order results](references/out-of-order-results.md)
  for a controlled response order and a check that both results were handled.

For a search that replaces one visible item, seed the initial list with
only `beta`. Searching for `alpha` must replace it with one visible card.
Adapt the fixture, API and assertions together.

```typescript
import { test, expect } from '@playwright/test'

test('search displays the expected item', async ({ page, baseURL }) => {
  if (!baseURL) throw new Error('Configure the owned application baseURL')
  const origin = new URL(baseURL).origin
  await page.goto('/items', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'Items', exact: true })).toBeVisible()
  const cards = page.getByTestId('item-card')
  await expect(cards).toHaveText(['beta'])
  await expect(cards).toBeVisible()
  const query = 'alpha'
  const [response] = await Promise.all([
    page.waitForResponse(response => {
      const url = new URL(response.url())
      return url.origin === origin && url.pathname === '/api/search' &&
        url.searchParams.get('q') === query && response.request().method() === 'GET'
    }),
    page.getByTestId('search-input').fill(query),
  ])
  expect(response.status()).toBe(200)
  await expect(cards).toHaveText([query])
  await expect(cards).toBeVisible()
})
```

## Diagnose the run (`diagnose-journey`)

Use the declared runtime and matching Playwright browser. Provision
missing dependencies through the locked setup in an owned environment.
Run the selected test independently. Confirm it rejects a stale or hidden
result with the right assertion. An initial-state failure means the
fixture did not establish the starting condition.

Reproduce a failure with retries disabled. Use targeted repetitions when they
test a specific race hypothesis. Preserve the first failure and distinguish
failed, retried, flaky and skipped tests. A [retry](https://playwright.dev/docs/test-retries)
may run in a fresh worker and browser while server data persists. Check
both the starting data and the failed attempt. Do not skip a failing critical journey
in CI, add retries or raise timeouts merely to obtain a green result. Explain
any explicitly approved quarantine and keep its failed behavior visible.

Keep each test's mutable state isolated. Use a declared application endpoint and
an owned server lifecycle; do not accidentally reuse another task's localhost
server. Bound workers and browser projects to the available resources.
Register cleanup immediately after acquiring each context, browser, listener
or process. Keep the cleanup active while acquiring the next resource, so
a partial setup failure still releases resources already opened. Use a fixture
with its own cleanup scope when the runner supports it. Verify that failed
setup released what it acquired and record whether the test body actually ran.
Use a writable, owned temporary location with paths the runtime supports.
Run each cleanup independently and retain teardown errors with the original failure.

Retain useful failure evidence with the test runner's unique output paths and
attachments. Fixed shared screenshot names can collide under parallel runs.
Use runner-managed Playwright traces; for standalone API controls use
`context.tracing.start()` and `stop()`. Chromium performance tracing is a
different artifact. Verify that requested traces, screenshots and reports were
actually produced, and report browser/platform coverage and remaining skips.

See the official [page APIs](https://playwright.dev/docs/api/class-page) and
[retrying assertions](https://playwright.dev/docs/test-assertions) for the
project's supported version. Component controls validate selected mechanisms;
they do not establish a model-performance gain or complete upstream readiness.
