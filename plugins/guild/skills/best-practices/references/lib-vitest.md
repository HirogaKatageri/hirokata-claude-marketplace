# Vitest — Best Practices

Unit and component tests in a Svelte or SvelteKit project. Checked 2026-12-04: `vitest` 5.1.2, `@vitest/browser-playwright` 5.1, `vitest-browser-svelte` 3.1.0. Vitest 5 needs Vite 6.4+ (Kit 3 already needs 8.0.12+) and Node 22.12+. General rules (isolation, doubles, determinism) are in [`testing.md`](testing.md); the framework summary is in [`svelte.md`](svelte.md).

## Setup

`npx sv add vitest` (options `usages:unit,component`) writes this layout into `vite.config.ts`:

```ts
import { defineConfig } from 'vitest/config';
import { playwright } from '@vitest/browser-playwright';
import { sveltekit } from '@sveltejs/kit/vite';

export default defineConfig({
  plugins: [sveltekit()],
  test: {
    expect: { requireAssertions: true },
    projects: [
      {
        extends: './vite.config.ts',
        test: {
          name: 'client',
          browser: { enabled: true, provider: playwright(), instances: [{ browser: 'chromium', headless: true }] },
          include: ['src/**/*.svelte.{test,spec}.{js,ts}'],
          exclude: ['src/lib/server/**']
        }
      },
      {
        extends: './vite.config.ts',
        test: {
          name: 'server',
          environment: 'node',
          include: ['src/**/*.{test,spec}.{js,ts}'],
          exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
        }
      }
    ]
  }
});
```

- Import `defineConfig` from `vitest/config`. The browser provider is a function from its own package (`playwright()` from `@vitest/browser-playwright`).
- `requireAssertions: true` fails a test that asserts nothing. Keep it.
- Files that use runes must have `.svelte` in the name (`cart.svelte.test.ts`) so they run in the client project.

## Practices

1. **Query by role, assert with `expect.element`.** Locators retry until the page settles, so there is no manual waiting:
   ```ts
   import { page } from 'vitest/browser';
   import { expect, it } from 'vitest';
   import { render } from 'vitest-browser-svelte';
   import Counter from './Counter.svelte';

   it('increments', async () => {
     await render(Counter, { initial: 0 });
     await page.getByRole('button', { name: 'Increment' }).click();
     await expect.element(page.getByText('Count is 1')).toBeVisible();
   });
   ```
2. **Test through the DOM, not the component's internals.** Do not read `$state` from the component. Click, type and read what the user sees.
3. **Server logic runs in the `server` project.** Load functions and actions are plain functions: call them with a small fake event, or cover them end to end with Playwright ([`lib-playwright.md`](lib-playwright.md)).
4. **Test reactive modules with `$effect.root`.** For `.svelte.ts` logic outside a component, wrap the code in `$effect.root(() => {...})`, call `flushSync()` after writes, then run the returned cleanup.
5. **Await every async assertion.** In Vitest 5 an unawaited `resolves`, `rejects` or `toMatchFileSnapshot` fails the test.

## Vitest 5 changes that break existing tests

| Change | Fix |
|---|---|
| `render` from `vitest-browser-svelte` returns a promise | `await render(...)` before querying |
| `toHaveTextContent` compares exactly and no longer takes a regex | Use `toMatchTextContent` for partial or regex matches |
| Locators match text exactly (`browser.locators.exact` is `true`) | Match the full text, or set `exact: false` for one config |
| `clearMocks` defaults to `true` | Mock history is cleared before every test; set it back to `false` to keep the old behavior |
| `expect.poll` rejects on timeout | Raise `timeout` when a poll needs longer |
| Yarn no longer installs `vite` for you | `yarn add -D vite` |
| `vitest/coverage`, `vitest/reporters`, `vitest/environments`, `vitest/snapshot`, `vitest/runners`, `vitest/suite` removed | Use `vitest/node` or `vitest/runtime`, or `TestRunner` from `vitest` |

A jsdom setup with `@testing-library/svelte` (5.4.2) is still valid; keep it if the project already uses it.

## Sources

Checked 2026-12-04: [Vitest 5 migration guide](https://github.com/vitest-dev/vitest/blob/main/docs/guide/migration/index.md), [`vitest-browser-svelte` README](https://github.com/vitest-community/vitest-browser-svelte), [`sv add vitest`](https://github.com/sveltejs/cli/blob/main/documentation/docs/30-add-ons/55-vitest.md), and the `create-with-all-addons` [snapshot](https://github.com/sveltejs/cli/tree/main/packages/sv/src/cli/tests/snapshots/create-with-all-addons) (`vite.config.ts`, spec file) for the config shown above.
