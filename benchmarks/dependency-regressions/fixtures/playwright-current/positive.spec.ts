import { defineConfig, expect, type Page } from '@playwright/test';
defineConfig({ outputDir: 'artifacts', use: { video: 'retain-on-failure', trace: 'retain-on-failure' } });
export async function search(page: Page, query: string) {
  const origin = new URL(page.url()).origin;
  const responsePromise = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.origin === origin && url.pathname === '/api/search'
      && url.searchParams.get('q') === query && response.request().method() === 'GET';
  });
  await page.getByRole('textbox', { name: 'Search' }).fill(query);
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const rows = page.getByRole('list', { name: 'Search results' }).getByRole('listitem');
  await expect(rows).toHaveText([query + ' result']);
  await expect(rows).toBeVisible();
}
