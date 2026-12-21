const { test: base, expect } = require('@playwright/test');

const test = base.extend({
  verifyPreview: [async ({ baseURL, playwright }, use) => {
    const { APP_TEST_INSTANCE: instance, APP_TEST_ORIGIN: origin } = process.env;
    if (!instance?.trim() || !origin || !baseURL) {
      throw new Error('Set APP_TEST_INSTANCE, APP_TEST_ORIGIN and the project baseURL.');
    }
    const target = new URL(origin);
    if (!['http:', 'https:'].includes(target.protocol) || target.origin !== new URL(baseURL).origin) {
      throw new Error('The project baseURL must point to APP_TEST_ORIGIN.');
    }

    // Keep readiness cookies out of the user's journey.
    const probe = await playwright.request.newContext();
    try {
      const reply = await probe.get(new URL('/health/ready', target).href, {
        maxRedirects: 0,
        timeout: 5_000,
      });
      expect(reply.status()).toBe(200);
      expect(await reply.json()).toMatchObject({ application: 'preview', instance, ready: true });
    } finally {
      await probe.dispose();
    }
    await use();
  }, { auto: true }],
});

module.exports = { test, expect };
