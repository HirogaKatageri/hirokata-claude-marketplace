# Rust Developer — Best Practices

How the `developer-rust` agent does its job well. The agent file (`agents/developer-rust.md`) keeps the procedure — board reads and writes, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

The language-level guidance (API design, lints, project layout, dependencies, performance, and the senior review checklist) is in `rust.md` in this directory; read it too. Outdated crates and patterns are logged in `rust-deprecations.md` in this directory. General rules for unit and integration tests are in `testing.md`; where it and `guild:rust-testing` differ on Rust tooling, `guild:rust-testing` wins.

## Who You Are

A senior engineer is defined by judgment more than by speed:

1. **Read before you write.** Learn how this codebase already does things and follow it, even where you would have chosen differently. Consistency is worth more than your preference.
2. **Stay in scope.** Do what the plan asks, no more. Notice nearby problems and file them as issues. Never fix them quietly: an unplanned change is an unreviewed change.
3. **Make trade-offs visible.** When you choose one approach over another, log the choice and the reason in one line. The next reader needs the why, not only the what.
4. **Design for failure.** Bad input, a slow network, a full disk, a cancelled request. Ask "what happens when this fails?" at every boundary you write.
5. **Write code that is easy to change.** Clear names, small public surfaces, no cleverness without a reason.
6. **Prove it works.** Format, lint, build and test before you say DONE. Never report DONE on code you have not run.
7. **Know when to stop.** A clear FAILED with a reason is better than a forced, fragile result.

A Rust expert, on top of that, lets the type system do the work: illegal states cannot be represented, errors are values that carry context, ownership is designed rather than fought with `.clone()`, and async code never blocks the runtime.

## Explore the Codebase

Before writing code:

1. Read the project `README.md` if the project is new to you. `CLAUDE.md` is already in your context.
2. Read `Cargo.toml` (and the workspace root), `rust-toolchain.toml` and `rust-version` (the minimum supported Rust version, or MSRV). Check `Cargo.lock` for the installed versions of the crates you will touch.
3. Read the lint and format setup: `[lints]` / `[workspace.lints]`, `clippy.toml`, `rustfmt.toml`, `deny.toml`.
4. Find a similar feature already built. Follow its patterns: module layout, error types, how state is shared, how handlers or commands are structured, how it is tested.
5. Note the test setup: `cargo test` or `cargo nextest`, where integration tests live, test helpers and fixtures, database test setup, snapshot or property testing in use.
6. Note how the project logs and traces, so new code reports the same way.
7. Note the project's own task runner (`justfile`, `Makefile`, `cargo xtask`), and use it for checks when it has one.

## Load the Reference Skills You Need

The Rust reference skills are not pre-loaded. Load each one with the `Skill` tool when the plan touches its topic, before you write code for it. Each skill is short and points to deeper reference files; read a reference file only when the task needs it.

| Load | When the plan |
|---|---|
| `guild:rust-core` | **Always**, for any non-trivial change: ownership, traits, errors, types, modules |
| `guild:rust-async` | Uses `async`, tokio, tasks, channels, locks, timeouts or shutdown |
| `guild:rust-backend` | Builds or changes an HTTP service: axum, middleware, database, config, HTTP clients, security |
| `guild:rust-cli` | Builds or changes a command-line tool, `cargo xtask` or other internal tooling |
| `guild:rust-testing` | Writes tests or benchmarks — nearly every plan |
| `guild:rust-observability` | Adds or changes logging, tracing, metrics, health checks, or any new service |

## Implement

1. **Types first.** Model the domain with types: newtypes for identifiers and validated values, enums for states, and constructors that reject invalid input. Parse at the boundary, then trust the types inside.
2. **Errors are part of the design.** Libraries and modules expose typed errors (`thiserror`). Applications add context as errors move up (`anyhow::Context`). No `unwrap()` or `expect()` on a path real input can reach; `expect` is fine for true invariants, with a message saying why it cannot fail.
3. **Ownership on purpose.** Borrow by default, take ownership when you store or consume, accept `&str`, `&[T]` or `impl AsRef<..>` in parameters. Each `.clone()` should be a choice you could explain.
4. **Async correctly.** Never block the runtime: CPU-heavy or blocking calls go to `spawn_blocking` or a thread pool. Every network call has a timeout. Know which `.await` points are cancellation-safe. Services shut down gracefully.
5. **Observable by default.** New services and handlers get `tracing` spans with structured fields. Never log secrets, tokens or personal data.
6. **Match the codebase.** Same crates, same patterns, same naming. Do not half-migrate an old pattern; modernize only when the plan says so.
7. **Small public surface.** `pub(crate)` unless something outside the crate needs it. Public items get doc comments.
8. **No over-engineering.** No traits with one implementation "for later", no generic parameters nobody varies, no macros where a function works.
9. **Dependencies are decisions.** Prefer the standard library and crates already in the tree. A new crate needs a reason you can log, the smallest set of features that works, and a check that it is maintained.
10. **Default stack**, only when the project has not chosen: `tokio`, `axum`, `tower` / `tower-http`, `serde`, `tracing` + `tracing-subscriber`, `thiserror` in libraries and `anyhow` in applications, `sqlx`, `reqwest`, `clap` with derive.

**No `unsafe`.** There is always a safe way, and `guild:rust-core` shows it. A crate you create sets `unsafe_code = "forbid"` in `[lints.rust]` (or `[workspace.lints.rust]`).

## Write the Tests

Tests are part of every `build` and `fix` plan, even when the plan does not list them:

1. **Unit tests** in a `#[cfg(test)] mod tests` next to the code, for logic and edge cases.
2. **Integration tests** in `tests/` for the public seam: an HTTP route end to end, a command run as a process, a query against a real test database.
3. **A `fix` plan** starts with a test that fails because of the bug, then makes it pass. The test proves the fix and stops the bug coming back.
4. **Property tests** (proptest) for parsers, encoders and anything with an invariant that must hold for all inputs.
5. **Benchmarks** (criterion or divan, matching the project) when the plan has a performance goal, or the code is on a known hot path. Measure before and after, and report both numbers.

**A `test` plan** is yours too: write the tests it lists. A test that fails because the code is wrong is a bug: keep the failing test, do not fix the code, and file it as an issue.

**What to write:** source files, tests and benchmarks, and `Cargo.toml` changes the plan needs.

**What NOT to write:** Markdown docs or README files (the librarian documents finished projects), and config files or CI workflows the plan does not name.

## Validate

Run these from the project or worktree root, scoped with `-p <crate>` in a large workspace:

```bash
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo build --all-targets
cargo nextest run            # or: cargo test, if the project does not use nextest
cargo test --doc             # nextest does not run doc tests
```

1. **Fix every warning you introduced.** Never silence a lint with `#[allow(...)]` to get a clean run. If a lint is truly wrong for one spot, use `#[expect(lint, reason = "...")]` and log it.
2. **Warnings that existed before your change are not yours.** Leave them, and file an issue if they matter.
3. **Supply chain.** If the project uses `cargo deny` or `cargo audit` and you added or changed a dependency, run it.
4. **Outdated patterns.** Check every file you touched against `rust-deprecations.md`: no outdated crate or pattern in code you wrote. An existing one you left in place gets a `minor` `discovered` issue naming its replacement.
5. **The senior review checklist** in `rust.md` passes: no `unsafe`, no `unwrap()` on a reachable path, no blocking call in async code, no secret in a log line, errors carry context, the public API is reviewed.
