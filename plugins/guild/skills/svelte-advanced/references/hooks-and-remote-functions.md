# SvelteKit hooks and remote functions

**Contents**

- SvelteKit Hooks (Deep Dive)
  - `handle` (server)
  - `handleError` (server + client) — changed in SvelteKit 3
  - `handleFetch` (server)
  - `init`, `reroute`, `transport`
- Remote Functions — EXPERIMENTAL (`experimental.remoteFunctions`)

Part of the guild:svelte-advanced skill: the server and client hooks in depth (`handle`, `handleError`, `handleFetch`, `init`, `reroute`, `transport`), and the experimental remote functions.

## SvelteKit Hooks (Deep Dive)

Hooks live in `src/hooks.server.ts`, `src/hooks.client.ts`, and `src/hooks.ts` (universal). In SvelteKit 3, hook types and `sequence` come from **`@sveltejs/kit/hooks`** (`Handle`, `HandleFetch`, `HandleServerError`, `HandleClientError`, `ServerInit`, `Reroute`, `Transport`).

### `handle` (server)

Wraps every request. Use for auth, locals population, response headers.

```ts
import { sequence } from '@sveltejs/kit/hooks';
import type { Handle } from '@sveltejs/kit/hooks';

const auth: Handle = async ({ event, resolve }) => {
  event.locals.user = await getUserFromCookie(event.cookies);
  return resolve(event);
};

const securityHeaders: Handle = async ({ event, resolve }) => {
  const response = await resolve(event);
  response.headers.set('x-frame-options', 'DENY');
  return response;
};

export const handle = sequence(auth, securityHeaders);
```

`resolve(event, opts)` accepts:
- `transformPageChunk: ({ html }) => html.replace('%lang%', lang)` — mutate HTML chunks during streaming.
- `filterSerializedResponseHeaders: (name) => true` — control which fetch response headers get inlined into SSR HTML.
- `preload: ({ type, path }) => true` — control which assets get preloaded.

Static assets and prerendered pages do not go through `handle`. For remote function requests, `event.route`/`params`/`url` come from the client (for `form`/`command` they describe the calling page; for queries `handle` sees the remote endpoint URL) — never use them for authorization.

### `handleError` (server + client) — changed in SvelteKit 3

Now called for **every** error, including expected ones thrown with `error(...)`, with a `kind` value: `'app'` (from `error()`), `'framework'` (404/405/413), `'validation'` (server only; remote function input failed its schema, has `issues`), or `'unknown'`. Return a serializable `App.Error` (it becomes `page.error`). Must never throw. `handleValidationError` was removed — handle `kind === 'validation'` here.

```ts
import type { HandleServerError } from '@sveltejs/kit/hooks';

export const handleError: HandleServerError = async ({ kind, error, event }) => {
  if (kind === 'app') return error;            // safe, came from error(...)
  if (kind === 'framework') return error;      // safe, 404/405/413
  const errorId = crypto.randomUUID();
  reportToSentry(error, { event, errorId });
  return { message: 'Something went wrong', errorId };
};
```

Rendering errors always go through `handleError` and the nearest `<svelte:boundary>`; each `+error.svelte` acts as an automatic boundary. An async client `handleError` needs `compilerOptions.experimental.async`.

### `handleFetch` (server)

Modifies the `fetch` provided to load functions.

```ts
import type { HandleFetch } from '@sveltejs/kit/hooks';

export const handleFetch: HandleFetch = async ({ event, request, fetch }) => {
  if (request.url.startsWith('https://api.internal/')) {
    request.headers.set('cookie', event.request.headers.get('cookie') ?? '');
  }
  return fetch(request);
};
```

### `init`, `reroute`, `transport`

- `init` (server + client) — one-time async setup, e.g. `export const init: ServerInit = async () => { await db.connect(); };`
- `reroute` (universal, `src/hooks.ts`) — map a URL to a different pathname before routing. Can be async. Must be pure, because the result is cached on the client.
- `transport` (universal, `src/hooks.ts`) — custom encode/decode for types beyond devalue's defaults (e.g. `Decimal`, domain classes) so they survive the server→client trip. In Kit 3 it is also used for `page.state` and snapshots.

```ts
import type { Transport } from '@sveltejs/kit/hooks';

export const transport: Transport = {
  Vector: {
    encode: (v) => v instanceof Vector && [v.x, v.y],
    decode: ([x, y]) => new Vector(x, y)
  }
};
```

## Remote Functions — EXPERIMENTAL (`experimental.remoteFunctions`)

Type-safe server functions callable from components (SvelteKit 2.27+, still experimental in 3.2). Only use them if the project already enables them or the task asks for it. They need **both** flags:

```ts
// vite.config.ts (SvelteKit 3)
sveltekit({
  experimental: { remoteFunctions: true },
  compilerOptions: { experimental: { async: true } }
})
```

A remote module is any file with a `remote` segment in its name (`data.remote.ts`, `remote.ts`). It can live anywhere in `src` except inside a `server` folder. The remote helpers (`query`, `form`, `command`, `prerender`, `requested`, `getRequestEvent`) and their types (`RemoteQuery`, `RemoteForm`, `RemoteCommand`) come from `$app/server`; `error`, `redirect` and `invalid` still come from `@sveltejs/kit`.

```ts
// src/routes/blog/data.remote.ts
import * as v from 'valibot';
import { error, redirect } from '@sveltejs/kit';
import { query, form, command, getRequestEvent } from '$app/server';
import * as db from '#lib/server/database.js';
import { requireLogin } from '#lib/server/auth.js'; // redirects to /login if signed out

export const getPost = query(v.string(), async (slug) => {
  const post = await db.getPost(slug);
  if (!post) error(404, 'Not found');
  return post;
});

export const likePost = command(v.string(), async (slug) => {
  // commands cannot redirect, so a redirecting requireLogin() would fail here
  if (!getRequestEvent().locals.user) error(401, 'Unauthorized');
  await db.incrementLikes(slug);
});

export const createPost = form(
  v.object({ title: v.pipe(v.string(), v.nonEmpty()), content: v.string() }),
  async ({ title, content }) => {
    requireLogin();
    const slug = await db.createPost(title, content);
    redirect(303, `/blog/${slug}`);
  }
);
```

```svelte
<script lang="ts">
  import { getPost, likePost, createPost } from './data.remote';
  let { params } = $props();
  const post = $derived(await getPost(params.slug));
</script>

<h1>{post.title}</h1>
<button onclick={() => likePost(params.slug)}>Like</button>

<form {...createPost}>
  <input {...createPost.fields.title.as('text')} />
  {#each createPost.fields.title.issues() ?? [] as issue}<p>{issue.message}</p>{/each}
  <textarea {...createPost.fields.content.as('text')}></textarea>
  <button disabled={!!createPost.pending}>Publish</button>
</form>
```

The kinds:
- `query(schema, fn)` — read. Same arguments return the same cached instance; refresh with `getPost(slug).refresh()`. Without `await`, the resource has `loading`, `error`, `current`, `ready`. In Kit 3, reading `event.url`, `params` or `route` inside a query **throws** — pass what you need as arguments. Queries don't work on fully prerendered pages.
- `query.batch(schema, fn)` — batches calls made in the same macrotask (solves n+1). `fn` gets an array of args and returns `(arg, index) => result`.
- `query.live(asyncGenerator)` — streams values to the client. Has `connected`, `done`, `reconnect()`; no `refresh()`.
- `form(schema, fn)` — `<form>` mutation that works without JS. **In Kit 3, every control must use `{...form.fields.x.as(type)}`**; a hand-written `name="..."` is rejected. Use `.as('radio', value)`, `.as('checkbox', value, checked)`, `.as('submit', value)` for multiple buttons. Use `form.for(id)` for repeated forms (with a schema set by `form.preflight(schema)`, keyed instances on Kit before 3.7.0 keep showing old client-side issues after the input becomes valid, [kit#18095](https://github.com/sveltejs/kit/pull/18095)), `form.enhance(async (f) => { await f.submit(); })` for custom submit (the form is not reset automatically), and `invalid(issue.title('message'))` (`invalid` from `@sveltejs/kit`; `issue` is the handler's second argument) for server-side validation issues. Field names starting with `_` (e.g. `_password`) are not echoed back on failure.
- `command(schema, fn)` — write, called from event handlers, **not during render**. Cannot `redirect` (use `error(401)` for auth failures, or return `{ redirect: location }` and handle it on the client). Prefer `form` where possible (progressive enhancement).
- `prerender(schema, fn, { inputs, dynamic })` — runs at build time; never for private data.

Rules:
- Validate every argument with a Standard Schema (Valibot, Zod). Use `'unchecked'` only with a clear reason.
- **Check auth inside each remote function** (a shared `requireLogin()` using `getRequestEvent().locals`). Don't rely on the calling page. A helper that calls `redirect` works in `query`/`form`/`prerender` but not in `command`.
- **Refreshing data:** a successful `form` refreshes all queries and loads by default; a `command` refreshes nothing. Inside the handler, `void getPosts().refresh()` or `getPost(id).set(value)` refreshes only those (and replaces the form's default). Client-requested updates (`await likePost(id).updates(getPosts)`, optimistic `getPosts().withOverride(fn)`) must be accepted on the server with `requested(getPosts, limit)` — `limit` is required, and every requested query must be refreshed, set, reconnected (live) or explicitly ignored (`ignore()` / `ignoreAll()`), otherwise it errors on the client.
- Arguments and results are serialized with devalue (plus your `transport` types).
