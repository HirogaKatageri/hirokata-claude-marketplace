# Cancellation, timeouts and graceful shutdown

**Contents**

- 1. How cancellation works in Rust
- 2. Cancellation safety
- 3. Timeouts
- 4. CancellationToken
- 5. TaskTracker
- 6. Signals
- 7. Graceful shutdown, end to end
- 8. Drop and async cleanup
- Checklist

Versions checked December 2026: tokio 1.54.1, tokio-util 0.7.20. `CancellationToken`
comes from `tokio-util` with default features. `TaskTracker` also needs the `rt` feature:
`tokio-util = { version = "0.7", features = ["rt"] }`. Check the project's `Cargo.lock`.

## 1. How cancellation works in Rust

A future does nothing unless polled. **Cancelling a future means dropping it.** It stops at
whatever `.await` it was paused on, and its locals are dropped. No code after that point
runs. This happens when:

- a `select!` branch loses,
- `timeout` expires,
- a `JoinHandle` is aborted, or a `JoinSet` is dropped,
- the HTTP server drops a request handler because the client disconnected,
- the runtime shuts down.

So every `.await` is a point where your function may stop forever. Design for it.

## 2. Cancellation safety

A future is **cancellation safe** if dropping it before it completes loses nothing: you can
create a new one and carry on. It matters most in a `select!` inside a loop, where the
losing branch is dropped and re-created every turn.

| Operation | Cancellation safe? | Note |
|---|---|---|
| `mpsc::Receiver::recv`, `recv_many` | Yes | No message is lost |
| `broadcast::Receiver::recv` | Yes | |
| `watch::Receiver::changed` | Yes | |
| `oneshot::Receiver` (awaiting it) | Yes | Await `&mut rx` to keep it |
| `mpsc::Sender::send` | Partly | Nothing is sent, but the value you passed is dropped. Use `reserve()` first |
| `TcpListener::accept` | Yes | |
| `AsyncReadExt::read`, `AsyncWriteExt::write` | Yes | Single call |
| `AsyncReadExt::read_exact`, `read_to_end`, `read_to_string` | No | Bytes already read are lost |
| `AsyncWriteExt::write_all` | No | You cannot tell how much was written |
| `AsyncBufReadExt::read_line` | No | Partial line lost; use `lines()` and `next_line()`, which is safe |
| `tokio::sync::Mutex::lock`, `RwLock::read/write`, `Semaphore::acquire` | No (fairness) | Nothing breaks, but the task loses its place in the queue |
| `tokio::time::sleep` | Yes | |
| `CancellationToken::cancelled` | Yes | |
| `JoinSet::join_next` | Yes | |
| `tokio_stream::StreamExt::next` | Yes | |
| Your own `async fn` that does two writes | Usually no | Can stop between them |

The tokio docs list cancellation safety on each method under "Cancel safety". Read it when
unsure.

### Fix: create the future once, poll it by reference

```rust
use tokio::io::AsyncReadExt;

let mut buf = [0u8; 1024];
let read = reader.read_exact(&mut buf); // not cancel safe
tokio::pin!(read); // or: let mut read = std::pin::pin!(read);

loop {
    tokio::select! {
        res = &mut read => { res?; break; }
        Some(msg) = control_rx.recv() => handle_control(msg),
    }
}
```

### Fix: keep the value when sending

```rust
tokio::select! {
    permit = tx.reserve() => permit?.send(value), // value only moves once a slot exists
    _ = token.cancelled() => return Ok(()),
}
```

### Fix: make state changes atomic

If an `async fn` must update two things, do the awaits first and the state change last, or
do the whole step in a spawned task (spawned tasks are not cancelled when the caller is):

```rust
// The caller (say, an HTTP handler) can be dropped any time.
// This write finishes even if the client hangs up.
let handle = tokio::spawn(async move { repo.transfer(from, to, amount).await });
handle.await??;
```

Database transactions protect you too: a dropped `sqlx` transaction rolls back.

## 3. Timeouts

Every call that waits on something outside the process needs a deadline.

```rust
use std::time::Duration;
use tokio::time::timeout;

match timeout(Duration::from_secs(3), fetch_profile(id)).await {
    Ok(Ok(profile)) => Ok(profile),
    Ok(Err(e)) => Err(e),
    Err(_elapsed) => Err(AppError::UpstreamTimeout),
}
```

- `timeout` drops the inner future on expiry, so the cancellation rules above apply.
- For a whole operation with several steps, use one deadline, not a timeout per step:

```rust
let deadline = tokio::time::Instant::now() + Duration::from_secs(10);
let a = tokio::time::timeout_at(deadline, step_one()).await??;
let b = tokio::time::timeout_at(deadline, step_two(a)).await??;
```

- Prefer the library's own timeout when it has one (`reqwest::ClientBuilder::timeout`,
  `sqlx` pool `acquire_timeout`, tower `TimeoutLayer`). See `guild:rust-backend`.
- A timeout does not stop `spawn_blocking` or rayon work. It only stops waiting for it.

### Intervals

```rust
let mut tick = tokio::time::interval(Duration::from_secs(30));
tick.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Delay);
loop {
    tick.tick().await; // the first tick completes at once
    run_job().await;
}
```

The default `Burst` fires missed ticks back to back after a slow run. `Delay` or `Skip` is
usually what a background job wants.

### Retries

Retry only idempotent operations, with a cap and backoff with jitter, inside an overall
deadline. Never retry in a tight loop without a sleep.

## 4. CancellationToken

`tokio_util::sync::CancellationToken` is a cheap, cloneable "please stop" signal. One
place calls `cancel()`; every task awaiting `cancelled()` wakes.

```rust
use tokio_util::sync::CancellationToken;

let token = CancellationToken::new();

let worker = tokio::spawn({
    let token = token.clone();
    async move {
        loop {
            tokio::select! {
                biased; // check shutdown first
                _ = token.cancelled() => break,
                Some(job) = rx.recv() => process(job).await,
                else => break, // channel closed
            }
        }
        tracing::info!("worker stopped");
    }
});

token.cancel();
worker.await?;
```

Shorter form when the loop just waits on one thing (tokio-util 0.7.12+):

```rust
while let Some(Some(job)) = token.run_until_cancelled(rx.recv()).await {
    process(job).await; // finishes the current job; only the wait is cancelled
}
```

Other parts of the API:

- `child_token()`: cancelled when the parent is, but cancelling the child does not cancel
  the parent. Give each subsystem or each connection a child.
- `is_cancelled()`: a cheap check for sync code, such as a `spawn_blocking` loop.
- `drop_guard()`: cancels the token when the guard is dropped. Ties "this scope ended" to
  "stop the helpers".
- `cancelled_owned()`: an owned future for when you need `'static`.

Do:
- Pass the token into constructors (`Worker::new(token.child_token(), ...)`), not through
  a global.
- Let a task finish its current unit of work, then exit at a clean point.

Don't:
- Use `JoinHandle::abort` as the normal stop path. It can stop a task halfway through a
  write. Keep it as the fallback after a deadline.
- Use a `watch<bool>` or `broadcast` for shutdown in new code if `tokio-util` is available.
  Follow the project if it already does.

## 5. TaskTracker

`tokio_util::task::TaskTracker` waits for a group of tasks to finish **without** collecting
their results and without aborting them on drop. Use it for long-lived, detached-style
tasks such as per-connection handlers. Pair it with a token.

```rust
use tokio_util::{sync::CancellationToken, task::TaskTracker};

let tracker = TaskTracker::new();
let token = CancellationToken::new();

loop {
    tokio::select! {
        _ = token.cancelled() => break,
        accepted = listener.accept() => {
            let (stream, _addr) = accepted?;
            let conn_token = token.child_token();
            tracker.spawn(async move { serve_conn(stream, conn_token).await });
        }
    }
}

tracker.close(); // no more tasks will be added
tracker.wait().await; // waits for every spawned task
```

`wait()` only returns after `close()` has been called. Forgetting `close()` hangs forever.

`JoinSet` or `TaskTracker`?

| | `JoinSet` | `TaskTracker` |
|---|---|---|
| Collects results | Yes | No |
| Drop aborts tasks | Yes | No |
| Memory for finished tasks | Held until joined | Freed at once |
| Best for | One operation's sub-tasks | Server connections, background jobs |

## 6. Signals

```rust
async fn shutdown_signal() {
    let ctrl_c = async {
        tokio::signal::ctrl_c()
            .await
            .expect("failed to listen for Ctrl+C");
    };

    #[cfg(unix)]
    let terminate = async {
        tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())
            .expect("failed to listen for SIGTERM")
            .recv()
            .await;
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
}
```

- Containers and orchestrators (Docker, Kubernetes, Railway, systemd) send SIGTERM, then
  SIGKILL after a grace period (often 10 to 30 seconds). Handle SIGTERM, not just Ctrl+C.
- Set your drain deadline shorter than the platform's grace period.
- Install the signal listener early, before slow startup work.
- A second Ctrl+C should force exit. One way: after the first signal, spawn a task that
  waits for `ctrl_c()` again and calls `std::process::exit(130)`.

## 7. Graceful shutdown, end to end

The order:

1. **Signal received.** Cancel the root token.
2. **Stop intake.** Stop accepting connections, stop pulling from queues. For axum, pass
   the token to `axum::serve(...).with_graceful_shutdown(...)` (see `guild:rust-backend`).
3. **Drain.** Let in-flight work finish, bounded by a deadline.
4. **Force.** After the deadline, abort what is left and log it.
5. **Flush.** Close DB pools, flush buffered writers, shut down telemetry exporters (see
   `guild:rust-observability`).
6. **Exit** with a code that reflects what happened.

```rust
use std::time::Duration;
use tokio_util::{sync::CancellationToken, task::TaskTracker};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let token = CancellationToken::new();
    let tracker = TaskTracker::new();

    tracker.spawn(run_queue_consumer(token.child_token()));
    tracker.spawn(run_http_server(token.child_token()));

    shutdown_signal().await;
    tracing::info!("shutdown requested");
    token.cancel();
    tracker.close();

    if tokio::time::timeout(Duration::from_secs(20), tracker.wait())
        .await
        .is_err()
    {
        tracing::warn!("tasks did not stop within 20s; exiting anyway");
    }

    flush_telemetry();
    Ok(())
}
```

When a background task fails, the whole service may need to stop. Watch the tasks too, so
a crash in one triggers shutdown of the rest:

```rust
let mut set = tokio::task::JoinSet::new();
set.spawn(run_queue_consumer(token.child_token()));
set.spawn(run_http_server(token.child_token()));

tokio::select! {
    _ = shutdown_signal() => tracing::info!("signal received"),
    Some(res) = set.join_next() => tracing::error!(?res, "a subsystem exited early"),
}
token.cancel();

let drain = async { while set.join_next().await.is_some() {} };
if tokio::time::timeout(Duration::from_secs(20), drain)
    .await
    .is_err()
{
    set.abort_all(); // set is dropped at the end of main, which also aborts
}
```

For CLIs: on Ctrl+C, clean up temp files and exit with code 130. Cancel in-progress
network work through the token rather than leaving it to the runtime drop.

## 8. Drop and async cleanup

`Drop` cannot be async. If a type needs async cleanup (send a "goodbye" message, flush a
buffer over the network), give it an explicit `async fn close(self)` and call it on the
shutdown path. Use `Drop` only for a best-effort sync fallback, such as logging that
`close` was never called, or `token.cancel()` through a `drop_guard`.

## Checklist

- [ ] Every future in a looping `select!` is cancellation safe, or pinned outside the loop.
- [ ] `mpsc` sends inside `select!` use `reserve()`; multi-step state changes are atomic
      or spawned.
- [ ] All outbound calls have a timeout or a shared deadline.
- [ ] Intervals set a `MissedTickBehavior` on purpose.
- [ ] One root `CancellationToken`; subsystems get child tokens passed in.
- [ ] Long-lived tasks are tracked (`TaskTracker` or `JoinSet`) and drained on shutdown.
- [ ] `tracker.close()` is called before `tracker.wait()`.
- [ ] SIGTERM and Ctrl+C both start shutdown; the drain deadline is shorter than the
      platform's grace period.
- [ ] Telemetry and buffers are flushed before exit.
- [ ] Shutdown was tried for real: start the program, send SIGTERM, watch it stop cleanly.
