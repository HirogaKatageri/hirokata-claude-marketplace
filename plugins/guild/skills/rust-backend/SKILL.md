---
name: rust-backend
description: >
  Rust backend reference for the guild's developer-rust agent, loaded on demand when the
  work touches an HTTP service. Covers axum routing, path syntax, extractors and their
  order, shared state, mapping errors to responses, tower and tower-http middleware
  (tracing, timeouts, CORS, compression, body limits, request ids, auth), configuration
  and secrets, serde, sqlx pools, queries, transactions and migrations, reqwest clients
  with timeouts and retries, health checks, and security basics (input validation, auth
  boundaries, rate limits, error messages that do not leak). Trigger phrases include
  "axum", "rust web service", "rust api", "rust backend", "tower layer", "tower-http",
  "sqlx", "rust migrations", "reqwest", "rust config", "IntoResponse", "axum extractor",
  "axum middleware", "rust health check", "rust rate limit".
user-invocable: false
---

# Rust Backend Services

How to build HTTP services in Rust that are correct, safe and easy to run: axum on tokio,
tower middleware, sqlx for the database, reqwest for outgoing calls.

This skill does not cover frontend web applications. The guild's Rust agent never builds
browser user interfaces (no Yew, Leptos or Dioxus).

## The project always wins

Before you write any code, read these files:

1. `Cargo.toml` — which crates and which **features** are enabled.
2. `Cargo.lock` — the exact versions installed. Code must compile against these.
3. `rust-toolchain.toml` and `rust-version` in `Cargo.toml` — the toolchain and the
   minimum supported Rust version (MSRV). Do not use language or library features newer
   than the MSRV.
4. The existing service code — how routers, state, errors and config are already built.

Follow the patterns already in the codebase. Do not upgrade or swap crates (for example
actix-web to axum, diesel to sqlx, or axum 0.7 to 0.8) unless the plan asks for it. If you
need a crate feature that is not enabled, enabling it is a dependency change: say so in
your report.

## Supported versions

Latest checked (December 2026, from crates.io and each crate's changelog):

| Crate / tool | Latest stable | Notes |
|---|---|---|
| Rust | 1.100.1 | Edition 2024 |
| tokio | 1.55.0 | |
| axum | 0.8.9 | MSRV 1.80. An unreleased 0.9 is in progress on `main`; do not use it. |
| axum-core | 0.5.6 | Extractor traits use native `async fn` (no `#[async_trait]`). |
| axum-extra | 0.12.7 | `TypedHeader`, `Host`, `WithRejection`, cookies (see `security.md`). |
| tower | 0.5.3 | |
| tower-http | 0.7.1 | 0.7 has breaking changes from 0.6, see `middleware.md`. |
| hyper | 1.13.1 | axum hides it; you rarely touch it. |
| serde / serde_json | 1.0.230 / 1.0.157 | serde 1.0.229 is yanked on crates.io. |
| sqlx | 0.9.1 | MSRV 1.94. Big changes from 0.8, see `data-and-persistence.md`. |
| reqwest | 0.13.5 | rustls is now the default TLS; `query` and `form` are opt-in features. |
| config | 0.15.27 | |
| secrecy | 0.10.3 | |
| validator / garde | 0.21.0 / 0.23.0 | Use whichever the project already has. |
| tower_governor | 0.8.0 | Rate limiting. |

If the project pins older versions, use the older API. The main version gates:

- **axum 0.7**: path params are `/:id` and `/*rest`; custom extractors need
  `#[async_trait]`. **axum 0.8**: `/{id}` and `/{*rest}`; native `async fn` in the trait.
- **tower-http before 0.6.7**: `TimeoutLayer::new(d)`. **0.6.7 and later**:
  `TimeoutLayer::with_status_code(status, d)` (`new` is deprecated).
- **sqlx 0.8 and earlier**: `query(&string)` accepts any `&str`. **sqlx 0.9**: `query()`
  takes `impl SqlSafeStr`; a runtime `String` needs `sqlx::AssertSqlSafe(..)`.
- **reqwest 0.12**: `.query()` and `.form()` always present. **reqwest 0.13**: enable the
  `query` / `form` features first.

## Default stack

Use these only when the project has not already chosen something:

```toml
[dependencies]
tokio = { version = "1", features = ["macros", "rt-multi-thread", "net", "signal"] }
axum = "0.8"
tower = { version = "0.5", features = ["util", "limit", "load-shed"] }
tower-http = { version = "0.7", features = ["trace", "timeout", "cors", "compression-gzip", "limit", "request-id", "util", "sensitive-headers"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
sqlx = { version = "0.9", features = ["runtime-tokio", "tls-rustls-aws-lc-rs", "postgres", "macros", "migrate", "uuid", "time"] }
reqwest = { version = "0.13", features = ["json"] }
thiserror = "2"
anyhow = "1"
tracing = "0.1"
secrecy = { version = "0.10", features = ["serde"] }
```

Check each version against crates.io before adding it. Never write a version you did not
confirm.

## Rules that matter most

1. **One error type per service, mapped to responses in one place.** Handlers return
   `Result<T, AppError>`; `AppError` implements `IntoResponse`. Log the details of a 500
   there; send the client a short, generic message.
2. **The body extractor goes last.** `Json<T>`, `Form<T>`, `String`, `Bytes` and `Request`
   consume the body. Only one per handler, and it must be the last argument.
3. **State is cheap to clone.** Put shared things (the database pool, the reqwest
   `Client`, config) in one `AppState` that derives `Clone`. Pools and clients are already
   reference-counted inside; wrap other large data in `Arc`.
4. **Every server has limits.** A request timeout, a body size limit, and a concurrency
   limit or load shedding. Without them one slow or large client can take the service down.
5. **Every outgoing call has a timeout.** Build one `reqwest::Client` at startup with a
   connect timeout and a total timeout, and reuse it. Retry only idempotent requests.
6. **Config is loaded and checked once, at startup.** Fail fast with a clear message if
   something is missing. Secrets are wrapped in `SecretString` so they never print.
7. **Queries use bind parameters.** Never build SQL with `format!` from user input. Prefer
   `sqlx::query!` / `query_as!` so the compiler checks the SQL against the schema.
8. **Validate at the edge.** Parse request data into types that cannot hold bad values
   (newtypes, enums) before it reaches business logic.
9. **Authenticate in one place, authorize on every resource.** An extractor or middleware
   proves who the caller is. Each handler checks that this caller may touch this record.
10. **No `unsafe`.** The crate should carry `#![forbid(unsafe_code)]` or the workspace lint
    `unsafe_code = "forbid"`. Nothing in a web service needs `unsafe`.

## Common mistakes

| Mistake | Fix |
|---|---|
| `Json<T>` placed before `State` or `Path` | Move the body extractor to the last argument. |
| `/:id` routes on axum 0.8 (panics at startup) | Use `/{id}`. |
| Returning `e.to_string()` of a database error to the client | Log it; return a generic message with a request id. |
| `.unwrap()` in handlers | Return `AppError`; a panic drops the connection and hides the cause. |
| `reqwest::Client::new()` inside a handler | Build one client at startup; store it in state. |
| No timeout on outgoing calls | Set `connect_timeout` and `timeout` on the client builder. |
| Holding a transaction open across an HTTP call | Do the remote call first, or after commit. |
| Editing a migration that already ran | Add a new migration. sqlx checks file checksums. |
| `CorsLayer::permissive()` or `very_permissive()` in production | List the allowed origins. |
| Logging the whole config or request headers | Wrap secrets in `SecretString`; mark sensitive headers. |
| `std::thread::sleep` or blocking file/CPU work in a handler | See `guild:rust-async` (`spawn_blocking`). |
| Layer order guessed | `Router::layer` wraps from the bottom up; see `middleware.md`. |

## Related skills

- `guild:rust-core` — error types with `thiserror` / `anyhow`, newtypes, traits.
- `guild:rust-async` — tokio runtime, blocking work, graceful shutdown, cancellation.
- `guild:rust-observability` — `tracing` subscriber setup, OpenTelemetry, metrics, what
  never to log.
- `guild:rust-testing` — testing routers with `tower::ServiceExt::oneshot`, `#[sqlx::test]`,
  HTTP mocks.
- `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages) — lints, dependency audits (cargo-deny, cargo-audit),
  deprecated crates.

## Reference files

Read only the file the work needs.

| File | Read it when |
|---|---|
| `references/axum-services.md` | Adding or changing routes, handlers, extractors, state, the error type, JSON input/output, health checks, server startup, or moving from axum 0.7 to 0.8. |
| `references/middleware.md` | Adding tower or tower-http layers: tracing, timeouts, CORS, compression, body limits, request ids, concurrency limits, auth middleware; or when layer order behaves oddly. |
| `references/data-and-persistence.md` | Working with sqlx: pools, `query!` macros and offline mode (`.sqlx` folder), transactions, migrations, mapping database errors; or designing serde request/response types. |
| `references/configuration-and-clients.md` | Loading config from env or files, handling secrets, or calling other services with reqwest (client reuse, timeouts, retries). |
| `references/security.md` | Any endpoint that takes user input, handles auth, exposes data per user, calls user-supplied URLs, or needs rate limits; and before calling a service done. |

## Done checklist

- [ ] Code compiles against the versions in `Cargo.lock` and the project MSRV.
- [ ] Routes use the path syntax of the installed axum version.
- [ ] Handlers return `Result<_, AppError>`; no `unwrap` or `expect` on request data.
- [ ] Timeout, body limit and tracing layers are present on the router.
- [ ] Outgoing clients have timeouts and are reused.
- [ ] SQL uses bind parameters; `.sqlx` offline data is updated if queries changed.
- [ ] New migrations are added, not edited; they run on startup or in the deploy step.
- [ ] Error responses do not leak internals; secrets never reach logs.
- [ ] `cargo clippy --all-targets -- -D warnings` and the tests pass.
