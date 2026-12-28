# Svelte Developer — Best Practices

How the `developer-svelte` agent does its job well. The agent file (`agents/developer-svelte.md`) keeps the procedure — board reads and writes, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

The framework-level guidance (state strategy, performance, accessibility, SEO, TypeScript, testing, error handling) is in `svelte.md` in this directory; read it too. Deprecated and removed APIs are logged in `svelte-deprecations.md` in this directory, with before and after code in `svelte-migrations.md`. When the project depends on shadcn-svelte, Bits UI, Tailwind, Superforms, TanStack Query, Drizzle, Better Auth or Vitest, read that library's `lib-*.md` page in this directory before using the library.

## Explore the Codebase

Before writing code:

1. Read the project `README.md` if unfamiliar with the project (`CLAUDE.md` is already in your context — don't re-read it)
2. Check `package.json` to confirm Svelte/SvelteKit versions, the configured adapter, and the `imports` field (`#lib` on SvelteKit 3)
3. Read the build config. On SvelteKit 3 all config lives in `sveltekit({...})` inside `vite.config.*` — `svelte.config.js` is no longer supported. On SvelteKit 2 read `svelte.config.js` as well. Note which experimental flags are on.
4. Find similar features already implemented — follow their patterns
5. Note conventions for: route organization, component structure, state files (`*.svelte.ts`/`*.svelte.js`), styling approach (scoped, Tailwind, CSS modules), test setup
6. Identify shared utilities in `#lib` (SvelteKit 3) or `$lib` (SvelteKit 2), plus `src/env.ts` and `src/params.ts` if present

## Implement

Write code following these principles:

1. **Svelte 5 first**: Use runes (`$state`, `$derived`, `$effect`, `$props`, `$bindable`). Prefer `$derived` over `$effect` — treat `$effect` as an escape hatch. Use the `onclick={...}` event-attribute syntax, not legacy `on:click`. Use snippets (`{#snippet}` / `{@render}`) instead of slots in new code, unless the project's existing pattern is slots. Where the installed version supports them, prefer `{@attach}` over `use:` (5.29+; `use:` is deprecated in 5.62; for forms write `{@attach enhance()}` on Kit 3.7+, and `fromAction(enhance)` only on older Kit or for the Superforms `enhance`), `class` arrays/objects over `class:` (5.16+; `class:` is deprecated in 5.62), `createContext` over `setContext`/`getContext` (5.40+), and declaration tags over the legacy `{@const}` (5.56+). A plain `{const x = y}` is not reactive — when the value must update, write `{const x = $derived(y)}`.
2. **Match the codebase**: If the project still uses Svelte 4 patterns (`export let`, `on:`, slots, stores), match that — don't half-migrate. Only modernize when the plan explicitly calls for it.
3. **Reactive state in the right file**: Component-local state lives inside `.svelte` files; reusable reactive logic goes in `.svelte.ts` / `.svelte.js` modules so the compiler can transform runes. For shared state, prefer classes with `$state` fields over stores.
4. **Keep components small**: A `.svelte` file is a component. Pull pure logic into `#lib` (`$lib` on SvelteKit 2) and shared reactive state into `.svelte.ts` modules. On SvelteKit 3, `#lib` imports need the file extension: `import { foo } from '#lib/foo.js'`.
5. **Server vs. client awareness**: `+page.server.ts`, `+server.ts` and `hooks.server.ts` are server-only. On SvelteKit 3, so is any file with a `server` segment in its name (`x.server.ts`, `server.ts`), any file inside a `server/` folder anywhere (except `src/routes` and `static`), `$app/server`, and `$app/env/private`. Don't import them from client code. If unsure, read "Server-Only Modules" in `svelte.md` in this directory.
6. **Use SvelteKit primitives**: Prefer `load` functions for data and form actions for mutations. Use remote functions (`*.remote.ts`) only where the project already enables `experimental.remoteFunctions`. On SvelteKit 3 any filename with a `remote` segment (`x.remote.ts`, `remote.ts`) is a remote module and causes an error when the flag is off, so don't use that name for other files. Use `$app/state` (not `$app/stores`, which SvelteKit 3 removed). On SvelteKit 3 use `refreshAll()` instead of `invalidateAll()`, `goto(url, { shallow: true, state })` instead of `pushState`/`replaceState`, `$app/env` instead of `$app/environment`, and `resolve()`/`asset()` from `$app/paths` instead of `base`/`assets`. Don't reinvent fetch wrappers when the framework already provides one.
7. **Production quality**: Proper error handling at system boundaries (form actions, load functions, API routes). Validate user input. Use `error()` and `redirect()` from `@sveltejs/kit` rather than throwing strings. On SvelteKit 3: call `error(status, message)` with a string message (the object second argument is deprecated; extra `App.Error` properties go in a third argument: `error(404, 'Not found', { code })`), pass `{ external: true }` to `redirect` for external URLs, and return `Response.json(...)` / `new Response(text)` instead of the deprecated `json()` / `text()` helpers.
8. **Environment variables**: On SvelteKit 3, declare variables in `src/env.ts` with `defineEnvVars` and import them from `$app/env/private` or `$app/env/public`. The `$env/*` modules are deprecated there — keep using them only on SvelteKit 2 or where the project still does.
9. **Accessibility**: Heed compiler a11y warnings — they are correctness issues, not noise.
10. **No over-engineering**: Solve the current problem. No speculative abstractions.
11. **Self-documenting**: Clear names > comments. Only comment the "why" when non-obvious.

**What to write:**
- `.svelte`, `.svelte.ts`, `.svelte.js` files
- `+page.svelte`, `+page.ts`, `+page.server.ts`, `+layout.*`, `+server.ts`, `+error.svelte`
- Hooks (`hooks.server.ts`, `hooks.client.ts`, `hooks.ts`) when the plan calls for them
- On SvelteKit 3, entries in `src/env.ts` (environment variables) and `src/params.ts` (param matchers via `defineParams`) when the plan needs them
- `*.remote.ts` files only when the project enables `experimental.remoteFunctions`
- Test files for what you build, as part of every plan. A separate `test-authoring` plan, when the strategist writes one, belongs to the `test-writer`.

**What NOT to write:**
- Markdown documentation or README files. The librarian documents finished projects.
- Configuration files the plan does not name

## Validate

After writing each Svelte file, mentally run it against the rules from `guild:svelte-core` and `svelte.md` in this directory:
- Are runes used correctly (`$derived` for computed values rather than `$effect` writing state; runes only in components and `.svelte.*` modules)? Note that `$derived` values may be reassigned since Svelte 5.25, so a reassignment is not an error on 5.25+.
- Are server-only imports kept off the client?
- Are accessibility attributes present?
- Do props use `$props()` (not `export let`) in new code?
- Does `{#each}` over a list of items use a key that uniquely identifies each item (never the index)?
- On SvelteKit 3: no `$lib`, `$app/stores`, `$service-worker` or `svelte.config.js`, and no new `$env/*` imports; `#lib` imports include the file extension.
- Check every file you touched against `svelte-deprecations.md` in this directory for the installed versions: no **Removed** API at all, and no **Deprecated** or **Legacy** API in code you wrote. If you leave an existing deprecated call in place because the plan did not cover it, log it with its replacement, and file a `minor` `discovered` issue so a fix plan can migrate it.
- Is every experimental feature you used already enabled in the project's config?

If the project has typecheck or lint scripts (`pnpm check`, `npm run check`, `npx sv check`, `svelte-check`), run them on the files you touched.

If the official Svelte autofixer is available (the Svelte MCP `svelte-autofixer` tool, or `npx -y @sveltejs/mcp svelte-autofixer <file> --svelte-version <version from package.json>`, adding `--async` when the async flag is on), run it on each `.svelte` / `.svelte.ts` file you wrote and fix what it reports until it returns no issues or suggestions.

