# Instrumenting code with `tracing`

**Contents**

- Spans versus events
- Levels and when to use each
- Structured fields
- `#[instrument]`
- Recording errors
- Spans across `.await`
- Spawned tasks
- Span naming
- Performance
- Libraries versus applications
- Checklist

How to add spans and events to Rust code so that a person reading logs or traces at 3 a.m.
can tell what happened. Targets `tracing` 0.1.44 and `tracing-attributes` 0.1.31. Check
the project's `Cargo.lock` first; everything here has worked since `tracing` 0.1.37.

## Spans versus events

- An **event** is one moment: "the payment was declined". It is what most people call a log
  line. Create it with `info!`, `warn!`, `error!`, `debug!` or `trace!`.
- A **span** is a stretch of time with a start and an end: "handling request 42". Events
  that happen inside a span carry the span's fields, so you do not repeat the request id on
  every line. Spans nest, and the tree of spans becomes a distributed trace once you export
  it (see `opentelemetry.md`).

Rule of thumb: one span per unit of work (a request, a job, a message, a command run, a
call to another service). Events for the things that happen during that work.

```rust
use tracing::{info, info_span, warn};

fn import_file(path: &std::path::Path) -> anyhow::Result<usize> {
    let span = info_span!("import_file", path = %path.display(), rows = tracing::field::Empty);
    let _guard = span.enter(); // fine in sync code; never hold across .await

    let rows = parse(path)?;
    span.record("rows", rows.len());
    if rows.is_empty() {
        warn!("file had no rows");
    }
    info!(count = rows.len(), "import finished");
    Ok(rows.len())
}
fn parse(_: &std::path::Path) -> anyhow::Result<Vec<u8>> {
    Ok(vec![])
}
```

`span.record` only works for fields declared when the span was created. Declare a field you
will fill in later as `tracing::field::Empty`.

## Levels and when to use each

| Level | Use it for | Example |
|---|---|---|
| `error!` | Something failed and a person may need to act. The operation did not complete. | Database unreachable after retries; a background job gave up. |
| `warn!` | Something unexpected happened, but the program handled it. | Retrying a call; falling back to a default config; a client sent bad input that we rejected (only if it is unusual). |
| `info!` | The normal story of the program at a coarse grain. Production default. | Server started on port 8080; job finished; migration applied. |
| `debug!` | Detail that helps a developer debug one component. Off in production by default. | Cache miss for key; chosen query plan; parsed config values (without secrets). |
| `trace!` | Very fine detail, often inside loops. | Each row read; each byte frame. |

Do:
- Log an error **once**, where it is handled, not at every layer it passes through.
- Keep `info!` volume low enough that a busy service can afford it.
- Use `warn!` for client mistakes only when they hint at a bug or an attack. A normal 404 is
  not a warning.

Don't:
- Do not log and then return the same error. The caller will log it again. Add context
  with `anyhow::Context` or a `thiserror` variant instead (see `guild:rust-core`).
- Do not use `error!` for expected business outcomes such as "user not found".

## Structured fields

Fields are key/value pairs. They make logs searchable (`user_id = 42` instead of
"user 42 did X" in free text).

```rust
use tracing::info;

let order_id = 991_u64;
let total_cents = 4_250_i64;
let region = "eu-west";

info!(order_id, total_cents, region, "order placed"); // shorthand: name = variable
info!(order.id = order_id, "order placed"); // dotted names are fine
info!(status = %http::StatusCode::OK, "sent response"); // % uses Display
info!(items = ?vec![1, 2, 3], "cart contents"); // ? uses Debug
```

- `%value` records with `Display`. `?value` records with `Debug`. Without a sigil, the value
  must be a primitive (`bool`, integers, floats, `&str`) or implement `tracing::Value`.
- Put the human message last. Keep it a constant string; put the changing parts in fields.
  `info!(user_id, "login ok")`, not `info!("login ok for {user_id}")`. Constant messages
  group well in log search tools.
- Use the same field name for the same thing across the codebase: `user_id`, not
  `user_id` here and `uid` there. Where an OpenTelemetry semantic convention name exists
  (`http.request.method`, `http.response.status_code`, `url.path`, `db.system.name`), prefer it.
- Never put secrets or personal data in a field. See `logging-hygiene.md`.

## `#[instrument]`

`#[instrument]` wraps a function in a span named after the function. It works on `async fn`
too and handles `.await` correctly.

By default it records **every argument** with `Debug`. That is the main danger: it can leak
passwords and tokens, and it can print huge structs. Prefer `skip_all` and list the fields
you want.

```rust
use tracing::instrument;

#[derive(Debug)]
struct Db;
struct Credentials {
    username: String,
    password: String,
}

#[instrument(skip_all, fields(username = %creds.username, user_id = tracing::field::Empty))]
async fn login(db: &Db, creds: Credentials) -> Result<u64, LoginError> {
    let user_id = check(db, &creds).await?;
    tracing::Span::current().record("user_id", user_id);
    Ok(user_id)
}
#[derive(Debug, thiserror::Error)]
#[error("bad login")]
struct LoginError;
async fn check(_: &Db, _: &Credentials) -> Result<u64, LoginError> {
    Ok(1)
}
```

Useful arguments (all confirmed in `tracing-attributes` 0.1.31):

| Argument | What it does |
|---|---|
| `skip(a, b)` / `skip_all` | Do not record these arguments / any argument. |
| `fields(k = v, k2 = tracing::field::Empty)` | Add fields; `Empty` reserves a field for `record` later. |
| `level = "debug"` | Span level. Default is `INFO`. Use `debug` for small helper functions. |
| `name = "custom"` | Override the span name. |
| `err` / `err(Debug)` | Emit an `ERROR` event when the function returns `Err` (uses `Display`, or `Debug`). |
| `err(level = Level::WARN)` | Same, at another level. |
| `ret` / `ret(level = Level::DEBUG)` | Emit an event with the return value. Avoid for large or sensitive values. |
| `parent = None` | Start a new root span (for example, a background loop). |
| `follows_from = [cause]` | Link to a span that caused this one without nesting under it. |
| `target = "audit"` | Set the target used by filters. |

`err` and the "log once" rule: `err` logs at the function boundary. Use it on the function
that handles the error at the top (a request handler, a job runner), not on every helper.

## Recording errors

```rust
use tracing::error;

fn handle(result: Result<(), anyhow::Error>) {
    if let Err(err) = result {
        // `{:#}` on anyhow prints the whole chain on one line: "load config: open file: not found"
        error!(error = format!("{err:#}"), "request failed");
    }
}
```

- For any `E: std::error::Error + 'static`, you can record it directly:
  `error!(error = &err as &dyn std::error::Error, "...")`. Subscribers then see the error
  and its `source()` chain. The JSON formatter writes the top message only, so many teams
  prefer the `format!("{err:#}")` form for `anyhow` errors.
- Use the field name `error` consistently. Log tools and the OpenTelemetry layer look for it
  (`tracing-opentelemetry` turns error fields into span exception data).
- Do not log `{:?}` of an error that wraps a request or a config. `Debug` may print secrets.

## Spans across `.await`

`span.enter()` returns a guard that marks the span as current **on this thread**. In async
code the task can pause at `.await` and another task can run on the same thread while the
guard is still alive. The other task's events then land in the wrong span. Never hold an
`enter()` guard across `.await`.

Use one of these instead:

```rust
use tracing::{Instrument, info_span};

async fn work() {}

async fn caller() {
    // 1. #[instrument] on the async fn (best when you own the function).
    // 2. .instrument(span) on a future:
    work().instrument(info_span!("work", attempt = 1)).await;

    // 3. A block of async code:
    async {
        work().await;
        work().await;
    }
    .instrument(info_span!("batch"))
    .await;
}
```

`span.in_scope(|| ...)` is fine for a short synchronous closure.

## Spawned tasks

`tokio::spawn` starts a new task with **no** current span. The span context does not follow
automatically. Attach it yourself:

```rust
use tracing::{Instrument, info_span};

async fn process(id: u64) {}

fn start(id: u64) {
    // Child of whatever span is current where we spawn:
    tokio::spawn(process(id).in_current_span());

    // Or give the task its own named span:
    tokio::spawn(process(id).instrument(info_span!("process", id)));
}
```

- For `spawn_blocking`, capture the span and enter it inside the closure:
  ```rust
  let span = tracing::Span::current();
  tokio::task::spawn_blocking(move || {
      let _guard = span.enter(); // fine: blocking code has no .await
      // heavy work
  });
  ```
- For long-lived background loops, start a root span (`info_span!(parent: None, "cleanup_loop")`)
  so the loop does not attach itself to the request that happened to start it.
- For `rayon`, capture `Span::current()` and enter it in each closure in the same way. See
  `guild:rust-async` for when to use `spawn_blocking` versus rayon.

## Span naming

- Use a short, constant name: `"http_request"`, `"charge_card"`, `"db.query"`. Put ids in
  fields, not in the name. Many distinct names break trace search and grouping.
- To show a dynamic name in OpenTelemetry, set the special field `otel.name`
  (see `opentelemetry.md`).

## Performance

- Disabled events cost very little (a cached check). Do not wrap them in `if` checks.
- Arguments to a disabled event are not evaluated, but `format!` calls you write before the
  macro are. Pass values as fields instead of formatting them yourself.
- Avoid spans inside hot inner loops. One span per item in a 10-million-row loop is too many.
  Use a span for the batch and a counter metric for the items (see `metrics.md`).
- `trace!` and `debug!` can be removed at compile time with `tracing`'s
  `max_level_*` / `release_max_level_*` features. Only do this if the project already does,
  because it affects every crate in the build.

## Libraries versus applications

- **Libraries** depend on `tracing` only. They emit spans and events and never install a
  subscriber.
- **Applications** (the binary with `main`) install exactly one subscriber. See
  `subscriber-setup.md`.

## Checklist

- [ ] Each unit of work (request, job, message, command) has one span with its key ids as fields.
- [ ] `#[instrument]` uses `skip_all` or `skip(...)` for anything large or sensitive.
- [ ] No `span.enter()` guard is held across `.await`; futures use `.instrument()` or `#[instrument]`.
- [ ] Every `tokio::spawn` future is wrapped with `.instrument(...)` or `.in_current_span()`.
- [ ] Each error is logged once, where it is handled, with the field name `error`.
- [ ] Messages are constant strings; changing values are fields with consistent names.
- [ ] Levels follow the table: no `error!` for expected outcomes, `info!` volume is affordable.
- [ ] No secret, token or personal data appears in a field, span argument or `Debug` output.
