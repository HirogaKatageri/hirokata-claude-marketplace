# Svelte and SvelteKit versions

The one place for the versions the guild's Svelte guidance targets and for the experimental flags.
`svelte.md`, `guild:svelte-core`, `guild:svelte-build-deploy`, `guild:svelte-advanced`,
`guild:svelte-env-vars-check` and the `developer-svelte` agent point here. Change a version here
and nowhere else.

Last checked: 2026-12-13.

## Supported versions

| Package | Targeted | Latest checked | Notes |
|---|---|---|---|
| `svelte` | 5.57+ (5.60+ preferred) | 5.61.0 | Svelte 6 is not released: never use or invent Svelte 6 APIs |
| `@sveltejs/kit` | 3.x (3.5+ preferred) | 3.5.2 | SvelteKit 3.0 needs Svelte 5.57.1 or newer. SvelteKit 2 projects are still supported (see below) |
| `vite` | 8.0.12+ | 8.4.2 | |
| `@sveltejs/vite-plugin-svelte` | 7+ | 7.3.3 | |
| Node | 22.17+ | | Needed by SvelteKit 3 |
| TypeScript | `^6.0.0 \|\| ^7.1.0` | | **TypeScript 7.0 is not supported**: stay on 6.x until 7.1 ships |
| `sv` | | 1.10.0 | The official command-line tool. 1.9.0 added `npx sv migrate const`. 1.10.0 makes the `sveltekit-adapter` add-on use `@sveltejs/adapter-cloudflare` v10 and removes its `cfTarget` option |
| `svelte-check` | | 4.8.0 | |

## Rules for every project

- **Always read `package.json` first.** Features are tagged with the version that added them (for
  example "5.56+"). If the installed version is older, do not use that feature: follow the patterns
  already in the codebase.
- **Do not upgrade or migrate** unless the task or plan asks for it. The official SvelteKit 3 upgrade
  is `npx sv migrate sveltekit-3`.
- In SvelteKit 3, all config lives in `sveltekit({...})` in `vite.config.ts`. `svelte.config.js` is
  no longer supported. Older projects still use `svelte.config.js` with a `kit: {...}` block.
- Version gates seen often:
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
