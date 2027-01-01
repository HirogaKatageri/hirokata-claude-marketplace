# Svelte & SvelteKit Migrations — Before and After

**Contents**

- Run the codemod first
- 1. Svelte 4 → Svelte 5
- 2. SvelteKit 2 → SvelteKit 3
- Sources

How to replace each deprecated or legacy pattern, with code. The status, version and codemod for each pattern are in [`svelte-deprecations.md`](svelte-deprecations.md); this page only shows the change. Lines starting with `-` are removed, lines starting with `+` are added.

Migrate only when the task asks. Never half-migrate a file: once a component uses runes, legacy syntax stops working in it.

## Run the codemod first

| From → to | Command | Notes |
|---|---|---|
| Svelte 4 → 5 | `npx sv migrate svelte-5` | Legacy migration (`svelte-migrate@1`), no longer updated. Review the diff. |
| SvelteKit 2 → 3 | `npx sv migrate sveltekit-3` | Task based. Run one task at a time, commit after each, then search for `@migration-task`. Tasks: `package-json`, `tsconfig`, `svelte-config`, `environment`, `paths`, `external-redirects`, `shallow-routing`, `params`, `app-state`. |
| Only `$app/stores` | `npx sv migrate app-state` | |
| `@sveltejs/package` 3 → 4 (libraries) | `npx sv migrate package-4` | Needs `sv` 1.13.0+ and Svelte 5; run `typescript-7` first when it asks. Edits only `package.json`. Manual steps: `guild:svelte-advanced`, "Packaging Libraries". |
| `{@const x = y}` → `{const x = $derived(y)}` | `npx sv migrate const` | Needs `sv` 1.9.0+. Only components in runes mode are changed. It raises `svelte` in `package.json` to 5.56 when the range allows an older version, so install dependencies first and review the diff. |

Upgrade to the latest SvelteKit 2.x first, so deprecation warnings show what is left.

## 1. Svelte 4 → Svelte 5

### Reactivity

```svelte
<script>
-  let count = 0;
-  $: double = count * 2;
-  $: if (count > 5) alert('Count is too high!');
+  let count = $state(0);
+  const double = $derived(count * 2);
+  $effect(() => {
+    if (count > 5) alert('Count is too high!');
+  });
</script>
```

Prefer `$derived` for values. Use `$effect` only for side effects; it does not run in the same order as `$:`.

### Props

```svelte
<script>
-  export let optional = 'unset';
-  export let required;
-  let klass = '';
-  export { klass as class };
+  let { optional = 'unset', required, class: klass, ...rest } = $props();
</script>

-<button class={klass} {...$$restProps}>click me</button>
+<button class={klass} {...rest}>click me</button>
```

`$$props` becomes `let props = $props()` (no destructuring).

### Events

```svelte
-<button on:click={handler}>click</button>
+<button onclick={handler}>click</button>

-<button on:click|preventDefault={handler}>click</button>
+<button onclick={(event) => { event.preventDefault(); handler(event); }}>click</button>

-<button on:click|capture={handler}>click</button>
+<button onclickcapture={handler}>click</button>
```

`once` and `preventDefault` become code inside the handler. `capture` goes on the event name. `passive` and `nonpassive` need an action or attachment that adds the listener.

### Component events

```svelte
<!-- Pump.svelte -->
<script>
-  import { createEventDispatcher } from 'svelte';
-  const dispatch = createEventDispatcher();
+  let { inflate } = $props();
  let power = $state(5);
</script>

-<button onclick={() => dispatch('inflate', power)}>inflate</button>
+<button onclick={() => inflate(power)}>inflate</button>
```

```svelte
<!-- App.svelte -->
-<Pump on:inflate={(e) => (size += e.detail)} />
+<Pump inflate={(power) => (size += power)} />
```

### Slots → snippets

```svelte
<!-- Card.svelte -->
<script>
+  let { header, children } = $props();
</script>

-<slot name="header" />
-<slot />
+{@render header?.()}
+{@render children?.()}
```

```svelte
<!-- usage -->
<Card>
-  <h2 slot="header">Title</h2>
+  {#snippet header()}<h2>Title</h2>{/snippet}
  Body
</Card>
```

Passing data back up: `<slot item={x} />` becomes `{@render row(x)}`, and `let:item` becomes `{#snippet row(item)}`.

### Dynamic and recursive components

```svelte
-<svelte:component this={Thing} />
+<Thing />

-<svelte:self {depth} />
+<script>
+  import Self from './Tree.svelte'; // the file's own name
+</script>
+<Self {depth} />
```

The variable must start with a capital letter, or use dot notation (`<item.component />`).

### Mounting

```js
+import { mount } from 'svelte';
import App from './App.svelte';
-const app = new App({ target: document.getElementById('app') });
+const app = mount(App, { target: document.getElementById('app') });
```

Use `hydrate` for server-rendered HTML. `$set` becomes a `$state` props object you mutate. `$on` becomes callback props.

### Other syntax

```svelte
-<script context="module">
+<script module>

-<svelte:options accessors immutable />
+<!-- remove: no effect in runes mode -->

-{@debug user}
+<!-- in <script>: -->
+$inspect(user);

-{@const total = a + b}
+{const total = $derived(a + b)}   <!-- Svelte 5.56+; codemod: npx sv migrate const -->

-<div class:active={isActive} class:large>
+<div class={[isActive && 'active', large && 'large']}>
+<!-- or: class={{ active: isActive, large }} (5.16+) -->
```

On Svelte 5.62+ `class:` is deprecated. `npx sv migrate class` (`sv` 1.12.0+) rewrites it. Search for the `@migration-task` comments it leaves: a spread that may supply `class`, a directive that could remove an existing class, or an expression that would run more often need a manual check. Unlike `class:active`, `{ active: false }` does not remove `active` added by another entry.

From 5.63.1 a `class:` or `style:` shorthand whose name is not a JavaScript identifier, such as `class:is-active`, is a compile error (`directive_invalid_shorthand`): write the value.

`beforeUpdate` and `afterUpdate` become `$effect.pre` and `$effect` (they are not allowed in runes mode).

### Actions → attachments (Svelte 5.29+)

```svelte
<script>
-  function tooltip(node, content) {
-    const t = tippy(node, { content });
-    return { update: (c) => t.setProps({ content: c }), destroy: () => t.destroy() };
-  }
+  function tooltip(content) {
+    return (element) => {
+      const t = tippy(element, { content });
+      return t.destroy;
+    };
+  }
</script>

-<div use:tooltip={content}>...</div>
+<div {@attach tooltip(content)}>...</div>
```

On Svelte 5.62+ every `use:` warns `action_deprecated`, and there is no codemod. The attachment re-runs when state it reads changes, so there is no `update`. To keep an old action, wrap it with `fromAction` from `svelte/attachments` (5.32+, [reference](https://github.com/sveltejs/svelte/blob/main/documentation/docs/98-reference/21-svelte-attachments.md)).

Before Svelte 5.63.1, a wrapped action's `update` is not called when a `$state` argument is mutated in place, although `use:` calls it. Upgrade, or pass a copy:

```svelte
-<div use:chart={options}>...</div>
+<div {@attach fromAction(chart, () => $state.snapshot(options))}>...</div>
```

#### `use:enhance` (SvelteKit)

Since SvelteKit 3.7.0 `enhance` from `$app/forms` is also an attachment. Call it, and pass the submit function as its argument:

```svelte
-<form method="POST" use:enhance>
+<form method="POST" {@attach enhance()}>

-<form method="POST" use:enhance={({ formData }) => { formData.set('source', 'web'); }}>
+<form method="POST" {@attach enhance(({ formData }) => { formData.set('source', 'web'); })}>
```

Coming from the Kit 3.6 workaround, remove the `fromAction` import when nothing else uses it:

```svelte
-<form method="POST" {@attach fromAction(enhance)}>
+<form method="POST" {@attach enhance()}>

-<form method="POST" {@attach fromAction(enhance, () => submit)}>
+<form method="POST" {@attach enhance(submit)}>
```

On 3.7.0+ both `use:enhance` and `fromAction(enhance)` pass the form element to `enhance` and warn `enhance_action_deprecated` in dev ([kit#18090](https://github.com/sveltejs/kit/pull/18090)). Before 3.7.0 there is no attachment form: keep `use:enhance`, or with Svelte 5.62+ use `{@attach fromAction(enhance)}`.

#### `use:enhance` from Superforms

The `enhance` that `superForm()` returns is Superforms' own action, not the one from `$app/forms`, so it cannot be called as `enhance()`. Wrap it: `{@attach fromAction(enhance)}`. Superforms 3.1.0 calls Kit's `enhance` with the form element internally, so on Kit 3.7.0 the dev console still warns `enhance_action_deprecated`; app code cannot remove that warning.

### `{#await}` → `await` expressions (only with `experimental.async`, Svelte 5.62+)

```svelte
-{#await data.comments}
-  <p>Loading…</p>
-{:then comments}
-  <Comments {comments} />
-{:catch error}
-  <p>{error.message}</p>
-{/await}
+<svelte:boundary>
+  <Comments comments={await data.comments} />
+
+  {#snippet pending()}
+    <p>Loading…</p>
+  {/snippet}
+
+  {#snippet failed(error)}
+    <p>{(error as Error).message}</p>
+  {/snippet}
+</svelte:boundary>
```

The `pending` snippet shows only when the boundary is first created. For later updates use `$effect.pending()`. Without the flag, keep `{#await}`.

### Events and component classes (Svelte 5.62+)

```ts
-import type { SvelteComponent, EventDispatcher } from 'svelte';
-let Widget: typeof SvelteComponent<{ name: string }>;
+import type { Component } from 'svelte';
+let Widget: Component<{ name: string; onsave?: (name: string) => void }>;
```

```ts
-hydrate(App, { target, events: { save: onsave } });
+hydrate(App, { target, props: { onsave } });
```

For `compatibility.componentApi`: replace every `new Component(...)` with `mount` or `hydrate`, update libraries that still use the class API, then delete the option.

### Stores → state classes

```ts
-// counter.ts
-import { writable } from 'svelte/store';
-export const count = writable(0);
+// counter.svelte.ts
+class Counter {
+  value = $state(0);
+}
+export const counter = new Counter();
```

```svelte
-<button onclick={() => count.update((n) => n + 1)}>{$count}</button>
+<button onclick={() => counter.value++}>{counter.value}</button>
```

A module-level instance is shared by every request on the server. For per-user state, create it in a component and share it with context.

### Context (Svelte 5.40+)

```ts
-import { setContext, getContext } from 'svelte';
-const KEY = Symbol('user');
-export const setUser = (u: User) => setContext(KEY, u);
-export const getUser = () => getContext<User>(KEY);
+import { createContext } from 'svelte';
+export const [getUser, setUser] = createContext<User>(); // [get, set, has] since 5.57
```

### Force runes mode for the whole app

After the last legacy file is migrated (dependencies stay as they are):

```ts
// vite.config.ts (SvelteKit 3) — in svelte.config.js under compilerOptions on SvelteKit 2
sveltekit({
  compilerOptions: {
    runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
  }
})
```

### `flushSync` in invalid positions (Svelte 5.61+)

`flushSync` forces pending updates to apply. Svelte 5.61 warns (`flush_sync_ignored`, dev mode) when it is called while Svelte is updating, and Svelte 6 will make it a no-op there. The callback you pass still runs. With `experimental.async` the call is already ignored today. Positions: a derived, a fork, a teardown, a component or branch constructor, a render effect (template updates, `$effect.pre`, an action's `update`) and, since 5.61.1, an `$effect`. A standalone `$effect.root` is exempt.

```svelte
<script>
  import { flushSync } from 'svelte';
  let open = $state(false);
  let panel;

-  $effect.pre(() => {
-    if (open) flushSync(); // render effect: warns, no-op in Svelte 6
-  });
+  function toggle() {
+    open = !open;
+    flushSync(); // event handler: always allowed
+    panel.focus();
+  }
</script>
```

If the code only needs the DOM after a state change, `await tick()` has no such restriction.

## 2. SvelteKit 2 → SvelteKit 3

### Configuration

```js
-// svelte.config.js
-import adapter from '@sveltejs/adapter-node';
-export default { kit: { adapter: adapter(), alias: { '@': './src/lib' } } };
```

```ts
+// vite.config.ts
+import { defineConfig } from 'vite';
+import { sveltekit } from '@sveltejs/kit/vite';
+import adapter from '@sveltejs/adapter-node';
+export default defineConfig({ plugins: [sveltekit({ adapter: adapter() })] });
```

`kit.*` options become top-level options of `sveltekit({...})`. `csrf.checkOrigin: false` becomes `csrf: { trustedOrigins: [...] }`.

```json
// tsconfig.json
-{ "extends": "./.svelte-kit/tsconfig.json" }
+{ "extends": "$app/tsconfig", "include": ["src", "vite.config.ts"] }
```

### `$lib` → `#lib`

```json
// package.json
+"imports": { "#lib": "./src/lib/index.js", "#lib/*": "./src/lib/*" }
```

```ts
-import { db } from '$lib/server/db';
+import { db } from '#lib/server/db/index.js'; // the file extension is required
```

### Stores → state

```svelte
<script>
-  import { page } from '$app/stores';
+  import { page } from '$app/state';
</script>
-<p>{$page.url.pathname}</p>
+<p>{page.url.pathname}</p>
```

`page.url` is read-only in Kit 3. Copy it first: `const url = new URL(page.url.href); url.searchParams.set('q', 'svelte');`.

### Environment variables

```ts
-import { DATABASE_URL } from '$env/static/private';
+import { DATABASE_URL } from '$app/env/private';
-import { PUBLIC_API_URL } from '$env/static/public';
+import { API_URL } from '$app/env/public';
```

```ts
// src/env.ts — declare every variable
+import { defineEnvVars } from '@sveltejs/kit/env';
+export const variables = defineEnvVars({
+  DATABASE_URL: {},                  // private by default
+  API_URL: { public: true }          // readable from the browser
+});
```

Public status comes from `public: true`, not from a `PUBLIC_` name prefix. `$app/environment` becomes `$app/env`. Audit with `svelte-env-vars-check`.

### Paths

```ts
-import { base, assets } from '$app/paths';
-const href = `${base}/blog/${slug}`;
+import { resolve, asset } from '$app/paths';
+const href = resolve('/blog/[slug]', { slug });
+const logo = asset('logo.png'); // no leading slash
```

### Navigation

```ts
-import { invalidateAll, pushState, replaceState, goto } from '$app/navigation';
+import { refreshAll, goto } from '$app/navigation';

-await invalidateAll();
+await refreshAll();

-pushState('/photos/1', { selected: 1 });
-replaceState('/photos/1', { selected: 1 });
+goto('/photos/1', { shallow: true, state: { selected: 1 } });
+goto('/photos/1', { shallow: true, replace: true, state: { selected: 1 } });

-goto('?q=x', { keepFocus: true, noScroll: true, replaceState: true });
+goto('?q=x', { reset: false, replace: true });
```

```html
-<a href="/x" data-sveltekit-keepfocus data-sveltekit-noscroll>
+<a href="/x" data-sveltekit-reset="false">
-<body data-sveltekit-preload-data="off">
+<body data-sveltekit-preload-data="false">
```

```svelte
<script>
-  export const snapshot = { capture: () => text, restore: (v) => (text = v) };
+  import { snapshot } from '$app/navigation';
+  snapshot({ capture: () => text, restore: (v) => (text = v) });
</script>
```

Call `snapshot(...)` during component init. New: `goto(..., { persistState: true })` re-applies `page.state` after a reload.

### Errors, redirects and responses

```ts
-error(404, { message: 'Not found', code: 'NOT_FOUND' });
+error(404, 'Not found', { code: 'NOT_FOUND' });

-redirect(303, 'https://other.site/login');
+redirect(303, 'https://other.site/login', { external: true });

-return json({ ok: true });
-return text('hello');
+return Response.json({ ok: true });
+return new Response('hello');
```

```ts
// hooks.server.ts
-export const handleValidationError = ({ issues }) => ({ message: 'Bad input' });
+export const handleError: HandleServerError = ({ kind, error, event }) => {
+  if (kind === 'app') return error; // made with error(...), already an App.Error
+  // kind: 'app' | 'framework' | 'validation' | 'unknown'
+  // 'validation' also carries `issues`; log them, do not return them
+  if (kind === 'unknown') report(error, event); // report only unexpected errors
+  return { message: 'Internal Error' }; // status and message are optional overrides
+};
```

`handleError` now sees every error, expected or not, and may return a `status`. Hook types come from `@sveltejs/kit/hooks` (`Handle`, `HandleServerError`, `sequence`).

### Param matchers

```ts
-// src/params/slug.ts
-export function match(param: string): boolean { return /^[a-z0-9-]+$/.test(param); }
+// src/params.ts — one file for all matchers
+import { defineParams } from '@sveltejs/kit/params';
+export const params = defineParams({
+  slug: (p) => (/^[a-z0-9-]+$/.test(p) ? p : undefined)
+});
```

A matcher returns the parsed value, or `undefined` for no match. It can also be a Standard Schema (for example a valibot pipe).

### Cloudflare platform bindings

```ts
-const row = await event.platform.env.DB.prepare('SELECT 1').first();
+import { env, waitUntil } from 'cloudflare:workers';
+const row = await env.DB.prepare('SELECT 1').first();
+waitUntil(task); // replaces ctx.waitUntil
```

`event.platform.cf` becomes `request.cf`; `platform.caches` becomes the global `caches`. Run `wrangler types`.

### Behaviour changes with no code change

Check these after upgrading — they change results without a compile error:

- `cookies.set` without a `path` now defaults to `'/'` (was the request path).
- A 204 (or any empty 2xx) response from `+server.ts` has no body.
- `goto()` rejects for a URL that is not a route in the app; use `window.location.href` for external URLs.
- `preloadData()` can return `{ type: 'error', status, error }`; add that branch.
- Cross-origin mutating requests without a `Content-Type` header are rejected as CSRF; add the origin to `csrf.trustedOrigins` if needed.
- `updated.current` becomes `true` more often (navigation, remote calls, focus, hourly poll).
- The `error` of an `+error.svelte` page (an `App.Error`) always has `status`.
- `delta` exists only on `popstate` navigations.

## Sources

Checked 2026-12-04; `sv migrate const` added 2026-12-11; `flushSync` section added 2026-12-13; `{@attach enhance()}` added 2026-12-23 ([kit 3.7.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.0)); Svelte 5.62 deprecations added 2026-12-22 ([compiler warnings](https://github.com/sveltejs/svelte/blob/svelte%405.63.0/packages/svelte/messages/compile-warnings/template.md), [`fromAction`](https://github.com/sveltejs/svelte/blob/svelte%405.63.0/packages/svelte/src/attachments/index.js)).

- [Svelte 5 migration guide](https://github.com/sveltejs/svelte/blob/main/documentation/docs/07-misc/07-v5-migration-guide.md), [`{@attach}`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/09-@attach.md), [`class`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/18-class.md), [context](https://github.com/sveltejs/svelte/blob/main/documentation/docs/06-runtime/02-context.md), [`{@debug}`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/11-@debug.md).
- [Migrating to SvelteKit 3](https://github.com/sveltejs/kit/blob/main/documentation/docs/60-appendix/35-migrating-to-sveltekit-3.md), [`sv migrate`](https://github.com/sveltejs/cli/blob/main/documentation/docs/20-commands/40-sv-migrate.md).
