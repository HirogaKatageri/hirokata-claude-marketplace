# Rust — Deprecations and Outdated Patterns

**Contents**

- 1. How to use this page
- 2. Crates replaced by std
- 3. Crates replaced by other crates
- 4. Deprecated std APIs and patterns
- 5. Edition 2024 changes that affect old code
- 6. Framework changes that often bite
- 7. Checklist

The single list of outdated Rust crates, std APIs and patterns the guild knows about, with what to use instead and the Rust or crate version where the replacement landed. Other Rust pages link here instead of keeping their own copies.

Researched 2026-12-04 against Rust 1.100.1 release notes, crates.io and the RustSec advisory database. Rust 1.101.0 items added 2026-12-25 from its [release notes](https://github.com/rust-lang/rust/releases/tag/1.101.0).

## 1. How to use this page

1. **Read the project first:** `rust-version` (the minimum supported Rust version, or MSRV) and `edition` in `Cargo.toml`, the toolchain in `rust-toolchain.toml`, and crate versions in `Cargo.lock`.
2. **A row applies only if the project is on or past its "Since" version.** If the MSRV is 1.75, `LazyLock` (1.80) is not available; keep `once_cell`.
3. **Status decides what you do:**

| Status | Meaning | New code | Existing code |
|---|---|---|---|
| **Removed** | Gone. Fails to compile on current versions. | Never use. | Must change when the project moves to that version. |
| **Deprecated** | Still compiles, warns, may be removed. | Don't use. | Leave it unless the plan touches that code or asks for migration. Never add more. |
| **Unmaintained** | The crate gets no fixes; often a RustSec "unmaintained" advisory. | Don't add. | Report it; replace only when the plan asks. |
| **Superseded** | Works fine, but std or a newer crate does the job with less. | Use the replacement. | Match the file's style; migrate only when asked. |

4. **Do not migrate on your own.** Replacing a crate or bumping the edition is a plan decision. When asked, change one thing per commit and run the full checks after each.

## 2. Crates replaced by std

| Old | Status | Since | Use instead | Notes |
|---|---|---|---|---|
| `lazy_static!` | Superseded | Rust 1.80 | `std::sync::LazyLock` | `static RE: LazyLock<Regex> = LazyLock::new(\|\| ...);` |
| `once_cell::sync::Lazy` | Superseded | Rust 1.80 | `std::sync::LazyLock` | `LazyLock::get` / `force_mut` added in 1.94 |
| `once_cell::sync::OnceCell` | Superseded | Rust 1.70 | `std::sync::OnceLock` | `get_or_try_init` is still unstable in std; keep `once_cell` if you need it |
| `once_cell::unsync::{Lazy, OnceCell}` | Superseded | Rust 1.80 / 1.70 | `std::cell::{LazyCell, OnceCell}` | — |
| `atty` | Unmaintained | Rust 1.70 | `std::io::IsTerminal` | `std::io::stdout().is_terminal()` |
| `is-terminal` crate | Superseded | Rust 1.70 | `std::io::IsTerminal` | — |
| `num_cpus` | Superseded | Rust 1.59 | `std::thread::available_parallelism()` | Returns `io::Result<NonZeroUsize>` |
| `memoffset` | Superseded | Rust 1.77 | `std::mem::offset_of!` | — |
| `matches` crate | Superseded | Rust 1.42 | `matches!` macro | — |
| `assert_matches` crate / `assert!(matches!(..))` | Superseded | Rust 1.96 | std's `assert_matches!` / `debug_assert_matches!` | Gives a better failure message |
| `cfg-if` | Superseded | Rust 1.95 | `cfg_select!` | rustfmt understands it since 1.98 |
| `fs2`, `fs4` (file locks) | Superseded | Rust 1.89 | `File::lock`, `lock_shared`, `try_lock`, `unlock` | Advisory locks; unsupported on some platforms (returns an error) |
| `os_pipe` | Superseded | Rust 1.87 | `std::io::pipe()` | — |
| `scopeguard` for simple cleanup | Superseded | — | A small struct with `Drop` | Keep the crate if the project uses it widely |
| `crossbeam::scope` | Superseded | Rust 1.63 | `std::thread::scope` | — |
| `home` / `dirs` just for the home directory | Superseded | Rust 1.87 | `std::env::home_dir()` | Undeprecated in 1.87 after the Windows fix in 1.85. Use `dirs` / `directories` for config and cache dirs |
| `criterion::black_box` | Superseded | criterion 0.6 / Rust 1.66 | `std::hint::black_box` | criterion 0.6+ uses std's internally |
| `#[bench]` (nightly `test` crate) | Removed | Rust 1.88 (hard error) | `criterion` or `divan` | See `guild:rust-testing` |
| `async-trait` for static dispatch | Superseded | Rust 1.75 | Native `async fn` in traits | Native async traits are **not** usable as `dyn Trait` (still unstable in 1.101). Keep `async-trait` (or `dynosaur`) when you need `Box<dyn Trait>` |
| `Box<dyn Future>` return for `-> impl Trait` in traits | Superseded | Rust 1.75 | Return-position `impl Trait` in traits | Same `dyn` caveat |
| `futures::future::BoxFuture` closures for async callbacks | Superseded | Rust 1.85 | Async closures `async \|x\| ...` and `AsyncFn*` bounds | — |

## 3. Crates replaced by other crates

| Old | Status | Use instead | Notes |
|---|---|---|---|
| `structopt` | Superseded (last release 2022) | `clap` 4 derive (`#[derive(Parser)]`) | clap 4.6.10 checked. See `guild:rust-cli` |
| `clap` 2 / 3 builder strings | Superseded | `clap` 4 derive | `#[clap(...)]` attributes became `#[arg(...)]` / `#[command(...)]` in clap 4 |
| `failure` | Deprecated / unmaintained | `thiserror` (libraries), `anyhow` (applications) | thiserror 2.0.30, anyhow 1.0.106 checked |
| `error-chain` | Deprecated / unmaintained | `thiserror` / `anyhow` | — |
| `quick-error` | Superseded | `thiserror` | — |
| `thiserror` 1 | Superseded | `thiserror` 2 | 2.0.0 declares `rust-version = "1.61"`; raw identifiers in format strings and some `#[source]` rules changed. Upgrade only when asked |
| `serde_yaml` | Deprecated (version string `0.9.34+deprecated`, March 2024) | `serde-saphyr` (3.2.0 checked; it declares `rust-version` 1.89) or `serde_norway` | Check the project's choice first |
| `serde_yml` | Unsound and unmaintained (RUSTSEC-2025-0068) | Same as `serde_yaml` | Do not add |
| `yaml-rust` | Unmaintained | `yaml-rust2` (0.13.2 checked) | — |
| `serde_cbor` | Unmaintained | `ciborium` | — |
| `dotenv` | Unmaintained (last release 2019) | `dotenvy` | Load only in development; production reads real env vars |
| `tempdir` | Deprecated | `tempfile` (`tempfile::tempdir()`) | — |
| `rustls-pemfile` | Unmaintained (RUSTSEC-2025-0134) | `rustls-pki-types` `pem::PemObject` | e.g. `CertificateDer::pem_file_iter(path)` |
| `derivative` | Unmaintained | `derive_more`, `educe`, or a manual impl | — |
| `proc-macro-error` | Unmaintained | `proc-macro-error2`, or `syn::Error::to_compile_error` | — |
| `instant` | Unmaintained | `std::time::Instant`; `web-time` only for wasm | — |
| `paste` | Unmaintained | `pastey` | Or avoid identifier pasting |
| `backoff` | Unmaintained | `backon` | Or `tower::retry` in tower stacks |
| `ansi_term` | Unmaintained | `anstyle`, `owo-colors`, `nu-ansi-term` | clap already depends on `anstyle` |
| `term_size` | Unmaintained | `terminal_size` | — |
| `log` + `env_logger` in services | Superseded (still maintained) | `tracing` + `tracing-subscriber` | `log` is fine in small libraries; tracing picks up `log` records. See `guild:rust-observability` |
| `time` 0.1 | Removed from use | `time` 0.3, `jiff` or `chrono` | Old `chrono` versions pulled in `time` 0.1 |
| `rusoto` | Unmaintained | `aws-sdk-*` (official AWS SDK) | — |
| `tokio-core`, `futures` 0.1 | Removed from use | `tokio` 1 | — |
| `hyper` 0.14 | Superseded | `hyper` 1 (1.13.1 checked) | Most services should use `axum` / `reqwest` instead of raw hyper |
| `actix-web` vs `axum` | Not deprecated | Keep whichever the project uses | The guild default for new services is axum |
| `openssl` / `native-tls` | Not deprecated | `rustls` preferred in new code | Pure Rust, no system library |

### Date and time crates

None of these is deprecated. Use what the project uses.

- `chrono` (0.4.46 checked) — the most common. Turn off default features you do not need. Use `chrono::Utc` and `DateTime<Utc>` in storage and APIs.
- `time` (0.3.55 checked) — smaller, well maintained. Common with some sqlx setups.
- `jiff` (1.2.0 checked, 1.x is stable) — the newest, with correct time-zone arithmetic built in. A good default for new projects that do real calendar maths.

Do not mix two of them in one project without a reason.

### rand

`rand` renamed much of its API (0.10.4 checked):

| Old (≤ 0.8) | 0.9 | 0.10 |
|---|---|---|
| `rand::thread_rng()` | `rand::rng()` | `rand::rng()` |
| `rng.gen()` (clashes with the `gen` keyword reserved in edition 2024) | `rng.random()` | same, trait renamed `Rng` → `RngExt` |
| `gen_range`, `gen_bool` | `random_range`, `random_bool` | same |
| `rand::distributions` | `rand::distr` | same |
| `OsRng`, `from_entropy` | `OsRng`, `from_os_rng` | `SysRng`; `from_os_rng` removed |
| `choose_multiple` | same | `sample` |

Write code for the version in `Cargo.lock`.

## 4. Deprecated std APIs and patterns

| Old | Status | Since | Use instead |
|---|---|---|---|
| `try!(x)` | Deprecated (and `try` is a reserved keyword since edition 2018) | Rust 1.39 | `x?` |
| `Error::description()` | Deprecated | Rust 1.42 | `Display` (`to_string()`) |
| `Error::cause()` | Deprecated | Rust 1.33 | `Error::source()` |
| `std::u32::MAX`, `std::i64::MIN`, other integer-module constants | Deprecated (all of them since 1.99) | Rust 1.43 for the replacement | `u32::MAX`, `i64::MIN` |
| `std::f64::EPSILON` etc. | Deprecated | Rust 1.43 for the replacement | `f64::EPSILON` |
| `std::char` module constants and functions (`std::char::from_u32`) | Deprecated | Rust 1.97 | Associated items: `char::from_u32`, `char::MAX` |
| `str::trim_left` / `trim_right` | Deprecated | Rust 1.33 | `trim_start` / `trim_end` |
| `std::sync::atomic::spin_loop_hint` | Deprecated | Rust 1.51 | `std::hint::spin_loop` |
| `std::mem::uninitialized` / `zeroed` patterns | Deprecated / `unsafe` | — | Forbidden in the guild; use `Default` or `Option` |
| `io::Error::new(ErrorKind::Other, e)` | Superseded | Rust 1.74 | `io::Error::other(e)` |
| `RustcEncodable` / `RustcDecodable` derives | Removed | Rust 1.86 | `serde` |
| `--nocapture` test flag | Deprecated | Rust 1.88 | `--no-capture` |
| `Eq::assert_receiver_is_total_eq` | Deprecated | Rust 1.95 | Nothing; it was an internal detail |
| `#[allow(lint)]` with no reason | Discouraged | Rust 1.81 | `#[expect(lint, reason = "...")]` |
| `#![deny(...)]` lint lists in `lib.rs` | Superseded | Cargo 1.74 | `[lints]` / `[workspace.lints]` in `Cargo.toml` |
| `extern crate foo;` and `#[macro_use]` | Superseded | Edition 2018 | `use foo::bar;` and `use foo::macro_name;` |
| `Box<dyn Error + Send + Sync>` as an app's error type | Superseded | — | `anyhow::Error` in applications, `thiserror` enums in libraries |
| `if let Some(x) = a { if let Some(y) = b { ... } }` | Superseded | Rust 1.88, edition 2024 only | Let chains: `if let Some(x) = a && let Some(y) = b { ... }` |
| `match` + nested `if` in arms for `Option` | Superseded | Rust 1.95 | `if let` guards on match arms |
| `Iterator::filter` then a second pass to remove from a `Vec` | Superseded | Rust 1.87 | `Vec::extract_if`; `HashMap::extract_if` since 1.88 |
| `std::vec::from_elem(x, n)` | Deprecated (it was marked stable by mistake) | Rust 1.101 | `vec![x; n]` |
| `std::convert::Infallible` | Changed | Rust 1.100 | Now an alias for the never type `!`; existing code keeps working |
| `RUSTFLAGS="-D warnings"` in CI | Superseded | Rust 1.97 | `build.warnings = "deny"` / `CARGO_BUILD_WARNINGS=deny`, or `cargo clippy -- -D warnings` |

### Rust 1.101 changes that can break an upgrade

These apply to every edition.

| Change | What to do |
|---|---|
| `#[cfg]` on an expression is rejected when removing the expression would leave invalid code, even if the condition is true ([rust#159580](https://github.com/rust-lang/rust/pull/159580)) | Move the `#[cfg]` to a statement or item, or use `cfg_select!` |
| A match guard can no longer change the matched value by first assigning to one of its fields or elements; nested slice index expressions have the same rule ([rust#160902](https://github.com/rust-lang/rust/pull/160902)) | Do the change in the arm body, or before the `match` |
| `*-windows-gnu` targets use native thread-local storage ([rust#159021](https://github.com/rust-lang/rust/pull/159021)) | Rebuild and test those targets; an old cross-compile linker may fail |
| `cargo run` no longer passes `OUT_DIR` to the program ([cargo#17503](https://github.com/rust-lang/cargo/pull/17503)) | Read it at compile time with `env!("OUT_DIR")` |
| Cargo fetches with the `git` command when it is installed | See `rust-dependencies.md` |

## 5. Edition 2024 changes that affect old code

Edition 2024 shipped with Rust 1.85 (February 2025). Migrate with `cargo fix --edition`, then set `edition = "2024"`, then fix what is left. Only migrate when the plan asks.

| Change | What breaks or changes | What to do |
|---|---|---|
| `std::env::set_var` and `remove_var` are `unsafe` | They no longer compile without `unsafe`, which the guild forbids | Pass configuration explicitly. In tests, set env on a child `Command` (`.env("KEY", "v")`) or inject a config struct |
| `unsafe extern` blocks, `#[unsafe(no_mangle)]` | FFI syntax changed | Not relevant: no `unsafe` in guild code |
| `unsafe_op_in_unsafe_fn` warns | — | Not relevant: no `unsafe` |
| References to `static mut` are denied | `&STATIC_MUT` is an error | Use `AtomicU64`, `Mutex`, `OnceLock` or `LazyLock` |
| `gen` is a reserved keyword | Identifiers named `gen` fail, e.g. `rng.gen()` | Rename, use `r#gen`, or upgrade `rand` (see section 3) |
| `impl Trait` in return position captures all in-scope lifetimes | Some functions now borrow longer than before and callers fail to compile | Add precise capturing: `-> impl Iterator<Item = u8> + use<'a>` (Rust 1.82) |
| `if let` temporary scope | Temporaries in the `if let` scrutinee drop before the `else` branch. Fixes the classic deadlock when `lock()` was held into `else` | Usually a fix; check code that relied on the old drop order |
| Tail expression temporary scope | Temporaries in a block's final expression drop before local variables | Usually a fix; rare borrow errors need a `let` |
| `Box<[T]>` implements `IntoIterator` by value | `boxed_slice.into_iter()` now yields `T`, not `&T` | Use `.iter()` where you wanted references |
| Never-type fallback changes | Some inferred `()` become `!` | Add the explicit type the lint suggests |
| `expr` macro fragment also matches `const { }` and `_` | Macro arms may match differently | Use `expr_2021` to keep the old behaviour |
| `Future` and `IntoFuture` in the prelude | Name clashes with your own traits of the same name | Rename or qualify |
| `missing_unsafe_on_extern`, `unsafe_attr_outside_unsafe` | — | Not relevant: no `unsafe` |
| Cargo: resolver 3 by default | Dependency versions now respect `rust-version` | Set `resolver = "3"` explicitly in virtual workspaces |
| Cargo: underscore keys (`default_features`, `dev_dependencies`) rejected | Old manifests fail to parse | Use the dashed forms (`default-features`) |
| Cargo: `default-features = false` on an inherited (`workspace = true`) dependency | Was ignored with a warning; edition 2024 members can override it from Rust 1.99 | Prefer putting `default-features = false` on the `[workspace.dependencies]` entry and letting members add features |
| rustfmt style edition 2024 | Version-sorted names (`u8` before `u16`), other small changes | Run `cargo fmt` once and commit the reformat on its own |

## 6. Framework changes that often bite

Details live in the owning pages; this is the reminder list.

| Change | Since | Page |
|---|---|---|
| axum route paths use `/{id}` and `/{*rest}`, not `/:id` and `/*rest` | axum 0.8 | `guild:rust-backend` |
| axum extractors no longer need `#[async_trait]` | axum 0.8 | `guild:rust-backend` |
| reqwest TLS feature `rustls-tls` renamed to `rustls` | reqwest 0.13 | `guild:rust-backend` |
| reqwest `build()` errors on an unusable proxy, custom proxies respect `no_proxy()`, and retry scopes cover the first attempt | reqwest 0.13.6 | `guild:rust-backend` |
| figment: `parse-value`, `pear` and `serde_yaml` features removed, `Dict` and `Error` changed, `file_exact` deprecated, and some lookups change with no compile error | figment 0.11 | `guild:rust-backend` |
| `tokio::time::delay_for` → `tokio::time::sleep` | tokio 1.0 | `guild:rust-async` |
| `tokio::io::simplex` is deprecated: use `tokio_util::io::simplex::new` (returns writer, then reader) | tokio 1.55 | `guild:rust-async` |
| tokio `full` no longer enables `parking_lot`: add the feature explicitly (Rust 1.95+) | tokio 1.55 | `guild:rust-async` |
| clap `#[clap(...)]` → `#[arg(...)]` / `#[command(...)]` | clap 4.0 | `guild:rust-cli` |

## 7. Checklist

- [ ] Checked `rust-version`, `edition` and `Cargo.lock` before applying any row.
- [ ] No new code uses a Removed, Deprecated or Unmaintained item from this page.
- [ ] New code uses the std replacement where the MSRV allows (`LazyLock`, `OnceLock`, `IsTerminal`, `File::lock`).
- [ ] `async-trait` kept only where `dyn Trait` is needed.
- [ ] No `std::env::set_var` / `remove_var` (they are `unsafe` in edition 2024).
- [ ] No crate swapped or edition bumped unless the plan asked; any migration is one change per commit.
- [ ] Deprecation warnings from rustc and clippy are fixed, not suppressed.
