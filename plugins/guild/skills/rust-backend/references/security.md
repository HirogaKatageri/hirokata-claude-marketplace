# Security for Rust Services

**Contents**

- No unsafe
- Input validation
- Injection
- Authentication
- Authorization
- Rate limits
- Error messages that do not leak
- Secrets and logs
- Outgoing requests to user-supplied URLs (SSRF)
- Response headers
- Dependency risks
- Checklist

Rust removes memory bugs. It does not remove logic bugs: missing auth checks, injection,
leaky errors, unbounded input. This file covers those. Latest checked (December 2026):
validator 0.21.0, garde 0.23.0, tower_governor 0.8.0, jsonwebtoken 12.0.0, argon2 0.6.0,
subtle 2.6.1, tower-http 0.7.1. Use the crates the project already has; check
`Cargo.lock` before following any API below.

## No unsafe

The service crate should start with `#![forbid(unsafe_code)]`, or the workspace sets
`unsafe_code = "forbid"` under `[workspace.lints.rust]`. Nothing in a web service needs
`unsafe`. Note that `std::env::set_var` is `unsafe` in edition 2024: pass values through
config instead. Lint setup is in `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).

## Input validation

### Parse, don't validate

Turn raw input into types that cannot hold bad values, at the edge. After that, the rest of
the code does not need to check again.

```rust
#[derive(Debug, Clone)]
pub struct Email(String);

impl TryFrom<String> for Email {
    type Error = AppError;
    fn try_from(s: String) -> Result<Self, Self::Error> {
        let s = s.trim().to_lowercase();
        if s.len() > 254 || !s.contains('@') || s.starts_with('@') || s.ends_with('@') {
            return Err(AppError::Validation("invalid email".into()));
        }
        Ok(Self(s))
    }
}
```

With serde, `#[serde(try_from = "String")]` on the newtype makes `Json<T>` reject bad
values during deserialization. Newtypes and type-driven design are covered in
`guild:rust-core`.

### Validation crates

If the project uses one, follow it:

```rust
use validator::Validate;

#[derive(serde::Deserialize, Validate)]
pub struct CreateUser {
    #[validate(email, length(max = 254))]
    pub email: String,
    #[validate(length(min = 1, max = 100))]
    pub display_name: String,
}

// in the handler, before any work:
input
    .validate()
    .map_err(|e| AppError::Validation(e.to_string()))?;
```

`garde` is similar (`#[garde(...)]` attributes). Its `validate()` signature changed across
versions (older ones take a context argument); check the installed version.

### Limits on everything

- Body size: `DefaultBodyLimit` and `RequestBodyLimitLayer` (see `middleware.md`).
- String lengths: every free-text field has a maximum.
- Collections: cap the number of items in arrays and in `limit` query parameters.
- Pagination: default page size, maximum page size, and cursor-based paging for large
  tables.
- Uploads: check the declared content type and the real content; store outside the web
  root with a generated name, never the client's file name.
- Header read timeout and request timeout, so slow clients cannot hold connections.

## Injection

- **SQL**: only `query!` macros or `.bind()` / `push_bind()`. Column and table names come
  from a fixed list in code. In sqlx 0.9, every `AssertSqlSafe(...)` must be reviewed: it
  marks SQL built at run time. See `data-and-persistence.md`.
- **Shell**: use `std::process::Command::new(prog).arg(x)`; never pass user input to
  `sh -c`.
- **Paths**: reject `..`, absolute paths and odd characters in user-given file names. Join
  onto a base directory, then check the result with `canonicalize()` and `starts_with(base)`.
- **HTML**: a JSON API does not render HTML. If the service does render, use a template
  engine that escapes by default.

## Authentication

Authentication answers "who is calling". Do it in one place: an extractor or middleware
(see `axum-services.md` and `middleware.md`).

- **Passwords**: hash with Argon2id (`argon2` crate) using the `PasswordHasher` /
  `PasswordVerifier` traits and a random salt per password. argon2 0.6 renamed its
  `simple` feature to `password-hash`; check the installed version's docs. Never store or
  log a plain password; never compare hashes with `==` yourself, use `verify_password`.
- **Hashing is slow on purpose.** Run it in `tokio::task::spawn_blocking` so it does not
  block the runtime (see `guild:rust-async`).
- **JWT** (JSON Web Token) with `jsonwebtoken`: pin the expected algorithm in `Validation`,
  and check `exp`, `iss` and `aud`. Never accept `alg: none`, never decode without
  verifying. Version 10+ needs a crypto provider feature; 11 and 12 had breaking changes,
  so follow the installed version's docs.
- **API keys**: store only a hash (SHA-256 is fine for long random keys). Compare with a
  constant-time function so timing does not reveal how many bytes matched:

```rust
use subtle::ConstantTimeEq;

fn keys_match(given: &[u8], stored: &[u8]) -> bool {
    given.ct_eq(stored).into()
}
```

- **axum-extra cookie jars** (0.12.7): when the request has several cookies with the same
  name, `CookieJar`, `SignedCookieJar` and `PrivateCookieJar` keep the first one, which is
  the most specific path. `remove` on a signed or private jar now also unsets a cookie that
  failed verification or decryption, for example after a key change
  ([changelog](https://github.com/tokio-rs/axum/blob/axum-extra-v0.12.7/axum-extra/CHANGELOG.md)).
- **Sessions and cookies**: `HttpOnly`, `Secure`, `SameSite=Lax` or `Strict`. For
  cookie-based auth, add CSRF protection (cross-site request forgery). tower-http 0.7 has
  `CsrfLayer` (feature `csrf`), which checks `Sec-Fetch-Site` and `Origin`.
- **Login errors are the same** for "no such user" and "wrong password", and take similar
  time.

## Authorization

Authorization answers "may this caller do this to this record". It is the most common
security bug in APIs.

- **Check ownership on every record access.** Fetching `/invoices/{id}` must confirm the
  invoice belongs to the caller's account. Missing this lets one user read another's data
  by changing the id (called IDOR: insecure direct object reference).
- Put the check in the query itself where you can, so it cannot be forgotten:

```rust
let invoice = sqlx::query_as!(
    Invoice,
    "SELECT id, account_id, total_cents FROM invoices WHERE id = $1 AND account_id = $2",
    invoice_id,
    user.account_id
)
.fetch_optional(&state.db)
.await?
.ok_or(AppError::NotFound)?;
```

- Return 404, not 403, when revealing that a record exists would itself leak information.
- **Deny by default.** A new route is private unless it is explicitly public. Group public
  routes in one router and protected ones in another with `route_layer`.
- Role checks belong in a function such as `user.require(Permission::ManageUsers)?`, not in
  scattered string comparisons.
- Never trust ids, roles or prices sent by the client. Read them from the session and the
  database.

## Rate limits

Protect login, sign-up, password reset, and expensive endpoints.

```rust
use std::net::SocketAddr;
use tower_governor::{GovernorLayer, governor::GovernorConfigBuilder};

let governor = GovernorConfigBuilder::default()
    .per_second(2) // one token back every 2 seconds
    .burst_size(5)
    .finish()
    .expect("valid rate limit config");

let auth_routes = Router::new()
    .route("/login", post(login))
    .layer(GovernorLayer::new(governor));

// The default key is the peer IP, so the server must expose it:
axum::serve(
    listener,
    app.into_make_service_with_connect_info::<SocketAddr>(),
)
.await?;
```

- This is the tower_governor 0.8 API. Older versions build the layer differently
  (`GovernorLayer { config: Arc::new(conf) }`); check the installed version.
- The limiter keeps state per key. Run its `retain_recent()` cleanup on a timer (see the
  crate docs) or memory grows.
- Behind a proxy, the peer IP is the proxy. `SmartIpKeyExtractor` reads
  `X-Forwarded-For` and similar headers, which **clients can forge**. Use it only when the
  proxy overwrites those headers.
- In-process limits are per instance. For a shared limit across instances, use the
  gateway's limiter or a shared store (for example Redis) the project already runs.
- Also limit per account (not only per IP) for login attempts.

## Error messages that do not leak

- Client gets: a status code, a short fixed message, and a request id.
- Logs get: the full error chain, with the same request id.
- Never send: database errors, SQL, stack traces, file paths, upstream responses, internal
  host names, or library error text for 500s.
- Keep `Debug` output of request data out of responses: rejection messages from your own
  validation are fine; `format!("{err:?}")` is not.
- Map every error in one `IntoResponse` impl (see `axum-services.md`) so a new error type
  cannot leak by accident.

## Secrets and logs

- Secrets live in `SecretString` (see `configuration-and-clients.md`).
- Mark `Authorization`, `Cookie` and `Set-Cookie` as sensitive with
  `SetSensitiveRequestHeadersLayer` / `SetSensitiveResponseHeadersLayer`.
- Do not log request or response bodies by default; they hold personal data. What never to
  log is in `guild:rust-observability`.

## Outgoing requests to user-supplied URLs (SSRF)

Server-side request forgery (SSRF) is when a user makes your server call an address it
should not, such as a cloud metadata endpoint or an internal admin service.

- Prefer an allowlist of hosts.
- Otherwise resolve the host, and reject loopback, private, link-local and
  unique-local addresses (`IpAddr::is_loopback`, `Ipv4Addr::is_private`,
  `Ipv4Addr::is_link_local`, and the IPv6 equivalents) before connecting.
- Disable redirects for these calls (`redirect(reqwest::redirect::Policy::none())`), or a
  safe URL can redirect to an internal one.
- Use a separate client with short timeouts and a response size cap.

## Response headers

For services that browsers reach, add basic headers with `SetResponseHeaderLayer`:

```rust
use axum::http::{HeaderValue, header};
use tower_http::set_header::SetResponseHeaderLayer;

let nosniff = SetResponseHeaderLayer::if_not_present(
    header::X_CONTENT_TYPE_OPTIONS,
    HeaderValue::from_static("nosniff"),
);
```

Also consider `Strict-Transport-Security` (when served only over HTTPS),
`X-Frame-Options: DENY` and `Cache-Control: no-store` on responses with personal data.

## Dependency risks

- Run `cargo audit` or `cargo deny check` in CI to catch crates with known advisories
  (RustSec), banned licenses and duplicate versions. Setup is in
  `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).
- Before adding a crate: is it maintained, widely used, and does it pull in many new
  dependencies? Prefer the crates already in `Cargo.lock`.
- Enable only the features you use (`default-features = false` where it matters); every
  feature is more code to trust.
- Build scripts and proc macros run code at build time. Treat a new one as code you
  execute.
- Keep `Cargo.lock` committed for services, so builds are reproducible.

## Checklist

- [ ] `unsafe_code` is forbidden for the crate or workspace.
- [ ] Every input has a type or validation rule and a size limit.
- [ ] No user input reaches SQL text, shell commands or file paths unchecked.
- [ ] Every protected route sits behind the auth extractor or `route_layer`.
- [ ] Every record access checks that the caller owns or may see the record.
- [ ] Login and other sensitive endpoints are rate limited per IP and per account.
- [ ] 500 responses show a generic message and a request id; details only in logs.
- [ ] Secrets are `SecretString`; sensitive headers are marked.
- [ ] Calls to user-supplied URLs block internal addresses and redirects.
- [ ] `cargo audit` / `cargo deny` pass.
