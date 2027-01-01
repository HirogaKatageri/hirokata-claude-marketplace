# Svelte & SvelteKit Deprecation Log

**Contents**

- How to use this log
- 1. Svelte 5 — component syntax
- 2. SvelteKit 3 — configuration
- 3. SvelteKit 3 — modules and imports
- 4. SvelteKit 3 — navigation
- 5. SvelteKit 3 — errors, redirects and hooks
- 6. SvelteKit 3 — routing files
- 7. Adapters
- Unconfirmed
- Sources

The single list of every deprecated, removed or legacy Svelte / SvelteKit API the guild knows about, with what to use instead. Other Svelte skills link here instead of keeping their own copies.

Researched 2026-12-04 against Svelte 5.60.2 and SvelteKit 3.5.0 (official docs, changelogs, migration guides, npm). Re-checked 2026-12-22: Svelte 5.63.0, SvelteKit 3.6.0, `sv` 1.12.1. `sv` 1.13.0 (`package-4`) checked 2027-01-01 ([release](https://github.com/sveltejs/cli/releases/tag/sv%401.13.0)). SvelteKit 3.7.0 checked 2026-12-23 ([release](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.0)). **Svelte 5.62.0 deprecates legacy mode, `use:`, `class:`, `{#await}` with `experimental.async`, `EventDispatcher` and the component class API** (section 1). Before and after code for each row: [`svelte-migrations.md`](svelte-migrations.md).

## How to use this log

1. **Read the installed versions first** (`svelte` and `@sveltejs/kit` in `package.json`). A row only applies once the project is on or past its "Since" version.
2. **Status decides what you do:**

| Status | Meaning | In new code | In existing code |
|---|---|---|---|
| **Removed** | Gone. Using it breaks the build or fails at runtime. | Never use. | Must be replaced when the project is on that version. |
| **Deprecated** | Still works, may warn, scheduled for removal. | Don't use. Write the replacement. | Leave it unless the task touches that code or asks for migration. Never add more of it. |
| **Legacy** | Still supported, but the docs say to use the modern form. | Don't use in runes-mode / new files. | Match the file's existing style; don't half-migrate a file. |

3. **On an older project** (e.g. SvelteKit 2), a row whose "Since" is newer than the installed version does not apply — keep the project's pattern. Example: `$lib` is correct on Kit 2.
4. **Don't migrate on your own.** Upgrading packages or running `sv migrate` only happens when the task asks. When it does, prefer the codemod in the last column, run one task at a time, commit after each, and search for the `@migration-task` comments it leaves.

Codemods: `npx sv migrate svelte-5` (Svelte 4 → 5, a legacy migration that no longer receives fixes), `npx sv migrate sveltekit-3` (tasks: `package-json`, `tsconfig`, `svelte-config`, `environment`, `paths`, `external-redirects`, `shallow-routing`, `params`, `app-state`), `npx sv migrate app-state`, `npx sv migrate const` (`{@const x = y}` → `{const x = $derived(y)}`; `sv` 1.9.0+; runs only on components in runes mode; raises `svelte` in `package.json` to 5.56 when it allows an older version), `npx sv migrate class` (`class:` → `class` attribute; `sv` 1.12.0+; legacy and runes mode; raises `svelte` to 5.16.3 when the range allows an older version), `npx sv migrate typescript-7` (TypeScript 7.1 content mappers and explicit SvelteKit types; `sv` 1.11.0+; Kit 2 projects run `sveltekit-3` first), `npx sv migrate package-4` (libraries only: `@sveltejs/package` 3 → 4 paths in `package.json`; `sv` 1.13.0+). There is no codemod for `use:` actions or `{#await}`. Upgrade to the latest Kit 2.x first to see deprecation warnings.

---

## 1. Svelte 5 — component syntax

Nothing has been removed in Svelte 5.x; legacy syntax still compiles in non-runes components, and 5.62+ warns about it (`legacy_mode_deprecated` and the codes below). In a runes-mode component, legacy syntax is unavailable. Svelte 6 (not released) is expected to remove some of these. Fix deprecation warnings by migrating, not by silencing them.

| Old | Status | Since | Use instead | Fix / warning |
|---|---|---|---|---|
| Implicit reactivity: `let count = 0` re-rendering on assign | Deprecated | 5.62 | `let count = $state(0)` | warning `legacy_mode_deprecated`; `sv migrate svelte-5` |
| `$:` reactive statements | Deprecated | 5.62 | `$derived(...)`; `$effect(...)` only for side effects | warning `legacy_mode_deprecated`; `sv migrate svelte-5` |
| `export let prop` | Deprecated | 5.62 | `let { prop } = $props()` | warning `legacy_mode_deprecated`; `sv migrate svelte-5` |
| `$$props`, `$$restProps` | Deprecated | 5.62 | `let { a, ...rest } = $props()` | warning `legacy_mode_deprecated`; `sv migrate svelte-5` |
| `on:click={...}` | Deprecated | 5.0 | `onclick={...}` | warning `event_directive_deprecated` |
| Event modifiers (`on:click\|preventDefault`) | Legacy (unavailable in runes mode) | 5.0 | Call `event.preventDefault()` in the handler | — |
| `createEventDispatcher` | Deprecated | 5.0 | Callback props (`let { onsave } = $props()`) | — |
| `<slot>`, `$$slots`, `<svelte:fragment slot>` | Deprecated | 5.0 | `{#snippet}` + `{@render}`; `children` prop | warning `slot_element_deprecated` |
| `<svelte:component this={C}>` | Deprecated | 5.0 | `<C />` (components are dynamic) | warning `svelte_component_deprecated` |
| `<svelte:self>` | Deprecated | 5.0 | `import Self from './ThisComponent.svelte'` | warning `svelte_self_deprecated` |
| `<script context="module">` | Deprecated | 5.0 | `<script module>` | warning `script_context_deprecated` |
| `<svelte:options accessors>` / `immutable` | Deprecated | 5.0 | Remove (no effect in runes mode) | warnings `options_deprecated_accessors`, `options_deprecated_immutable` |
| `new Component({ target })` | Removed (components are no longer classes) | 5.0 | `mount(Component, { target, props })` / `hydrate` / `unmount` | `legacy_component_creation` |
| `beforeUpdate` / `afterUpdate` | Deprecated | 5.0 | `$effect.pre` / `$effect` (unavailable in runes mode) | — |
| Stores for shared state (`writable` etc.) | Legacy | 5.0 | Classes with `$state` fields, or `$state` in `.svelte.ts` | Stores still fine for async streams / interop |
| `spring()` / `tweened()` stores | Deprecated | 5.8 | `Spring` / `Tween` classes from `svelte/motion` | — |
| `use:action` | Deprecated | 5.62 | `{@attach fn}` (5.29+); reuse an existing action with `fromAction` (5.32+) | warning `action_deprecated` |
| `use:enhance` from `$app/forms`, also through `fromAction(enhance)` | Deprecated | Kit 3.7.0 | `{@attach enhance()}`, `{@attach enhance(submit)}` | dev warning `enhance_action_deprecated` |
| `class:name={cond}` directive | Deprecated | 5.62 | `class={[base, cond && 'name']}` or `class={{ name: cond }}` (5.16+) | warning `class_directive_deprecated`; `sv migrate class` |
| `{#await ...}` with `experimental.async` on | Deprecated | 5.62 | `await` expressions inside `<svelte:boundary>`. Without the flag `{#await}` is not deprecated | warning `await_block_deprecated` |
| `EventDispatcher` type; `on:` properties on the element types in `svelte/elements`; `hydrate`'s `events` option | Deprecated | 5.62 | Callback props; `onclick`-style properties | type deprecation |
| `compatibility.componentApi` compiler option | Deprecated | 5.62 | Migrate to `mount` / `hydrate` / `render`, then remove the option | warning `options_deprecated_component_api` |
| `SvelteComponent` type | Deprecated | 5.62 | `Component<Props>`, `ComponentProps<typeof X>` | type deprecation |
| `parse`'s `filename` option; asking `parse` / `compile` for the legacy AST | Deprecated | 5.62 | Drop `filename`; use the modern AST (tooling authors only) | — |
| `setContext(key)` / `getContext(key)` | Legacy | 5.40 | `createContext()` → `[get, set]` (`[get, set, has]` since 5.57) | — |
| `{@const x = ...}` (runes mode) | Deprecated | 5.62 | `{const x = ...}` (5.56+); reactive: `{const x = $derived(...)}` | warning `const_tag_deprecated`; `sv migrate const` (`sv` 1.9.0+) |
| Quoted single expressions (`disabled="{x}"`) | Legacy | 5.0 | `disabled={x}` — Svelte 6 will coerce quoted values to strings | — |
| `flushSync()` called while Svelte is updating (in a derived, a fork, a teardown, a component or branch constructor, a render effect: template updates, `$effect.pre`, an action's `update`; and since 5.61.1 an `$effect`) | Deprecated | 5.61.0 | Call `flushSync` from an event handler or other imperative code (and in tests). With `experimental.async` the call is already ignored there (its callback still runs), and Svelte 6 makes that the behaviour. A standalone `$effect.root` is exempt | warning `flush_sync_ignored` (dev mode) |
| `{@debug ...}` | Deprecated | 5.60.1 | `$inspect(...)` (works in scripts and templates). In 5.60.1+ template inspections are also removed from production builds | — |

## 2. SvelteKit 3 — configuration

| Old | Status | Since | Use instead | Codemod |
|---|---|---|---|---|
| `svelte.config.js` | Removed | Kit 3.0 | `sveltekit({...})` in `vite.config.ts`; `kit.*` options become top-level plugin options | `svelte-config` |
| `files.lib` | Removed | Kit 3.0 | `#lib` subpath import in `package.json` | `svelte-config` |
| `files` option | Deprecated | Kit 3.0 | Monorepo / standard layout | — |
| `alias` option | Deprecated | Kit 3.0 | `package.json` `imports` (subpath imports) | — |
| `typescript.config` | Deprecated | Kit 3.0 | Edit `tsconfig.json` directly | — |
| `vitePlugin` | Removed | Kit 3.0 | Pass vite-plugin-svelte options directly to `sveltekit({...})` | `svelte-config` |
| `preloadStrategy` | Removed | Kit 3.0 | Nothing — always `modulepreload` | `svelte-config` |
| `prerender.origin` | Removed | Kit 3.0 | `paths.origin` | `svelte-config` |
| `csrf.checkOrigin` | Removed | Kit 3.0 | `csrf.trustedOrigins` (CSRF is always on) | `svelte-config` |
| `experimental.tracing` | Removed | Kit 3.0 | Top-level `tracing: { server: true }` | `svelte-config` |
| `experimental.instrumentation` | Removed | Kit 3.0 | `src/instrumentation.server.ts` is picked up automatically | `svelte-config` |
| `experimental.handleRenderingErrors` | Removed | Kit 3.0 | Nothing — always on; each `+error.svelte` is a boundary | `svelte-config` |
| `tsconfig.json` extending `./.svelte-kit/tsconfig.json` | Removed | Kit 3.0 | `"extends": "$app/tsconfig"` with explicit `include` / `exclude` | `tsconfig` |
| TypeScript 5.x | Removed | Kit 3.0 | TypeScript `^6.0.0 \|\| ^7.1.0` (peer dependency). **7.0 is not supported**; Kit 3.5.0 added 7.1+ support | `package-json` |

## 3. SvelteKit 3 — modules and imports

| Old | Status | Since | Use instead | Codemod |
|---|---|---|---|---|
| `$lib/foo` | Removed | Kit 3.0 | `#lib/foo.js` — file extension required | `svelte-config` |
| `$app/stores` (`$page`, `$navigating`, `$updated`) | Deprecated 2.12 → Removed | Kit 3.0 | `$app/state` (`page`, `navigating`, `updated` — no `$`) | `app-state` |
| `$app/environment` | Deprecated (removed in Kit 4) | Kit 3.0 | `$app/env` (`browser`, `building`, `dev`, `version`) | `environment` |
| `$env/static/private`, `$env/static/public`, `$env/dynamic/private`, `$env/dynamic/public` | Deprecated (removed in Kit 4) | Kit 3.0 | Declare in `src/env.ts` with `defineEnvVars`; import from `$app/env/private` / `$app/env/public` | `environment` |
| `$service-worker` | Removed | Kit 3.0 | `version` from `$app/env`; `assets`, `immutable`, `prerendered` from `$app/manifest`; paths from `$app/paths`; types from `$app/service-worker` | — |
| `base`, `assets` from `$app/paths` | Deprecated 2.26 → Removed | Kit 3.0 | `resolve('path')` / `asset('file.png')` — no leading `/` (route IDs keep it: `resolve('/blog/[slug]', { slug })`) | `paths` |
| `resolveRoute` | Deprecated 2.26 → Removed | Kit 3.0 | `resolve()` | `paths` |
| `json()` / `text()` from `@sveltejs/kit` | Deprecated | Kit 3.0 | `Response.json(data)` / `new Response(text)` | — |
| `@sveltejs/kit/node/polyfills` | Removed | Kit 3.0 | Nothing — Node 22.17+ has the globals | — |
| `getRequest` / `setResponse` awaited | Changed | Kit 3.0 | Both are synchronous now; drop `await` | — |

### Types that moved (Kit 3.0)

| Type | Import from |
|---|---|
| `Handle`, `HandleFetch`, `HandleServerError`, `Reroute`, `Transport` … and `sequence` | `@sveltejs/kit/hooks` |
| `defineEnvVars`, `EnvVarConfig` | `@sveltejs/kit/env` |
| `defineParams` | `@sveltejs/kit/params` |
| `RemoteQuery`, `RemoteForm`, `RemoteCommand` | `$app/server` |
| `Page`, `ReadonlyURL`, `ReadonlyURLSearchParams` | `$app/state` |
| `BeforeNavigate`, `OnNavigate`, `AfterNavigate`, `Navigation*`, `GotoOptions` | `$app/navigation` |
| `ActionResult`, `SubmitFunction` | `$app/forms` |
| `Pathname` → renamed `Path`; `Asset` → renamed `AssetPath` | `$app/types` |

## 4. SvelteKit 3 — navigation

| Old | Status | Since | Use instead | Codemod |
|---|---|---|---|---|
| `invalidateAll()` | Deprecated | Kit 3.0 | `refreshAll()` (keeps `page.state`) | — |
| `pushState(url, state)` | Deprecated | Kit 3.0 | `goto(url, { shallow: true, state })` | `shallow-routing` |
| `replaceState(url, state)` | Deprecated | Kit 3.0 | `goto(url, { shallow: true, replace: true, state })` | `shallow-routing` |
| `goto` option `invalidateAll` | Deprecated | Kit 3.0 | `refreshAll` | — |
| `goto` options `keepFocus` / `noScroll` | Deprecated | Kit 3.0 | `reset: false` | — |
| `goto` option `replaceState` | Deprecated | Kit 3.0 | `replace` | — |
| `data-sveltekit-keepfocus` / `data-sveltekit-noscroll` | Replaced | Kit 3.0 | `data-sveltekit-reset="false"` | — |
| `data-sveltekit-*="off"` | Removed | Kit 3.0 | `"false"` | — |
| `export const snapshot = { capture, restore }` | Deprecated | Kit 3.0 | `snapshot({ capture, restore })` from `$app/navigation`, called during component init | — |

## 5. SvelteKit 3 — errors, redirects and hooks

| Old | Status | Since | Use instead | Codemod |
|---|---|---|---|---|
| `throw error(...)` / `throw redirect(...)` | Removed (Kit 1 syntax) | Kit 2.0 | `error(...)` / `redirect(...)` — they throw themselves | `sv migrate sveltekit-2` |
| `error(404, { message, ...extra })` | Deprecated | Kit 3.0 | `error(404, 'Not found', { ...extra })` — message is always a string | — |
| `redirect(303, 'https://other.site')` | Removed for external URLs | Kit 3.0 | `redirect(303, url, { external: true })` (or allow-list) | `external-redirects` |
| `handleValidationError` hook | Removed | Kit 3.0 | `handleError` — validation errors arrive with `kind: 'validation'` | — |
| `handleError` only seeing unexpected errors | Changed | Kit 3.0 | It now receives every error with `kind: 'app' \| 'framework' \| 'validation' \| 'unknown'` and may return `status` | — |

## 6. SvelteKit 3 — routing files

| Old | Status | Since | Use instead | Codemod |
|---|---|---|---|---|
| `src/params/<name>.ts` exporting `match()` → boolean | Removed | Kit 3.0 | One `src/params.ts` with `defineParams({ name: (p) => parsed \| undefined })` | `params` |
| Server-only = only `$lib/server/*` and `*.server.ts` | Widened | Kit 3.0 | Also any file with a `server` name segment and any `server/` directory (except `src/routes`, `static`) | — |
| Any file with a `remote` name segment while remote functions are off | Error | Kit 3.0 | Rename it, or enable `experimental.remoteFunctions` | — |

### Behaviour changes with no API change (Kit 3.0)

| Old behaviour | New behaviour |
|---|---|
| `cookies.set` without `path` used the request path | Defaults to `'/'`. Cookie names must be ASCII (`cookie` v2). Types renamed: `CookieSerializeOptions` → `SerializeOptions`, `CookieParseOptions` → `ParseOptions` |
| 204 / empty 2xx from `+server` wrapped in an envelope | No body |
| `goto()` to a non-route URL resolved | Rejects. Use `window.location.href` for external URLs |
| `preloadData()` returned `loaded` for a failing page | Returns `{ type: 'error', status, error }`; `redirect` result now has the correct `status` |
| `page.url` mutable | `ReadonlyURL`: copy with `new URL(page.url.href)` before changing |
| Cross-origin POST without `Content-Type` | Rejected as CSRF; add the origin to `csrf.trustedOrigins` |
| `handle`'s `resolve` typed `MaybePromise<Response>` | `Promise<Response>` |
| `updated.current` only after `check()` | Also on navigation, remote calls, focus and an hourly poll |

## 7. Adapters

| Old | Status | Since | Use instead |
|---|---|---|---|
| adapter-vercel `runtime: 'edge'` | Removed | adapter-vercel 7 (Kit 3) | A Node or Bun runtime (`nodejs24.x`, see `svelte-build-deploy/references/adapters.md`) |
| adapter-cloudflare `event.platform.env` / `.ctx` / `.cf` / `.caches` | Removed | adapter-cloudflare 8 (Kit 3) | `import { env, waitUntil } from 'cloudflare:workers'`; `request.cf`; global `caches`. Run `wrangler types` (adapter-cloudflare 8 and 9; version 10 generates the types). |
| adapter-cloudflare Cloudflare Pages output, `fallback` option, `routes` option, `_routes.json` | Removed | adapter-cloudflare 9 | Workers with Static Assets only. Replace `fallback` with Wrangler's `assets.not_found_handling`; drop `pages_build_output_dir`; test the build with `vite preview` (runs in workerd since 9.1.0) and deploy with `wrangler deploy` (`cf deploy` since adapter-cloudflare 10). New `worker` option (default `true`); `main` is set automatically; `paths.assets` is rejected |
| adapter-auto building for Cloudflare Pages | Changed | adapter-auto 9 | Builds for Cloudflare Workers |
| adapter-cloudflare Wrangler config file (`wrangler.jsonc`, `.json`, `.toml`), `config` option, `platformProxy` option | Removed | adapter-cloudflare 10.0.0 (2026-12-08; needs Kit 3.4.0+) | `cloudflare.config.ts` in the root of the Vite project (the Cloudflare CLI's `cf migrate` converts a Wrangler file). `platformProxy` becomes `persistState` and `remoteBindings`. Passing `config` or `platformProxy` throws. Local binding data is stored in `<path>/v3` in `vite dev` too. Steps: `svelte-build-deploy/references/adapters.md` |
| adapter-auto 9 with a Wrangler config for Cloudflare | Changed | adapter-auto 10.0.0 (needs Kit 3.4.0+) | adapter-auto 10 uses adapter-cloudflare 10, so a Cloudflare project needs `cloudflare.config.ts` |
| `cfTarget` option of `npx sv add sveltekit-adapter` (`adapter:cloudflare+cfTarget:workers`) | Removed | `sv` 1.10.0 | `npx sv add sveltekit-adapter="adapter:cloudflare"`. The add-on now installs `@sveltejs/adapter-cloudflare` v10, which supports Workers only. With the `better-auth` add-on it also adds the D1 `DB` binding to `cloudflare.config.ts` |
| `@sveltejs/adapter-cloudflare-workers` (Workers Sites) | Deprecated | — | `@sveltejs/adapter-cloudflare` |
| adapter-node `ORIGIN` env var | Removed in 6.0.0, restored in 6.0.2 | adapter-node 6 (Kit 3) | Prefer `paths.origin` in config. Since 6.0.2 `ORIGIN` is read again when `paths.origin` is not set (adapter-bun 1.0.1+ too), so one build can serve an origin known only at startup |
| adapter-netlify `publish` read from `netlify.toml` | Changed | adapter-netlify 7 (Kit 3) | `publish` is an adapter option; needs Netlify CLI 17.31+ |

### For adapter authors (Kit 3.0)

`builder.config.kit` removed; `builder.createEntries` removed; `builder.generateManifest` → `builder.generateServerInstance` + `builder.manifest`; `builder.mkdirp` / `builder.rimraf` deprecated; `adapter.emulate` deprecated (Kit 3.2.1). Kit 3.6.0 adds `builder.root` (the Vite `root`): resolve adapter output paths against it, not the working directory. Adapters with their own preview can set `vite.customPreview: true` (Kit 3.4.0).

## Unconfirmed

These conflict in the official sources. Follow the safer reading shown:

- `error(status, {...})`: the changelog says *deprecated*; the migration guide says the message *must* be a string. Treat it as unusable in new code.
- Whether `data-sveltekit-keepfocus` / `data-sveltekit-noscroll` still work as aliases on Kit 3. Use `data-sveltekit-reset`.

## Sources

Checked 2026-12-22: [svelte@5.61.1](https://github.com/sveltejs/svelte/releases/tag/svelte%405.61.1) and PR [#19649](https://github.com/sveltejs/svelte/pull/19649) (`flushSync` in `$effect`; the warning text published with 5.63.0 still lists `$effect` as exempt, and the code and the PR say otherwise), [svelte@5.62.0](https://github.com/sveltejs/svelte/releases/tag/svelte%405.62.0) and PRs [#19710](https://github.com/sveltejs/svelte/pull/19710), [#19712](https://github.com/sveltejs/svelte/pull/19712), [#19713](https://github.com/sveltejs/svelte/pull/19713), [#19714](https://github.com/sveltejs/svelte/pull/19714), [#19716](https://github.com/sveltejs/svelte/pull/19716), [#19717](https://github.com/sveltejs/svelte/pull/19717), [#19718](https://github.com/sveltejs/svelte/pull/19718), [#19743](https://github.com/sveltejs/svelte/pull/19743), [`sv migrate`](https://github.com/sveltejs/cli/blob/sv%401.12.1/documentation/docs/20-commands/40-sv-migrate.md), [`@sveltejs/kit` 3.6.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.6.0).

Checked 2026-12-04; versions and adapters re-checked 2026-12-09; `sv` and the declaration tags re-checked 2026-12-11; Svelte 5.61.0 (`flushSync` warning, `$state.eager` in teardowns) and `sv` 1.10.0 re-checked 2026-12-13 ([svelte@5.61.0](https://github.com/sveltejs/svelte/releases/tag/svelte%405.61.0), PRs [#19532](https://github.com/sveltejs/svelte/pull/19532) and [#19647](https://github.com/sveltejs/svelte/pull/19647), the [`flush_sync_ignored` warning](https://github.com/sveltejs/svelte/blob/svelte%405.61.0/packages/svelte/messages/client-warnings/warnings.md), [sv@1.10.0](https://github.com/sveltejs/cli/releases/tag/sv%401.10.0) and the [`sveltekit-adapter` add-on docs](https://github.com/sveltejs/cli/blob/sv%401.10.0/documentation/docs/30-add-ons/45-sveltekit-adapter.md)); earlier sources ([`{@const}`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/10-@const.md), [declaration tags](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/11-declaration-tags.md), [sv@1.9.0](https://github.com/sveltejs/cli/releases/tag/sv%401.9.0)) (adapter-cloudflare 10.0.0: [release](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-cloudflare%4010.0.0), PR [#17707](https://github.com/sveltejs/kit/pull/17707)).

- Svelte: [CHANGELOG](https://github.com/sveltejs/svelte/blob/main/packages/svelte/CHANGELOG.md), [`{@debug}`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/11-@debug.md), [Svelte 5 migration guide](https://github.com/sveltejs/svelte/blob/main/documentation/docs/07-misc/07-v5-migration-guide.md).
- SvelteKit: [CHANGELOG](https://github.com/sveltejs/kit/blob/main/packages/kit/CHANGELOG.md), [migrating to SvelteKit 3](https://github.com/sveltejs/kit/blob/main/documentation/docs/60-appendix/35-migrating-to-sveltekit-3.md), [`@sveltejs/kit` peer dependencies](https://github.com/sveltejs/kit/blob/main/packages/kit/package.json).
- Adapters: changelogs in [`packages/adapter-*`](https://github.com/sveltejs/kit/tree/main/packages) (cloudflare 9.0.0 and 10.0.0, auto 9.0.0 and 10.0.0, node 6.0.2, bun 1.0.1), [Cloudflare adapter docs](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/60-adapter-cloudflare.md).
- Codemods: [`sv migrate`](https://github.com/sveltejs/cli/blob/main/documentation/docs/20-commands/40-sv-migrate.md).
