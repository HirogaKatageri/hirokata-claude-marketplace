---
name: rust-async
description: >
  Rust async reference for the guild's developer-rust agent, loaded on demand when the
  work touches async code. Covers the tokio runtime, spawning tasks, Send and 'static
  bounds, blocking work (spawn_blocking, rayon), async fn in traits, channels (mpsc,
  oneshot, broadcast, watch), sync primitives (Mutex, RwLock, Semaphore, Notify),
  structured concurrency (JoinSet, TaskTracker), select!, cancellation safety, timeouts,
  CancellationToken and graceful shutdown. Trigger phrases include "tokio", "async rust",
  "spawn a task", "spawn_blocking", "future is not Send", "tokio::select", "JoinSet",
  "mpsc channel", "tokio Mutex", "Semaphore", "rate limit concurrency", "cancellation
  safety", "timeout", "CancellationToken", "graceful shutdown", "SIGTERM", "rayon".
user-invocable: false
---

# Rust Async (tokio)

How to write async Rust that does not block, does not leak tasks, and shuts down cleanly.

## Supported versions

Latest checked (December 2026):

| Item | Version | Notes |
|---|---|---|
| Rust stable | 1.101.0 | Edition 2024 needs Rust 1.85+ |
| `tokio` | 1.55.0 | MSRV (minimum supported Rust version) 1.85 since tokio 1.54; 1.95 if you enable the `parking_lot` feature (1.55+) |
| `tokio` LTS (long term support) | 1.51.x (to March 2027), 1.53.x (to September 2027) | Both have MSRV 1.71 |
| `tokio-util` | 0.7.20 | `CancellationToken`, `TaskTracker` |
| `tokio-stream` | 0.1.19 | `StreamExt`, wrappers for receivers |
| `futures` | 0.3.34 | `join_all`, `buffer_unordered`, `StreamExt` |
| `rayon` | 1.12.0 | CPU-bound data parallelism |
| `async-trait` | 0.1.92 | Only when you need `dyn Trait` with async methods |

Version gates that matter:

- `async fn` in traits and `-> impl Trait` in traits: Rust 1.75+.
- Async closures (`async || {}`) and the `AsyncFn*` traits: Rust 1.85+.
- tokio 1.55+: `#[cfg(...)]` on a `select!` branch, `RwLock::blocking_read_owned` / `blocking_write_owned`, `SetOnce::get_mut`, `Interval::deadline`, `TcpListener::take_error`.
- tokio 1.55+: `full` no longer enables `parking_lot`, and `tokio::io::simplex` is deprecated.
- `JoinSet`: tokio 1.21+. `JoinSet::join_all`: tokio 1.40+.
- `CancellationToken::run_until_cancelled`: tokio-util 0.7.12+. `run_until_cancelled_owned`: 0.7.14+. `TaskTracker`: 0.7.10+.
- Return type notation (`T::method(..): Send`) was still unstable when checked. Do not use it.

**The project always wins.** Before writing code:

1. Read `Cargo.toml` (tokio features, which runtime flavor), `Cargo.lock` (exact versions),
   `rust-toolchain.toml` and `rust-version` (MSRV).
2. Use only APIs the installed versions have. A project pinned to `tokio = "~1.51"` is on
   an LTS line; do not use 1.54 APIs there.
3. Follow the patterns already in the codebase (its shutdown code, its channel style, its
   error type). If it uses `async-std` or `smol`, follow it; this skill is tokio-first.
4. Never add, upgrade or swap crates unless the plan asks.

`unsafe` is forbidden. Nothing in async Rust needs it: pin with `std::pin::pin!` or
`Box::pin`, share with `Arc`, mutate with a lock or a channel.

## The rules that matter most

1. **Never block a runtime worker thread.** No `std::thread::sleep`, no blocking file or
   network calls, no long CPU loops inside `async fn`. Use `tokio::time::sleep`, the
   `tokio::fs` / `tokio::net` types, `spawn_blocking` for blocking calls, and `rayon` for
   heavy CPU work. A blocked worker stalls every task queued on it.
2. **Every spawned task has an owner.** Keep the `JoinHandle`, or spawn into a `JoinSet`
   or `TaskTracker`. A detached `tokio::spawn` hides panics and outlives shutdown.
3. **Bound everything.** Use bounded `mpsc::channel(n)`, a `Semaphore` to cap concurrent
   work, and `timeout` on every network call. Unbounded queues turn slow consumers into
   memory growth.
4. **Do not hold a lock across `.await`.** Copy what you need out of the guard, drop it,
   then await. If you truly must hold it across an await, use `tokio::sync::Mutex`.
5. **Prefer `std::sync::Mutex` for short, sync critical sections.** It is faster than
   `tokio::sync::Mutex`. The tokio docs say the same.
6. **Know which futures are cancellation safe** before you put them in `select!` in a loop.
   A future dropped mid-way can lose data (`read_exact`, `write_all`, `Mutex::lock` queue
   position).
7. **Cancel cooperatively.** Pass a `CancellationToken` down, race work against
   `token.cancelled()`, and let tasks finish their current unit of work. Use
   `JoinHandle::abort` only as a last resort.
8. **Shut down in order.** Stop accepting new work, signal cancellation, drain in-flight
   tasks with a deadline, flush (logs, telemetry, buffered writers), then exit.
9. **Spawned futures must be `Send + 'static`.** Move owned data in (`Arc`, clones). Do not
   keep `Rc`, `RefCell` borrows or a `std::sync::MutexGuard` alive across an `.await`.
10. **Use `Box<dyn Error + Send + Sync>` or `anyhow::Error`** for errors that cross tasks.
    A plain `Box<dyn Error>` is not `Send`.

## Most common mistakes

| Mistake | Fix |
|---|---|
| `std::thread::sleep` in async code | `tokio::time::sleep(dur).await` |
| `reqwest::blocking` or `std::fs::read` in a handler | async client, `tokio::fs`, or `spawn_blocking` |
| Calling `Runtime::block_on` from inside async code (panics) | just `.await`; or `Handle::current()` from sync code that is not on a worker |
| `std::sync::MutexGuard` held across `.await` ("future is not Send") | scope the guard in a block so it drops before the await |
| `tokio::spawn` result ignored | keep the handle, or use `JoinSet` / `TaskTracker` |
| `mpsc::unbounded_channel` for a work queue | `mpsc::channel(capacity)` and handle backpressure |
| `select!` in a loop re-creating a non-cancel-safe future | create the future once outside the loop and poll `&mut fut` |
| `tokio::time::timeout` missing on outbound calls | wrap the call, or set the client's own timeout |
| `#[tokio::main]` inside a library | libraries take a runtime from the caller; never start one |
| Expecting `abort()` to stop `spawn_blocking` work | blocking tasks cannot be aborted; check a flag or token inside the loop |
| `join_all` over 10,000 futures at once | `JoinSet` + `Semaphore`, or `stream::iter(..).buffer_unordered(n)` |
| Exiting `main` while tasks still write | drain with `JoinSet::join_next` / `TaskTracker::wait` before returning |

## Quick shapes

Spawn and join:

```rust
let handle = tokio::spawn(async move { work(id).await });
let value = handle.await?; // JoinError if the task panicked or was aborted
```

Blocking call:

```rust
let hash = tokio::task::spawn_blocking(move || bcrypt_hash(&password)).await??;
```

Timeout:

```rust
let resp = tokio::time::timeout(Duration::from_secs(5), client.get(url).send()).await??;
```

Cancellable loop:

```rust
while let Some(job) = token.run_until_cancelled(rx.recv()).await.flatten() {
    handle(job).await;
}
```

## Where this skill stops

- Error types, ownership and trait design in general: see `guild:rust-core`.
- axum's `with_graceful_shutdown`, tower timeouts, HTTP clients: see `guild:rust-backend`.
- `#[tokio::test]`, paused time, `loom` for concurrency tests, benchmarks: see `guild:rust-testing`.
- `tracing` spans across tasks (`Instrument`), flushing telemetry at exit: see `guild:rust-observability`.
- Lint setup (`clippy::await_holding_lock`), deprecated crates: see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).

## Reference files

Read the file that matches the work. Do not read them all up front.

| File | Read it when |
|---|---|
| `references/tokio-runtime.md` | Setting up `main` or a runtime, picking a flavor or features, spawning tasks, `spawn_blocking` vs `block_in_place`, "future is not Send" errors, `LocalSet`, async fn in traits, `dyn` async traits, async closures |
| `references/concurrency-patterns.md` | Choosing a channel, choosing `std` vs tokio `Mutex`, `RwLock`, `Semaphore`, `Notify`, `OnceCell`, `JoinSet`, `join!` / `try_join!`, `select!`, bounded fan-out, actor pattern, mixing in `rayon` for CPU work |
| `references/cancellation-and-shutdown.md` | Anything in `select!` loops, cancellation safety tables, timeouts and deadlines, retries, `CancellationToken`, `TaskTracker`, signal handling (Ctrl+C, SIGTERM), draining tasks on shutdown |

## Before saying done

- [ ] No blocking calls on runtime threads (search for `std::thread::sleep`, `std::fs`, `blocking`).
- [ ] Every spawned task is owned and joined, or tracked and drained on shutdown.
- [ ] Channels are bounded, concurrency is capped, network calls have timeouts.
- [ ] No lock guard lives across an `.await`.
- [ ] Futures used in `select!` loops are cancellation safe, or pinned outside the loop.
- [ ] Shutdown was tested: Ctrl+C or SIGTERM stops the process within the deadline.
- [ ] `cargo clippy --all-targets` is clean, including `await_holding_lock`.
