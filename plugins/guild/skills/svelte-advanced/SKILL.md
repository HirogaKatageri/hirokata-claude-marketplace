---
name: svelte-advanced
description: >
  Advanced Svelte 5 and SvelteKit 3 reference for the guild's developer-svelte agent: attachments
  ({@attach}), actions (use:), transitions and animations, the motion module, custom elements,
  library packaging, server hooks, async Svelte, remote functions, service workers, shallow routing,
  snapshots and view transitions. Load it when the task involves animation, DOM integration, library
  packaging, advanced data flow or offline features. Trigger phrases include "svelte transition",
  "svelte animation", "svelte attachment", "sveltekit remote function", "sveltekit shallow routing",
  "sveltekit service worker", "svelte custom element", "svelte:boundary".
user-invocable: false
---

# Svelte 5 / SvelteKit 3 — Advanced Techniques

For tasks that go beyond standard component work: animation, DOM integration, packaging, advanced server flows, and PWA features.

## Supported Versions

Targets Svelte 5.57+ and SvelteKit 3.2+. The versions, the config location and the experimental flags are in [`svelte-versions.md`](../best-practices/references/svelte-versions.md). **Read `package.json` first** and follow the installed version. Experimental features below are marked with their flag.

Deprecated, removed and legacy APIs, with their replacements, are listed in `guild:best-practices` → [`references/svelte-deprecations.md`](../best-practices/references/svelte-deprecations.md).

## Transitions

Apply enter/exit animations to elements that conditionally render.

```svelte
<script>
  import { fade, fly } from 'svelte/transition';
  import { prefersReducedMotion } from 'svelte/motion';
  let visible = $state(true);
</script>

{#if visible}
  <div transition:fade={{ duration: 300 }}>fades both in and out</div>
{/if}

{#if visible}
  <div in:fly={{ y: prefersReducedMotion.current ? 0 : 20, duration: 200 }} out:fade>independent in/out</div>
{/if}
```

Built-ins from `svelte/transition`: `fade`, `fly`, `slide`, `scale`, `blur`, `draw` (SVG path), `crossfade` (paired enter/exit between elements).

A custom transition is a function returning a config:

```ts
import { cubicOut } from 'svelte/easing';

export function spin(node: Element, { duration = 400 }) {
  return {
    duration,
    easing: cubicOut,
    css: (t: number) => `transform: rotate(${t * 360}deg); opacity: ${t}`
  };
}
```

Prefer `css` over `tick(t, u)`; use `tick` only when you need frame-by-frame JS work.

Transitions are **local** by default (they don't play when a parent block is created or destroyed). Use `transition:fade|global` to opt in.

**Accessibility:** transitions are driven by the Web Animations API, not CSS. A global `@media (prefers-reduced-motion: reduce)` rule has **no effect** on them. Read `prefersReducedMotion.current` (from `svelte/motion`) and reduce or skip the motion yourself.

Transitions and animations still use directives (`transition:`, `in:`, `out:`, `animate:`). There is no attachment-based replacement.

## Animations (`animate:`)

Smoothly reorder items inside a keyed `{#each}` block.

```svelte
<script>
  import { flip } from 'svelte/animate';
  let items = $state([...]);
</script>

{#each items as item (item.id)}
  <li animate:flip={{ duration: 300 }}>{item.text}</li>
{/each}
```

`flip` (First-Last-Invert-Play) is the standard. Required: the `(item.id)` key — otherwise Svelte can't track identity through reorders.

## Motion Module

`svelte/motion` provides the `Spring` and `Tween` classes (5.8+):

```svelte
<script lang="ts">
  import { Spring, Tween } from 'svelte/motion';

  let { value }: { value: number } = $props();

  const x = new Spring(0, { stiffness: 0.1, damping: 0.4 });
  const opacity = new Tween(1, { duration: 300 });
  const follow = Spring.of(() => value); // tracks a value; call during component init
</script>

<button onclick={() => { x.target = 200; opacity.target = 0; }}>animate</button>
<div style:transform="translateX({x.current}px)" style:opacity={opacity.current}>...</div>
```

- Set `.target` (or `await x.set(value, { instant: true })`), read `.current`.
- The old `spring()` and `tweened()` stores are **deprecated**. Use `Spring` and `Tween`.
- `prefersReducedMotion` is a `MediaQuery`; read `prefersReducedMotion.current` and respect it.

## Attachments (`{@attach}`)

The preferred way (5.29+) to run code against a DOM element. An attachment runs in an effect when the element mounts, re-runs when state it reads changes, and can return a cleanup function.

```svelte
<script lang="ts">
  import type { Attachment } from 'svelte/attachments';

  const focusOnMount: Attachment<HTMLInputElement> = (element) => {
    element.focus();
    return () => { /* cleanup if needed */ };
  };

  function tooltip(content: string): Attachment {
    return (element) => {
      const tip = createTooltip(element, content);
      return () => tip.destroy();
    };
  }
</script>

<input {@attach focusOnMount} />
<button {@attach tooltip(text)}>?</button>        <!-- factory: re-created when `text` changes -->
<input {@attach enabled && focusOnMount} />      <!-- falsy = no attachment -->
```

- An element can have any number of attachments.
- **Expensive setup:** pass a getter and read it inside a nested `$effect`, so setup does not re-run on every change:

  ```ts
  function chart(getData: () => Data): Attachment {
    return (node) => {
      const c = expensiveSetup(node);
      $effect(() => { c.update(getData()); });
      return () => c.destroy();
    };
  }
  ```

- **On components:** `{@attach ...}` on a component becomes a Symbol-keyed prop. When the wrapper spreads `{...props}` onto an element, the attachment is forwarded.
- **In props objects:** use `createAttachmentKey()` from `svelte/attachments` as the key: `{ class: 'x', [createAttachmentKey()]: (node) => {...} }`.
- Prefer `{@attach}` over `$effect` for syncing an element with an external library.

## Actions (`use:`) — deprecated

Actions still work, but Svelte 5.62 deprecates `use:` (warning `action_deprecated`). Write `{@attach}` in new code. Only write actions when you are on Svelte older than 5.29. The action below is what you may find in existing code.

```ts
import type { Action } from 'svelte/action';

export const tooltip: Action<HTMLElement, string> = (node, text) => {
  const tip = document.createElement('div');
  tip.textContent = text ?? '';
  return {
    update: (newText) => { tip.textContent = newText ?? ''; },
    destroy: () => { tip.remove(); }
  };
};
```

To use an existing action as an attachment, wrap it with `fromAction` (5.32+). The second argument is a **function** that returns the action's argument:

```svelte
<script>
  import { fromAction } from 'svelte/attachments';
</script>

<button {@attach fromAction(tooltip, () => text)}>?</button>
```

The action's `update` runs when the argument changes. From 5.63.1 it also runs when a `$state`
object passed as the argument is mutated in place, as with `use:`. On older versions, pass a copy:
`() => $state.snapshot(options)`.

## Async Svelte — EXPERIMENTAL (`compilerOptions.experimental.async`)

Needs Svelte 5.36+ and the flag. Only use it if the project already enables it or the task asks for it. The details can change outside a major release; the flag goes away in Svelte 6, where async becomes the default.

```ts
// vite.config.ts (SvelteKit 3)
sveltekit({ compilerOptions: { experimental: { async: true } } })
```

With the flag, `await` is allowed at the top level of a component `<script>`, inside `$derived(...)`, and in markup:

```svelte
<script>
  import { getAbortSignal } from 'svelte';
  let { id } = $props();

  async function getData(id) {
    const res = await fetch(`/items/${id}`, { signal: getAbortSignal() });
    return res.json();
  }

  const data = $derived(await getData(id));
</script>

<p>{data.name}</p>
{#if $effect.pending()}<p>updating…</p>{/if}
```

- **Synchronized updates:** the UI does not show new state until the `await`s that depend on it resolve, so it never shows a mix of old and new.
- **Concurrency:** independent `await`s in markup run in parallel. Sequential `await`s in `<script>` run one after another; avoid waterfalls (`await_waterfall` warning).
- **Loading UI:** a `<svelte:boundary>` `pending` snippet shows only on first load. For later updates use `$effect.pending()` (number of pending promises in the current boundary).
- **Errors** in `await` go to the nearest `<svelte:boundary>`.
- `settled()` (from `svelte`) resolves once state changes and the async work they cause have finished and the DOM is updated. `tick()` only waits for pending state changes to be applied.
- `getAbortSignal()` (5.35+) aborts when the current derived or effect re-runs or is destroyed. Call it only while a derived or effect is running.
- `$state.eager(value)` (5.41+) updates the UI right away even while related `await`s are pending. Use it sparingly, for instant user feedback such as `aria-current`. Since 5.61 it also reads the latest value inside an effect teardown, where a plain read gives the value from before the change that re-ran the effect: `$effect(() => { console.log(count); return () => console.log($state.eager(count)); })`.
- With the flag on: `setContext` must run at init (not after an `await`), `{#await}` is deprecated (5.62+: use `await` expressions), and `flushSync` is ignored (its callback still runs) in a derived, a fork, a teardown, a component or branch constructor, a render effect (template updates, `$effect.pre`, an action's `update`) and, since 5.61.1, an `$effect`. Dev mode warns `flush_sync_ignored` in those positions with or without the flag, and Svelte 6 will make `flushSync` a no-op there. Move the call to an event handler or other imperative code. A standalone `$effect.root` is exempt.
- `fork(fn)` (5.42) and `hydratable(key, fn)` (5.44) are low-level APIs for frameworks and library authors (SvelteKit uses them for preloading and remote functions). Do not reach for them in normal app code. Since 5.61, `fork().commit()` rejects with `fork_timing` when called inside an effect or while state changes are pending, as `fork()` already did.

## Custom Elements (Web Components)

Compile a Svelte component into a real custom element:

```svelte
<svelte:options customElement="my-counter" />

<script lang="ts">
  let { count = 0 }: { count?: number } = $props();
</script>

<button onclick={() => count++}>{count}</button>
```

- Requires the `customElement: true` compiler option. In SvelteKit 3 set it in `sveltekit({ compilerOptions: { customElement: true } })` in `vite.config.ts`. Since 5.54 it can be a function of the file, so only some files compile as custom elements.
- Register by importing the file, or register an untagged component with `customElements.define('my-element', MyElement.element)`.
- Use `$host()` to access the host element (for example to `dispatchEvent`).
- List props explicitly. `let props = $props()` alone cannot expose properties.
- The options object form takes `tag`, `shadow` (`"open"`, `"none"`, or a `ShadowRootInit` object such as `{ mode: 'closed' }` since 5.49), `props` (`attribute`, `reflect`, `type`), and `extend` (subclass the generated class, for example for form-associated elements).
- Caveats: styles are encapsulated (no global CSS), not suitable for SSR, slotted content renders eagerly, no context across custom elements, and do not name props starting with `on`.

## Packaging Libraries

`@sveltejs/package` (`svelte-package` command) builds a publishable package from `src/lib/` into `dist/`: runtime files in `dist/src`, type declarations in `dist/types` (version 4.0+). Check the installed major version first: 3.x writes both directly into `dist/`.

```bash
npm run package    # runs svelte-package → dist/
```

`package.json` for version 4:

```json
{
  "exports": {
    ".": {
      "types": "./dist/types/index.d.ts",
      "svelte": "./dist/src/index.js"
    }
  },
  "files": ["dist"],
  "sideEffects": ["**/*.css"]
}
```

A direct component export uses `"types": "./dist/types/Foo.d.svelte.ts"` with `"svelte": "./dist/src/Foo.svelte"`.

- Put `types` before the runtime conditions.
- Don't bundle Svelte source when publishing — keep `.svelte` files intact so consumers' compilers can process them.
- Use package.json subpath imports (`#lib/...`) for aliases. `svelte-package` rewrites `#`-prefixed imports to relative paths.
- Relative imports need file extensions.
- Avoid SvelteKit-only modules (`$app/env`, `$app/state`, `$app/navigation`) unless the library is only for SvelteKit apps. Use `esm-env` (`BROWSER`) and pass URLs or callbacks as props instead.
- Removing an `exports` path or condition is a breaking change.

### Moving a library from `@sveltejs/package` 3 to 4

Only when the task asks. Start with the codemod, `npx sv migrate package-4` (`sv` 1.13.0+), then check what it leaves to you.

- It stops when `@sveltejs/package` is not a dependency or the library is not on Svelte 5 (`sv migrate svelte-5` first).
- It also stops until `sv migrate typescript-7` has run, when the library uses SvelteKit before 3.5, or uses `svelte-check` (also through `sv check`) without the Svelte content mapper.
- It edits only `package.json`: raises `@sveltejs/package` to `^4.0.0` and `typescript` to `^7.1.0` (although `svelte-package` 4.0.1 brings its own), moves `types`, `typings`, `svelte`, `main`, `module`, `sideEffects` and `exports` paths into `src/` and `types/`, and removes `typesVersions`.
- It warns, without fixing, about preprocessors, custom component extensions, `files` patterns that miss the new folders, `sideEffects` globs and paths it cannot match. Run `npm pack --dry-run` afterwards.
- It does not rewrite source imports (`$lib`, aliases) or add the `svelte` export condition: do steps 3 and 4 by hand.

Sources: [sv@1.13.0](https://github.com/sveltejs/cli/releases/tag/sv%401.13.0), [`sv migrate`](https://github.com/sveltejs/cli/blob/sv%401.13.0/documentation/docs/20-commands/40-sv-migrate.md) and the [migration source](https://github.com/sveltejs/cli/tree/sv%401.13.0/packages/sv/src/migrate/migrations/package-4), checked 2027-01-01.

[Packaging docs](https://github.com/sveltejs/kit/blob/main/documentation/docs/30-advanced/70-packaging.md), releases [4.0.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fpackage%404.0.0) and [4.0.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fpackage%404.0.1), checked 2026-12-22.

1. Running `svelte-package` needs Node `^24.22.0 || >=26.9.0` and the library needs Svelte 5+. Consumers of the package are not affected by the Node requirement. 4.0.1 installs TypeScript 7 as its own dependency, so the project does not have to upgrade its TypeScript.
2. Point every entry at `dist/src` and `dist/types`: `exports` (with wildcards), top-level `main`, `module`, `types`, and the paths in `sideEffects`.
3. Use the `svelte` export condition. The top-level `svelte` field is no longer checked.
4. `files.lib` and `alias` are no longer read: pass `--input` for another source folder, and replace `$lib` and aliases with `#` subpath imports.
5. Preprocessors and custom component extensions no longer run. If components need preprocessing, preprocess into a temporary folder first and package that.
6. A handwritten `.d.ts` that would be overwritten now fails the build: rename it, or use `--no-types`.

## SvelteKit Hooks and Remote Functions

Before you write or change `hooks.server.ts`, `hooks.client.ts` or `hooks.ts`, or any `*.remote.ts` file, **read `references/hooks-and-remote-functions.md`**. It covers `handle` (and `sequence`), `handleError` (changed in SvelteKit 3), `handleFetch`, `init`, `reroute` and `transport`, and the experimental remote functions (`query`, `form`, `command`, `prerender`) with the config flag they need.

## Shallow Routing

Create history entries without navigating — for modals, lightboxes and drawers that should close on the back button. In **SvelteKit 3, `pushState` and `replaceState` are deprecated**; use `goto` with `shallow: true`.

```svelte
<script lang="ts">
  import { goto, preloadData } from '$app/navigation';
  import { page } from '$app/state';
</script>

<a
  href="/photos/42"
  onclick={async (e) => {
    if (innerWidth < 640 || e.shiftKey || e.metaKey || e.ctrlKey) return; // normal navigation
    e.preventDefault();
    const result = await preloadData('/photos/42');
    if (result.type === 'loaded' && result.status === 200) {
      goto('/photos/42', { shallow: true, state: { selected: result.data } });
    } else {
      goto('/photos/42');               // fall back to a full navigation
    }
  }}
>
  View
</a>

{#if page.state.selected}
  <Modal data={page.state.selected} onclose={() => history.back()} />
{/if}
```

- `goto(url, { shallow: true, replace: true, state })` replaces the current entry.
- `persistState: true` keeps `page.state` after a reload.
- Type `page.state` via `App.PageState`. `page.shallow` gives the route that would render on reload.
- Shallow navigations now run `beforeNavigate`/`onNavigate`/`afterNavigate` with `navigation.shallow === true`; filter on it where needed.
- On SvelteKit 2 use `pushState('', state)` / `replaceState('', state)` instead.

## Snapshots

Keep ephemeral UI state (form drafts, scroll in a list) across back/forward navigation. SvelteKit 3 adds a `snapshot()` helper, called during component init; values are serialized with devalue and stored in `sessionStorage`.

```svelte
<script>
  import { snapshot } from '$app/navigation';
  let comment = $state('');
  snapshot({ capture: () => comment, restore: (value) => (comment = value) });
</script>
```

`export const snapshot = { capture, restore }` in `+page.svelte` is deprecated in Kit 3 (still the API on Kit 2).

## Service Workers

`src/service-worker/index.ts` (or `src/service-worker.js`) is bundled and registered automatically (as `type: 'module'` in Kit 3; not bundled in dev). In **SvelteKit 3 the `$service-worker` module is removed**:

```ts
import { self } from '$app/service-worker';
import { version } from '$app/env';
import { immutable, assets } from '$app/manifest';
import { resolve } from '$app/paths';

const CACHE = `cache-${version}`;
const ASSETS = [...immutable, ...assets].map((a) => resolve(a.path));

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    )
  );
});

self.addEventListener('fetch', (event) => {
  // strategy of choice (cache-first, network-first, stale-while-revalidate)
});
```

- Old → new: `build` → `immutable`, `files` → `assets`, `prerendered` → `$app/manifest`, `version` → `$app/env`, `base` → `resolve()`.
- The service worker has its own `tsconfig.json` extending `$app/tsconfig/service-worker`; exclude `src/service-worker` from the root tsconfig.
- Don't cache `query.live` responses.
- Disable auto-registration with `sveltekit({ serviceWorker: { register: false } })`.
- On SvelteKit 2, keep using `$service-worker` (`build`, `files`, `version`).

## View Transitions

Use the View Transitions API for cross-page animations. `onNavigate` must be called **during component initialization**, so put it in the root `+layout.svelte`:

```svelte
<!-- src/routes/+layout.svelte -->
<script>
  import { onNavigate } from '$app/navigation';
  let { children } = $props();

  onNavigate((navigation) => {
    if (!document.startViewTransition) return;
    return new Promise((resolve) => {
      document.startViewTransition(async () => {
        resolve();
        await navigation.complete;
      });
    });
  });
</script>

{@render children()}
```

CSS `view-transition-name: ...` per element controls the morph. Keep the returned promise fast — navigation waits for it.

## `<svelte:boundary>`

Error and async boundaries inside a component (5.3+):

```svelte
<svelte:boundary onerror={(error) => report(error)}>
  <FlakyComponent />

  {#snippet failed(error, reset)}
    <p>Something broke</p>
    <button onclick={reset}>Try again</button>
  {/snippet}

  {#snippet pending()}
    <p>Loading…</p>
  {/snippet}
</svelte:boundary>
```

- `failed(error, reset)` renders on error; `reset()` re-runs the children. `onerror` is for reporting.
- Catches errors during rendering and effects — **not** in event handlers, `setTimeout`, or other async work outside rendering.
- `pending` shows while `await` expressions inside are first resolving (needs the async flag).
- Since 5.53 boundaries also work on the server when `render` is given `transformError`. In SvelteKit 3, errors reach the `failed` snippet already processed by `handleError` (typed `App.Error`).

## Special Elements

- `<svelte:window>`, `<svelte:document>`, `<svelte:body>` — add global listeners (`<svelte:window onkeydown={...} />`) instead of `addEventListener` in `onMount`/`$effect`.
- `<svelte:head>` — inject into `<head>`.
- `<svelte:element this={tag}>` — render a tag chosen at runtime.
- `<svelte:options>` — per-component compiler options (`customElement`, `runes`, `namespace`, `css`). `accessors`/`immutable` do nothing in runes mode.
- Recursive components: `import Self from './Tree.svelte'` and render `<Self />`. `<svelte:self>` is legacy.
- Dynamic components: render `<Component />` directly from a variable. `<svelte:component>` is legacy.
- For imperative listeners use `on(target, event, handler)` from `svelte/events` (returns a remove function) instead of `addEventListener`, so ordering with `onclick`-style handlers stays correct.

## Reactive Built-ins

`svelte/reactivity` exports `SvelteMap`, `SvelteSet`, `SvelteDate`, `SvelteURL`, `SvelteURLSearchParams`, `MediaQuery` and `createSubscriber`. Use the collection classes instead of the native versions when you want their mutations to be tracked:

```ts
import { SvelteMap, SvelteSet } from 'svelte/reactivity';

const selected = new SvelteSet<string>();
selected.add('foo');                         // triggers reactivity

const cache = new SvelteMap<string, Item>();
cache.getOrInsertComputed(id, (id) => load(id)); // 5.57+
```

- Values inside `SvelteMap`/`SvelteSet` are **not** deeply reactive.
- `new MediaQuery('min-width: 800px', fallback)` exposes `.current`; `fallback` is the server value. Prefer CSS media queries when they are enough (avoids hydration mismatches).
- `createSubscriber(start)` (5.7+) turns an external event source into reactive reads. The docs recommend it over `$effect` for observing things outside Svelte:

  ```ts
  import { createSubscriber } from 'svelte/reactivity';
  import { on } from 'svelte/events';

  export class OnlineStatus {
    #subscribe = createSubscriber((update) => {
      const offA = on(window, 'online', update);
      const offB = on(window, 'offline', update);
      return () => { offA(); offB(); };
    });
    get current() {
      this.#subscribe();
      return navigator.onLine;
    }
  }
  ```

`svelte/reactivity/window` (5.11+) exposes reactive window values with `.current`: `innerWidth`, `innerHeight`, `outerWidth`, `outerHeight`, `scrollX`, `scrollY`, `screenLeft`, `screenTop`, `devicePixelRatio`, `online`.
