# Playwright — Best Practices

End-to-end tests for a SvelteKit app. Checked 2026-12-04: `@playwright/test` 1.65.2. The e2e discipline (what to assert, the oracle) is in `guild:qa-mindset`; this page covers the tool in a SvelteKit project. Unit and component tests: [`lib-vitest.md`](lib-vitest.md).

## Setup

`npx sv add playwright` adds scripts, a config, a `.gitignore` update and one example test. The generated config:

```ts
// playwright.config.ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  webServer: { command: 'npm run build && npm run preview', port: 4173 },
  testMatch: '**/*.e2e.{ts,js}'
});
```

- Tests run against the production build served by `vite preview`, not the dev server.
- Only `*.e2e.ts` files run. Name tests `page.svelte.e2e.ts` or `home.e2e.ts`, next to the route they cover.
- The generated `test:e2e` script runs `playwright install` before the tests.

## Practices

1. **Test what the user sees.** Locate by role, label or text, never by CSS class or DOM position:
   ```ts
   await page.getByRole('button', { name: 'Sign in' }).click();
   await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
   ```
2. **Use web-first assertions.** `await expect(locator).toBeVisible()` retries until it passes or times out. Do not write `expect(await locator.isVisible()).toBe(true)`: it checks once and returns immediately.
3. **Keep tests independent.** Each test sets up its own state (fresh data, its own login) and does not rely on another test's order.
4. **Do not test third-party services.** Stub their responses with `page.route(url, route => route.fulfill({ status: 200, body }))` and assert the app's own behavior.
5. **Debug with the trace viewer, not videos.** Record a trace on the first retry of a failed test in CI, and run `npx playwright test --trace on` locally when developing. Do not record traces for every test in CI: it is slow. Debug live with `--debug` or the VS Code extension.
6. **Install only what CI runs.** `npx playwright install chromium --with-deps` instead of every browser.

## Newer options (1.65)

- `failures` reporter prints failures and successful retries as they occur; `onlyFailures` on the HTML, JSON and JUnit reporters keeps only failed, flaky and interrupted tests.
- Tests can run under Bun with `bunx --bun playwright test` (no watch mode; `--tsconfig` has no effect). Keep Node for SvelteKit projects unless the project already uses Bun.
- `{ lock: '-exclusive-' }` runs one test while no other test runs.

## Sources

Checked 2026-12-04: [best practices](https://github.com/microsoft/playwright/blob/main/docs/src/best-practices-js.md), [release notes](https://github.com/microsoft/playwright/blob/main/docs/src/release-notes-js.md) (1.65), [`sv add playwright`](https://github.com/sveltejs/cli/blob/main/documentation/docs/30-add-ons/30-playwright.md), and the `create-with-all-addons` [snapshot](https://github.com/sveltejs/cli/tree/main/packages/sv/src/cli/tests/snapshots/create-with-all-addons) (`playwright.config.ts`, e2e test).
