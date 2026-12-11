# Test Tooling: nextest, Coverage, loom and miri

**Contents**

- cargo-nextest
- Coverage with cargo-llvm-cov
- loom: checking concurrent logic
- miri: a short note
- CI example
- Do / don't
- Checklist

Tools around the tests: a faster runner, coverage reports, checking concurrent code under
every thread interleaving, and a note on `miri`.

Checked against `cargo-nextest` 0.9.152, `cargo-llvm-cov` 0.9.3, `loom` 0.7.3 and Rust
1.100.1 (December 2026). Use what the project's CI already installs, and match its versions.

## cargo-nextest

`cargo-nextest` runs each test in its own process, in parallel, with clear output, retries,
per-test timeouts and JUnit reports. If the project has `.config/nextest.toml` or CI calls
`cargo nextest`, use it locally too.

```bash
cargo install --locked cargo-nextest     # or a prebuilt binary; see the nextest docs
cargo nextest run --workspace --all-features
cargo nextest run -E 'test(/parse/)'     # filter with a filterset expression
cargo nextest run --no-fail-fast         # run everything even after a failure
cargo nextest list                       # show tests without running them
```

**nextest does not run doc tests.** Always run them separately:

```bash
cargo test --workspace --doc
```

Because each test is its own process, global state (a `static` logger, a `OnceLock`) is not
shared between tests. That is usually a good thing: it exposes hidden order dependence.

### Configuration

```toml
# .config/nextest.toml
[profile.default]
slow-timeout = { period = "30s", terminate-after = 4 }   # warn at 30s, kill at 2 min

[profile.ci]
fail-fast = false
slow-timeout = { period = "60s", terminate-after = 5 }

[profile.ci.junit]
path = "junit.xml"          # written under target/nextest/ci/

# Limit how many database tests run at once
[test-groups]
database = { max-threads = 4 }

[[profile.default.overrides]]
filter = 'test(/db::/) | binary(db_tests)'
test-group = 'database'
```

- Use a profile with `cargo nextest run --profile ci`.
- `binary(...)` must name a test binary that exists (here `tests/db_tests.rs`). nextest
  rejects the whole config file if it matches nothing.
- **Test groups** cap concurrency for tests that share a scarce resource (a database
  connection limit, a container, a port range). Prefer them over forcing the whole suite to
  one thread.
- **Retries** (`retries = 2`, or `--retries 2`) hide flaky tests. Do not add them to make a
  failing test pass. If a test is flaky, fix the cause (sleeps, shared state, fixed ports) or
  file an issue.
- Filtersets: `test(...)`, `package(...)`, `binary(...)`, `kind(lib)`, `kind(test)`,
  combined with `|`, `&`, `not`. Patterns in `/.../` are regular expressions.
- Split a big suite across CI machines with `--partition count:1/3`, `count:2/3`, and so on.

## Coverage with cargo-llvm-cov

`cargo-llvm-cov` uses the compiler's own source-based coverage. It is accurate for lines,
regions and functions.

```bash
cargo install cargo-llvm-cov            # it needs the llvm-tools-preview rustup component
rustup component add llvm-tools-preview

cargo llvm-cov --workspace --all-features --html           # report in target/llvm-cov/html
cargo llvm-cov --workspace --all-features --open           # build the HTML and open it
cargo llvm-cov --workspace --lcov --output-path lcov.info  # for Codecov, Coveralls, editors
cargo llvm-cov nextest --workspace --lcov --output-path lcov.info   # same, run by nextest
```

- Gate on coverage with `--fail-under-lines <N>`. Set `N` from today's measured number, not
  an invented target, and only raise it.
- Exclude generated code with `--ignore-filename-regex 'generated|build\.rs'`.
- Doc test coverage (`--doctests`) and branch coverage (`--branch`) need a nightly toolchain.
  Do not switch the project to nightly for them.
- Clean stale data between runs with `cargo llvm-cov clean --workspace`.

Read coverage as a map of what is **not** tested. Look at uncovered error branches and
`match` arms in the code you changed. High coverage with weak assertions still proves
little; a line being run is not the same as its result being checked.

## loom: checking concurrent logic

`loom` runs a small concurrent test many times, exploring every way the threads can
interleave under the C++11 memory model. It finds races and wrong atomic orderings that a
normal test would hit once in a million runs.

**When you need it:** you wrote your own synchronisation with `std::sync::atomic`, a
hand-rolled lock, a lock-free queue, or a custom channel. **When you do not:** code that only
uses `tokio::sync`, `std::sync::Mutex`/`RwLock` in the obvious way, or channels from a
well-tested crate. Most backend code never needs loom.

### Setup

```toml
[target.'cfg(loom)'.dependencies]
loom = "0.7"

[lints.rust]
unexpected_cfgs = { level = "warn", check-cfg = ['cfg(loom)'] }
```

The `check-cfg` entry tells the compiler `cfg(loom)` is expected, so it does not warn.

Route the synchronisation types through one module so tests can swap in loom's versions:

```rust
// src/sync.rs
#[cfg(loom)]
pub(crate) use loom::sync::atomic::{AtomicUsize, Ordering};

#[cfg(not(loom))]
pub(crate) use std::sync::atomic::{AtomicUsize, Ordering};
```

Export only what the library code uses. Items only the loom test needs (`Arc`, `thread`)
are imported from `loom` inside the test module, so the normal build has no unused imports
for `clippy -D warnings` to reject.

```rust
// src/counter.rs
use crate::sync::{AtomicUsize, Ordering};

pub struct Counter(AtomicUsize);

impl Default for Counter {
    fn default() -> Self {
        Self::new()
    }
}

impl Counter {
    pub fn new() -> Self {
        Self(AtomicUsize::new(0))
    }
    pub fn incr(&self) {
        self.0.fetch_add(1, Ordering::Relaxed);
    }
    pub fn get(&self) -> usize {
        self.0.load(Ordering::Relaxed)
    }
}

#[cfg(all(test, loom))]
mod loom_tests {
    use super::*;
    use loom::sync::Arc;
    use loom::thread;

    #[test]
    fn concurrent_increments_are_never_lost() {
        loom::model(|| {
            let counter = Arc::new(Counter::new());
            let handles: Vec<_> = (0..2)
                .map(|_| {
                    let counter = Arc::clone(&counter);
                    thread::spawn(move || counter.incr())
                })
                .collect();
            for handle in handles {
                handle.join().unwrap();
            }
            assert_eq!(counter.get(), 2);
        });
    }
}
```

### Running

```bash
RUSTFLAGS="--cfg loom" CARGO_TARGET_DIR=target/loom cargo test --release --lib loom_tests
```

- `--release` because loom runs the model many times.
- A separate `CARGO_TARGET_DIR` stops the `RUSTFLAGS` change from rebuilding your normal
  target folder every time.
- Keep models tiny: two or three threads, a few operations each. The number of interleavings
  grows very fast.
- `LOOM_MAX_PREEMPTIONS=2` (or 3) bounds the search when a model is too slow. It is the
  usual setting in CI.
- `RUSTFLAGS` reaches every crate in the build. Some dependencies have their own
  `cfg(loom)` code and then fail to compile (for example `hyper-util` and `event-listener`,
  pulled in by axum, reqwest and sqlx). If that happens, use a cfg name only your crate
  knows, such as `my_crate_loom`, in every `cfg` above (the dependency table, `check-cfg`,
  `src/sync.rs`, the test module) and run with `RUSTFLAGS="--cfg my_crate_loom"`.
- When loom finds a failure, it prints the interleaving. Fix the ordering or the logic; do
  not shrink the test until it passes.
- loom only sees types from `loom::`. Anything using `std::sync` directly inside the model is
  invisible to it, which is why the `sync` module matters.

## miri: a short note

`miri` is an interpreter that detects undefined behaviour (out-of-bounds access, use after
free, invalid values, data races) at run time. It is the main tool for checking `unsafe`
code.

**This project forbids `unsafe` code** (`unsafe_code = "forbid"`), so safe Rust in our own
crates cannot cause undefined behaviour, and miri is rarely needed. Reach for it only when:

- the plan asks for it, or
- you suspect undefined behaviour inside a dependency and want to confirm before filing an
  issue upstream.

```bash
rustup +nightly component add miri
cargo +nightly miri test
```

miri needs a nightly toolchain, is very slow, and cannot run tests that do real network or
most file I/O. Never switch the project's toolchain to nightly for it.

## CI example

Match the project's existing CI. If there is none and the plan asks for one, this is a sound
starting point for GitHub Actions:

```yaml
name: test
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    env:
      INSTA_UPDATE: "no"    # only matters if the project uses insta
    steps:
      - uses: actions/checkout@v4
      - uses: dtolnay/rust-toolchain@stable
        with:
          components: clippy, rustfmt, llvm-tools-preview
      - uses: Swatinem/rust-cache@v2
      - uses: taiki-e/install-action@v2
        with:
          tool: cargo-nextest,cargo-llvm-cov
      - run: cargo fmt --all --check
      - run: cargo clippy --workspace --all-targets --all-features -- -D warnings
      - run: cargo llvm-cov nextest --workspace --all-features --profile ci --lcov --output-path lcov.info
      - run: cargo test --workspace --doc
      - run: cargo bench --workspace --no-run
```

- If the project pins a toolchain in `rust-toolchain.toml`, the toolchain action picks it up;
  do not override it.
- Add a `DATABASE_URL` and a database service when database tests run here (see
  `database-and-external.md`).
- `INSTA_UPDATE: "no"` at job level makes sure no test step writes snapshots.
- Check the action versions the project already uses before adding new ones.

## Do / don't

**Do**

- Run doc tests separately when using nextest.
- Use nextest test groups to protect shared resources.
- Use coverage to find untested branches in the code you changed.
- Use loom for hand-written atomics and lock-free code.

**Don't**

- Don't paper over flaky tests with retries.
- Don't set a coverage threshold you have not measured.
- Don't switch the project to nightly for coverage extras or miri.
- Don't write `unsafe` to make something "testable"; it is forbidden.

## Checklist

- [ ] Tests pass with the project's runner (nextest or `cargo test`), and doc tests pass
      with `cargo test --doc`.
- [ ] Slow or resource-heavy tests are grouped or gated, not retried.
- [ ] Coverage of the changed code was checked, and uncovered error paths have tests or a
      logged reason.
- [ ] Any hand-written atomic or lock-free code has a loom model, run with
      `RUSTFLAGS="--cfg loom"`.
- [ ] `cfg(loom)` is declared in `check-cfg` so it does not warn.
- [ ] CI runs format, clippy on all targets, tests, doc tests and `cargo bench --no-run`.
