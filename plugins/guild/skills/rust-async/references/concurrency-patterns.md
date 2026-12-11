# Concurrency patterns

**Contents**

- 1. Pick the right tool
- 2. join! and try_join!
- 3. JoinSet
- 4. Channels
- 5. Mutex: std or tokio
- 6. RwLock and read-mostly data
- 7. Notify and OnceCell
- 8. Limiting concurrency
- 9. Actor pattern
- 10. select!
- 11. rayon for CPU-bound work
- Checklist

Versions checked December 2026: tokio 1.54.1, tokio-util 0.7.20, futures 0.3.34,
rayon 1.12.0, arc-swap 1.9.5, dashmap 6.2.1. Check the project's `Cargo.lock` first and use
what is already there.

## 1. Pick the right tool

| Need | Tool |
|---|---|
| Run a few futures at once, wait for all | `tokio::join!` / `tokio::try_join!` |
| Run N similar tasks, collect results as they finish | `tokio::task::JoinSet` |
| Cap how many run at the same time | `Semaphore`, or `buffer_unordered(n)` |
| Wait for whichever finishes first | `tokio::select!` |
| Send work from many producers to one consumer | `mpsc` |
| Reply to one request | `oneshot` |
| Every subscriber sees every event | `broadcast` |
| Share the latest value (config, state, shutdown flag) | `watch` |
| Shared mutable data, short updates | `std::sync::Mutex` in an `Arc` |
| Shared data where you must hold the lock across `.await` | `tokio::sync::Mutex` |
| Read-mostly data, rare swaps | `arc_swap::ArcSwap` or `RwLock` |
| Wake one waiting task without data | `tokio::sync::Notify` |
| Initialise once, async | `tokio::sync::OnceCell` |
| Heavy CPU work | `rayon` |

## 2. join! and try_join!

Runs futures concurrently on the **same task**. No spawn, no `'static` needed, borrows work.

```rust
let (user, orders) = tokio::try_join!(users.get(id), orders.for_user(id),)?; // returns the first error and drops the other future
```

Use `join!` when you want all results even if some fail. These run concurrently, not in
parallel: one slow CPU-bound branch blocks the others.

## 3. JoinSet

A set of spawned tasks owned by one value. Dropping the `JoinSet` aborts every task in it.
That makes it the default for structured concurrency.

```rust
use tokio::task::JoinSet;

async fn fetch_all(client: reqwest::Client, urls: Vec<String>) -> Vec<anyhow::Result<String>> {
    let mut set = JoinSet::new();
    for url in urls {
        let client = client.clone();
        set.spawn(async move {
            let body = client
                .get(&url)
                .send()
                .await?
                .error_for_status()?
                .text()
                .await?;
            anyhow::Ok(body)
        });
    }

    let mut out = Vec::new();
    while let Some(joined) = set.join_next().await {
        match joined {
            Ok(result) => out.push(result),
            Err(e) => out.push(Err(anyhow::anyhow!("task failed: {e}"))),
        }
    }
    out
}
```

Useful methods: `spawn`, `spawn_blocking`, `join_next` (results in finish order),
`join_next_with_id`, `abort_all`, `shutdown().await` (abort and wait), `len`, and
`join_all` (tokio 1.40+, panics if a task panicked, so prefer `join_next` in services).

Do:
- Use `JoinSet` when the tasks belong to one operation.
- Stop early on the first error by returning; the drop aborts the rest.

Don't:
- Spawn unlimited tasks into it. Combine with a `Semaphore` (section 8).

## 4. Channels

All tokio channels live in `tokio::sync`. Every one reports "the other side is gone":
treat that as a normal shutdown signal, not a panic.

### mpsc (many producers, one consumer)

```rust
use tokio::sync::mpsc;

let (tx, mut rx) = mpsc::channel::<Job>(1024); // bounded: send waits when full

tokio::spawn(async move {
    while let Some(job) = rx.recv().await {
        // None once every Sender is dropped
        process(job).await;
    }
});

if tx.send(job).await.is_err() {
    tracing::warn!("worker stopped; job dropped");
}
```

- Bounded `channel(n)` gives backpressure: slow consumers slow producers down.
- `try_send` fails fast with `TrySendError::Full`. Use it where waiting is wrong
  (for example, return HTTP 503 instead of queueing forever).
- `reserve().await` gets a slot first, then `permit.send(v)` cannot fail. This keeps the
  value if you are cancelled while waiting (see `cancellation-and-shutdown.md`).
- `unbounded_channel` only when the producer is sync code that must not wait and the rate
  is known to be small.
- `recv_many(&mut buf, limit)` drains a batch in one call.

### oneshot (one value, one time)

The usual way to get a reply back from another task or thread.

```rust
use tokio::sync::oneshot;

let (reply_tx, reply_rx) = oneshot::channel();
cmd_tx
    .send(Command::Get {
        key,
        reply: reply_tx,
    })
    .await?;
let value = reply_rx.await?; // RecvError if the sender was dropped
```

### broadcast (every receiver gets every message)

```rust
use tokio::sync::broadcast::{self, error::RecvError};

let (tx, _) = broadcast::channel::<Event>(256);
let mut rx = tx.subscribe();
loop {
    match rx.recv().await {
        Ok(event) => handle(event),
        Err(RecvError::Lagged(skipped)) => tracing::warn!(skipped, "subscriber fell behind"),
        Err(RecvError::Closed) => break,
    }
}
```

`T` must be `Clone`. Slow receivers lose old messages (`Lagged`); always handle it.

### watch (latest value only)

Good for config reloads and status flags. Receivers see only the newest value.

```rust
use tokio::sync::watch;

let (tx, mut rx) = watch::channel(Config::default());
tokio::spawn(async move {
    while rx.changed().await.is_ok() {
        let cfg = rx.borrow_and_update().clone(); // clone out; do not hold the borrow across await
        apply(cfg).await;
    }
});
tx.send_replace(new_config);
```

`rx.borrow()` holds a read lock. Never keep it across `.await`.

### Sync to async

A tokio `mpsc::Sender` has `blocking_send` and `Receiver` has `blocking_recv` for use from
plain threads (not from runtime threads). `crossbeam-channel` (0.5.17) is the choice for
sync-only code; do not use it inside async tasks because `recv` blocks.

## 5. Mutex: std or tokio

| | `std::sync::Mutex` | `tokio::sync::Mutex` |
|---|---|---|
| Lock | `lock()` blocks the thread briefly | `lock().await` yields |
| Hold across `.await` | No (guard not `Send`, and it would block) | Yes |
| Speed | Faster | Slower |
| Poisoning | Yes, `lock()` returns `Result` | No |

Default to `std::sync::Mutex` (or `parking_lot::Mutex` if the project uses it) for short
critical sections with no `.await` inside. Wrap the logic in methods so the guard can never
escape:

```rust
use std::{
    collections::HashMap,
    sync::{Arc, Mutex},
};

#[derive(Clone, Default)]
pub struct Sessions {
    inner: Arc<Mutex<HashMap<SessionId, Session>>>,
}

impl Sessions {
    pub fn insert(&self, id: SessionId, s: Session) {
        self.inner
            .lock()
            .expect("sessions lock poisoned")
            .insert(id, s);
    }

    pub fn get(&self, id: &SessionId) -> Option<Session> {
        self.inner
            .lock()
            .expect("sessions lock poisoned")
            .get(id)
            .cloned()
    }
}
```

Use `tokio::sync::Mutex` only when the guard must live across an await, for example a
shared connection that must not be used by two tasks at once. Often an actor (section 9)
is cleaner than that.

Poisoning: a poisoned lock means another thread panicked mid-update. `expect` with a clear
message is acceptable in applications; in libraries, decide deliberately and document it.

## 6. RwLock and read-mostly data

- `std::sync::RwLock` / `tokio::sync::RwLock` help only when reads are long or very
  frequent and writes are rare. For short sections a `Mutex` is often as fast.
- `tokio::sync::RwLock` is fair: a waiting writer blocks new readers. Holding a read guard
  and then asking for a write guard in the same task deadlocks.
- For config or routing tables that are swapped whole, `ArcSwap` gives lock-free reads:

```rust
use arc_swap::ArcSwap;
use std::sync::Arc;

let config = Arc::new(ArcSwap::from_pointee(Config::load()?));
let current = config.load(); // cheap snapshot
config.store(Arc::new(Config::load()?)); // replace
```

- For a concurrent map with many writers, `dashmap` (6.2.1) works, but never hold a
  `dashmap` reference across `.await`: it holds a shard lock.

## 7. Notify and OnceCell

```rust
use tokio::sync::OnceCell;

static CLIENT: OnceCell<ApiClient> = OnceCell::const_new();

async fn client() -> &'static ApiClient {
    CLIENT
        .get_or_init(|| async { ApiClient::connect().await })
        .await
}
```

Use `get_or_try_init` when init can fail. For sync init, use `std::sync::OnceLock` or
`LazyLock` (see `guild:rust-core`). `Notify::notify_one` / `notified().await` wakes a task
with no payload; prefer a channel when you also need data.

## 8. Limiting concurrency

### Semaphore

```rust
use std::sync::Arc;
use tokio::{sync::Semaphore, task::JoinSet};

let limit = Arc::new(Semaphore::new(16));
let mut set = JoinSet::new();

for item in items {
    let permit = Arc::clone(&limit).acquire_owned().await?; // waits when 16 are running
    set.spawn(async move {
        let _permit = permit; // released when the task ends
        process(item).await
    });
}
while let Some(res) = set.join_next().await {
    res??;
}
```

Acquire **before** spawning, so you never hold thousands of idle tasks in memory.
`acquire` returns an error only if the semaphore was closed with `close()`, which you can
use as a shutdown signal.

### buffer_unordered

For a stream of futures that do not need to be spawned:

```rust
use futures::stream::{self, StreamExt};

let results: Vec<_> = stream::iter(urls)
    .map(|url| fetch(&client, url))
    .buffer_unordered(16)
    .collect()
    .await;
```

Runs on the current task (concurrent, not parallel). Use `buffered(n)` to keep input order.

## 9. Actor pattern

One task owns the state; others talk to it through a channel. No locks, and the state can
hold non-`Sync` things.

```rust
use tokio::sync::{mpsc, oneshot};

enum Command {
    Get {
        key: String,
        reply: oneshot::Sender<Option<String>>,
    },
    Set {
        key: String,
        value: String,
    },
}

#[derive(Clone)]
pub struct CacheHandle {
    tx: mpsc::Sender<Command>,
}

impl CacheHandle {
    pub fn spawn() -> Self {
        let (tx, mut rx) = mpsc::channel(256);
        tokio::spawn(async move {
            let mut map = std::collections::HashMap::new();
            while let Some(cmd) = rx.recv().await {
                match cmd {
                    Command::Get { key, reply } => {
                        let _ = reply.send(map.get(&key).cloned());
                    }
                    Command::Set { key, value } => {
                        map.insert(key, value);
                    }
                }
            }
        });
        Self { tx }
    }

    pub async fn get(&self, key: String) -> Option<String> {
        let (reply, rx) = oneshot::channel();
        self.tx.send(Command::Get { key, reply }).await.ok()?;
        rx.await.ok().flatten()
    }
}
```

The actor stops on its own when every handle is dropped. Keep the `JoinHandle` if
shutdown must wait for it.

## 10. select!

Waits on several futures and runs the branch of the first that finishes. The others are
**dropped**. Read `cancellation-and-shutdown.md` before using it in a loop.

```rust
tokio::select! {
    res = do_work() => res?,
    _ = tokio::time::sleep(Duration::from_secs(10)) => anyhow::bail!("timed out"),
}
```

- Branches are polled in random order. Add `biased;` as the first line to poll top to
  bottom, for example to check shutdown first.
- A branch with a pattern (`Some(x) = rx.recv()`) is disabled if the pattern does not
  match. Add an `else => break` branch for when all are disabled.
- Use `if cond` preconditions to switch branches off.

## 11. rayon for CPU-bound work

rayon has its own thread pool built for CPU work. Do not call rayon's blocking APIs
(`par_iter().collect()`, `join`, `scope`) directly on a tokio worker; bridge with a oneshot.

```rust
use rayon::prelude::*;

async fn hash_all(files: Vec<Vec<u8>>) -> anyhow::Result<Vec<[u8; 32]>> {
    let (tx, rx) = tokio::sync::oneshot::channel();
    rayon::spawn(move || {
        let hashes = files.par_iter().map(|f| blake3::hash(f).into()).collect();
        let _ = tx.send(hashes); // receiver may be gone if the caller was cancelled
    });
    Ok(rx.await?)
}
```

- `spawn_blocking` + rayon inside also works, but uses a blocking thread just to wait.
- Size: rayon defaults to one thread per core. With a multi-thread tokio runtime on the
  same machine, the two pools compete. For CPU-heavy services, consider fewer tokio
  workers or a smaller rayon pool (`rayon::ThreadPoolBuilder::new().num_threads(n)`).
- Panics in `rayon::spawn` abort the process by default. Return `Result` from the closure
  instead of panicking.
- rayon work cannot be cancelled from outside. For long jobs, check a token inside.

## Checklist

- [ ] Each concurrent operation uses the simplest fitting tool (`join!` before `JoinSet`
      before raw `spawn`).
- [ ] Channels are bounded; closed channels are handled as shutdown, not unwrapped.
- [ ] `broadcast` receivers handle `Lagged`.
- [ ] `std::sync::Mutex` for short sync sections; no guard, `watch` borrow or `dashmap`
      reference lives across `.await`.
- [ ] Concurrency is capped with a `Semaphore` acquired before `spawn`, or `buffer_unordered`.
- [ ] `select!` branches are cancellation safe (see `cancellation-and-shutdown.md`).
- [ ] CPU-heavy work runs on rayon, bridged with a oneshot, never on tokio workers.
