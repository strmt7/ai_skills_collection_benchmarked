# A Playwright-managed local server

Use the example with a locked Playwright Test project that provides a
`test:serve` command. The command starts the intended application and reads
`APP_TEST_ORIGIN` and `APP_TEST_INSTANCE` from its environment. Supply an
isolated local origin and a fresh nonsecret instance value.

1. Copy or merge the [runner configuration](../assets/playwright.config.cjs).
   Its readiness URL is `/health/ready`. Replace it with the project's actual
   endpoint or equivalent condition and set a startup deadline for that app.
2. Adapt the [automatic fixture](../assets/preview-test.cjs) to your
   application's readiness contract. Keep the [standalone smoke test](../assets/preview-health.spec.cjs)
   for diagnosis. A runner can select either file independently.
3. Run the project's locked test command in a run-owned workspace. Inspect
   the first failure, preserve useful startup output, and verify that the
   owned server and workers stopped. Start with one worker while qualifying
   startup.

The example keeps startup errors on stderr. If diagnosis requires stdout,
pipe it to a runner that can retain bounded logs. Test process-tree cleanup
on the actual operating system before using the configuration as a reusable
supervisor. [Playwright web server configuration](https://playwright.dev/docs/test-webserver)

## Check each selected journey

Copy `preview-test.cjs` next to the journey. Import the extended test in each
file that needs the check. If the project already has a custom test, extend
that base and keep existing fixtures and assertions.

```js
const { test, expect } = require('./preview-test.cjs');

test('opens the cart', async ({ page }) => {
  await page.goto('/cart');
  await expect(page.getByRole('heading', { name: 'Cart' })).toBeVisible();
});
```

The example requires `baseURL` and `APP_TEST_ORIGIN` to share an HTTP(S)
origin. It sends a separate request to `/health/ready` before each test,
rejects redirects and requires HTTP 200, the preview app, the supplied
instance value and `ready: true`. The probe discards its cookies. Adapt the
endpoint, marker and assertions together.

The [automatic fixture](https://playwright.dev/docs/test-fixtures#automatic-fixtures)
runs before `beforeEach`. Keep writes out of module initialization,
`beforeAll`, worker startup and earlier fixtures. Check those separately
if unavoidable. This check covers the selected base origin at probe time.
Verify any later destination change before acting. A new tab, absolute URL
or replacement process can take the journey elsewhere.
