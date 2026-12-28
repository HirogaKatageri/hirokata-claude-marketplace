# Setting up `tracing-subscriber`

**Contents**

- Features to enable
- The registry and layers
- One init, in `main`
- `EnvFilter` and `RUST_LOG`
- Text, pretty or JSON output
- Different filters per layer
- Changing the level at runtime
- Subscribers in tests
- Common mistakes
- Checklist

Spans and events do nothing until a **subscriber** collects them. This file shows how to
build one in `main`, how filtering works, and how to get logs in tests. Targets
`tracing-subscriber` 0.3.24 (December 2026). Check the project's `Cargo.lock` and its
existing init code first; if one exists, extend it instead of writing a second one.

## Features to enable

```toml
[dependencies]
tracing = "0.1"
tracing-subscriber = { version = "0.3", features = ["env-filter", "json"] }
```

- `env-filter` gives you `EnvFilter` (the `RUST_LOG` syntax). Not on by default.
- `json` gives you `.json()` output. Not on by default.
- Default features already include `fmt` (text output), `ansi` (colours) and `tracing-log`
  (forwards events from crates that still use the `log` crate).

## The registry and layers

The modern shape is a **registry** with **layers** stacked on it. Each layer does one job:
filter, print, export to OpenTelemetry. This is more flexible than
`tracing_subscriber::fmt::init()`, which only prints.

```rust
use tracing_subscriber::{EnvFilter, fmt, layer::SubscriberExt, util::SubscriberInitExt};

fn init_tracing() {
    let filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"));

    tracing_subscriber::registry()
        .with(filter)
        .with(fmt::layer())
        .init();
}
```

- `SubscriberExt` gives `.with(layer)`. `SubscriberInitExt` gives `.init()` and
  `.try_init()`.
- `.init()` sets the global default subscriber, and also installs the `log` bridge so
  `log::info!` from dependencies shows up. It **panics** if a global subscriber is already
  set. Use `.try_init()` where a second call is possible (tests, libraries of helpers).

## One init, in `main`

Call the init function exactly once, as the first thing in `main`, before anything that
might log (config loading, database connection).

```rust
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    init_tracing();
    let config = load_config()?; // already traced
    run(config).await
}
```

Rules:
- Only binaries install a subscriber. Libraries never do.
- Do not call `init` in a `lazy`/`OnceLock` helper that many modules touch. Hidden global
  setup is hard to test and easy to call twice.
- If the init can fail (for example, OpenTelemetry exporter setup), return a `Result` from
  the init function and let `main` report it with `eprintln!`, since logging is not ready yet.

## `EnvFilter` and `RUST_LOG`

`EnvFilter` reads directives from the `RUST_LOG` environment variable.

| `RUST_LOG` value | Meaning |
|---|---|
| `info` | `INFO` and above for every crate. |
| `warn,my_service=debug` | `WARN` for everything, `DEBUG` for `my_service`. |
| `info,sqlx=warn,hyper=warn` | Quiet down noisy dependencies. |
| `my_service::db=trace` | Very detailed for one module only. |
| `info,[http_request]=debug` | `DEBUG` inside spans named `http_request`. |
| `info,[{user_id=42}]=trace` | `TRACE` inside spans whose field `user_id` is 42. Handy, but slow; avoid in production. |

The crate name in a directive uses underscores (`my_service`), even if `Cargo.toml` uses a
dash (`my-service`).

Give a sensible default when `RUST_LOG` is not set. Two ways:

```rust
use tracing_subscriber::{EnvFilter, filter::LevelFilter};

// 1. Fallback string when RUST_LOG is missing or invalid.
let filter = EnvFilter::try_from_default_env()
    .unwrap_or_else(|_| EnvFilter::new("info,my_service=debug"));

// 2. Builder: a default directive, plus RUST_LOG on top. Invalid parts are skipped.
let filter = EnvFilter::builder()
    .with_default_directive(LevelFilter::INFO.into())
    .from_env_lossy();
```

If the project reads its own config (for example a `log_level` setting or a `--verbose`
flag on a CLI), build the filter from that value with `EnvFilter::try_new(value)?` and fail
early on a bad value. For CLI verbosity flags, see `guild:rust-cli`.

## Text, pretty or JSON output

| Format | Use it for |
|---|---|
| `fmt::layer()` (compact text, the default) | Local development, CLIs. |
| `fmt::layer().pretty()` | Reading spans while debugging locally. Multi-line; never in production. |
| `fmt::layer().json()` | Production services. Log platforms parse JSON lines without regexes. |

A common pattern: JSON when an environment variable says so, text otherwise. An `Option` of
a layer is itself a layer (`None` does nothing), which avoids two different subscriber types:

```rust
use tracing_subscriber::{EnvFilter, fmt, layer::SubscriberExt, util::SubscriberInitExt};

pub fn init_tracing(json: bool) {
    let filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"));

    let json_layer = json.then(|| {
        fmt::layer()
            .json()
            .flatten_event(true) // event fields at the top level, not under "fields"
            .with_current_span(true) // include the current span and its fields
            .with_span_list(false) // skip the full parent list to keep lines short
    });
    let text_layer = (!json).then(fmt::layer);

    tracing_subscriber::registry()
        .with(filter)
        .with(json_layer)
        .with(text_layer)
        .init();
}
```

Other useful options on `fmt::layer()`:
- `.with_target(false)` hides the module path.
- `.with_ansi(false)` turns off colour codes (for files, or when stdout is not a terminal).
- `.with_writer(std::io::stderr)` sends logs to standard error. **CLIs must log to stderr**
  so that stdout stays clean for program output (see `guild:rust-cli`).
- `.with_span_events(FmtSpan::CLOSE)` prints one line when each span closes, with its
  duration. Good for quick local timing; too noisy for production.

## Different filters per layer

The filter added with `.with(filter)` at the registry level applies to every layer. When
layers need different levels (for example, `debug` to OpenTelemetry but `info` to stdout),
attach a filter to the layer itself with `Layer::with_filter`:

```rust
use tracing_subscriber::{
    EnvFilter, Layer, fmt, layer::SubscriberExt, util::SubscriberInitExt,
};

let stdout = fmt::layer().with_filter(EnvFilter::new("info"));
let debug_file = fmt::layer()
    .with_ansi(false)
    .with_writer(std::sync::Mutex::new(std::fs::File::create("debug.log")?))
    .with_filter(EnvFilter::new("debug"));

tracing_subscriber::registry()
    .with(stdout)
    .with(debug_file)
    .init();
```

Note the import of the `Layer` trait; `with_filter` is a trait method.

For files with rotation and a non-blocking writer, `tracing-appender` (0.2.6) exists. The rolling
appender constructors such as `rolling::daily` panic if the log directory or file cannot be
created; use `RollingFileAppender::builder()` and `build()` to get a `Result`
([changelog](https://github.com/tokio-rs/tracing/blob/main/tracing-appender/CHANGELOG.md)). Keep the
`WorkerGuard` it returns alive until the end of `main`, or the last lines are lost. In
containers, prefer stdout and let the platform collect logs.

## Changing the level at runtime

`tracing_subscriber::reload::Layer::new(filter)` returns a layer and a `Handle`. Calling
`handle.modify(|f| *f = EnvFilter::new("debug"))` changes the level without a restart. Only
add this when the plan asks for it; it adds an admin surface that must be protected.

## Subscribers in tests

Tests run in parallel threads and a global subscriber can only be set once. Options:

1. **See logs while a test runs.** Set a subscriber that writes through the test harness's
   capture, and ignore the error if another test set it first:

   ```rust
   fn init_test_tracing() {
       let _ = tracing_subscriber::fmt()
           .with_env_filter("debug")
           .with_test_writer() // output is captured per test; shown on failure or --nocapture
           .try_init();
   }

   #[test]
   fn parses() {
       init_test_tracing();
       // ...
   }
   ```

2. **Scope a subscriber to one test** without touching the global one:

   ```rust
   #[test]
   fn scoped() {
       let subscriber = tracing_subscriber::fmt().with_test_writer().finish();
       tracing::subscriber::with_default(subscriber, || {
           // only code on this thread, inside this closure, uses it
       });
   }
   ```

   For async tests, use `let _guard = tracing::subscriber::set_default(subscriber);` at the
   top of the test. It covers the current thread only, so it works with the default
   single-threaded `#[tokio::test]` runtime but not with spawned work on other threads.

3. **Assert on log output.** If the project already uses `tracing-test` (0.2.6), its
   `#[traced_test]` attribute installs a subscriber and gives a `logs_contain("...")` helper.
   Do not add it only for one test; testing behaviour is usually better than testing log
   lines. See `guild:rust-testing`.

## Common mistakes

- Two `init()` calls (one in `main`, one in a helper): the second panics.
- Forgetting `features = ["env-filter"]`: `EnvFilter` does not exist and the error is confusing.
- Logging to stdout from a CLI whose output is piped into another program.
- `RUST_LOG=my-service=debug` with a dash: matches nothing. Use `my_service`.
- Using `.pretty()` in production: multi-line output breaks log collection.
- Turning on `trace` globally in production: huge volume and possible personal data from
  dependencies. Raise levels per module instead.

## Checklist

- [ ] Exactly one subscriber init, at the top of `main`; libraries install none.
- [ ] `EnvFilter` honours `RUST_LOG` and has a sensible default (`info` plus your crate).
- [ ] Noisy dependencies (`hyper`, `h2`, `tower`, `sqlx`, `reqwest`) are capped where needed.
- [ ] Production output is JSON (one line per event); local output is readable text.
- [ ] CLI programs write logs to stderr, not stdout.
- [ ] Tests use `try_init` or a scoped subscriber, never `init`.
- [ ] Any non-blocking writer guard lives until `main` returns.
