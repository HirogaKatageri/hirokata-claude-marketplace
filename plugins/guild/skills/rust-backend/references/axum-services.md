# axum Services

**Contents**

- Server startup
- Routing
- Handlers
- Extractors and their order
- State
- The error type
- JSON
- Health checks
- axum 0.7 vs 0.8
- Do / Don't
- Checklist

Routing, handlers, extractors, state, errors and JSON in axum 0.8 (latest checked: axum
0.8.9, December 2026). Notes for axum 0.7 are at the end. Check `Cargo.lock` first and use
the API of the installed version.

## Server startup

Build the router in a function so tests can call it without a socket.

```rust
use axum::{Router, routing::get};
use tokio::net::TcpListener;

pub fn app(state: AppState) -> Router {
    Router::new()
        .route("/health/live", get(live))
        .route("/health/ready", get(ready))
        .nest("/api/v1", api_routes())
        .with_state(state)
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let config = Config::load()?;
    let state = AppState::new(&config).await?;
    let listener = TcpListener::bind(config.listen_addr).await?;
    tracing::info!(addr = %listener.local_addr()?, "listening");
    axum::serve(listener, app(state))
        .with_graceful_shutdown(shutdown_signal())
        .await?;
    Ok(())
}
```

`shutdown_signal()` waits for Ctrl+C or SIGTERM. See `guild:rust-async` for the full
graceful shutdown pattern. If a layer needs the client address (rate limiting by IP), serve
with `app.into_make_service_with_connect_info::<std::net::SocketAddr>()`.

## Routing

```rust
use axum::{Router, routing::get};

fn api_routes() -> Router<AppState> {
    Router::new()
        .route("/users", get(list_users).post(create_user))
        .route(
            "/users/{id}",
            get(get_user).patch(update_user).delete(delete_user),
        )
        .route("/files/{*path}", get(get_file))
        .fallback(not_found)
}
```

- `Router<AppState>` means "this router still needs an `AppState`". Call `.with_state(state)`
  once, at the top. After that the type is `Router<()>`.
- `nest("/api/v1", r)` mounts a router under a prefix. `merge(r)` combines two routers at
  the same level.
- Chain methods on one `.route()` call (`get(..).post(..)`). Calling `.route()` twice with
  the same path panics at startup.
- `fallback` handles unmatched paths. `method_not_allowed_fallback` handles a matched path
  with the wrong method.

### Path syntax (axum 0.8)

| Pattern | Matches | Extract with |
|---|---|---|
| `/users/{id}` | one segment | `Path(id): Path<Uuid>` |
| `/orgs/{org}/users/{id}` | two segments | `Path((org, id)): Path<(String, Uuid)>` or a struct |
| `/files/{*path}` | the rest of the path | `Path(path): Path<String>` |
| `/{{literal}}` | the text `{literal}` | escaped braces |

The old `/:id` and `/*rest` syntax panics at startup on 0.8. That is on purpose, so you
cannot ship a silently broken route.

## Handlers

A handler is an `async fn` whose arguments are extractors and whose return type implements
`IntoResponse`.

```rust
use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use uuid::Uuid;

async fn get_user(
    State(state): State<AppState>,
    Path(id): Path<Uuid>,
) -> Result<Json<UserResponse>, AppError> {
    let user = state.users.find(id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(user.into()))
}

async fn create_user(
    State(state): State<AppState>,
    Json(input): Json<CreateUser>,
) -> Result<(StatusCode, Json<UserResponse>), AppError> {
    let user = state.users.create(input.try_into()?).await?;
    Ok((StatusCode::CREATED, Json(user.into())))
}
```

Keep handlers thin: extract, call a service function, map the result. Business rules live
in plain functions or service structs that do not know about HTTP. That keeps them easy to
test.

If a handler does not compile with a long trait error, add `#[axum::debug_handler]` (needs
the `macros` feature) to get a readable message. Remove it when fixed, or keep it; it only
changes error messages.

## Extractors and their order

axum runs extractors left to right. There are two kinds:

- **`FromRequestParts`** — reads only the head (method, URI, headers, extensions):
  `State`, `Path`, `Query`, `HeaderMap`, `Method`, `Uri`, `Extension`, `ConnectInfo`,
  your auth extractor. Any number, any order.
- **`FromRequest`** — consumes the body: `Json`, `Form`, `String`, `Bytes`, `Multipart`,
  `Request`. **At most one, and it must be the last argument.**

```rust
// Right: body extractor last
async fn update(
    State(s): State<AppState>,
    user: CurrentUser,
    Path(id): Path<Uuid>,
    Json(b): Json<Patch>,
) {
}

// Wrong: does not compile, Json is not last
// async fn update(Json(b): Json<Patch>, State(s): State<AppState>) {}
```

Put cheap checks first. An auth extractor before `Json` rejects an anonymous caller before
the body is read.

`Option<T>` and `Result<T, T::Rejection>` work as extractors when you need to handle a
missing or bad value yourself. In 0.8, `Option<Path<T>>` and `Option<Query<T>>` no longer
hide every error; they reject bad input and give `None` only when the value is absent.

### Custom extractor (axum 0.8)

The trait uses native `async fn`. Do not add `#[async_trait]` on 0.8.

```rust
use axum::{extract::FromRequestParts, http::request::Parts};

#[derive(Clone)]
pub struct CurrentUser {
    pub id: Uuid,
    pub role: Role,
}

impl<S> FromRequestParts<S> for CurrentUser
where
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        parts
            .extensions
            .get::<CurrentUser>()
            .cloned()
            .ok_or(AppError::Unauthorized)
    }
}
```

(`.cloned()` is why `CurrentUser` derives `Clone`. The auth middleware that puts it into the
extensions is in `middleware.md`.)

To read the app state inside an extractor, bound on `AppState: FromRef<S>` and call
`AppState::from_ref(state)`.

## State

```rust
use std::sync::Arc;

#[derive(Clone)]
pub struct AppState {
    pub db: sqlx::PgPool,      // already an Arc inside
    pub http: reqwest::Client, // already an Arc inside
    pub config: Arc<Config>,   // wrap plain data in Arc
}
```

- `State<T>` is checked at compile time. Prefer it over `Extension<T>`, which fails at run
  time if you forget the layer.
- Mutable shared data goes behind `Arc<tokio::sync::RwLock<_>>` or `Arc<std::sync::Mutex<_>>`.
  Use the std `Mutex` when you never hold it across `.await`. See `guild:rust-async`.
- Sub-state: derive `axum::extract::FromRef` on `AppState` (needs the `macros` feature) so
  a handler can take `State<PgPool>` directly.

## The error type

One enum per service, mapped to HTTP in one place.

```rust
use axum::{
    Json,
    http::StatusCode,
    response::{IntoResponse, Response},
};
use serde_json::json;

#[derive(Debug, thiserror::Error)]
pub enum AppError {
    #[error("not found")]
    NotFound,
    #[error("unauthorized")]
    Unauthorized,
    #[error("forbidden")]
    Forbidden,
    #[error("conflict: {0}")]
    Conflict(&'static str),
    #[error("invalid input: {0}")]
    Validation(String),
    #[error(transparent)]
    Database(#[from] sqlx::Error),
    #[error(transparent)]
    Other(#[from] anyhow::Error),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, message) = match &self {
            AppError::NotFound => (StatusCode::NOT_FOUND, "not found".to_owned()),
            AppError::Unauthorized => (StatusCode::UNAUTHORIZED, "unauthorized".to_owned()),
            AppError::Forbidden => (StatusCode::FORBIDDEN, "forbidden".to_owned()),
            AppError::Conflict(m) => (StatusCode::CONFLICT, (*m).to_owned()),
            AppError::Validation(m) => (StatusCode::UNPROCESSABLE_ENTITY, m.clone()),
            AppError::Database(sqlx::Error::RowNotFound) => {
                (StatusCode::NOT_FOUND, "not found".to_owned())
            }
            AppError::Database(_) | AppError::Other(_) => {
                // Full detail goes to the log, never to the client.
                tracing::error!(error = ?self, "internal error");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    "internal error".to_owned(),
                )
            }
        };
        (status, Json(json!({ "error": message }))).into_response()
    }
}
```

- `#[from]` lets handlers use `?` on `sqlx::Error` and `anyhow::Error`.
- Validation and conflict messages are written by you, so they are safe to show. Database
  and other errors are not.
- If the project uses RFC 9457 problem details (`application/problem+json`), keep that
  format; do not invent a second one.
- Mapping specific database errors (unique violation to 409) is in
  `data-and-persistence.md`.

## JSON

- `Json<T>` as an extractor needs `T: DeserializeOwned`; as a response, `T: Serialize`.
- It rejects a missing or wrong `Content-Type` (415), bad syntax (400) and a body that does
  not match `T` (422). Since 0.8.5 it also rejects trailing characters after the JSON.
- The default rejection body is plain text. To return your own error format, wrap it:

```rust
use axum::extract::FromRequest;

#[derive(FromRequest)]
#[from_request(via(axum::Json), rejection(AppError))]
pub struct AppJson<T>(pub T);

impl From<axum::extract::rejection::JsonRejection> for AppError {
    fn from(r: axum::extract::rejection::JsonRejection) -> Self {
        AppError::Validation(r.body_text())
    }
}
```

`body_text()` describes what was wrong with the JSON, not the server, so it is safe to
return. `axum-extra`'s `WithRejection<Json<T>, AppError>` does the same without a new type.

## Health checks

Two endpoints, two meanings:

```rust
async fn live() -> StatusCode {
    StatusCode::OK // the process is up; no dependencies checked
}

async fn ready(State(state): State<AppState>) -> StatusCode {
    match sqlx::query("SELECT 1").execute(&state.db).await {
        Ok(_) => StatusCode::OK,
        Err(e) => {
            tracing::warn!(error = %e, "readiness check failed");
            StatusCode::SERVICE_UNAVAILABLE
        }
    }
}
```

- Liveness never checks dependencies; if the database is down, restarting the service will
  not help.
- Readiness checks what the service needs to serve traffic, with a short timeout.
- Keep health routes outside auth and rate limits, and out of request logs if they are
  noisy. See `guild:rust-observability`.

## axum 0.7 vs 0.8

| Topic | 0.7 | 0.8 |
|---|---|---|
| Path params | `/:id`, `/*rest` | `/{id}`, `/{*rest}` (old syntax panics) |
| Custom extractors | `#[async_trait]` on the impl | native `async fn`, no macro |
| Optional extractors | `Option<T>` swallowed all errors | `OptionalFromRequestParts` / `OptionalFromRequest`; bad input is rejected |
| `Host` extractor | `axum::extract::Host` | moved to `axum_extra::extract::Host` |
| Handler bounds | `Send` | handlers and services must also be `Sync` |
| Tuple `Path` | extra params ignored | count must match exactly |
| `serve` | TCP only, `tcp_nodelay()` method | generic over listener; use `ListenerExt::tap_io` for socket options |
| WebSocket `Message` | `Vec<u8>`, `String` | `Bytes`, `Utf8Bytes` |

When upgrading (only when the plan asks): fix every route string, remove
`#[async_trait]` from extractor impls, check `Option<...>` extractors, and run the full test
suite. The compiler will not find route strings; search for `"/:` and `"/*`.

## Do / Don't

Do:
- Build the router in a function and test it with `tower::ServiceExt::oneshot`
  (see `guild:rust-testing`).
- Use typed extractors (`Path<Uuid>`, `Query<Pagination>`) so bad input is rejected early.
- Give `Query` structs defaults and caps (`limit` max 100).

Don't:
- Return `String` errors from handlers; use `AppError`.
- Read the body twice or put two body extractors in one handler.
- Use `Extension<T>` for app state when `State<T>` works.
- Spawn untracked tasks from handlers for work that must finish; see `guild:rust-async`.

## Checklist

- [ ] Route strings match the installed axum version's syntax.
- [ ] Each handler has at most one body extractor, and it is last.
- [ ] `AppState` derives `Clone` and holds the pool, client and config.
- [ ] Handlers return `Result<_, AppError>`; 500s are logged and return a generic message.
- [ ] JSON rejections use the service's error format.
- [ ] `/health/live` and `/health/ready` exist and are outside auth.
- [ ] The router is built in a function and covered by at least one `oneshot` test.
