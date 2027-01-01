# Svelte and SvelteKit versions

The one place for the versions the guild's Svelte guidance targets and for the experimental flags.
`svelte.md`, `guild:svelte-core`, `guild:svelte-build-deploy`, `guild:svelte-advanced`,
`guild:svelte-env-vars-check` and the `developer-svelte` agent point here. Change a version here
and nowhere else.

Last checked: 2027-01-01.

## Supported versions

| Package | Targeted | Latest checked | Notes |
|---|---|---|---|
| `svelte` | 5.57+ (5.60+ preferred) | 5.64.0 | Svelte 6 is not released: never use or invent Svelte 6 APIs. 5.62 deprecates legacy mode, `use:`, `class:` and more (see `svelte-deprecations.md`) |
| `@sveltejs/kit` | 3.x (3.5+ preferred) | 3.7.1 | SvelteKit 3.0 needs Svelte 5.57.1 or newer. SvelteKit 2 projects are still supported (see below) |
| `vite` | 8.0.12+ | 8.4.6 | |
| `@sveltejs/vite-plugin-svelte` | 7+ | 7.4.0 | |
| Node | 22.17+ | | Needed by SvelteKit 3 |
| TypeScript | `^6.0.0 \|\| ^7.1.0` | 7.1.2 | **TypeScript 7.0 is not supported**: use 6.x or 7.1+. Move a project to 7.1 only when asked: `npx sv migrate typescript-7` (`sv` 1.11.0+) |
| `sv` | | 1.13.0 | The official command-line tool. 1.9.0 added `npx sv migrate const`, 1.11.0 `typescript-7`, 1.12.0 `class`, 1.13.0 `package-4`. 1.10.0 makes the `sveltekit-adapter` add-on use `@sveltejs/adapter-cloudflare` v10 and removes its `cfTarget` option |
| `svelte-check` | | 4.8.2 | TypeScript 7.1 support is experimental ([README](https://github.com/sveltejs/language-tools/blob/svelte-check%404.8.2/packages/svelte-check/README.md)) |
| `@sveltejs/package` | | 4.0.1 | Libraries only. 4.0 is a breaking release: see `guild:svelte-advanced` |

## Rules for every project

- **Always read `package.json` first.** Features are tagged with the version that added them (for
  example "5.56+"). If the installed version is older, do not use that feature: follow the patterns
  already in the codebase.
- **Do not upgrade or migrate** unless the task or plan asks for it. The official SvelteKit 3 upgrade
  is `npx sv migrate sveltekit-3`.
- In SvelteKit 3, all config lives in `sveltekit({...})` in `vite.config.ts`. `svelte.config.js` is
  no longer supported. Older projects still use `svelte.config.js` with a `kit: {...}` block.
- Version gates seen often:
  - SvelteKit < 3.7.1:
    - The build does not fail when a web worker (`?worker`, `?sharedworker`) imports a server-only
      module, so check worker imports yourself.
    - On Windows, a drive letter cased differently from the project root (`c:` and `C:`) can turn
      the server-only guard off.
    - `build.cssCodeSplit: false` is not respected.
    - On the server, `match` resolves relative paths against the root, not the current page, and
      `resolve` / `asset` in remote `query` and `prerender` functions throw or depend on the page.
    - With `paths.base: '/app'`, a path such as `/apple` counts as part of the app.
    - `./$types` are not generated when TypeScript is not installed.
  - SvelteKit < 3.7: no `{@attach enhance()}`. Keep `use:enhance`, or use `fromAction(enhance)` on Svelte 5.62+.
  - Svelte < 5.64: no `$derived.deep.by`. When `value` changes to `null` or `undefined` in the
    browser, `<progress>`, `<meter>` and `<li>` get `0` instead of losing the attribute, so a
    progress bar shows empty, not indeterminate.
  - Svelte < 5.63.1: `fromAction` does not call the action's `update` when a `$state` argument is
    mutated in place.
  - Svelte < 5.63: no `$state.deep` or `$derived.deep`.
  - Svelte < 5.62: no `onAnimationFrame`, and no `$state` / `$derived` in computed class fields.
  - Svelte < 5.32: no `fromAction`. Keep `use:` for existing actions.
  - Svelte < 5.56: no declaration tags. Use `{@const}`.
  - Svelte < 5.40: no `createContext`. Use `setContext` and `getContext`.
  - Svelte < 5.29: no `{@attach}`. Use `use:` actions.
  - Svelte < 5.25: `$derived` values are read-only.
  - SvelteKit 2: `svelte.config.js`, `$lib`, `$app/environment`, `$env/*`, `invalidateAll`,
    `pushState` and `replaceState` are still the normal APIs.

## Experimental flags

Use a flag **only if the project already enables it, or the task or plan asks for it**. Experimental
features are not covered by semantic versioning, and their details can change in a minor release.

| Feature | Flag | Since |
|---|---|---|
| `await` in components, async SSR, `$effect.pending()`, `fork`, `hydratable` | `compilerOptions.experimental.async` | Svelte 5.36 |
| Custom renderers (`<svelte:options customRenderer>`): render components to a target other than the DOM | `compilerOptions.experimental.customRenderer` | Svelte 5.59 |
| Remote functions (`*.remote.ts`: `query`, `form`, `command`, `prerender`) | `experimental.remoteFunctions` **and** `compilerOptions.experimental.async` | SvelteKit 2.27 |
| Forked link preloading, with Svelte's `fork` API | `experimental.forkPreloads` | SvelteKit 2.49.4 |

In SvelteKit 3 these flags live in `sveltekit({...})` inside `vite.config.ts`.

Deprecated, removed and legacy APIs are in `svelte-deprecations.md`, in this folder.
