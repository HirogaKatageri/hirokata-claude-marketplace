# Rust — Best Practices

**Contents**

- 1. Supported versions
- 2. Core rules
- 3. Most common mistakes
- 4. Documentation (rustdoc)
- 5. Senior review checklist
- 6. Where other topics live
- 7. Index of the pages for this topic
- 8. Finish checklist

The project's own conventions and the approved plans take precedence over everything on this page.

Cross-cutting rules for Rust backend services, command-line tools and internal tooling: public API shape, lints and formatting, workspace layout, dependencies, performance and outdated patterns. This page holds the core rules and the senior review checklist. The sibling pages listed in section 7 hold the detail.

## 1. Supported versions

Researched 2026-12-04 against crates.io and the official Rust release notes.

| Tool or crate | Latest checked (1 January 2027) |
|---|---|
| Rust stable (`rustc`, `cargo`, `clippy`, `rustfmt`) | 1.101.0 (released 2026-12-24) |
| Edition | 2024 (stable since Rust 1.85) |
| `cargo-deny` | 0.22.3 |
| `cargo-audit` | 0.23.0 |
| `cargo-machete` | 0.10.1 |
| `cargo-shear` | 1.14.1 |
| `cargo-udeps` (needs nightly) | 0.1.61 |
| `cargo-semver-checks` | 0.52.0 |
| `cargo-nextest` | 0.9.155 |
| `thiserror` / `anyhow` | 2.0.30 / 1.0.106 |

Newer toolchain features this page relies on, with the Rust version that brought them:

| Feature | Since |
|---|---|
| `[lints]` table in `Cargo.toml` | 1.74 |
| `#[expect(lint, reason = "...")]` | 1.81 |
| Resolver 3 (respects `rust-version` when picking dependency versions) | 1.84 |
| Edition 2024, `style_edition` in `rustfmt.toml` | 1.85 |
| `build.warnings = "deny"` in `.cargo/config.toml` | 1.97 |
| Cargo's own lints, `[lints.cargo]`, `unused_dependencies` | 1.100 |
| `trim-paths` profile setting, `build.profile` and `install.profile` in `.cargo/config.toml`, the `#[optimize]` attribute | 1.101 |

### Read the project first

Before writing any code, read these files and follow what they say:

1. `rust-toolchain.toml` — the toolchain the project builds with.
2. `Cargo.toml` (root and members) — `edition`, `rust-version` (the minimum supported Rust version, or MSRV), `[workspace.dependencies]`, `[lints]`, `[profile.*]`, features.
3. `Cargo.lock` — the exact crate versions in use. Write code against these, not against the latest release.
4. `clippy.toml`, `rustfmt.toml`, `deny.toml`, `.cargo/config.toml` — the project's lint, format and supply-chain rules.
5. Existing code — copy the error, module and naming patterns already there.

Rules:

- Use only what the installed toolchain and the MSRV support. A feature newer than `rust-version` breaks downstream builds even if it compiles for you.
- Never upgrade, add or swap a crate unless the plan asks. If the plan needs a new crate, follow `rust-dependencies.md`.
- If you cannot confirm a version, say "check the project's `Cargo.lock`" instead of guessing.

## 2. Core rules

Each rule has its reason. The sibling pages expand on them.

1. **No `unsafe`.** Set `unsafe_code = "forbid"` in the workspace `[lints.rust]` table. Reason: the guild's policy; safe Rust covers backend and command-line work. If something seems to need `unsafe`, find a safe crate or a safe std API and say so in the plan.
2. **Format with `cargo fmt`; lint with `cargo clippy --all-targets --all-features -- -D warnings`.** Reason: reviewers should read logic, not style. See `rust-lints-and-formatting.md`.
3. **Never silence a lint with a bare `#[allow]`.** Use `#[expect(lint, reason = "...")]`. Reason: `expect` warns when the lint no longer fires, so dead suppressions do not pile up, and the reason tells the next reader why.
4. **No `unwrap()`, `expect()`, `panic!` or indexing that can panic in production paths.** Return a `Result` instead. Allowed: tests, and `expect` on an invariant the code itself guarantees, with a message that states the invariant. Reason: a panic in a server task or a command-line tool is an outage or a crash with no context.
5. **Errors carry context.** Libraries return typed errors (`thiserror`); applications add context (`anyhow::Context`). Reason: "No such file or directory" with no path costs hours. See `guild:rust-core`.
6. **Design the public API on purpose.** Minimal `pub`, standard trait impls, `#[non_exhaustive]` on public enums and structs that may grow. Reason: every `pub` item is a promise you cannot break without a major version. See `rust-api-design.md`.
7. **One crate per job.** A thin binary crate on top of a library crate. Reason: the library is testable and reusable; the binary only wires things together. See `rust-project-layout.md`.
8. **Few, well-chosen dependencies with minimal features.** Run `cargo deny check` in CI. Reason: each dependency is code you ship and must trust. See `rust-dependencies.md`.
9. **Measure before you optimise.** Benchmark or profile first, then change one thing at a time. Reason: guessed hot spots are usually wrong. See `rust-performance.md`.
10. **Write modern Rust.** `std::sync::LazyLock` not `lazy_static`, native `async fn` in traits, `clap` derive not `structopt`. Reason: fewer dependencies and fewer surprises. See `rust-deprecations.md`.
11. **Document every public item.** `#![warn(missing_docs)]` in libraries; examples in doc comments run as tests. Reason: docs are part of the API. See section 4.

## 3. Most common mistakes

| Mistake | Why it hurts | Do instead |
|---|---|---|
| `.unwrap()` on input, I/O, parsing or a lock | Panics on bad data in production | `?` with context; handle `None` / `Err` |
| `#[allow(clippy::...)]` with no reason | Hides real problems forever | Fix the code, or `#[expect(..., reason = "...")]` |
| `RUSTFLAGS="-D warnings"` in CI | Changes the build fingerprint, so every build recompiles | `cargo clippy ... -- -D warnings`, or `build.warnings = "deny"` (Rust 1.97+) |
| Lint groups in `[lints.clippy]` without `priority = -1` | Single-lint overrides may be ignored | Put groups at `priority = -1` |
| `clone()` to silence the borrow checker in a hot loop | Hidden allocations | Borrow, `Arc`, or `Cow` (see `rust-performance.md`) |
| A new crate for something std already has | More compile time and supply-chain risk | Check std first (see `rust-deprecations.md`) |
| `default-features = true` on heavy crates | Pulls code you do not use | `default-features = false`, then enable only what you need |
| Public enum without `#[non_exhaustive]` | Adding a variant breaks callers | Mark it `#[non_exhaustive]` when it may grow |
| `pub` fields on a type with invariants | Callers can break the invariant | Private fields, a constructor that validates |
| Benchmark in debug mode or without `black_box` | Numbers are meaningless | `cargo bench`, `std::hint::black_box` |
| `String` / `Vec<T>` parameters where a borrow works | Forces callers to allocate | `&str`, `&[T]`, `impl AsRef<Path>` |
| `std::env::set_var` in tests | `unsafe` in edition 2024, and races between tests | Pass configuration explicitly; set env on `Command` for child processes |

## 4. Documentation (rustdoc)

Rules:

- Every public item gets a doc comment (`///`). The first line is one sentence: what it does. Reason: it shows in search results and summaries.
- Use the standard headings when they apply: `# Errors` (when it returns `Result`), `# Panics` (when it can panic), `# Examples`. Clippy's `missing_errors_doc` and `missing_panics_doc` (pedantic group) check the first two.
- Examples are doc tests. They compile and run under `cargo test`. Use `?` in examples by ending with `Ok::<(), Box<dyn std::error::Error>>(())`.
- Crate-level docs go in `//!` at the top of `lib.rs`: what the crate is for, a short example, the feature flags.
- Link items with intra-doc links: [`Config::load`]. Run `cargo doc --no-deps` and fix every `rustdoc::broken_intra_doc_links` warning.
- Document feature-gated items with the feature they need.

```rust
/// Parses a port number from text.
///
/// # Errors
///
/// Returns [`PortError::NotANumber`] if `text` is not a number, and
/// [`PortError::OutOfRange`] if it is 0.
///
/// # Examples
///
/// ```
/// let port = mycrate::parse_port("8080")?;
/// assert_eq!(port.get(), 8080);
/// # Ok::<(), mycrate::PortError>(())
/// ```
pub fn parse_port(text: &str) -> Result<std::num::NonZeroU16, PortError> {
    let n: u16 = text.parse().map_err(|_| PortError::NotANumber)?;
    std::num::NonZeroU16::new(n).ok_or(PortError::OutOfRange)
}
```

## 5. Senior review checklist

Run these before calling any Rust work done. Every command must pass with no warnings. Use the project's own scripts (`just`, `make`, `cargo xtask`) when they exist; they may add flags.

**Build and tooling**

- [ ] `cargo fmt --all --check` passes.
- [ ] `cargo clippy --all-targets --all-features -- -D warnings` passes. If the crate has mutually exclusive features, run clippy once per feature set instead of `--all-features`.
- [ ] `cargo test --all-targets --all-features` passes (or `cargo nextest run` plus `cargo test --doc` when the project uses nextest; nextest does not run doc tests).
- [ ] `cargo doc --no-deps` builds with no warnings.
- [ ] If the project has an MSRV, the code builds on it (`cargo +<msrv> check`, or CI does it). No API newer than `rust-version`.
- [ ] `cargo deny check` (or `cargo audit`) passes if the project uses it.

**Code**

- [ ] No `unsafe` anywhere; `unsafe_code = "forbid"` is still set.
- [ ] No `unwrap()`, `expect()`, `panic!`, `todo!`, `unimplemented!` or unchecked indexing in production paths. Any `expect` that remains states the invariant.
- [ ] Every error carries context: which file, which id, which step. No error is swallowed (`let _ = ...` on a `Result` needs a comment saying why).
- [ ] No `#[allow]` without a reason; new suppressions use `#[expect(..., reason = "...")]`.
- [ ] No `dbg!`, `println!` debugging or commented-out code left behind. Logging goes through `tracing` (see `guild:rust-observability`).
- [ ] No blocking calls inside async code (see `guild:rust-async`).
- [ ] No secrets or personal data in logs, errors or `Debug` output.

**Public API**

- [ ] Every new `pub` item is needed. Everything else is `pub(crate)` or private.
- [ ] Names follow the Rust API Guidelines (`as_`/`to_`/`into_`, no `get_` prefix on getters).
- [ ] Public types implement the common traits that make sense (`Debug`, `Clone`, `PartialEq`, `Default`, `Display` for errors).
- [ ] Enums and structs that may grow are `#[non_exhaustive]`.
- [ ] If the crate is published, `cargo semver-checks` passes or the version bump matches the break.
- [ ] Every public item has docs, with `# Errors` and `# Panics` where they apply.

**Tests and dependencies**

- [ ] New behaviour has tests: unit tests for logic, integration tests for the public surface (see `guild:rust-testing`).
- [ ] No new dependency unless the plan asked; any new one has minimal features and an allowed licence.
- [ ] `Cargo.lock` is committed and only changed by the intended dependency change.

## 6. Where other topics live

| Topic | Skill |
|---|---|
| Ownership, traits, error types, newtypes, modules, edition and MSRV basics | `guild:rust-core` |
| tokio, tasks, channels, cancellation, shutdown | `guild:rust-async` |
| axum, tower, sqlx, reqwest, configuration | `guild:rust-backend` |
| clap, exit codes, command-line output, `cargo xtask` | `guild:rust-cli` |
| Unit, integration and property tests, benchmarks, coverage | `guild:rust-testing` |
| `tracing`, OpenTelemetry, metrics | `guild:rust-observability` |

## 7. Index of the pages for this topic

| Page | Read it when |
|---|---|
| `rust-api-design.md` | Adding or changing anything `pub`: names, conversions (`From`, `TryFrom`, `AsRef`), builders, `Default`, `#[non_exhaustive]`, sealed traits, semver hazards. |
| `rust-lints-and-formatting.md` | Setting up or changing lints, `clippy.toml`, `rustfmt.toml`, CI lint commands, or deciding whether a lint may be suppressed. |
| `rust-project-layout.md` | Creating a crate or workspace, splitting a library from a binary, adding Cargo features, setting the MSRV, `rust-toolchain.toml`, `Cargo.lock` policy. |
| `rust-dependencies.md` | Adding, removing or upgrading a crate; setting up `cargo-deny`, `cargo-audit`, or unused-dependency checks; licence questions. |
| `rust-performance.md` | A plan names a speed, memory or latency goal; reviewing allocations, `Cow`, `Arc`, collection choice, or the release profile. |
| `rust-deprecations.md` | Touching older code, choosing between a crate and std, migrating to edition 2024, or when clippy or rustc reports something deprecated. |

## 8. Finish checklist

- [ ] Read `rust-toolchain.toml`, `Cargo.toml`, `Cargo.lock` and the lint and format configs before starting.
- [ ] Followed the project's existing patterns; no unrequested crate changes.
- [ ] Ran the full senior review checklist in section 5.
- [ ] Read the sibling page for every topic the change touched.
