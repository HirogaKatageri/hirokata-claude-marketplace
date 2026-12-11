# Middleware: tower and tower-http

**Contents**

- tower-http features
- Layer order
- Tracing
- Timeouts
- Body size limits
- CORS
- Compression
- Request ids
- Auth middleware
- Concurrency and load shedding
- Catching panics
- Writing your own layer
- Checklist

Middleware wraps every request with shared behaviour: logging, timeouts, limits, CORS,
compression, auth. In axum, middleware is a tower `Layer`. Latest checked (December 2026):
tower 0.5.3, tower-http 0.7.1, axum 0.8.9. Check `Cargo.lock` and the enabled features
before using any layer below.

## tower-http features

Each layer sits behind a Cargo feature. A missing feature shows up as "could not find
`trace` in `tower_http`".

| Layer | Feature |
|---|---|
| `TraceLayer` | `trace` |
| `TimeoutLayer`, body timeouts | `timeout` |
| `CorsLayer` | `cors` |
| `CompressionLayer` | `compression-gzip`, `compression-br`, `compression-zstd`, ... |
| `RequestBodyLimitLayer` | `limit` |
| `SetRequestIdLayer`, `PropagateRequestIdLayer`, `MakeRequestUuid` | `request-id` |
| `SetSensitiveHeadersLayer` | `sensitive-headers` |
| `CatchPanicLayer` | `catch-panic` |
| `SetResponseHeaderLayer` | `set-header` |
| `CsrfLayer` (new in 0.7) | `csrf` |

### tower-http 0.6 to 0.7 breaking changes

Only matters if the project upgrades (and only when the plan asks):

- The empty `tokio` and `async-compression` features are gone. Remove them from
  `Cargo.toml`.
- Compression now answers `406 Not Acceptable` when the client rejects every encoding
  (`*;q=0`, `identity;q=0`) instead of sending uncompressed data.
- `SizeAbove` takes a `u64` instead of `u16`.
- `FollowRedirect` now forwards request extensions on same-origin redirects.
- gRPC classifier types are `#[non_exhaustive]`.

## Layer order

This is the most common source of confusion.

- `Router::layer(a).layer(b)`: **the last one added is the outermost**. A request passes
  `b`, then `a`, then the handler.
- `tower::ServiceBuilder::new().layer(a).layer(b)`: **top to bottom**. A request passes `a`,
  then `b`. This reads in request order, so prefer it for a stack of layers.

```rust
use axum::{
    Router,
    http::{StatusCode, header},
};
use std::time::Duration;
use tower::ServiceBuilder;
use tower_http::{
    compression::CompressionLayer,
    limit::RequestBodyLimitLayer,
    request_id::{MakeRequestUuid, PropagateRequestIdLayer, SetRequestIdLayer},
    sensitive_headers::SetSensitiveRequestHeadersLayer,
    timeout::TimeoutLayer,
    trace::TraceLayer,
};

pub fn with_middleware(router: Router) -> Router {
    router.layer(
        ServiceBuilder::new()
            // 1. Hide secrets before anything can log them.
            .layer(SetSensitiveRequestHeadersLayer::new([
                header::AUTHORIZATION,
                header::COOKIE,
            ]))
            // 2. Give every request an id, so the trace span can include it.
            .layer(SetRequestIdLayer::x_request_id(MakeRequestUuid))
            // 3. One span per request.
            .layer(TraceLayer::new_for_http())
            // 4. Copy the id onto the response.
            .layer(PropagateRequestIdLayer::x_request_id())
            // 5. Limits.
            .layer(TimeoutLayer::with_status_code(
                StatusCode::REQUEST_TIMEOUT,
                Duration::from_secs(30),
            ))
            .layer(RequestBodyLimitLayer::new(1024 * 1024))
            .layer(CompressionLayer::new()),
    )
}
```

`Router::layer` applies only to routes that exist when it is called. Add routes first, then
layers.

### `layer` vs `route_layer`

- `layer` wraps every route and the fallback. An auth layer here turns unknown paths into
  401 instead of 404.
- `route_layer` wraps only matched routes. Use it for auth on a group of routes:

```rust
let admin = Router::new()
    .route("/admin/users", get(list_all_users))
    .route_layer(axum::middleware::from_fn_with_state(
        state.clone(),
        require_admin,
    ));
```

## Tracing

`TraceLayer::new_for_http()` opens a span per request and logs the response status and
latency. To put the request id into the span:

```rust
use axum::http::Request;
use tower_http::trace::TraceLayer;

let trace = TraceLayer::new_for_http().make_span_with(|req: &Request<_>| {
    let request_id = req
        .headers()
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("-");
    tracing::info_span!(
        "http_request",
        method = %req.method(),
        path = %req.uri().path(),
        request_id,
    )
});
```

- Log `uri().path()`, not the full URI. Query strings often carry tokens or personal data.
- The request id layer must sit **outside** (before) the trace layer, or the header is not
  there yet.
- Subscriber setup, JSON output and OpenTelemetry are in `guild:rust-observability`.

## Timeouts

`tower_http::timeout::TimeoutLayer` turns a slow request into a response.

- tower-http 0.6.7 and later: `TimeoutLayer::with_status_code(status, duration)`.
  `TimeoutLayer::new(duration)` still exists but is deprecated; it returns 408.
- Older versions: only `TimeoutLayer::new(duration)`.
- Choose 503 or 504 if the timeout usually means a slow dependency; 408 says the client was
  slow.

Body timeouts (also `timeout` feature):

- `RequestBodyTimeoutLayer` — resets on every chunk. Catches stalled uploads.
- `RequestBodyDeadlineLayer` (0.7+) — caps the **total** upload time. Catches a client that
  sends one byte per second forever.

Do not use `tower::timeout::TimeoutLayer` directly on an axum router. It returns an error,
not a response, and needs `HandleErrorLayer` to compile. The tower-http one is simpler.

## Body size limits

axum's body extractors (`Json`, `Form`, `Bytes`, `String`) already cap bodies at **2 MB**
through `DefaultBodyLimit`.

```rust
use axum::extract::DefaultBodyLimit;

let uploads = Router::new()
    .route("/uploads", post(upload))
    .layer(DefaultBodyLimit::max(50 * 1024 * 1024)); // only this route
```

- `DefaultBodyLimit::max(n)` changes the limit for extractors; `DefaultBodyLimit::disable()`
  removes it. Only disable it when another limit is in place.
- `RequestBodyLimitLayer::new(n)` limits every body, including handlers that read the raw
  `Request`. It answers `413 Payload Too Large`.
- Use both: a small global `RequestBodyLimitLayer`, and larger `DefaultBodyLimit` only on
  routes that need it. If a route needs more than the global layer allows, put the large
  route in its own router without the global limit.

## CORS

Only needed when browsers on another origin call the service.

```rust
use axum::http::{HeaderValue, Method, header};
use tower_http::cors::{AllowOrigin, CorsLayer};

fn cors(allowed: &[String]) -> anyhow::Result<CorsLayer> {
    let origins = allowed
        .iter()
        .map(|o| o.parse::<HeaderValue>())
        .collect::<Result<Vec<_>, _>>()?;
    Ok(CorsLayer::new()
        .allow_origin(AllowOrigin::list(origins))
        .allow_methods([Method::GET, Method::POST, Method::PATCH, Method::DELETE])
        .allow_headers([header::AUTHORIZATION, header::CONTENT_TYPE])
        .allow_credentials(true)
        .max_age(std::time::Duration::from_secs(600)))
}
```

- Read allowed origins from config, not code.
- `allow_credentials(true)` with `Any` origin, methods or headers panics at run time. List
  them explicitly.
- `CorsLayer::permissive()` and `very_permissive()` are for local development only.
- CORS is not access control. It only tells browsers what they may read. The server must
  still authenticate every request.

## Compression

```rust
use tower_http::compression::{
    CompressionLayer,
    predicate::{DefaultPredicate, Predicate, SizeAbove},
};

let compression =
    CompressionLayer::new().compress_when(DefaultPredicate::new().and(SizeAbove::new(1024)));
```

- Enable only the algorithms you want through features (`compression-gzip`,
  `compression-br`, `compression-zstd`).
- `DefaultPredicate` already skips images, gRPC and server-sent events.
- Skip compression when a proxy in front already compresses.

## Request ids

```rust
let set_id = SetRequestIdLayer::x_request_id(MakeRequestUuid); // adds x-request-id if missing
let propagate_id = PropagateRequestIdLayer::x_request_id(); // copies it to the response
```

Both go in the `ServiceBuilder` shown above, with `SetRequestIdLayer` before `TraceLayer` so
the trace span can include the id.

- An incoming `x-request-id` is kept. If the service is public, a client can send any
  value; never trust it for security, and keep it out of anything but logs.
- Read it in a handler with `Extension<tower_http::request_id::RequestId>` or from the
  headers. Put it in 500 error bodies so users can quote it to support.
- Propagating ids to outgoing calls is in `guild:rust-observability`.

## Auth middleware

Two options. Pick the one the project already uses.

**Extractor** (see `axum-services.md`): each handler takes `CurrentUser`. Clear and
type-checked; a handler without it is visibly public.

**Middleware** with `axum::middleware::from_fn_with_state`: one check for a whole group,
then the user is placed in request extensions.

```rust
use axum::{
    extract::{Request, State},
    http::header,
    middleware::Next,
    response::Response,
};

pub async fn require_auth(
    State(state): State<AppState>,
    mut req: Request,
    next: Next,
) -> Result<Response, AppError> {
    let token = req
        .headers()
        .get(header::AUTHORIZATION)
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
        .ok_or(AppError::Unauthorized)?;

    let user = state
        .auth
        .verify(token)
        .await
        .map_err(|_| AppError::Unauthorized)?;
    req.extensions_mut().insert(user);
    Ok(next.run(req).await)
}
```

- The middleware function's extractors follow the same rule: `Request` is last, then
  `Next`.
- Combine both: middleware authenticates, the `CurrentUser` extractor reads the extension.
- Authorization (may this user touch this record?) still happens in the handler or service.
  See `security.md`.

## Concurrency and load shedding

Protect the service from more work than it can do.

```rust
use axum::{BoxError, error_handling::HandleErrorLayer, http::StatusCode};
use tower::ServiceBuilder;

let protect = ServiceBuilder::new()
    .layer(HandleErrorLayer::new(|_: BoxError| async {
        StatusCode::SERVICE_UNAVAILABLE
    }))
    .load_shed()
    .concurrency_limit(512);
```

- Needs tower features `util`, `limit` and `load-shed`.
- `load_shed` rejects at once when the limit is full, instead of queueing forever.
- tower layers that can fail need `HandleErrorLayer` above them to turn the error into a
  response.
- Per-client rate limits are in `security.md`.

## Catching panics

`CatchPanicLayer::new()` turns a panic in a handler into a 500 instead of dropping the
connection. It is a safety net; the fix is still to remove the panic.

## Writing your own layer

Prefer `axum::middleware::from_fn` / `from_fn_with_state` / `map_request` /
`map_response`. They are plain async functions. Write a full `tower::Layer` and
`tower::Service` only for reusable middleware shared across services; it needs
`poll_ready` handling and is easy to get wrong.

## Checklist

- [ ] Every layer's tower-http feature is enabled in `Cargo.toml`.
- [ ] Layer order is intentional: sensitive headers and request id before tracing.
- [ ] A request timeout, a body limit and a concurrency limit are present.
- [ ] `TimeoutLayer` uses the constructor of the installed tower-http version.
- [ ] CORS lists origins from config; no `permissive()` in production code.
- [ ] Auth layers on route groups use `route_layer`, so unknown paths still return 404.
- [ ] Traces log the path, not the full URI; `Authorization` and `Cookie` are marked sensitive.
