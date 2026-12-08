# Adapter configuration detail

Per-adapter setup, once the overview table in the main skill has picked one.

## Supported versions

This file targets **SvelteKit 3.5** (3.5.1 is the latest; needs Node 22.17+, Svelte 5.57.1+, Vite 8.0.12+) and these adapter versions (checked 2026-12-08 with `npm view`). Every adapter below needs `@sveltejs/kit` ^3.

| Adapter | Version |
|---|---|
| `@sveltejs/adapter-auto` | 9.0.0 |
| `@sveltejs/adapter-node` | 6.0.7 |
| `@sveltejs/adapter-bun` | 1.0.3 |
| `@sveltejs/adapter-static` | 4.0.1 |
| `@sveltejs/adapter-vercel` | 7.0.5 |
| `@sveltejs/adapter-cloudflare` | 9.1.0 |
| `@sveltejs/adapter-netlify` | 7.1.1 |

Check `package.json` first. If the project is still on SvelteKit 2 (adapters on the `version-2` line, such as adapter-node 5.x or adapter-cloudflare 7.x; adapter-cloudflare 8 and 9 need Kit 3), follow the project's existing config and the APIs of its installed adapter. Do not mix Kit 3 options into a Kit 2 project.

## Where the adapter goes

In SvelteKit 3, `svelte.config.js` is no longer supported. Pass the adapter to the `sveltekit()` plugin in `vite.config.js` / `vite.config.ts`:

```js
// vite.config.js (SvelteKit 3)
import { defineConfig } from 'vite';
import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-node';

export default defineConfig({
  plugins: [sveltekit({ adapter: adapter() })]
});
```

In a SvelteKit 2 project, the adapter stays in `svelte.config.js` under `kit: { adapter }`.

To add an adapter with the CLI: `npx sv add sveltekit-adapter="adapter:node"` (also `adapter:bun`, and others).

All examples below show only the `adapter(...)` call. It goes in `sveltekit({ adapter: ... })`.

## `adapter-auto`

The default from `sv create`. It detects Cloudflare Workers, Netlify, Vercel, Azure Static Web Apps, AWS via SST, Google Cloud Run and Render (the last two use adapter-node). Since adapter-auto 9 it builds for Cloudflare Workers, not Pages. It takes **no options**. Pin a specific adapter for production so you can set options.

## `adapter-node`

Outputs a standalone Node server:

```js
import adapter from '@sveltejs/adapter-node';
adapter({ out: 'build', precompress: true, envPrefix: '' });
```

- Run with `node build`. `.env` is not loaded in production, so use `node --env-file=.env build` if needed.
- Devdependencies are bundled into the output (with Rolldown). Packages in `dependencies` stay external, so install them on the server.
- Common env vars: `PORT` (default 3000), `HOST` (default 0.0.0.0), `SOCKET_PATH`, `BODY_SIZE_LIMIT` (default 512K, `Infinity` disables), `SHUTDOWN_TIMEOUT` (default 30), `IDLE_TIMEOUT`, `KEEP_ALIVE_TIMEOUT`, `HEADERS_TIMEOUT`.
- Behind a reverse proxy: set `PROTOCOL_HEADER`, `HOST_HEADER`, `PORT_HEADER`, `ADDRESS_HEADER` and `XFF_DEPTH` to match the proxy.
- Public origin: prefer the `paths.origin` config option (new in Kit 3). When it is not set, the `ORIGIN` env var is read at runtime (adapter-node 6.0.2+), so one build can serve an origin known only at startup.
- Static files are served only for `GET` and `HEAD` (others get 405), with content-hash ETags. Files of up to 64 KiB are served without a stream (6.0.7+). `precompress` defaults to `true`.
- Graceful shutdown: `process.on('sveltekit:shutdown', async (reason) => { ... })`, where `reason` is `SIGINT`, `SIGTERM` or `IDLE`.
- Custom server: `import { handler } from './build/handler.js'` and mount it in your own server. Only the header and body env vars apply there. In Kit 3, `getRequest` / `setResponse` from `@sveltejs/kit/node` are synchronous, and `@sveltejs/kit/node/polyfills` is removed.

## `adapter-bun` (new)

Official Bun server adapter. Needs Bun 1.4 or later.

```js
import adapter from '@sveltejs/adapter-bun';
adapter({
  out: 'build',
  precompress: false,
  envPrefix: '',
  serverOptions: { idleTimeout: 30 },
  buildOptions: { compile: true } // single executable at build/server
});
```

Build with `bun run --bun build` (`--bun` overrides Vite's Node shebang), run with `bun ./build`, or `./build/server` when `compile` is set. `precompress` defaults to off and is ignored when `buildOptions.compile` is set. `event.platform.server` is the Bun server instance (for example `platform.server.pendingRequests`). Env vars mirror adapter-node (`HOST`, `PORT`, `SOCKET_PATH`, `BODY_SIZE_LIMIT`, `ORIGIN`, the proxy header vars, `XFF_DEPTH`, `SHUTDOWN_TIMEOUT`), plus `REUSE_PORT`, `IPV6_ONLY`, `CONNECTION_IDLE_TIMEOUT` and `DEVELOPMENT`.

## `adapter-static`

Pure static output:

```js
import adapter from '@sveltejs/adapter-static';
adapter({
  pages: 'build',
  assets: 'build',
  fallback: undefined, // '200.html' for SPA mode ('404.html' on GitHub Pages)
  precompress: false,
  strict: true
});
```

- Every page must be prerendered: put `export const prerender = true;` in the root `+layout.js`.
- SPA mode: set `fallback: '200.html'` and `export const ssr = false;` in the root layout.
- GitHub Pages under a sub-path: in `sveltekit({...})`, set `paths: { base: process.argv.includes('dev') ? '' : process.env.BASE_PATH }`.
- If the host does not serve `/a.html` for a request to `/a`, set `export const trailingSlash = 'always';` in the root layout so pages are written as `/a/index.html`.
- Remote function queries cannot be used when the whole site is prerendered.
- On Vercel it works with zero config (omit options).

## `adapter-vercel`

- The **`edge` runtime is removed** in adapter-vercel 7. Do not use `runtime: 'edge'`.
- Per-route options go in `export const config` (typed as `import('@sveltejs/adapter-vercel').Config`) in `+page` / `+layout` / `+server` files:

```js
/** @type {import('@sveltejs/adapter-vercel').Config} */
export const config = {
  runtime: 'nodejs24.x', // Node versions such as 'nodejs22.x', 'nodejs24.x', 'nodejs26.x' (every version from 26 up is accepted), 'bun1.x' or 'bun1.4.x'
  regions: ['iad1'],
  memory: 1024,
  maxDuration: 30,
  isr: { expiration: 60 } // also bypassToken, allowQuery
};
```

- Other options: `split`, and the adapter-level `images` option for image optimization. Skew protection is supported.
- With no `runtime` set, the adapter uses the Node version chosen in the Vercel dashboard (or Bun when you build with Bun).
- ISR has no effect on prerendered routes. `bypassToken` must be at least 32 characters.
- For `waitUntil`, use `@vercel/functions`.
- `node:fs` does not work in the functions. Use `read` from `$app/server`, or prerender the route.

## `adapter-cloudflare`

Targets **Cloudflare Workers** with Static Assets. Cloudflare Pages output was removed in adapter-cloudflare 9. Needs wrangler `^4.162.0`.

```js
import adapter from '@sveltejs/adapter-cloudflare';
adapter({
  config: undefined, // path to a Wrangler config with another name than wrangler.jsonc / .json / .toml
  platformProxy: { configPath: undefined, environment: undefined, persist: undefined },
  worker: true // false = static assets only (sets assets.not_found_handling to "404-page" if unset)
});
```

- The Wrangler `main` setting is written automatically. The `fallback` and `routes` options are gone: use Wrangler's `assets.not_found_handling`, and delete `_routes.json`. `paths.assets` is rejected.
- Deploy with `npx wrangler deploy` or Workers Builds. Test the build locally with `vite preview` (see below).
- Env vars and bindings (KV, D1, R2) come from `cloudflare:workers`, not `event.platform`. Read bindings and `waitUntil` from there, use `request.cf`, and use the global `caches`:

```ts
import { env, waitUntil } from 'cloudflare:workers';
const row = await env.DB.prepare('SELECT 1').first();
```

- **`vite preview` runs the built Worker in `workerd` (adapter-cloudflare 9.1.0+).** It uses the Cloudflare Vite plugin, so preview now runs on the Workers runtime, not the Node server SvelteKit normally uses. Run `vite build`, then `vite preview`. `vite preview` replaces `wrangler dev` for testing a build; Cloudflare's [migration guide](https://developers.cloudflare.com/workers/vite-plugin/reference/migrating-from-wrangler-dev/) covers the switch. In preview only the `persist` and `remoteBindings` options of `platformProxy` apply. On adapter-cloudflare 9.0.x, preview still ran on the Node server.
- Bindings are emulated in dev and preview from your wrangler config (tune with `platformProxy`). Generate binding types with `wrangler types`. Durable Objects and Workflows (custom exported classes) are not supported in local emulation.
- For plain environment variables, prefer SvelteKit's `$app/env/*` modules over `env` from `cloudflare:workers`.
- There is no file system. Use `read` from `$app/server` instead of `fs`. `.txt`, `.html`, `.sql` and `.bin` imports go through Vite: add `?raw` for the contents or `?url` for a URL to pass to `read`.
- `_headers` and `_redirects` in the project root apply to static assets only, not to responses rendered by SvelteKit.
- To leave Pages: remove `pages_build_output_dir`, the adapter `routes` option and `_routes.json`, and replace `wrangler pages dev` with `vite preview` and `wrangler pages deploy` with `wrangler deploy`.
- `adapter-cloudflare-workers` (Workers Sites) is deprecated. Use `adapter-cloudflare`: remove `main` and every `site` setting from the Wrangler config.
- In a SvelteKit 2 project, bindings still come from `event.platform.env`.

## `adapter-netlify`

```js
import adapter from '@sveltejs/adapter-netlify';
adapter({ edge: false, nodeVersion: 'nodejs24.x', split: false, publish: 'build' });
```

- Uses the Netlify Frameworks API. Needs Netlify CLI 17.31.0 or later.
- The publish folder is now the adapter's `publish` option. It is no longer read from `netlify.toml`.
- `edge: true` deploys to Netlify Edge Functions. `nodeVersion` (7.1.0+) sets the function's Node runtime, `'nodejs22.x'` or `'nodejs24.x'`; it cannot be combined with `edge: true`.
- Netlify context is available as `event.platform?.context`.
- Since 7.1.1 the adapter writes its internal server files (`server/`, `serverless.js`, `server-*.js`) to `.netlify/v1/sveltekit`, not `.netlify/v1/server`, so they cannot clash with Netlify Frameworks API paths. The pull request says nothing changes for users.

## Sources

Checked 2026-12-04 and re-checked 2026-12-08: [adapter changelogs](https://github.com/sveltejs/kit/tree/main/packages) (`packages/adapter-*/CHANGELOG.md`; 2026-12-08 additions: [adapter-cloudflare 9.1.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-cloudflare%409.1.0) and PR [#17521](https://github.com/sveltejs/kit/pull/17521), [adapter-node 6.0.7](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-node%406.0.7), [adapter-netlify 7.1.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-netlify%407.1.1) and PR [#17931](https://github.com/sveltejs/kit/pull/17931), [kit 3.5.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/kit%403.5.1)), [Cloudflare](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/60-adapter-cloudflare.md), [Netlify](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/80-adapter-netlify.md), [Vercel](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/90-adapter-vercel.md) and [adapter-auto](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/30-adapter-auto.md) docs.
