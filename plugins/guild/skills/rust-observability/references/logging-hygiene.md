# Logging hygiene

**Contents**

- What never to log
- Where leaks come from in Rust
- Redaction with wrapper types
- Safe instrumentation patterns
- Volume control and sampling
- Request ids
- Health and readiness endpoints
- Review questions
- Checklist

Logs and traces are copied to many places: log platforms, backups, vendor dashboards,
laptops during an incident. Anything written there should be treated as readable by many
people for a long time. This file covers what never to log, how to make leaking hard,
how to control volume, and health and readiness endpoints.

## What never to log

| Never log | Examples |
|---|---|
| Secrets | Passwords, API keys, private keys, database URLs with passwords, signing secrets, OTLP API key headers. |
| Tokens | Bearer tokens, session ids, cookies, refresh tokens, JWTs (they contain claims and are replayable), password reset links, one-time codes. |
| Personal data | Email, phone, full name, postal address, government ids, date of birth, precise location, IP address (personal data under GDPR, the EU General Data Protection Regulation), free-text user input. |
| Payment and health data | Card numbers, bank accounts, CVV (never stored at all), medical details. |
| Whole payloads | Request or response bodies, full headers, whole config structs, whole database rows. These are where the items above hide. |

Safe to log: internal ids that are not secret and not personal on their own (`user_id = 42`,
`order_id`), counts, durations, status codes, route templates, enum states, error kinds.

If the project has a data classification policy or a list of personal fields, follow it; it
overrides this list.

## Where leaks come from in Rust

1. **`#[derive(Debug)]` on a struct with a secret**, then `?config` or `{:?}` somewhere.
2. **`#[instrument]` without `skip`**: it records every argument with `Debug` by default.
3. **Errors that carry inputs**: `format!("bad token {token}")` inside an error, or an
   `sqlx`/`reqwest` error whose message includes a URL with credentials.
4. **HTTP middleware** that logs all headers (`Authorization`, `Cookie`) or bodies.
5. **Panics**: a panic message may contain a value formatted with `Debug`.
6. **`trace`/`debug` in dependencies** turned on globally in production: they may print
   headers and bodies.

## Redaction with wrapper types

Make the safe path the default: wrap sensitive values in a type whose `Debug` (and
`Display`, if any) never shows the value. Then `#[derive(Debug)]` on the outer struct is safe.

**If the project already uses `secrecy`** (0.10.3, latest checked December 2026), use it:

```rust
use secrecy::{ExposeSecret, SecretString};

#[derive(Debug, serde::Deserialize)]
pub struct DbConfig {
    pub host: String,
    pub password: SecretString, // Debug prints "SecretBox<str>([REDACTED])"
}

fn connect_url(cfg: &DbConfig) -> String {
    // The only place the secret is read. Easy to find in review: grep expose_secret.
    format!(
        "postgres://app:{}@{}/app",
        cfg.password.expose_secret(),
        cfg.host
    )
}
```

`secrecy` 0.10 also zeroes the memory on drop, and it is `#![forbid(unsafe_code)]`. Its
`serde` feature is needed for `Deserialize`. In 0.10, `SecretString` is `SecretBox<str>`;
older code may use `Secret<String>` from 0.8, so follow the installed version.

**Without a dependency**, a small newtype does the job:

```rust
use std::fmt;

/// A value that must never appear in logs.
#[derive(Clone, serde::Deserialize)]
#[serde(transparent)]
pub struct Redacted<T>(T);

impl<T> Redacted<T> {
    pub fn new(value: T) -> Self {
        Self(value)
    }
    /// Named so that every read of the secret is easy to spot in review.
    pub fn expose(&self) -> &T {
        &self.0
    }
}

impl<T> fmt::Debug for Redacted<T> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("[REDACTED]")
    }
}
// No Display impl on purpose: `{}` will not compile, which is what we want.
```

Do:
- Wrap the value at the edge, when it enters the program (config load, request parsing).
- Keep the name of the reveal method loud (`expose_secret`, `expose`) and call it only where
  the value is actually used.
- Write a manual `Debug` for structs that hold personal data, listing only safe fields, or
  use `finish_non_exhaustive()`:

```rust
use std::fmt;

pub struct Customer {
    pub id: u64,
    pub email: String,
    pub name: String,
}

impl fmt::Debug for Customer {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Customer")
            .field("id", &self.id)
            .finish_non_exhaustive()
    }
}
```

Don't:
- Do not "mask" by hand at each log call (`&token[..4]`). It is easy to forget once, and
  slicing a `&str` can panic on a non-ASCII boundary.
- Do not implement `Serialize` on a secret wrapper unless needed; JSON logs and API responses
  use `Serialize`. If you must, serialise to `"[REDACTED]"` too.
- Do not hash personal data and log the hash as "anonymous". Hashes of emails are easy to
  reverse with a list of emails. Log the internal id instead.

## Safe instrumentation patterns

```rust
use axum::http::HeaderMap;

#[tracing::instrument(skip_all, fields(user_id = %user_id))]
async fn update_profile(user_id: u64, body: ProfileUpdate, headers: HeaderMap) { /* ... */
}
```

- `skip_all` plus explicit `fields(...)` on every `#[instrument]` that touches request data.
- Never record `HeaderMap`, request bodies or whole configs. Record the few fields you need.
- `tower_http::trace::TraceLayer`'s default span records method, URI and version, not headers.
  The URI can include a query string with tokens (`?token=...`, `?email=...`); record
  `uri.path()` or the matched route instead. Use `tower_http::sensitive_headers::SetSensitiveRequestHeadersLayer`
  for `Authorization`, `Cookie`, `Set-Cookie` and API key headers, so any header logging marks
  them sensitive. See `guild:rust-backend`.
- For errors from HTTP clients and database drivers, log the error kind and the status, and
  check the message does not include a full URL with credentials. `reqwest::Error::without_url()`
  strips the URL.
- Panic messages: avoid `expect` messages or `assert!` messages that format secret values.

## Volume control and sampling

More logs are not more insight. They cost money, slow searches and hide the important lines.

- Default production filter `info` with noisy crates capped (`hyper=warn`, `sqlx=warn`). See
  `subscriber-setup.md`.
- No `info!` per item in a loop over thousands of items. Log one summary event with counts,
  and use a metric for per-item rates (see `metrics.md`).
- Repeated identical errors (a dependency is down): log the first, then a periodic summary.
  A small rate limiter around the log call, or a counter metric plus an alert, is better than
  10,000 identical lines a second.
- Successful health checks and `/metrics` scrapes should not produce `info` logs. Skip them
  in the trace middleware or log them at `debug`.
- Traces are sampled in the tracer (`opentelemetry.md`, Sampling). Logs are usually not
  sampled; control them by level instead. If you must sample logs, keep all `warn` and
  `error` events and sample only `info` and below.
- Do not change log levels as a fix for leaking data. Remove the data.

## Request ids

Every request should carry an id that appears in all its log lines, so one request's story
can be found. With tower-http (0.7.1 checked), its `request-id` feature gives
`SetRequestIdLayer::x_request_id(MakeRequestUuid)` to create an `x-request-id` header and
`PropagateRequestIdLayer::x_request_id()` to copy it to the response. Record it as a field
on the request span. If OpenTelemetry is in use, also record the trace id (see
`opentelemetry.md`). The exact middleware order is in `guild:rust-backend`.

A request id is not a secret, but do not trust one from the internet blindly: cap its
length, or replace it at the edge.

## Health and readiness endpoints

Orchestrators (Kubernetes, ECS, Railway, Fly) poll these to decide whether to restart a
process or send it traffic.

| Endpoint | Question | Checks | Fails when |
|---|---|---|---|
| Liveness, e.g. `/healthz` or `/livez` | Is the process alive and not stuck? | Nothing external. Returns 200 if the server can answer. | Only if the process is broken; failing it causes a restart. |
| Readiness, e.g. `/readyz` | Can this instance serve traffic right now? | Database ping, required caches warmed, startup finished, not shutting down. | Dependency down, still starting, or draining for shutdown; traffic is routed elsewhere, no restart. |

```rust
use axum::{Router, extract::State, http::StatusCode, routing::get};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::Duration;

#[derive(Clone)]
struct AppState {
    db: sqlx::PgPool,
    shutting_down: Arc<AtomicBool>,
}

async fn livez() -> StatusCode {
    StatusCode::OK
}

async fn readyz(State(state): State<AppState>) -> StatusCode {
    if state.shutting_down.load(Ordering::Relaxed) {
        return StatusCode::SERVICE_UNAVAILABLE;
    }
    let ping = sqlx::query("SELECT 1").execute(&state.db);
    match tokio::time::timeout(Duration::from_secs(2), ping).await {
        Ok(Ok(_)) => StatusCode::OK,
        _ => StatusCode::SERVICE_UNAVAILABLE,
    }
}

fn health_routes() -> Router<AppState> {
    Router::new()
        .route("/livez", get(livez))
        .route("/readyz", get(readyz))
}
```

Rules:
- Never put dependency checks in liveness. If the database is down and liveness fails, every
  instance restarts in a loop and recovery gets slower.
- Give every readiness check a short timeout. A hanging check is a failed check.
- Return only a status code (or a tiny JSON with check names and `ok`/`fail`). Never return
  error messages, versions of dependencies, hostnames or connection strings on a public port.
- Do not run expensive queries; `SELECT 1` or a pool check is enough.
- Set the shutting-down flag at the start of graceful shutdown so readiness fails while
  in-flight requests drain (see `guild:rust-async`).
- Keep health routes out of request logs at `info` and out of RED metrics, or label them so
  they can be excluded.
- For a CLI or batch job, health endpoints do not apply; exit codes and logs do (see
  `guild:rust-cli`).

## Review questions

When reviewing a change, ask:
1. Does any new `Debug` derive cover a field holding a secret or personal data?
2. Does any new `#[instrument]` lack `skip_all` / `skip`?
3. Does any log line or error message include a header, body, URL query or config value?
4. Can any new metric label or span name take unbounded values?
5. Does any new `info!` run per item in a loop or per health check?

## Checklist

- [ ] No secret, token or personal data in any log line, span field, metric label or error message.
- [ ] Secrets are wrapped (`secrecy` or a `Redacted<T>` newtype) from the moment they are loaded.
- [ ] Structs with personal data have a manual `Debug` that shows only safe fields.
- [ ] `#[instrument]` uses `skip_all` with explicit `fields(...)` near request data.
- [ ] Sensitive headers are marked sensitive; query strings are not logged raw.
- [ ] Log volume is controlled: no per-item `info!`, no logs for successful health checks.
- [ ] Every request has a request id (and trace id, if OTel is used) on its span.
- [ ] Liveness checks nothing external; readiness checks dependencies with a timeout and fails during shutdown.
- [ ] Health responses reveal no internal details.
