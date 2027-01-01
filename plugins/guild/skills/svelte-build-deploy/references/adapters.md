# Adapter configuration detail

**Contents**

- Supported versions
- Where the adapter goes
- `adapter-auto`
- `adapter-node`
- `adapter-bun` (new)
- `adapter-static`
- `adapter-vercel`
- `adapter-cloudflare`
- `adapter-netlify`
- Writing a server adapter
- Sources

Per-adapter setup, once the overview table in the main skill has picked one.

## Supported versions

This file targets **SvelteKit 3.7** (3.7.1 is the latest; needs Node 22.17+, Svelte 5.57.1+, Vite 8.0.12+) and these adapter versions (checked 2027-01-01 on npm). Every adapter below needs `@sveltejs/kit` ^3; adapter-auto 10 and adapter-cloudflare 10 need `@sveltejs/kit` ^3.4.0.

| Adapter | Version |
|---|---|
| `@sveltejs/adapter-auto` | 10.0.0 |
| `@sveltejs/adapter-node` | 6.0.9 |
| `@sveltejs/adapter-bun` | 1.1.0 |
| `@sveltejs/adapter-static` | 4.0.3 |
| `@sveltejs/adapter-vercel` | 7.0.6 |
| `@sveltejs/adapter-cloudflare` | 10.1.0 |
| `@sveltejs/adapter-netlify` | 7.1.2 |

With SvelteKit 3.6.0 these patches resolve output against the Vite `root` instead of the working directory: `out` in adapter-node 6.0.8 and adapter-bun 1.0.4, `pages` and `assets` in adapter-static 4.0.2. This matters when `root` is not the folder you build from. Custom adapters can use the new `builder.root` (it is `undefined` before 3.6). Releases: [kit 3.6.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.6.0), PR [#17996](https://github.com/sveltejs/kit/pull/17996).

Other fixes of 2026-12-22: adapter-node 6.0.8 lets `read()` from `$app/server` read server-only assets in `build/server`; adapter-cloudflare 10.0.2 reads imported assets on the server when `paths.base` is set and allows `cloudflare:sockets` and other built-ins in dev and build; adapter-netlify 7.1.2 reads imported assets in edge functions with `paths.base`, from the requested domain.

Patches of 2026-12-31 change behaviour in adapter-node 6.0.9, adapter-bun 1.1.0, adapter-static 4.0.3 and adapter-vercel 7.0.6; each is noted in its section below.

Check `package.json` first. If the project is still on SvelteKit 2 (adapters on the `version-2` line, such as adapter-node 5.x or adapter-cloudflare 7.x; adapter-cloudflare 8, 9 and 10 need Kit 3, and 10 needs Kit 3.4.0+), follow the project's existing config and the APIs of its installed adapter. Do not mix Kit 3 options into a Kit 2 project.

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

To add an adapter with the CLI: `npx sv add sveltekit-adapter="adapter:node"` (also `adapter:bun`, and others). Since `sv` 1.10.0, `adapter:cloudflare` installs adapter-cloudflare 10 and the `cfTarget` option is gone (Workers only).

All examples below show only the `adapter(...)` call. It goes in `sveltekit({ adapter: ... })`.

## `adapter-auto`

The default from `sv create`. It detects Cloudflare Workers, Netlify, Vercel, Azure Static Web Apps, AWS via SST, Google Cloud Run and Render (the last two use adapter-node). Since adapter-auto 9 it builds for Cloudflare Workers, not Pages. Since adapter-auto 10 it needs Kit 3.4.0+ and uses adapter-cloudflare 10, so a Cloudflare project is configured with `cloudflare.config.ts` (see `adapter-cloudflare`). It takes **no options**. Pin a specific adapter for production so you can set options.

## `adapter-node`

Outputs a standalone Node server:

```js
import adapter from '@sveltejs/adapter-node';
adapter({ out: 'build', precompress: true, envPrefix: '' });
```

- Run with `node build`. `.env` is not loaded in production, so use `node --env-file=.env build` if needed.
- Devdependencies are bundled into the output (with Rolldown). Packages in `dependencies` stay external, so install them on the server.
- Common env vars: `PORT` (default 3000), `HOST` (default 0.0.0.0), `SOCKET_PATH` (`HOST` and `PORT` are then ignored; before 6.0.9 a set `PORT` won and the server listened on TCP, so a deployment reached through that port stops answering there after the upgrade), `BODY_SIZE_LIMIT` (default 512K, `Infinity` disables), `SHUTDOWN_TIMEOUT` (default 30), `IDLE_TIMEOUT`, `KEEP_ALIVE_TIMEOUT`, `HEADERS_TIMEOUT`.
- Behind a reverse proxy: set `PROTOCOL_HEADER`, `HOST_HEADER`, `PORT_HEADER`, `ADDRESS_HEADER` and `XFF_DEPTH` to match the proxy. `XFF_DEPTH` is a positive integer; since 6.0.9 any other value stops the server at startup (before, `getClientAddress()` failed or misread it).
- HTTP/2 (`build/handler.js` on a `node:http2` server): since 6.0.9 the origin is read from `:authority`, after `HOST_HEADER` and before `host`. Before, such requests got a 400 "Could not determine host" unless an origin was configured. `HOST_HEADER=host` keeps the old URL when the two headers differ.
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

Build with `bun run --bun build` (`--bun` overrides Vite's Node shebang), run with `bun ./build`, or `./build/server` when `compile` is set. `precompress` defaults to off. Since 1.1.0 it also works with `buildOptions.compile`: the `.br` and `.gz` variants are embedded in the executable, which makes it larger (1.0.x ignored it there). `event.platform.server` is the Bun server instance (for example `platform.server.pendingRequests`). Env vars mirror adapter-node (`HOST`, `PORT`, `SOCKET_PATH`, `BODY_SIZE_LIMIT`, `ORIGIN`, the proxy header vars, `XFF_DEPTH`, `SHUTDOWN_TIMEOUT`), plus `REUSE_PORT`, `IPV6_ONLY`, `CONNECTION_IDLE_TIMEOUT` and `DEVELOPMENT`.

- `PORT` must be an integer from `0` through `65535`; since 1.1.0 anything else stops the server at startup. With `envPrefix`, an empty prefixed `PORT` no longer falls back to the unprefixed `PORT`.
- `buildOptions` (only used when `compile` is set) accepts every `Bun.build` option since 1.1.0, except `entrypoints`, `outdir`, `target`, `format` and `throw`, which the adapter sets. `sourcemap` now defaults to `linked` (it was `external`); `'none'` turns source maps off.
- Since 1.1.0 static files smaller than 1 MiB stay in memory after their first request, up to 64 MiB in total. Count that when you size a container.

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
- On Vercel it works with zero config (omit options). Since 4.0.3 the zero-config output goes below `paths.base` (`.vercel/output/static{base}`). Before, a site with a base path loaded without its JavaScript and CSS; if you worked around that by pointing `paths.assets` at the same site, add the base path to it.
- Since 4.0.3 a prerendered page with `$` in its path (such as `$host`) is served as written on Vercel, which used to expand it.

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
- Since 7.0.6 a prerendered page with `$` in its path (such as `$host`) is served as written; Vercel used to expand it.
- ISR has no effect on prerendered routes. `bypassToken` must be at least 32 characters.
- For `waitUntil`, use `@vercel/functions`.
- `node:fs` does not work in the functions. Use `read` from `$app/server`, or prerender the route.

## `adapter-cloudflare`

Targets **Cloudflare Workers** with Static Assets. Cloudflare Pages output was removed in adapter-cloudflare 9. **Version 10.0.0 (2026-12-08) is a breaking release:** it needs `@sveltejs/kit` ^3.4.0 and is configured with `cloudflare.config.ts`, not a Wrangler config file. On a project still on adapter-cloudflare 9.x, follow [the 9.x notes](#adapter-cloudflare-9x-wrangler-config) at the end of this section.

```js
import adapter from '@sveltejs/adapter-cloudflare';
adapter({
  persistState: true, // default true. Whether and where local binding data (KV, D1) is kept in vite dev and vite preview
  remoteBindings: true, // default true. Whether bindings marked `dev.remote` in cloudflare.config.ts use the real resources on your account in dev and preview
  inspectorPort: 9229, // 10.1.0+. Port of the Worker inspector in vite dev and vite preview; false disables it
  worker: true // false = static assets only (sets assets.notFoundHandling to "404-page" if unset)
});
```

- **Config file.** The adapter reads `cloudflare.config.ts` from the root of the Vite project. The `config` option is gone, and so is `platformProxy`: passing either one throws an error when the adapter is created. `persistState` and `remoteBindings` are the Cloudflare Vite plugin's options of the same name; see [`PluginConfig`](https://developers.cloudflare.com/workers/vite-plugin/reference/api/#interface-pluginconfig) for their exact types. The adapter depends on `wrangler` ^4.169.0 and `@cloudflare/vite-plugin` ^2.0.0-rc.9 itself (a release candidate), so `wrangler` is no longer a peer dependency you install.
- **Inspector port** (10.1.0+). `inspectorPort` is forwarded to the Cloudflare Vite plugin; the default is 9229. Set another port, or `false`, when several dev or preview servers run at once and fail with `EADDRINUSE` ([release](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-cloudflare%4010.1.0), PR [#18103](https://github.com/sveltejs/kit/pull/18103)).
- The adapter sets the Worker entry itself and adds an `ASSETS` binding when `cloudflare.config.ts` has none (with `worker: true`). `assets.basePath` in `cloudflare.config.ts` throws; set `paths.base` in the SvelteKit config instead. The `fallback` and `routes` options are gone: use `assets.notFoundHandling` and delete `_routes.json`. `paths.assets` is rejected.
- Deploy with `npx cf deploy` (the Cloudflare CLI) or Workers Builds. Test the build locally with `vite preview` (see below).
- Env vars and bindings (KV, D1, R2) come from `cloudflare:workers`, not `event.platform`. Read bindings and `waitUntil` from there, use `request.cf`, and use the global `caches`:

```ts
import { env, waitUntil } from 'cloudflare:workers';
const row = await env.DB.prepare('SELECT 1').first();
```

- **`vite preview` runs the built Worker in `workerd`** (since adapter-cloudflare 9.1.0). It uses the Cloudflare Vite plugin, so preview runs on the Workers runtime, not the Node server SvelteKit normally uses. Run `vite build`, then `vite preview`. It replaces `wrangler dev` for testing a build; Cloudflare's [migration guide](https://developers.cloudflare.com/workers/vite-plugin/reference/migrating-from-wrangler-dev/) covers the switch.
- **Local binding data lives in `<path>/v3` in dev and in preview** (10.0.0+). In 9.1.0, preview already used `<path>/v3` while `vite dev` used the path from `platformProxy.persist` as is, so the two were out of sync.
- **Dev platform proxy** (10.0.1+). In `vite dev` the adapter starts a platform proxy, and `env` and `cloudflare:workers` read from it. With `worker: false` the adapter does not start the proxy in dev. When the dev server restarts because `cloudflare.config.ts` changed, or because the environment that a declared secret is read from changed (for example an edited `.env` file loaded by a Vite plugin), the adapter starts a new proxy, so the new values show up without stopping `vite dev`. On 10.0.0 the proxy was kept across restarts, so only stopping and starting `vite dev` picked such a change up.
- Local bindings are created from `cloudflare.config.ts` and fill `env` in dev and preview. The pull request says the Cloudflare Vite plugin now generates the Workers types for you, so `wrangler types` is no longer needed (see Cloudflare's [generated types](https://developers.cloudflare.com/workers/vite-plugin/v2-beta/#generated-types)). Durable Objects and Workflows (custom exported classes) are not supported in local emulation.
- For plain environment variables, prefer SvelteKit's `$app/env/*` modules over `env` from `cloudflare:workers`.
- There is no file system. Use `read` from `$app/server` instead of `fs`. `.txt`, `.html`, `.sql` and `.bin` imports go through Vite: add `?raw` for the contents or `?url` for a URL to pass to `read`.
- `_headers` and `_redirects` in the project root apply to static assets only, not to responses rendered by SvelteKit.
- To leave Pages: remove `pages_build_output_dir` from your Wrangler configuration, the adapter `routes` option and `_routes.json`, and replace `wrangler pages dev` with `vite preview` and `wrangler pages deploy` with `cf deploy`.
- `adapter-cloudflare-workers` (Workers Sites) is deprecated. Use `adapter-cloudflare`: replace the package, and remove every `site` setting from your Cloudflare configuration file.
- In a SvelteKit 2 project, bindings still come from `event.platform.env`.

### Migrating from adapter-cloudflare 9 to 10

Sources: the SvelteKit adapter docs and Cloudflare's [`cf` migration guide](https://developers.cloudflare.com/cf/wrangler/migrate/). Cloudflare marks `cf` 1.0 as a release candidate.

1. Upgrade `@sveltejs/kit` to 3.4.0 or later, then `@sveltejs/adapter-cloudflare` to 10 (or `@sveltejs/adapter-auto` to 10).
2. Commit or stash every change (`cf migrate` writes nothing when `git status` shows changes). In the folder with the Wrangler config, run `cf migrate --dry-run`, then `cf migrate`. It writes `cloudflare.config.ts` beside the Wrangler file and converts bindings, routes, triggers and environments. It lists the items you finish by hand, such as Durable Object migrations, Workflows, Containers and package scripts. Review the whole diff, `vite.config.ts` included.
3. In the adapter call, delete `config`. Replace `platformProxy` with `persistState` and `remoteBindings`; the old `persist` and `remoteBindings` fields were the ones that applied in preview. No replacement is documented for `platformProxy.configPath` or `platformProxy.environment`; Cloudflare's `cf` picks an environment with `--mode`, where Wrangler used `--env`.
4. Replace `wrangler deploy` with `cf deploy` in scripts and CI. Keep `vite preview` for testing a build.
5. Wrangler does not read `cloudflare.config.ts`. Keep the Wrangler config file for as long as you still run Wrangler commands, and delete it when you do not.
6. Local binding data from `vite dev` is now stored in `<path>/v3`, where `vite preview` has kept it since 9.1.0.

<a id="adapter-cloudflare-9x-wrangler-config"></a>
### adapter-cloudflare 9.x (Wrangler config)

Needs Kit 3 and wrangler `^4.162.0` as a peer dependency. Configured with a Wrangler file (`wrangler.jsonc`, `.json` or `.toml`):

```js
import adapter from '@sveltejs/adapter-cloudflare';
adapter({
  config: undefined, // path to a Wrangler config with another name than wrangler.jsonc / .json / .toml
  platformProxy: { configPath: undefined, environment: undefined, persist: undefined },
  worker: true // false = static assets only (sets assets.not_found_handling to "404-page" if unset)
});
```

- The Wrangler `main` setting is written automatically. Use Wrangler's `assets.not_found_handling` instead of `fallback`. Deploy with `npx wrangler deploy`.
- Bindings are emulated in dev and preview from your Wrangler config (tune with `platformProxy`; in preview only its `persist` and `remoteBindings` options apply, since 9.1.0). Generate binding types with `wrangler types`. On 9.0.x, preview still ran on the Node server.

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

## Writing a server adapter

For adapter authors only; an app sets environment variables and uses `$app/env/*`. `@sveltejs/adapter-server` (0.3.0) holds the building blocks that adapter-node and adapter-bun share. It is not an adapter. Since 0.3.0 the server your adapter generates can read its environment variables with `@sveltejs/adapter-server/runtime`:

```js
import { createEnv, integer, origin } from '@sveltejs/adapter-server/runtime';

const envPrefix = 'MY_APP_';
const env = createEnv(process.env, envPrefix, {
  HOST: (value) => value,
  PORT: integer(0, 65535),
  ORIGIN: origin
});

const port = env('PORT') ?? 3000;
```

- `createEnv(env, prefix, parsers)` returns a function that takes a name without the prefix and gives the parsed value, or `undefined` when the variable is not set.
- With a non-empty prefix, `createEnv` itself throws on a variable that has the prefix and no parser.
- A parser is `(value, fail) => result`. `fail('what was expected')` throws an error that names the variable and its value. An invalid value is reported when the variable is read, so read every one at startup.
- `integer(min, max?)` makes a parser for digits in that range. `origin` is itself a parser: it returns the origin of an `http:` or `https:` URL.

## Sources

Checked 2027-01-01 (2026-12-31 releases): [kit 3.7.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.1), [adapter-server 0.3.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-server%400.3.0) with PR [#18190](https://github.com/sveltejs/kit/pull/18190) and [`runtime.js`](https://github.com/sveltejs/kit/blob/%40sveltejs%2Fadapter-server%400.3.0/packages/adapter-server/runtime.js), [adapter-bun 1.1.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-bun%401.1.0) with PRs [#18137](https://github.com/sveltejs/kit/pull/18137), [#18201](https://github.com/sveltejs/kit/pull/18201), [#18189](https://github.com/sveltejs/kit/pull/18189), [#17944](https://github.com/sveltejs/kit/pull/17944) and its [docs](https://github.com/sveltejs/kit/blob/%40sveltejs%2Fadapter-bun%401.1.0/documentation/docs/25-build-and-deploy/45-adapter-bun.md), [adapter-node 6.0.9](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-node%406.0.9) with PRs [#17868](https://github.com/sveltejs/kit/pull/17868), [#18209](https://github.com/sveltejs/kit/pull/18209), [#17852](https://github.com/sveltejs/kit/pull/17852), [adapter-static 4.0.3](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-static%404.0.3) with PRs [#18208](https://github.com/sveltejs/kit/pull/18208), [#18226](https://github.com/sveltejs/kit/pull/18226), [adapter-vercel 7.0.6](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-vercel%407.0.6).

Checked 2026-12-04 and re-checked 2026-12-08 and 2026-12-09: [adapter changelogs](https://github.com/sveltejs/kit/tree/main/packages) (`packages/adapter-*/CHANGELOG.md`; 2026-12-08 additions: [adapter-cloudflare 9.1.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-cloudflare%409.1.0) and PR [#17521](https://github.com/sveltejs/kit/pull/17521), [adapter-node 6.0.7](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-node%406.0.7), [adapter-netlify 7.1.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-netlify%407.1.1) and PR [#17931](https://github.com/sveltejs/kit/pull/17931), [kit 3.5.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/kit%403.5.1); 2026-12-09 additions: [adapter-cloudflare 10.0.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-cloudflare%4010.0.0) with PRs [#17707](https://github.com/sveltejs/kit/pull/17707), [#17899](https://github.com/sveltejs/kit/pull/17899) and [#17900](https://github.com/sveltejs/kit/pull/17900) and the adapter source at that tag, [adapter-auto 10.0.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/adapter-auto%4010.0.0), [kit 3.5.2](https://github.com/sveltejs/kit/releases/tag/%40sveltejs/kit%403.5.2)), Cloudflare's [`cf` migration guide](https://developers.cloudflare.com/cf/wrangler/migrate/) and ["cf for Wrangler users"](https://developers.cloudflare.com/cf/wrangler/), [Cloudflare](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/60-adapter-cloudflare.md), [Netlify](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/80-adapter-netlify.md), [Vercel](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/90-adapter-vercel.md) and [adapter-auto](https://github.com/sveltejs/kit/blob/main/documentation/docs/25-build-and-deploy/30-adapter-auto.md) docs.
