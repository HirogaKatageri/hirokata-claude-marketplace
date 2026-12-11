# Test doubles and async tests

**Contents**

- Test doubles through traits
  - mockall, only when the project uses it
- Testing async code
  - Controlling time with `tokio::time::pause`
- Checklist

How to replace real dependencies with fakes through traits, when to use `mockall`, and how to
test async code without real waiting. For test layout, naming and fixtures, see
`unit-and-integration.md`.

Checked against Rust 1.100.1, edition 2024, `tokio` 1.54.1, `mockall` 0.15.0 (December 2026).
Always use the versions in the project's `Cargo.lock`.

## Test doubles through traits

Code that talks to a database, an HTTP API, the clock or randomness should take that
dependency as a trait (or generic). Tests pass a fake. This keeps tests fast and exact.

```rust
use std::future::Future;

pub trait UserStore: Send + Sync {
    fn find(&self, id: u64) -> impl Future<Output = Result<Option<User>, StoreError>> + Send;
    fn save(&self, user: &User) -> impl Future<Output = Result<(), StoreError>> + Send;
}

pub async fn deactivate<S: UserStore>(store: &S, id: u64) -> Result<User, ServiceError> {
    let mut user = store.find(id).await?.ok_or(ServiceError::NotFound)?;
    user.active = false;
    store.save(&user).await?;
    Ok(user)
}
```

Why `-> impl Future + Send` instead of `async fn` in a public trait: callers on a multi-thread
runtime need the future to be `Send`, and a plain `async fn` in a trait cannot promise that
(the `async_fn_in_trait` lint warns about this). Implementations may still write `async fn`.

The fake:

```rust
#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashMap;
    use std::sync::Mutex;

    #[derive(Default)]
    struct FakeStore {
        users: Mutex<HashMap<u64, User>>,
    }

    impl UserStore for FakeStore {
        async fn find(&self, id: u64) -> Result<Option<User>, StoreError> {
            Ok(self.users.lock().unwrap().get(&id).cloned())
        }
        async fn save(&self, user: &User) -> Result<(), StoreError> {
            self.users.lock().unwrap().insert(user.id, user.clone());
            Ok(())
        }
    }

    #[tokio::test]
    async fn deactivate_marks_user_inactive() {
        let store = FakeStore::default();
        store.users.lock().unwrap().insert(1, fixtures::user());

        let user = deactivate(&store, 1).await.unwrap();

        assert!(!user.active);
        assert!(!store.users.lock().unwrap()[&1].active);
    }

    #[tokio::test]
    async fn deactivate_unknown_user_is_not_found() {
        let store = FakeStore::default();
        let err = deactivate(&store, 42).await.unwrap_err();
        assert!(matches!(err, ServiceError::NotFound));
    }
}
```

- A `std::sync::Mutex` is fine in a fake: the lock is never held across `.await`.
- Prefer **fakes** (small working versions) over mocks that check exact call sequences.
  Fakes test outcomes; call-sequence mocks test implementation.
- For time, inject a clock trait, or use tokio's paused time (below).
- When the trait must be used as `dyn Trait` (stored in axum state as `Arc<dyn UserStore>`),
  a trait with `impl Future` returns is not object safe. Follow whatever pattern the project
  already uses (a boxed-future trait, or the `async-trait` crate). See `guild:rust-core`.

### mockall, only when the project uses it

If `mockall` is already in `[dev-dependencies]`, follow its existing style. Do not add it to a
project that uses hand-written fakes.

```rust
#[cfg_attr(test, mockall::automock)]
pub trait Mailer {
    fn send(&self, to: &str, body: &str) -> Result<(), MailError>;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signup_sends_one_welcome_mail() {
        let mut mailer = MockMailer::new();
        mailer
            .expect_send()
            .withf(|to, _body| to == "ana@example.com")
            .times(1)
            .returning(|_, _| Ok(()));

        signup(&mailer, "ana@example.com").unwrap();
    }
}
```

- `#[cfg_attr(test, ...)]` keeps the generated `MockMailer` out of release builds. It is
  only visible to unit tests in the same crate.
- For async traits, mockall 0.15 supports native async traits, `async_trait` and
  `trait_variant`, with ordering rules: `#[automock]` goes **before** the other attribute.
- With the `-> impl Future + Send` style shown above, `returning` must give back a boxed
  future:

```rust
use std::future::Future;

#[cfg_attr(test, mockall::automock)]
pub trait Mailer: Send + Sync {
    fn send(&self, to: &str, body: &str) -> impl Future<Output = Result<(), MailError>> + Send;
}

#[tokio::test]
async fn signup_sends_one_welcome_mail() {
    let mut mailer = MockMailer::new();
    mailer
        .expect_send()
        .withf(|to, _body| to == "ana@example.com")
        .times(1)
        .returning(|_, _| Box::pin(async { Ok(()) }));

    signup(&mailer, "ana@example.com").await.unwrap();
}
```

- With a plain `async fn send(...)` in the trait, `returning(|_, _| Ok(()))` takes the value
  directly. A plain `async fn` in a `pub` trait trips the `async_fn_in_trait` lint, so prefer
  the `impl Future + Send` form for public traits.
- Keep expectations loose (`withf` on what matters). Over-specified mocks break on harmless
  refactors.

## Testing async code

```toml
[dev-dependencies]
tokio = { version = "1", features = ["macros", "rt", "rt-multi-thread", "test-util"] }
```

```rust
#[tokio::test] // current-thread runtime
async fn fetches_profile() { /* ... */
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn handles_parallel_requests() { /* ... */
}
```

- The default `#[tokio::test]` runtime is **current-thread**. Use `multi_thread` when the
  code under test needs real parallelism, `block_in_place`, or to prove `Send` behaviour.
  `flavor = "multi_thread"` needs tokio's `rt-multi-thread` feature; without it the test
  does not compile.
- Each test gets its own runtime. Never share a runtime or a `static` client between tests.
- Guard against a hang with a timeout, so a bug fails the test instead of stalling CI:

```rust
let msg = tokio::time::timeout(Duration::from_secs(5), rx.recv())
    .await
    .expect("no message within 5s");
```

- Await a spawned task's `JoinHandle` and check its result. A panic inside a spawned task
  does not fail the test unless you await the handle.
- To know when background work has happened, have it send on a channel, and wait on the
  channel. Never poll with sleeps.

### Controlling time with `tokio::time::pause`

With the `test-util` feature, tokio can freeze its clock. While paused, when every task is
waiting on a timer, tokio jumps the clock to the next timer at once. A test of a 30-second
timeout finishes in microseconds.

```rust
use std::time::Duration;
use tokio::time::{self, Instant};

#[tokio::test(start_paused = true)]
async fn retries_three_times_with_1_2_4_second_backoff() {
    let start = Instant::now();

    // max_retries = 3: four attempts, with sleeps of 1s, 2s and 4s between them
    let result = retry_with_backoff(|| async { Err::<(), _>("down") }, 3).await;

    assert!(result.is_err());
    assert_eq!(start.elapsed(), Duration::from_secs(1 + 2 + 4));
}

#[tokio::test(start_paused = true)]
async fn cache_entry_expires_after_ttl() {
    let cache = Cache::new(Duration::from_secs(60));
    cache.insert("k", 1);

    time::advance(Duration::from_secs(59)).await;
    assert_eq!(cache.get("k"), Some(1));

    time::advance(Duration::from_secs(2)).await;
    assert_eq!(cache.get("k"), None);
}
```

- `start_paused = true` works only with the current-thread runtime.
- Paused time affects `tokio::time` (`sleep`, `timeout`, `interval`, `tokio::time::Instant`).
  It does **not** affect `std::time::Instant` or `SystemTime`. Code under test must use
  `tokio::time::Instant` for this to work, or take a clock trait.
- Real I/O (sockets, files) still takes real time. Auto-advance can fire a timeout while a
  real socket is still working; keep paused-time tests free of real I/O.
- You can also call `time::pause()` inside a test, before any timers are created.

## Checklist

- [ ] Outside dependencies are behind traits, and tests pass fakes (or `mockall` if the
      project already uses it).
- [ ] No sleeps; timing logic uses `start_paused = true` or channels.
- [ ] Async tests that could hang are wrapped in `tokio::time::timeout`.
