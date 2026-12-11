# Data and Persistence: sqlx and serde

**Contents**

- sqlx 0.8 to 0.9: what changed
- Pools
- Queries
- Transactions
- Mapping database errors
- Migrations
- serde patterns
- Checklist

Latest checked (December 2026): sqlx 0.9.1 (MSRV 1.94), sqlx-cli to match, serde 1.0.230,
serde_json 1.0.157. Examples use PostgreSQL; MySQL and SQLite work the same way with their
own pool types. If the project uses diesel, SeaORM or another layer, follow that instead;
the rules about transactions, migrations and serde still apply.

Check `Cargo.lock` for the sqlx version and the enabled features (`runtime-tokio`, a TLS
feature, the database, `macros`, `migrate`, and type features like `uuid`, `time` or
`chrono`).

## sqlx 0.8 to 0.9: what changed

Use the API of the installed version. The 0.9 changes you will meet:

- **`SqlSafeStr`**: `query()`, `query_as()` and friends take `impl SqlSafeStr`. Only
  `&'static str` (a string literal) and `sqlx::AssertSqlSafe(..)` qualify. A `String` built
  at run time must be wrapped: `sqlx::query(AssertSqlSafe(sql))`. The wrapper is a flag for
  reviewers: "this SQL was built by hand; check it for injection."
- **MSRV** is now 1.94.
- The combined runtime+TLS features (`runtime-tokio-rustls`, etc.) were removed. Use
  `runtime-tokio` plus one TLS feature (`tls-rustls-aws-lc-rs`, `tls-rustls-ring-webpki`,
  `tls-native-tls`, ...).
- New optional `sqlx.toml` per-crate config (feature `sqlx-toml`) for renaming
  `DATABASE_URL`, type overrides, and the migrations table.
- `#[derive(sqlx::Type)]` on a newtype now also generates `PgHasArrayType`. Delete manual
  impls if they conflict.
- Postgres `query!` nullability inference changed for some queries. Re-run
  `cargo sqlx prepare` and fix any new `Option` types.

## Pools

Create one pool at startup and share it through `AppState`. `PgPool` is a cheap,
reference-counted handle.

```rust
use secrecy::ExposeSecret;
use sqlx::postgres::{PgPool, PgPoolOptions};
use std::time::Duration;

pub async fn connect(cfg: &DatabaseConfig) -> anyhow::Result<PgPool> {
    let pool = PgPoolOptions::new()
        .max_connections(cfg.max_connections) // e.g. 10-20 per instance
        .min_connections(1)
        .acquire_timeout(Duration::from_secs(5)) // fail fast when the pool is exhausted
        .idle_timeout(Duration::from_secs(600))
        .connect(cfg.url.expose_secret())
        .await?;
    Ok(pool)
}
```

- `max_connections` times the number of instances must stay below the database's limit.
- `acquire_timeout` turns "pool exhausted" into an error instead of a hung request.
- `connect_lazy(url)` builds the pool without connecting. Useful when the service must
  start even if the database is briefly down; readiness then reports the problem.
- Never create a pool per request.

## Queries

### Compile-time checked macros (preferred)

`query!`, `query_as!` and `query_scalar!` check the SQL and the types against a real
database while compiling.

```rust
#[derive(Debug)]
pub struct User {
    pub id: uuid::Uuid,
    pub email: String,
    pub display_name: Option<String>,
    pub created_at: time::OffsetDateTime,
}

pub async fn find_user(pool: &PgPool, id: uuid::Uuid) -> sqlx::Result<Option<User>> {
    sqlx::query_as!(
        User,
        r#"SELECT id, email, display_name, created_at FROM users WHERE id = $1"#,
        id
    )
    .fetch_optional(pool)
    .await
}
```

- `fetch_one` errors with `RowNotFound` if there is no row; `fetch_optional` returns
  `None`; `fetch_all` returns a `Vec`; `fetch` returns a stream.
- Override inferred types in the column alias:
  - `id AS "id!"` — never null.
  - `name AS "name?"` — may be null.
  - `status AS "status: Status"` — decode into your own `sqlx::Type`.
- Bind parameter nullability is **not** checked. Passing `None` to a `NOT NULL` column
  compiles and fails at run time.

### Offline mode

The macros need `DATABASE_URL` at build time, or saved query data.

```sh
cargo install sqlx-cli --version <same as sqlx in Cargo.lock>   # once
cargo sqlx prepare                    # single crate: writes .sqlx/
cargo sqlx prepare --workspace        # workspace: writes .sqlx/ at the root
cargo sqlx prepare --check            # CI: fails if .sqlx/ is out of date
```

- Commit the `.sqlx/` folder. CI and Docker builds then compile without a database.
- If `DATABASE_URL` is set, the macros use the live database. Set `SQLX_OFFLINE=true` to
  force the saved data (for example in CI).
- After changing any query or migration: run migrations locally, then
  `cargo sqlx prepare`, and commit both.
- Match the `sqlx-cli` version to the `sqlx` version in `Cargo.lock`.

### Runtime queries

Use `query_as::<_, T>()` with `#[derive(sqlx::FromRow)]` when the SQL is not known at
compile time or the project does not use the macros.

```rust
#[derive(sqlx::FromRow)]
struct Row {
    id: uuid::Uuid,
    email: String,
}

let rows: Vec<Row> = sqlx::query_as("SELECT id, email FROM users WHERE org_id = $1")
    .bind(org_id)
    .fetch_all(&pool)
    .await?;
```

### Dynamic SQL

For filters and sorting chosen at run time, use `QueryBuilder`. Values go through
`push_bind`; never `push` user input.

```rust
use sqlx::{Postgres, QueryBuilder};

let mut qb = QueryBuilder::<Postgres>::new("SELECT id, email FROM users WHERE 1=1");
if let Some(email) = &filter.email {
    qb.push(" AND email = ").push_bind(email);
}
// Column names cannot be bound. Map user choices to a fixed list.
let order = match filter.sort {
    Sort::Newest => "created_at DESC",
    Sort::Email => "email ASC",
};
qb.push(" ORDER BY ")
    .push(order)
    .push(" LIMIT ")
    .push_bind(filter.limit.min(100));
let rows: Vec<Row> = qb.build_query_as().fetch_all(&pool).await?;
```

## Transactions

```rust
pub async fn transfer(pool: &PgPool, from: Uuid, to: Uuid, cents: i64) -> Result<(), AppError> {
    let mut tx = pool.begin().await?;

    sqlx::query!(
        "UPDATE accounts SET balance = balance - $1 WHERE id = $2",
        cents,
        from
    )
    .execute(&mut *tx)
    .await?;
    sqlx::query!(
        "UPDATE accounts SET balance = balance + $1 WHERE id = $2",
        cents,
        to
    )
    .execute(&mut *tx)
    .await?;

    tx.commit().await?;
    Ok(())
}
```

- Pass `&mut *tx` (re-borrow the connection) to each query.
- If the function returns early with `?`, the transaction is dropped and **rolled back**.
  Only `commit()` makes changes stick.
- Write helpers that take `&mut PgConnection`. They then work with a transaction
  (`&mut *tx`) and with a plain connection (`&mut *pool.acquire().await?`):

```rust
use sqlx::PgConnection;

async fn insert_audit(conn: &mut PgConnection, action: &str) -> sqlx::Result<()> {
    sqlx::query!("INSERT INTO audit_log (action) VALUES ($1)", action)
        .execute(conn)
        .await?;
    Ok(())
}
```

- Keep transactions short. Never hold one open across an outgoing HTTP call, a user wait,
  or a long computation; it holds locks and a pool connection.
- For "read, then update" races, use `SELECT ... FOR UPDATE` or a single `UPDATE ...
  WHERE` with a condition, not a read in Rust followed by a write.
- Transaction cancellation: if the request future is dropped mid-transaction, the
  transaction is rolled back. Do not rely on code after an `.await` always running; see
  `guild:rust-async`.

## Mapping database errors

```rust
// AppError has `Database(#[from] sqlx::Error)`, see axum-services.md.
match sqlx::query!("INSERT INTO users (email) VALUES ($1)", email)
    .execute(&pool)
    .await
{
    Ok(_) => Ok(()),
    Err(sqlx::Error::Database(e)) if e.is_unique_violation() => {
        Err(AppError::Conflict("email already registered"))
    }
    Err(e) => Err(e.into()),
}
```

- `is_unique_violation()`, `is_foreign_key_violation()` and `is_check_violation()` exist
  on the database error. For anything else, match `e.code()` against the database's error
  code and check the constraint name with `e.constraint()`.
- Never send the database message to the client. It can reveal table and column names.

## Migrations

```sh
sqlx migrate add -r create_users     # -r makes up/down files
sqlx migrate run                     # apply locally
sqlx migrate revert                  # undo the last one (reversible only)
```

Run them on startup or in a separate deploy step. Pick one and keep it.

```rust
sqlx::migrate!("./migrations").run(&pool).await?; // embeds the files at compile time
```

- **Never edit a migration that has run anywhere shared.** sqlx stores a checksum and will
  refuse to start. Write a new migration instead.
- One change per migration. Give it a clear name.
- Make changes safe for a rolling deploy (old and new code run at once): add a nullable
  column, deploy, backfill, then add the constraint in a later migration. Rename in steps
  (add new, copy, switch code, drop old).
- Postgres: `CREATE INDEX CONCURRENTLY` cannot run in a transaction. Put
  `-- no-transaction` on the first line of that migration.
- Test migrations against a real database. `#[sqlx::test]` runs them for each test; see
  `guild:rust-testing`.

## serde patterns

Separate the three shapes of data. Each changes for different reasons.

| Type | Derives | Purpose |
|---|---|---|
| Request DTO (`CreateUser`) | `Deserialize` | What clients send. Strict. |
| Domain / row type (`User`) | `FromRow` or none | What the code works with. |
| Response DTO (`UserResponse`) | `Serialize` | What clients see. Never includes secrets. |

(DTO means data transfer object: a type that only carries data across a boundary.)

```rust
use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CreateUser {
    pub email: String,
    pub display_name: Option<String>,
    #[serde(default)]
    pub marketing_opt_in: bool,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct UserResponse {
    pub id: uuid::Uuid,
    pub email: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub display_name: Option<String>,
    #[serde(with = "time::serde::rfc3339")]
    pub created_at: time::OffsetDateTime,
}

impl From<User> for UserResponse {
    fn from(u: User) -> Self {
        Self {
            id: u.id,
            email: u.email,
            display_name: u.display_name,
            created_at: u.created_at,
        }
    }
}
```

- `deny_unknown_fields` on inputs catches client typos. Skip it if the API must accept
  newer clients that send extra fields.
- Never derive `Serialize` on a type that holds a password hash or token. A future
  `Json(user)` would leak it.
- Enums: `#[serde(rename_all = "snake_case")]` for simple enums; `#[serde(tag = "type")]`
  for enums with data, which gives clearer JSON than the default.
- PATCH with "absent" vs "null": `Option<Option<T>>` needs help. With `serde_with` (3.x)
  use `#[serde(default, with = "::serde_with::rust::double_option")]`; or keep the
  project's existing approach.
- Time: `time` needs its `serde` feature (and `serde-well-known` for `rfc3339`); `uuid`
  needs `serde`. Enable the same type features on sqlx.
- Money: integers in the smallest unit (cents), or a decimal type. Never `f64`.

## Checklist

- [ ] One pool, created at startup, with `acquire_timeout` set.
- [ ] Queries use `query!` / `query_as!` or `.bind()`; no user input in SQL text.
- [ ] Any `AssertSqlSafe` (sqlx 0.9) builds SQL only from fixed strings.
- [ ] `.sqlx/` is updated and committed; `cargo sqlx prepare --check` passes.
- [ ] Multi-step writes use a transaction; no remote calls inside it.
- [ ] New schema changes are new migration files; no applied migration was edited.
- [ ] Unique and foreign key violations map to 409 / 422, not 500.
- [ ] Request and response types are separate from row types; no secrets serialize.
