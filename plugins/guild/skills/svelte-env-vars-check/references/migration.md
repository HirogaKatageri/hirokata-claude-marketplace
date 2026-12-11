# Phase 5: Perform Migration

Part of `guild:svelte-env-vars-check`. Read it only when the user chose to migrate in Phase 4. Section links such as "Phase 6" point back to `SKILL.md`.

Work file by file. Read each file before editing it.

### 5.1 Kit 3: declare vars in `src/env.ts`

1. Create `src/env.ts` if it does not exist (use `.js` if the project has no TypeScript), with the `defineEnvVars` skeleton shown above.
2. For each var being migrated, add an entry if missing:
   - `public: true` if it is used in client code or `app.html`; otherwise leave it private.
   - `static: true` if the timing choice is static.
3. Keep existing entries. Do not add a `schema` unless the user asks — flag vars that would benefit from one (ports, URLs, booleans) in the final report.

### 5.2 Kit 3: replace imports and `process.env`

- `process.env.VAR` in a server file → `import { VAR } from '$app/env/private';`
- `import { VAR } from '$env/static/private'` or `'$env/dynamic/private'` → `import { VAR } from '$app/env/private';`
- `import { VAR } from '$env/static/public'` or `'$env/dynamic/public'` (client file) → `import { VAR } from '$app/env/public';`
- `import { env } from '$env/dynamic/*'` then `env.VAR` → import `VAR` by name from `$app/env/*` and replace `env.VAR` with `VAR`.
- Keep var names as they are. A `PUBLIC_` prefix is allowed but no longer needed — renaming is optional and out of scope.
- Merge into an existing `$app/env/*` import instead of adding a duplicate.

### 5.3 Kit 2: migrate `process.env.VAR` in client-side files

1. New name: `PUBLIC_VAR` (add the `PUBLIC_` prefix if missing).
2. Add `import { PUBLIC_VAR } from '$env/<timing>/public';` (merge into an existing import from the same module).
3. Replace every `process.env.VAR` with `PUBLIC_VAR`.
4. Flag that the user must add `PUBLIC_VAR=<value>` to `.env`.

### 5.4 Kit 2: migrate `process.env.VAR` in server-side files

1. Keep the name `VAR`.
2. Add `import { VAR } from '$env/<timing>/private';` (merge into an existing import).
3. Replace every `process.env.VAR` with `VAR`.

### 5.5 Public imports in server-side files (both versions)

- **Kit 2:** replace `import { PUBLIC_VAR } from '$env/*/public'` with `import { VAR } from '$env/<timing>/private'`, rename uses to `VAR`, and flag that `VAR=<value>` must be added to `.env`. Client imports of `PUBLIC_VAR` stay as they are.
- **Kit 3:** a var is either public or private in `src/env.ts`. If the server needs a private copy, add a separate private entry (for example `VAR`) and flag the `.env` addition. If this is ambiguous, flag for manual review.

### 5.6 Private imports in client-side files (both versions)

These need architectural changes and cannot be automated safely:
```
⚠️  Cannot auto-migrate: src/routes/dashboard/+page.svelte

  This file imports private env vars but runs on the client.
  Private vars must not be exposed to the client.

  Options:
  a) Move the logic to a +page.server.ts, +server.ts or other server-only module
     and pass the result as page data.
  b) If the var is safe to expose:
     - Kit 3: set `public: true` in src/env.ts and import from $app/env/public.
     - Kit 2: rename it to PUBLIC_VAR and import from $env/static/public.

  Flagged for manual review.
```

### 5.7 `process.env.VAR` in universal files (`+page.ts`, `+layout.ts`, `hooks.ts`)

These run on client and server. Flag for manual review:
```
⚠️  Universal file (runs on client + server): src/routes/+page.ts

  process.env.VAR at line N needs manual review.
  - If VAR should be public: Kit 3 → public: true + $app/env/public; Kit 2 → PUBLIC_ prefix + $env/static/public
  - If VAR should be private: move this logic to +page.server.ts
```

### 5.8 After each file migration

State what changed:
```
✓ Migrated: src/routes/api/+server.ts
  - Replaced process.env.API_KEY → import { API_KEY } from '$app/env/private'
  - Declared API_KEY in src/env.ts (private, dynamic)
```

---
