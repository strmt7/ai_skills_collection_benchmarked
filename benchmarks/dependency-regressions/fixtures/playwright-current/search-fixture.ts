import { test } from '@playwright/test'

// This fixture never contacts a real application.
const cases = ['replace', 'already', 'hidden', 'stale', 'duplicate', 'http']
test.use({ baseURL: 'http://search.invalid', serviceWorkers: 'block' })

test.beforeEach(async ({ page }, testInfo) => {
  const scenario = testInfo.project.name
  if (!cases.includes(scenario)) throw new Error('Unrecognized scenario')
  const initial = scenario === 'already' ? 'alpha' : 'beta'
  await page.route('**/*', async route => {
    const url = new URL(route.request().url())
    if (url.origin !== 'http://search.invalid') return route.abort()
    if (url.pathname === '/items') {
      return route.fulfill({
        contentType: 'text/html',
        body: `<!doctype html><h1>Items</h1>
          <input data-testid="search-input"><div data-testid="item-card">${initial}</div>
          <script>
            const mode = ${JSON.stringify(scenario)};
            document.querySelector('input').oninput = async event => {
              const query = encodeURIComponent(event.currentTarget.value);
              await fetch('/api/search?q=unrelated');
              const r = await fetch('/api/search?q=' + query);
              const value = await r.text();
              if (mode === 'stale' || mode === 'already') return;
              const card = document.querySelector('div');
              if (mode === 'hidden') card.hidden = true;
              if (mode === 'duplicate') card.after(card.cloneNode(true));
              card.textContent = value;
            }
          </script>`,
      })
    }
    if (url.pathname === '/api/search' && url.searchParams.get('q') === 'alpha') {
      return route.fulfill({ status: scenario === 'http' ? 503 : 200, body: 'alpha' })
    }
    return route.fulfill({ status: 404, body: 'unknown' })
  })
})
