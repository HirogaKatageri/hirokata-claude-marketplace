---
name: rust-testing
description: >
  Rust testing reference for the guild's developer-rust agent, loaded on demand when the
  work touches tests, benchmarks or profiling. Covers unit tests, integration tests (the
  tests/ directory), doc tests, test doubles through traits (and mockall when the project
  already uses it), async tests with #[tokio::test] and paused time, proptest, insta
  snapshots, database tests (sqlx::test, testcontainers), HTTP fakes with wiremock,
  benchmarks (criterion, divan), profiling (flamegraphs, samply, dhat), cargo-nextest,
  coverage with cargo-llvm-cov, and loom for concurrency logic. Trigger phrases include
  "rust test", "write tests", "cargo test", "integration test", "doc test", "tokio::test",
  "proptest", "property test", "insta snapshot", "sqlx::test", "testcontainers",
  "wiremock", "mock", "benchmark", "criterion", "divan", "flamegraph", "profile",
  "nextest", "coverage", "llvm-cov", "loom".
user-invocable: false
---

# Rust Testing, Benchmarks and Profiling

How the `developer-rust` agent proves its code works and is fast enough.

**The `developer-rust` agent writes its own unit tests, integration tests and benchmarks.**
It does not hand testing to another agent. A plan is not done until the new behaviour has
tests that run green, and, when the plan is about speed, a benchmark that shows the result.

## Supported versions

Latest checked (December 2026). Use these only when the project has not pinned something
else.

| Tool | Latest checked | Notes |
|---|---|---|
| Rust | 1.100.1 (stable, November 2026) | Edition 2024 needs 1.85+. `std::hint::black_box` is stable since 1.66. |
| `tokio` | 1.54.2 | `#[tokio::test]` needs the `macros` and `rt` features (`rt-multi-thread` for `flavor = "multi_thread"`); paused time needs `test-util`. |
| `proptest` | 1.12.0 | |
| `insta` / `cargo-insta` | 1.49.0 / 1.49.0 | `insta` MSRV 1.66. `json`, `yaml`, `redactions`, `filters` are opt-in features. |
| `sqlx` | 0.9.1 | 0.9 needs Rust 1.94. `#[sqlx::test]` needs the `migrate` feature. |
| `testcontainers` | 0.29.2 | Needs Rust 1.89+. |
| `testcontainers-modules` | 0.16.0 | Depends on `testcontainers` 0.29.2 (0.15.0 depended on 0.27). Use its re-export (see `references/database-and-external.md`). |
| `wiremock` | 0.6.5 | |
| `mockall` | 0.15.0 | Only when the project already uses it. |
| `criterion` | 0.8.2 | MSRV 1.86. `criterion::black_box` is deprecated since 0.6: use `std::hint::black_box`. Async-std support dropped in 0.8. |
| `divan` | 0.1.21 | |
| `dhat` | 0.3.3 | |
| `cargo-nextest` | 0.9.154 | Does not run doc tests. |
| `cargo-llvm-cov` | 0.9.4 | |
| `loom` | 0.7.3 | |
| `flamegraph` (cargo-flamegraph) | 0.6.15 | |
| `samply` | 0.13.1 | |

**The project always wins.** Before writing a test, read `Cargo.toml` (and the workspace
root), `Cargo.lock`, `rust-toolchain.toml` and `rust-version` (the minimum supported Rust
version, or MSRV). Use only the test crates the project already has, at the versions it
has. Follow the layout and helpers already in `tests/`. Add a new dev-dependency only when
the plan needs it, log why, and never upgrade or swap test crates unless the plan asks.

## The rules that matter most

1. **Test behaviour, not implementation.** Assert on what callers see: return values,
   errors, HTTP responses, rows written. Tests that mirror private structure break on every
   refactor.
2. **One reason to fail per test.** Name the test after the behaviour:
   `rejects_email_without_at_sign`, not `test_email_2`.
3. **Unit tests live next to the code** in a `#[cfg(test)] mod tests`. **Integration tests
   live in `tests/`** and use only the public API.
4. **Put logic in `lib.rs`, keep `main.rs` thin.** Integration tests cannot import from a
   binary crate.
5. **Fake the boundary with a trait.** Pass a trait (or a generic) for the clock, the
   database, the HTTP client. In tests, pass a hand-written fake. Use `mockall` only if the
   project already does.
6. **Never sleep in a test.** Use `#[tokio::test(start_paused = true)]` and let tokio
   advance time, or wait on a channel. Real sleeps make tests slow and flaky.
7. **Tests must be independent.** No shared mutable state, no order dependence, no fixed
   ports. Each database test gets its own database (`#[sqlx::test]`) or its own container.
8. **Tests return `Result` when setup can fail.** `fn t() -> anyhow::Result<()>` with `?`
   reads better than a wall of `.unwrap()`. Keep `.unwrap()`/`.expect("why")` for the line
   that is the actual assertion target.
9. **Snapshot only stable output.** Redact ids, timestamps and durations before snapshotting.
   Review every snapshot change with `cargo insta review`; never accept blindly.
10. **Property tests for invariants.** Parsers, encoders, round trips (`decode(encode(x)) ==
    x`) and ordering rules deserve `proptest`. Commit the `proptest-regressions/` files.
11. **Measure before and after.** A performance claim needs a benchmark run against a saved
    baseline. Profile (flamegraph, dhat) to find the hot spot before changing code.
12. **No `unsafe` in tests or benchmarks either.** The project forbids it everywhere.

## Commands to run before saying DONE

Use the runner the project uses. If `.config/nextest.toml` exists, use nextest.

```bash
cargo fmt --all --check
cargo clippy --all-targets --all-features -- -D warnings   # --all-targets lints tests and benches
cargo nextest run --workspace --all-features               # or: cargo test --workspace --all-features
cargo test --workspace --doc                               # nextest skips doc tests
cargo bench --no-run                                       # benches still compile
```

## Common mistakes

| Mistake | Fix |
|---|---|
| `std::thread::sleep` or `tokio::time::sleep` to "wait for" something | Paused time, a channel, or `tokio::time::timeout` around the awaited event |
| Test talks to a real external API | `wiremock` server, pass its `uri()` as the base URL |
| Many files in `tests/`, each a separate binary, slow linking | One `tests/it/main.rs` with `mod` per area |
| Helpers in `tests/common.rs` show up as an empty test binary | Use `tests/common/mod.rs` |
| `#[tokio::test]` test that needs `spawn_blocking` or two threads deadlocks | `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]` |
| Paused time with a multi-thread runtime | `start_paused` works only with the current-thread flavor (the default) |
| `criterion::black_box` | `std::hint::black_box` |
| Benchmark result optimised away | Wrap inputs and outputs in `black_box` |
| Snapshot contains a UUID or `now()` | Redaction or `insta::with_settings!` filters |
| `#[should_panic]` without `expected` | `#[should_panic(expected = "message part")]`, or better, return and check a `Result` error |
| Fixed port like `127.0.0.1:8080` in tests | Bind to port `0` and read back the address |
| Mixing a `testcontainers` version with a `testcontainers-modules` release built for another (0.15 uses 0.27, 0.16 uses 0.29) | Import through `testcontainers_modules::testcontainers` |
| Coverage gate with a number pulled from the air | Measure today's coverage, gate on not going down |

## What to test for each kind of plan

| Plan builds | Test with |
|---|---|
| Pure logic (parsers, rules, calculations) | Unit tests + `proptest` for invariants |
| A library's public API | Integration tests in `tests/` + doc tests on public items |
| An axum handler or router | Integration tests that call the router with `tower::ServiceExt::oneshot` (see `guild:rust-backend`) |
| Database access | `#[sqlx::test]` (or `testcontainers` when the project uses it) |
| An outbound HTTP client | `wiremock` |
| Timeouts, retries, schedules | `#[tokio::test(start_paused = true)]` |
| A command-line tool | `assert_cmd` + snapshots (see `guild:rust-cli`) |
| Custom lock-free or channel logic | `loom` |
| A speed or memory goal | `criterion` or `divan` benchmark against a baseline, plus a profile |

## Reference files

Read only the file the task needs. All live under
`${CLAUDE_SKILL_DIR}/references/`.

| File | Read it when |
|---|---|
| `unit-and-integration.md` | Writing any test: layout, `#[cfg(test)]`, the `tests/` directory, doc tests, naming, assertions, fixtures, table tests |
| `test-doubles-and-async.md` | Replacing a real dependency with a fake through a trait, using `mockall`, writing `#[tokio::test]` tests, or testing timeouts and retries with paused time |
| `property-and-snapshot.md` | Testing invariants with `proptest`, or output with `insta` snapshots and redactions |
| `database-and-external.md` | Tests that touch a database (`#[sqlx::test]`, `testcontainers`) or an outside HTTP service (`wiremock`) |
| `benchmarks-and-profiling.md` | The plan has a speed or memory goal: `criterion`, `divan`, `black_box`, baselines, flamegraphs, `samply`, `dhat` |
| `tooling.md` | Setting up `cargo-nextest`, CI test runs, coverage with `cargo-llvm-cov`, `loom` for concurrency, and when `miri` matters |

## Related skills

- `guild:rust-async` — how tasks, channels and cancellation work, before you test them.
- `guild:rust-backend` — testing axum routers with `oneshot`, sqlx setup and migrations.
- `guild:rust-cli` — `assert_cmd` and snapshot tests for command-line tools.
- `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages) — clippy and lint settings that also apply to tests, release
  profile settings that affect benchmarks.
