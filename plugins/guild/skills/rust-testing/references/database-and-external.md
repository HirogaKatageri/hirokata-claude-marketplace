# Database and External Service Tests

**Contents**

- Pick the right level
- sqlx: `#[sqlx::test]`
- testcontainers
- wiremock: fake HTTP services
- Do / don't
- Checklist

Tests for code that talks to a real database or to an HTTP service you do not own.

Checked against `sqlx` 0.9.1, `testcontainers` 0.29.2, `testcontainers-modules` 0.16.0 and
`wiremock` 0.6.5 (December 2026). Use the versions in the project's `Cargo.lock`.

## Pick the right level

| Question you need answered | Use |
|---|---|
| Does my business logic do the right thing? | A fake behind a trait (see `test-doubles-and-async.md`). No database. |
| Does my SQL work against the real database: types, constraints, migrations? | `#[sqlx::test]` |
| The project does not use sqlx, or needs a service sqlx cannot reach (Redis, Kafka, S3) | `testcontainers` |
| Does my HTTP client send the right request and handle every response? | `wiremock` |

Do not test business rules through a database when a fake would do. Database tests are
slower; save them for the queries themselves.

## sqlx: `#[sqlx::test]`

`#[sqlx::test]` creates a **fresh database for each test**, runs your migrations into it, and
hands the test a pool. Tests can run in parallel and never see each other's rows.

```toml
[dependencies]
sqlx = { version = "0.9", features = ["runtime-tokio", "postgres", "macros", "migrate"] }
```

The `migrate` feature is required for the per-test database. For Postgres and MySQL,
`DATABASE_URL` must be set (environment or `.env`) and must point to a user allowed to create
databases. SQLite needs no URL; its test databases go under `target/sqlx/test-dbs/`.

### Basic test

```rust
use sqlx::PgPool;

#[sqlx::test]
async fn inserts_and_reads_back_a_user(pool: PgPool) -> sqlx::Result<()> {
    let id = users::insert(&pool, "ana@example.com").await?;

    let email: String = sqlx::query_scalar("SELECT email FROM users WHERE id = $1")
        .bind(id)
        .fetch_one(&pool)
        .await?;

    assert_eq!(email, "ana@example.com");
    Ok(())
}

#[sqlx::test]
async fn rejects_duplicate_email(pool: PgPool) -> sqlx::Result<()> {
    users::insert(&pool, "ana@example.com").await?;

    let err = users::insert(&pool, "ana@example.com").await.unwrap_err();

    let db_err = err.as_database_error().expect("a database error");
    assert!(db_err.is_unique_violation());
    Ok(())
}
```

Accepted test signatures:

| Signature | Use when |
|---|---|
| `async fn(pool: PgPool)` | Most tests |
| `async fn(conn: PoolConnection<Postgres>)` | The test needs one connection |
| `async fn(opts: PgPoolOptions, connect: PgConnectOptions)` | The test must build its own pool (for example `max_connections(1)`) |

### Migrations and fixtures

- Migrations in a `migrations/` folder next to `Cargo.toml` run automatically.
- Another path: `#[sqlx::test(migrations = "db/migrations")]`. The path is relative to
  `Cargo.toml`. A bare folder name like `"migrations"` is rejected; write `"./migrations"`.
- A migrator from another crate: `#[sqlx::test(migrator = "my_db::MIGRATOR")]`.
- No migrations: `#[sqlx::test(migrations = false)]`.

Fixtures are SQL files that insert test data after migrations:

```rust
// Loads ./fixtures/users.sql then ./fixtures/orders.sql, relative to this test file.
#[sqlx::test(fixtures("users", "orders"))]
async fn lists_orders_for_user(pool: PgPool) -> sqlx::Result<()> {
    let orders = orders::for_user(&pool, 1).await?;
    assert_eq!(orders.len(), 2);
    Ok(())
}
```

Other forms: `fixtures("./fixtures/users.sql")` (explicit path) and
`fixtures(path = "./fixtures", scripts("users", "orders"))`. Fixtures run in the order listed,
so put parent tables before child tables.

Keep fixtures small and specific. One giant `seed.sql` shared by every test makes each test
depend on rows it never mentions.

### Things to know

- A **passing** test's database is dropped. A **failing** test's database is kept so you can
  inspect it; leftovers are cleaned up the next time the test binary runs.
- All test pools share one connection limit. If tests fail with `PoolTimedOut`, lower
  concurrency (`cargo test -- --test-threads 4`, or a nextest test group), raise the server's
  `max_connections`, or use the `PoolOptions` signature with a small pool.
- sqlx 0.9 query functions take `impl SqlSafeStr`, which a `&'static str` satisfies. Do not
  build test SQL with `format!`; bind values instead.
- The compile-time macros (`query!`, `query_as!`) need either a live `DATABASE_URL` at build
  time or the `.sqlx/` folder from `cargo sqlx prepare` with `SQLX_OFFLINE=true`. Follow what
  the project already does. See `guild:rust-backend` for setup and migrations.

### In CI

Run a database as a CI service container and point `DATABASE_URL` at it:

```yaml
services:
  postgres:
    image: postgres:17
    env:
      POSTGRES_PASSWORD: postgres
    ports: ["5432:5432"]
    options: >-
      --health-cmd "pg_isready -U postgres"
      --health-interval 5s --health-timeout 5s --health-retries 10
env:
  DATABASE_URL: postgres://postgres:postgres@localhost:5432/postgres
```

Use the same major Postgres version as production. Check the project's deployment config.

## testcontainers

`testcontainers` starts a throwaway Docker container from the test and removes it when the
handle is dropped. Use it when `#[sqlx::test]` does not fit, or for services other than SQL
databases.

**Version trap:** each `testcontainers-modules` release is built for one `testcontainers`
version: 0.16.0 uses 0.29 (which needs Rust 1.89+), 0.15.0 uses 0.27. Two versions in one
build give "expected type X, found type X" errors. Do not add `testcontainers` separately;
import it through the modules crate's re-export, `testcontainers_modules::testcontainers`.
Check `Cargo.lock` for what the project has.

```toml
[dev-dependencies]
testcontainers-modules = { version = "0.16", features = ["postgres"] }
tokio = { version = "1", features = ["macros", "rt-multi-thread"] }
```

```rust
use testcontainers_modules::{postgres::Postgres, testcontainers::runners::AsyncRunner};

#[tokio::test]
async fn migrations_apply_on_a_clean_database() -> anyhow::Result<()> {
    let container = Postgres::default().start().await?;
    let host = container.get_host().await?;
    let port = container.get_host_port_ipv4(5432).await?;
    let url = format!("postgres://postgres:postgres@{host}:{port}/postgres");

    let pool = sqlx::PgPool::connect(&url).await?;
    sqlx::migrate!("./migrations").run(&pool).await?;

    Ok(())
    // `container` is dropped here and the container is removed.
}
```

- Keep the container handle alive for the whole test. Binding it to `_` drops it at once.
- Never hard-code the host port. Always ask the container with `get_host_port_ipv4`.
- Pin the image tag (`ImageExt::with_tag("17-alpine")`) to match production, instead of
  relying on the module's default tag.
- Starting a container takes seconds. For many tests against one service, start one
  container per test binary and give each test its own database or key prefix inside it.
- These tests need Docker. Follow the project's way of marking them: a Cargo feature, a
  nextest filter, or `#[ignore = "needs Docker"]`. Do not let a missing Docker daemon break
  the plain `cargo test` run if the project does not already require it.

## wiremock: fake HTTP services

`wiremock` runs a real HTTP server on a random local port. Point your client at it, describe
the expected requests, and choose the responses. Each test gets its own server, so tests run
in parallel.

Design for it: every HTTP client in the code takes its **base URL** from config, never a
hard-coded constant.

```toml
[dev-dependencies]
wiremock = "0.6"
```

```rust
use serde_json::json;
use wiremock::matchers::{bearer_token, method, path};
use wiremock::{Mock, MockServer, ResponseTemplate};

#[tokio::test]
async fn fetches_a_user_by_id() {
    let server = MockServer::start().await;
    Mock::given(method("GET"))
        .and(path("/users/42"))
        .and(bearer_token("test-token"))
        .respond_with(ResponseTemplate::new(200).set_body_json(json!({"id": 42, "name": "Ana"})))
        .expect(1)
        .mount(&server)
        .await;

    let client = UserClient::new(&server.uri(), "test-token");
    let user = client.get_user(42).await.unwrap();

    assert_eq!(user.name, "Ana");
} // `.expect(1)` is checked when `server` is dropped.
```

### Error paths are the point

Test every response your client claims to handle:

```rust
#[tokio::test]
async fn maps_404_to_not_found() {
    let server = MockServer::start().await;
    Mock::given(method("GET"))
        .respond_with(ResponseTemplate::new(404))
        .mount(&server)
        .await;

    let err = UserClient::new(&server.uri(), "t")
        .get_user(1)
        .await
        .unwrap_err();
    assert!(matches!(err, ClientError::NotFound));
}

#[tokio::test]
async fn retries_after_two_503s() {
    let server = MockServer::start().await;
    Mock::given(method("GET"))
        .respond_with(ResponseTemplate::new(503))
        .up_to_n_times(2)
        .expect(2)
        .mount(&server)
        .await;
    Mock::given(method("GET"))
        .respond_with(ResponseTemplate::new(200).set_body_json(json!({"id": 1, "name": "Ana"})))
        .expect(1)
        .mount(&server)
        .await;

    let user = UserClient::new(&server.uri(), "t")
        .get_user(1)
        .await
        .unwrap();
    assert_eq!(user.id, 1);
}
```

- `up_to_n_times(n)` stops a mock matching after `n` hits, so the next mock takes over.
- `ResponseTemplate::new(200).set_delay(Duration::from_secs(5))` tests your client's timeout.
  This delay is real time: keep the client timeout short in the test (for example 100 ms),
  and do not combine it with tokio's paused time.
- Malformed bodies (`set_body_string("not json")`) check that decode errors are handled.
- Inspect what was sent with `server.received_requests().await` when matchers are not
  enough (for example, to check a JSON body field by field).
- Matchers include `method`, `path`, `path_regex`, `query_param`, `header`, `bearer_token`
  and `body_json`. Match only what matters to the test.

## Do / don't

**Do**

- Give every database test its own database (`#[sqlx::test]`) or its own schema/prefix.
- Test constraint violations, not only successful inserts.
- Use `.expect(n)` on mocks so a missing or extra call fails the test.
- Keep external-service tests offline: never call a real third-party API from a test.

**Don't**

- Don't share one database between tests that write to it.
- Don't hard-code ports or hosts for containers or mock servers.
- Don't mix two `testcontainers` versions in one build.
- Don't put real credentials in tests; use obvious fakes like `"test-token"`.

## Checklist

- [ ] Business logic is tested with fakes; only queries are tested against a database.
- [ ] Database tests use `#[sqlx::test]` (or containers) and need no manual cleanup.
- [ ] Fixtures are small and ordered parent-before-child.
- [ ] Container tests keep the handle alive, use mapped ports and a pinned image tag.
- [ ] Container tests are gated the way the project gates Docker-dependent tests.
- [ ] HTTP clients take a base URL; tests point it at `MockServer::uri()`.
- [ ] Success, client error, server error, timeout and bad-body paths are each tested.
- [ ] CI provides `DATABASE_URL` (and Docker, if container tests run there).
