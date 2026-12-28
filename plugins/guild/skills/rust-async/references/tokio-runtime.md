# tokio runtime, tasks and Send

**Contents**

- 1. Cargo features
- 2. Starting the runtime
- 3. Spawning tasks
- 4. Blocking work
- 5. Send, Sync and "future is not Send"
- 6. async fn in traits
- 7. Async closures
- 8. Fairness and long loops
- Checklist

Versions checked December 2026: tokio 1.55.0 (MSRV 1.85; 1.95 with the `parking_lot` feature), Rust 1.101.0. Check the
project's `Cargo.lock` before using anything marked with a version below.

## 1. Cargo features

tokio ships almost everything behind features. Turn on only what the crate uses.

```toml
# Application (binary) Cargo.toml
[dependencies]
tokio = { version = "1.54", features = ["rt-multi-thread", "macros", "net", "time", "signal", "sync"] }
```

```toml
# Library Cargo.toml: no runtime flavor, only the pieces it calls
[dependencies]
tokio = { version = "1.54", features = ["sync", "time"] }
```

| Feature | Gives you |
|---|---|
| `rt` | Current-thread runtime, `spawn`, `spawn_blocking`, `JoinSet` |
| `rt-multi-thread` | The work-stealing multi-thread runtime |
| `macros` | `#[tokio::main]`, `#[tokio::test]`, `select!`, `join!` |
| `net`, `fs`, `io-util`, `io-std`, `process` | Async networking, files, I/O helpers, stdin/stdout, child processes |
| `time` | `sleep`, `timeout`, `interval` |
| `sync` | Channels, `Mutex`, `RwLock`, `Semaphore`, `Notify`, `OnceCell` |
| `signal` | `ctrl_c`, Unix signals |
| `test-util` | Paused time in tests (see `guild:rust-testing`) |
| `full` | All stable features except `parking_lot` since 1.55. Fine for apps, avoid in libraries |
| `parking_lot` | Uses `parking_lot` inside tokio. Not in `full` since 1.55; needs Rust 1.95 |

**Upgrading to 1.55 ([release](https://github.com/tokio-rs/tokio/releases/tag/tokio-1.55.0)).** A project that relied on `full` to get `parking_lot` must now ask for it, if it still wants it and builds with Rust 1.95 or newer:

```toml
tokio = { version = "1.55", features = ["full", "parking_lot"] }
```

`tokio::io::simplex` is deprecated. Use `tokio_util::io::simplex::new` (`tokio-util` 0.7.20), which returns `(Sender, Receiver)`, that is **writer first**; the old function returned `(ReadHalf, WriteHalf)`, reader first:

```rust
// before
let (reader, writer) = tokio::io::simplex(1024);
// after
let (writer, reader) = tokio_util::io::simplex::new(1024);
```

Do:
- Use `full` in a binary if the project already does. Do not "tidy" it unless asked.
- Keep library feature lists minimal so users are not forced into extra code.

Don't:
- Enable `rt-multi-thread` in a library.
- Use `tokio_unstable` APIs (task builder, some metrics, `LocalRuntime`) unless the project
  already sets `--cfg tokio_unstable`.

## 2. Starting the runtime

The default: the attribute macro on `main`.

```rust
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    run().await
}
```

Flavors:

```rust
// One thread. Good for CLIs and small tools with little parallel work.
#[tokio::main(flavor = "current_thread")]
async fn main() { /* ... */
}

// Fixed worker count. Default is one worker per CPU core.
#[tokio::main(flavor = "multi_thread", worker_threads = 4)]
async fn main() { /* ... */
}
```

When you need control (thread names, stack size, blocking pool size), build it by hand:

```rust
fn main() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(4)
        .max_blocking_threads(64)
        .thread_name("app-worker")
        .enable_all() // turn on the I/O and time drivers
        .build()?;

    runtime.block_on(run())
}
```

Forgetting `.enable_all()` (or `.enable_io()` / `.enable_time()`) causes a panic the first
time you use a socket or a timer.

Which flavor:

| Situation | Flavor |
|---|---|
| HTTP service, many concurrent connections | `multi_thread` (default) |
| CLI that makes a few requests | `current_thread` |
| Tests | `current_thread` (the `#[tokio::test]` default) |
| Code that uses `block_in_place` | must be `multi_thread` |

Sync code that needs to call async code once (for example a CLI subcommand in a mostly
sync program) can build a `current_thread` runtime and `block_on` it. Never do this inside
code that is already running on a runtime: `block_on` there panics.

Getting a handle to the current runtime from sync code that runs on a runtime thread:

```rust
let handle = tokio::runtime::Handle::current(); // panics if no runtime is active
handle.spawn(async { /* ... */ });
```

Use `Handle::try_current()` when "no runtime" is a valid case.

**Libraries never start a runtime.** Expose `async fn` and let the application choose.

## 3. Spawning tasks

`tokio::spawn` runs a future as an independent task. It needs the future to be
`Send + 'static`, because the task can move between threads and can outlive the caller.

```rust
use std::sync::Arc;

let state = Arc::new(AppState::new());
let handle = tokio::spawn({
    let state = Arc::clone(&state);
    async move { state.refresh().await }
});

match handle.await {
    Ok(result) => result?,
    Err(e) if e.is_panic() => tracing::error!("refresh task panicked"),
    Err(e) => tracing::warn!(error = %e, "refresh task cancelled"),
}
```

Facts to remember:

- Dropping a `JoinHandle` does **not** cancel the task. It detaches it.
- `handle.abort()` cancels it at its next `.await` point. The handle then returns a
  `JoinError` where `is_cancelled()` is true.
- A panic inside a task does not crash the process. It shows up only as a `JoinError`
  when someone awaits the handle. An ignored handle means a silent failure.
- Spawning is cheap (a small allocation), but not free. Do not spawn per item for tiny
  work; just `.await` it, or use `join!`.

Do:
- Spawn when work must run concurrently with the caller or outlive the current request.
- Put groups of tasks in a `JoinSet` (see `concurrency-patterns.md`).
- Attach a tracing span: `tokio::spawn(fut.instrument(span))` (see `guild:rust-observability`).

Don't:
- `tokio::spawn` just to call one async function and immediately await it.
- Fire and forget. Somebody must own every handle.

## 4. Blocking work

A tokio worker runs many tasks by switching at each `.await`. Code that does not reach an
`.await` for a long time (a blocking syscall, a tight CPU loop) stops every other task on
that worker. Rough rule: more than about 100 microseconds without an `.await` is blocking.

| Kind of work | Tool |
|---|---|
| Blocking I/O or a blocking library (sync DB driver, `std::fs`, compression of a file) | `tokio::task::spawn_blocking` |
| Short CPU work (parse a small JSON body) | Just do it inline |
| Heavy CPU work (hashing many files, image processing) | `rayon`, bridged with a oneshot channel |
| Long-running blocking loop that never ends | `std::thread::spawn` with a channel |
| Must block inside an existing async fn, multi-thread runtime only | `tokio::task::block_in_place` (rare) |

```rust
use anyhow::Context;

async fn load_config(path: std::path::PathBuf) -> anyhow::Result<Config> {
    let text = tokio::task::spawn_blocking(move || std::fs::read_to_string(&path))
        .await
        .context("config loader task failed")??;
    Ok(toml::from_str(&text)?)
}
```

`spawn_blocking` facts:

- Runs on a separate pool (default up to 512 threads, set with `max_blocking_threads`).
- Cannot be aborted once started. `abort()` only stops it if it has not started yet.
  For a long blocking loop, check an `Arc<AtomicBool>` or `CancellationToken::is_cancelled()`
  inside the loop.
- The runtime waits for blocking tasks on shutdown. A stuck blocking task can hang exit;
  use `Runtime::shutdown_timeout` when you build the runtime yourself.
- `tokio::fs` uses `spawn_blocking` under the hood. For many small file operations, one
  `spawn_blocking` that does them all in sync code is faster than many `tokio::fs` calls.

The blocking pool is sized for I/O waits, not for CPU. Do not send thousands of CPU jobs to
it; use rayon (see `concurrency-patterns.md`).

## 5. Send, Sync and "future is not Send"

A future is `Send` only if everything it holds across an `.await` is `Send`. The compiler
error usually points at the value that lives across the await.

Common causes and fixes:

```rust
// Bad: std MutexGuard is not Send and lives across the await.
async fn bump(counter: &std::sync::Mutex<u64>, db: &Db) {
    let mut n = counter.lock().unwrap();
    *n += 1;
    db.save(*n).await; // guard still alive here
}

// Good: drop the guard before awaiting.
async fn bump(counter: &std::sync::Mutex<u64>, db: &Db) {
    let n = {
        let mut n = counter.lock().unwrap();
        *n += 1;
        *n
    }; // guard dropped here
    db.save(n).await;
}
```

| Not `Send` | Use instead |
|---|---|
| `Rc<T>` | `Arc<T>` |
| `RefCell<T>` borrow across await | `std::sync::Mutex<T>` (short) or restructure |
| `std::sync::MutexGuard` across await | drop before await, or `tokio::sync::Mutex` |
| `Box<dyn Error>` | `Box<dyn Error + Send + Sync>` or `anyhow::Error` |
| `Box<dyn Trait>` | `Box<dyn Trait + Send + Sync>` |

A field that is `Send` but not `Sync`, only ever used through `&mut`, can go in
`std::sync::SyncView` (Rust 1.101+). The wrapper is `Sync`, so no lock is needed
([docs](https://doc.rust-lang.org/stable/std/sync/struct.SyncView.html)).

Calling `drop(guard)` before the await is not enough: the compiler still treats the guard as
live across the await, and the future stays not `Send`. A block scope `{ ... }` is the fix.

`'static` errors on `spawn` mean the future borrows something from the caller. Move owned
data in: clone an `Arc`, clone a `String`, or pass ownership.

### Non-Send work: `LocalSet`

For a `!Send` future you cannot change (rare in services), run it on a `LocalSet`:

```rust
let local = tokio::task::LocalSet::new();
local
    .run_until(async {
        tokio::task::spawn_local(async { /* may use Rc */ })
            .await
            .unwrap();
    })
    .await;
```

Prefer making the code `Send`. `LocalSet` ties the work to one thread.

## 6. async fn in traits

Stable since Rust 1.75. Use it instead of the `async-trait` crate for generic (static)
dispatch.

```rust
trait UserStore {
    async fn get(&self, id: UserId) -> Result<User, StoreError>;
}
```

This plain form is fine for a trait used only inside your crate. On a `pub` trait, rustc
warns (`async_fn_in_trait`), and `-D warnings` turns that into an error.

The catch: callers cannot tell whether the returned future is `Send`. Generic code that
spawns it fails to compile. For a public trait that will be used with `tokio::spawn`,
declare the `Send` bound by writing the return type out. Implementors can still write
`async fn`.

```rust
use std::future::Future;

pub trait UserStore: Send + Sync {
    fn get(&self, id: UserId) -> impl Future<Output = Result<User, StoreError>> + Send;
}

impl UserStore for PgUserStore {
    async fn get(&self, id: UserId) -> Result<User, StoreError> {
        // ...
    }
}

// Compiles because the trait promises a `Send` future. The caller owns the handle.
fn spawn_lookup<S: UserStore + 'static>(
    store: std::sync::Arc<S>,
    id: UserId,
) -> tokio::task::JoinHandle<Result<User, StoreError>> {
    tokio::spawn(async move { store.get(id).await })
}
```

The `trait-variant` crate (0.1.3) can generate the `Send` version from one definition, if
the project already uses it. Return type notation (`S::get(..): Send`) is not stable as of
this check; do not use it.

### `dyn Trait` with async methods

Traits with `async fn` or `-> impl Future` are not dyn compatible: you cannot make
`Box<dyn UserStore>` or `Arc<dyn UserStore>`. Options, best first:

1. Use generics (`S: UserStore`) or an enum of the concrete types.
2. Return a boxed future by hand:

```rust
use std::{future::Future, pin::Pin};

pub type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub trait Notifier: Send + Sync {
    fn notify<'a>(&'a self, msg: &'a str) -> BoxFuture<'a, anyhow::Result<()>>;
}

impl Notifier for SlackNotifier {
    fn notify<'a>(&'a self, msg: &'a str) -> BoxFuture<'a, anyhow::Result<()>> {
        Box::pin(async move { self.post(msg).await })
    }
}
```

   `futures::future::BoxFuture` is the same type if `futures` is already a dependency.
3. Use `#[async_trait::async_trait]` (0.1.92) when the project already depends on it.
   It does the boxing for you. See `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages) for when it is still needed.

## 7. Async closures

Stable since Rust 1.85: `async || { ... }` and the `AsyncFn`, `AsyncFnMut`, `AsyncFnOnce`
traits. Prefer them over `F: Fn() -> Fut, Fut: Future` when the MSRV allows.

```rust
async fn with_retry<T, E>(attempts: u32, op: impl AsyncFn() -> Result<T, E>) -> Result<T, E> {
    let mut last = op().await;
    for _ in 1..attempts {
        if last.is_ok() {
            break;
        }
        last = op().await;
    }
    last
}
```

Note: you cannot yet add a `Send` bound to the future an `AsyncFn` returns. If the result
must be spawned, use the older `F: Fn() -> Fut, Fut: Future + Send` form.

## 8. Fairness and long loops

tokio gives each task a budget and makes tokio resources return `Pending` when it runs
out, so one busy task cannot starve others forever. Your own CPU loops do not get this.
In a long async loop that may not hit a real `.await`, yield now and then:

```rust
for (i, item) in items.iter().enumerate() {
    process(item);
    if i % 1024 == 0 {
        tokio::task::yield_now().await;
    }
}
```

If the loop is pure CPU work, move it to `spawn_blocking` or rayon instead.

## Checklist

- [ ] tokio features match what the crate uses; libraries do not enable `rt-multi-thread`.
- [ ] Only the binary starts a runtime; no `block_on` inside async code.
- [ ] Every `JoinHandle` is awaited, aborted, or held by a `JoinSet` / `TaskTracker`.
- [ ] Blocking I/O goes through `spawn_blocking`; heavy CPU work goes to rayon.
- [ ] Long blocking loops check a cancellation flag.
- [ ] No `Rc`, `RefCell` borrow or `std::sync::MutexGuard` lives across `.await`.
- [ ] Errors that cross tasks are `Send + Sync`.
- [ ] Public async traits that will be spawned declare `+ Send` on the returned future.
- [ ] No `tokio_unstable` APIs unless the project already opts in.
