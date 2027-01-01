# Better Auth — Best Practices

Authentication in SvelteKit with Better Auth. Checked 2027-01-01: `better-auth` **1.7.32** (`latest`; 1.8 is in beta). It supports `@sveltejs/kit` ^2 or ^3 and `drizzle-orm` ^0.45.2 (or 1.0 RC). Pairs with [`lib-drizzle.md`](lib-drizzle.md). Check authorization with the SvelteKit rules in the official [auth guide](https://github.com/sveltejs/kit/blob/main/documentation/docs/40-best-practices/03-auth.md) and the load docs, "Implications for authentication".

## Setup

`npx sv add better-auth` (option `demo:password` and/or `demo:github`) wires Better Auth to Drizzle with email and password on. By hand:

1. `.env`: `BETTER_AUTH_SECRET` (at least 32 characters, high entropy, for example `openssl rand -base64 32`) and the app origin. Declare them in `src/env.ts` on Kit 3.
2. Create the server instance in a server-only folder:

```ts
// src/lib/server/auth.ts
import { ORIGIN, BETTER_AUTH_SECRET } from '$app/env/private'; // Kit 2: $env/dynamic/private
import { betterAuth } from 'better-auth/minimal'; // smaller bundle when you use a database adapter
import { drizzleAdapter } from 'better-auth/adapters/drizzle';
import { sveltekitCookies } from 'better-auth/svelte-kit';
import { getRequestEvent } from '$app/server';
import { db } from '#lib/server/db/index.js'; // Kit 2: $lib/server/db

export const auth = betterAuth({
  baseURL: ORIGIN,
  secret: BETTER_AUTH_SECRET,
  database: drizzleAdapter(db, { provider: 'sqlite' }), // 'pg' | 'mysql' | 'sqlite'
  emailAndPassword: { enabled: true },
  plugins: [sveltekitCookies(getRequestEvent)] // must be the last plugin
});
```

3. Generate the Better Auth tables into your Drizzle schema, then migrate with Drizzle:
   `npx auth@latest generate --config src/lib/server/auth.ts --output src/lib/server/db/auth.schema.ts --yes`, re-export it from `schema.ts` (`export * from './auth.schema'`), then `drizzle-kit generate` and `drizzle-kit migrate` (or `push`). Re-run `auth generate` after adding a plugin.
4. Mount the handler and fill `locals`:

```ts
// src/hooks.server.ts
import { building } from '$app/env'; // Kit 2: $app/environment
import { auth } from '#lib/server/auth.js';
import { svelteKitHandler } from 'better-auth/svelte-kit';
import type { Handle } from '@sveltejs/kit/hooks'; // Kit 2: from '@sveltejs/kit'

export const handle: Handle = async ({ event, resolve }) => {
  const session = await auth.api.getSession({ headers: event.request.headers });
  if (session) {
    event.locals.session = session.session;
    event.locals.user = session.user;
  }
  return svelteKitHandler({ event, resolve, auth, building });
};
```

```ts
// src/app.d.ts
import type { User, Session } from 'better-auth';
declare global {
  namespace App {
    interface Locals { user?: User; session?: Session }
  }
}
export {};
```

`svelteKitHandler` does not fill `locals` for you. Combine with other hooks through `sequence` from `@sveltejs/kit/hooks`.

## Practices

1. **Sign in and out from server actions.** Call `auth.api.signInEmail({ body })` and `auth.api.signUpEmail({ body })` in a form action, catch `APIError` (from `better-auth/api`) and return `fail(400, { message })`; redirect on success. The `sveltekitCookies` plugin sets the cookies from inside the action.
2. **Authorize in every protected entry point.** Check `event.locals.user` in `+page.server.ts` `load`, form actions, `+server` handlers and remote functions. Layout `load` functions do not run on every client-side navigation and run in parallel with page loads, so guard in `handle` (many routes) or in `+page.server` `load` (one route), not in `+layout.server`. In a `handle` guard match `event.route.id`, not the URL path. Prerendered pages and static files skip `handle`.
3. **The browser client is for UI state.** `createAuthClient` from `better-auth/svelte`; `authClient.useSession()` returns a store, read as `$session.data`. Do not use it as the only access check.
   ```svelte
   <script lang="ts">
     import { authClient } from '#lib/client.js';
     const session = authClient.useSession();
   </script>
   {#if $session.data}
     <button onclick={() => authClient.signOut()}>Sign out</button>
   {/if}
   ```
4. **Set `trustedOrigins` for every origin that calls the API.** Better Auth rejects untrusted origins (CSRF and open-redirect protection). Direct `auth.api.*` calls **skip** these checks, so validate `callbackURL` and `redirectTo` values taken from the request yourself, and reject cross-origin state changes in your own routes.
5. **Rotate secrets without logging users out** with `BETTER_AUTH_SECRETS` (versioned secrets). Never commit the secret.
6. **Do not disable security checks** (`disableCSRFCheck`, `disableOriginCheck`) to make a local setup work; fix the origin instead.
7. **Imports.** The Drizzle adapter is exported as `better-auth/adapters/drizzle` in 1.7.32; the current docs import it from the standalone `@better-auth/drizzle-adapter` package. Use whichever the project already installs.
8. **Check these when you upgrade from 1.7.29.**
   - Email OTP (1.7.32): `verifyEmail` no longer re-verifies or signs in an already verified account. Sign in with a code through `signIn.emailOtp`.
   - `adapter.delete` with an empty `where` now removes nothing (1.7.32). Use `deleteMany`.
   - Captcha plugin (1.7.31): `endpoints` entries are relative to the auth base path, so an entry that includes the mount path no longer matches and that route goes unprotected. Write it without the mount path.

## Sources

Checked 2027-01-01: releases [1.7.31](https://github.com/better-auth/better-auth/releases/tag/v1.7.31) and [1.7.32](https://github.com/better-auth/better-auth/releases/tag/v1.7.32), PRs [#11399](https://github.com/better-auth/better-auth/pull/11399), [#13493](https://github.com/better-auth/better-auth/pull/13493), [#13497](https://github.com/better-auth/better-auth/pull/13497); `npm view better-auth@1.7.32 peerDependencies exports`.

Checked 2026-12-04: [SvelteKit integration](https://github.com/better-auth/better-auth/blob/main/docs/content/docs/integrations/svelte-kit.mdx), [installation](https://github.com/better-auth/better-auth/blob/main/docs/content/docs/installation.mdx), [Drizzle adapter](https://github.com/better-auth/better-auth/blob/main/docs/content/docs/adapters/drizzle.mdx), [security](https://github.com/better-auth/better-auth/blob/main/docs/content/docs/reference/security.mdx); [`sv add better-auth`](https://github.com/sveltejs/cli/blob/main/documentation/docs/30-add-ons/02-better-auth.md) and the `create-with-all-addons` [snapshot](https://github.com/sveltejs/cli/tree/main/packages/sv/src/cli/tests/snapshots/create-with-all-addons) (`auth.ts`, `hooks.server.ts`, `app.d.ts`, login `+page.server.ts`); `npm view better-auth@1.7.29 peerDependencies exports`; SvelteKit [auth guide](https://github.com/sveltejs/kit/blob/main/documentation/docs/40-best-practices/03-auth.md) and the load docs, "Implications for authentication".
