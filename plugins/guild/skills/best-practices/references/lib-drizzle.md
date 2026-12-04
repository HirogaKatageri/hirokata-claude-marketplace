# Drizzle ORM — Best Practices

Database access from SvelteKit with Drizzle. Checked 2026-12-04: `drizzle-orm` **0.45.4** and `drizzle-kit` **0.31.11** are the stable (`latest`) releases. Drizzle 1.0 is still a release candidate (`1.0.0-rc.6`, 2026-11-20) with breaking changes to codecs and migrations. Use 1.0 only if the project already does, and then read its release notes first. Pairs with [`lib-better-auth.md`](lib-better-auth.md).

## Setup

`npx sv add drizzle` (options `database:postgresql|mysql|sqlite`, a client, `docker:yes`) creates the layout below. Clients it offers: `postgres.js` and `neon` (PostgreSQL), `mysql2` and `planetscale` (MySQL), `better-sqlite3`, `libsql` and `turso` (SQLite). Any other Drizzle driver can replace the placeholder.

```ts
// src/lib/server/db/index.ts  — a server-only folder
import { drizzle } from 'drizzle-orm/libsql';
import { createClient } from '@libsql/client';
import * as schema from './schema';
import { DATABASE_URL } from '$app/env/private'; // SvelteKit 2: $env/dynamic/private

if (!DATABASE_URL) throw new Error('DATABASE_URL is not set');

export const db = drizzle(createClient({ url: DATABASE_URL }), { schema });
```

```ts
// src/lib/server/db/schema.ts
import { integer, sqliteTable, text } from 'drizzle-orm/sqlite-core';

export const task = sqliteTable('task', {
  id: text('id').primaryKey().$defaultFn(() => crypto.randomUUID()),
  title: text('title').notNull(),
  priority: integer('priority').notNull().default(1)
});
```

```ts
// drizzle.config.ts (project root; not part of the app bundle)
import { defineConfig } from 'drizzle-kit';

if (!process.env.DATABASE_URL) throw new Error('DATABASE_URL is not set');

export default defineConfig({
  schema: './src/lib/server/db/schema.ts',
  dialect: 'sqlite', // 'postgresql' | 'mysql'
  dbCredentials: { url: process.env.DATABASE_URL },
  verbose: true,
  strict: true
});
```

Scripts `sv` adds: `db:push`, `db:generate`, `db:migrate`, `db:studio` (each is `drizzle-kit <command>`). Declare `DATABASE_URL` in `src/env.ts` on Kit 3.

## Practices

1. **Keep `db` in a server-only module.** A `server/` folder (Kit 3: any `server` directory, Kit 2: `src/lib/server`) makes importing it from client code a build error, so credentials and queries never reach the browser.
2. **Import the `db` only from load functions, actions, `+server` files and hooks.** Return plain data to the page; do not pass Drizzle rows with class instances or secrets (such as password hashes) to the client. Select the columns you need.
3. **Pick one migration flow per database.** `drizzle-kit push` applies the schema straight to the database and writes no SQL files (code-first, fast for local work). `drizzle-kit generate` writes SQL migration files and `drizzle-kit migrate` applies them, which gives a reviewable history. Do not mix the two on the same database.
4. **Edit the schema, never the generated SQL by hand** unless you create a custom migration on purpose. Commit the generated migration folder.
5. **Pass `{ schema }` to `drizzle()`** so the relational query API (`db.query.<table>`) is typed. In 0.45, declare relations with `relations(table, ({ one, many }) => ({...}))`.
6. **One client per process.** Create the client at module level, as above.
7. **Validate input at the boundary** with a schema library before it reaches a query (see [`lib-superforms.md`](lib-superforms.md)).
8. **Use a different `DATABASE_URL` per environment**, and keep `.env` out of version control.

## Sources

Checked 2026-12-04: [`sv add drizzle`](https://github.com/sveltejs/cli/blob/main/documentation/docs/30-add-ons/05-drizzle.md) and the `create-with-all-addons` [snapshot](https://github.com/sveltejs/cli/tree/main/packages/sv/src/cli/tests/snapshots/create-with-all-addons) (`src/lib/server/db/*`, `drizzle.config.ts`, `package.json`); Drizzle docs [Kit overview](https://github.com/drizzle-team/drizzle-orm-docs/blob/main/src/content/docs/pg/kit-overview.mdx) and [`push`](https://github.com/drizzle-team/drizzle-orm-docs/blob/main/src/content/docs/pg/drizzle-kit-push.mdx), [relations](https://github.com/drizzle-team/drizzle-orm-docs/blob/main/src/content/docs/relations.mdx); [releases](https://github.com/drizzle-team/drizzle-orm/releases) (0.45.4, 1.0.0-rc.6); `npm view drizzle-orm dist-tags`.
