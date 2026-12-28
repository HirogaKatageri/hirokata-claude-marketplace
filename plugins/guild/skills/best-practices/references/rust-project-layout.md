# Rust — Project Layout

**Contents**

- 1. One crate or a workspace?
- 2. Single package: library plus thin binary
- 3. Workspace layout
- 4. Cargo features
- 5. MSRV: `rust-version`
- 6. `rust-toolchain.toml`
- 7. `Cargo.lock` policy
- 8. Other files at the root
- 9. Do / Don't
- 10. Checklist

How to lay out crates and workspaces, split library from binary, design Cargo features, set the minimum supported Rust version (MSRV), pin the toolchain and handle `Cargo.lock`.

The existing layout wins. Do not move crates, rename packages or restructure a workspace unless the plan asks. Reason: moves break imports, CI paths, Docker files and other people's open branches.

Versions: Rust 1.101.0 stable (December 2026). `rust-version` field since Rust 1.56; `dep:` feature syntax since 1.60; `[workspace.package]` and `[workspace.dependencies]` inheritance since 1.64; resolver 3 since 1.84; edition 2024 since 1.85; `cargo publish --workspace` since 1.90.

## 1. One crate or a workspace?

| Situation | Layout |
|---|---|
| One small tool or service | One package with `src/lib.rs` and `src/main.rs` |
| Several binaries sharing code, or a service plus a CLI plus a worker | A workspace |
| Compile times hurt and the code splits into clear layers | A workspace, split by layer |
| A proc macro | Always its own crate (Cargo requires it) |

Start with one package. Split when there is a real reason: separate deployables, a reusable library, or build time. Reason: every crate boundary adds `Cargo.toml` upkeep and `pub` surface.

## 2. Single package: library plus thin binary

```text
my-tool/
├── Cargo.toml
├── Cargo.lock
├── rust-toolchain.toml
├── src/
│   ├── lib.rs          # all logic; public API for main.rs and tests
│   ├── main.rs         # parse args, set up logging, call the library, map errors to exit codes
│   ├── config.rs
│   └── commands/
│       ├── mod.rs      # or commands.rs next to the folder; follow the project
│       └── sync.rs
├── tests/              # integration tests: see guild:rust-testing
│   └── cli.rs
└── benches/
    └── parse.rs
```

`main.rs` stays small:

```rust
// src/main.rs
use std::process::ExitCode;

fn main() -> ExitCode {
    match my_tool::run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("error: {err:#}");
            ExitCode::FAILURE
        }
    }
}
```

Reasons for the split:

- Integration tests in `tests/` and benchmarks in `benches/` can only import a library, not a binary.
- The library can be reused by a second binary or a service later.
- `main.rs` holds only process concerns: arguments, logging setup, exit codes. See `guild:rust-cli` for exit codes and `guild:rust-backend` for service startup.

Multiple binaries in one package go in `src/bin/<name>.rs` (or `src/bin/<name>/main.rs`).

Module files: Rust 2018+ allows both `foo.rs` + `foo/` and `foo/mod.rs`. Use whichever the project uses; do not mix them in one crate.

## 3. Workspace layout

```text
my-service/
├── Cargo.toml          # virtual manifest: [workspace] only, no [package]
├── Cargo.lock          # one lock file for the whole workspace
├── rust-toolchain.toml
├── deny.toml
├── crates/
│   ├── api/            # axum service binary
│   ├── worker/         # background job binary
│   ├── domain/         # pure types and business rules, no I/O
│   └── storage/        # sqlx repository layer
└── xtask/              # build automation in Rust; see guild:rust-cli
```

Root `Cargo.toml`:

```toml
[workspace]
resolver = "3"
members = ["crates/*", "xtask"]

[workspace.package]
edition = "2024"
rust-version = "1.85"
license = "MIT OR Apache-2.0"
repository = "https://example.com/org/my-service"

[workspace.dependencies]
# One version for the whole workspace. Members opt in with `workspace = true`.
tokio = { version = "1", default-features = false }
serde = { version = "1", features = ["derive"] }
thiserror = "2"
anyhow = "1"
domain = { path = "crates/domain" }
storage = { path = "crates/storage" }

[workspace.lints.rust]
unsafe_code = "forbid"

[profile.release]
lto = "thin"
codegen-units = 1
```

A member's `Cargo.toml`:

```toml
[package]
name = "api"
version = "0.1.0"
edition.workspace = true
rust-version.workspace = true
license.workspace = true
publish = false

[dependencies]
tokio = { workspace = true, features = ["rt-multi-thread", "macros", "net", "signal"] }
serde.workspace = true
domain.workspace = true

[lints]
workspace = true
```

Rules:

- **Virtual manifest at the root.** The root has `[workspace]` only. Reason: no accidental "root crate" that everything depends on.
- **`resolver = "3"`** must be set explicitly in a virtual manifest; it is not inferred from members' edition. Resolver 3 picks dependency versions compatible with `rust-version` when it can.
- **All shared versions in `[workspace.dependencies]`.** Reason: one version per crate across the workspace, one place to upgrade.
- **Features add up.** A member can add features on top of the workspace entry (`features = [...]`), but cannot remove ones the workspace entry turns on (from Rust 1.99, edition 2024 members may override an inherited `default-features`). So keep `default-features = false` and few features at workspace level, and let members opt in.
- **`publish = false`** on internal crates. Reason: stops an accidental `cargo publish`.
- **Profiles live only in the root manifest.** `[profile.*]` in a member is ignored, with a warning.
- **`.cargo/config.toml` can change the default profile** (Cargo 1.101+): `build.profile` for builds, `install.profile` for `cargo install` (`release` if unset). Check it before assuming `cargo build` makes a debug build. `--profile` and `--release` override `build.profile`; `--profile` and `--debug` override `install.profile` ([config](https://doc.rust-lang.org/stable/cargo/reference/config.html#buildprofile)).
- **`trim-paths`** (Cargo 1.101+) removes absolute paths from build output, such as panic messages and debug info: `"none"` (the default in every profile), `"object"` (compiled binaries) or `"all"` (also compiler messages, which can confuse editors). Cargo 1.100 and older reject a manifest that sets it, so add it only when the MSRV and pinned toolchain are 1.101+ ([profiles](https://doc.rust-lang.org/stable/cargo/reference/profiles.html#trim-paths)).
- **Dependency direction points inward.** `api` → `storage` → `domain`. `domain` depends on nothing in the workspace and does no I/O. Reason: pure code is easy to test and fast to compile.
- **Name crates with the project prefix if they are published** (`myproj-domain`), and plain names if internal.

## 4. Cargo features

Features turn optional code on at compile time.

```toml
[features]
default = ["json"]
json = ["dep:serde_json"]
yaml = ["dep:serde-saphyr"]
tls = ["reqwest/rustls"]          # check the dependency's own feature names in its Cargo.toml

[dependencies]
serde_json = { version = "1", optional = true }
serde-saphyr = { version = "2", optional = true }
reqwest = { version = "0.13", default-features = false }   # 0.13 names the feature `rustls`; 0.12 called it `rustls-tls`
```

```rust
#[cfg(feature = "json")]
pub fn to_json<T: serde::Serialize>(value: &T) -> Result<String, serde_json::Error> {
    serde_json::to_string(value)
}
```

Rules:

- **Features must be additive.** Turning a feature on may add code, never remove or change behaviour. Reason: Cargo unifies features across the dependency graph; if any crate turns it on, every crate gets it.
- **No mutually exclusive features.** If two backends cannot coexist, use a runtime choice or separate crates. If you must, fail clearly with `compile_error!` under `cfg(all(feature = "a", feature = "b"))`.
- **Use `dep:name`** for optional dependencies. Reason: without `dep:`, Cargo creates an implicit feature with the dependency's name, which becomes public API.
- **Keep `default` small.** Callers can only turn defaults off all at once.
- **Name features after what they enable** (`json`, `tls`), not `use-json` or `with-json`.
- **Test feature combinations.** At least `--no-default-features` and `--all-features`. Use `cargo hack --feature-powerset` when the project has it.
- **Document features** in the crate docs.
- Removing a feature, or moving one out of `default`, is a breaking change (see `rust-api-design.md`).

## 5. MSRV: `rust-version`

The MSRV is the oldest Rust compiler the project promises to support.

```toml
[package]
rust-version = "1.85"   # 1.85 is the first version that supports edition 2024
```

Rules:

- **Read it before writing code.** Do not use any std API or language feature newer than `rust-version`. Clippy reads it and stays quiet about newer APIs; rustc does not stop you.
- **Edition 2024 needs at least 1.85.** Let chains need 1.88. `LazyLock` needs 1.80. See `rust-deprecations.md` for more "since" versions.
- **Resolver 3** prefers dependency versions whose own `rust-version` fits yours. Configure with `resolver.incompatible-rust-versions = "fallback"` in `.cargo/config.toml` on older resolvers.
- **Check it in CI** with a job that runs `cargo +1.85 check --all-targets --locked` (use the real number).
- **Raising the MSRV** is a decision for the plan or the user, not a side effect. Say it in the changelog.
- Applications (services, internal tools) can track recent stable and set `rust-version` to what they test. Published libraries should support older compilers longer.

## 6. `rust-toolchain.toml`

Pins the toolchain for everyone who builds the repository. `rustup` reads it automatically.

```toml
# rust-toolchain.toml
[toolchain]
channel = "1.101.0"          # or "stable" if the project prefers to float
components = ["rustfmt", "clippy"]
profile = "minimal"
```

Rules:

- **Applications and services: pin an exact version.** Reason: the same clippy and rustfmt for every developer and CI run; new lints arrive on purpose, in a toolchain-bump commit.
- **Libraries: usually no pin**, or `channel = "stable"`, and test the MSRV separately.
- Pinned version ≥ `rust-version`, always.
- Add `targets = [...]` only for cross-compilation the project actually does.
- Bumping the pinned toolchain is its own change: bump, fix new lints, commit.

## 7. `Cargo.lock` policy

**Commit `Cargo.lock` for every project, including libraries.** This has been Cargo's recommendation since 2023.

Reasons:

- Builds and CI are reproducible: the code that was reviewed is the code that ships.
- `git bisect` works because old commits build with their old dependencies.
- Library users are not affected: Cargo ignores a dependency's lock file.

Rules:

- Run CI with `--locked`. It fails if `Cargo.lock` does not match `Cargo.toml`.
- Never hand-edit `Cargo.lock`.
- Update on purpose: `cargo update -p <crate>` for one crate, `cargo update` for all compatible updates. Do it in its own commit, not mixed with feature work.
- Review lock changes in a pull request. A new crate in the lock file is a new crate you trust.
- Do not run `cargo update` as part of a plan unless the plan asks.

## 8. Other files at the root

| File | Purpose |
|---|---|
| `.cargo/config.toml` | Build settings, aliases (`xtask = "run --package xtask --"`), `build.warnings`, resolver settings |
| `deny.toml` | `cargo-deny` policy (see `rust-dependencies.md`) |
| `clippy.toml`, `rustfmt.toml` | Lint and format settings (see `rust-lints-and-formatting.md`) |
| `CHANGELOG.md` | User-facing changes, per release |
| `README.md` | What it is, how to build, run and test |

Do not commit `target/`. Add it to `.gitignore`.

## 9. Do / Don't

Do:

- Keep logic in a library crate; keep `main.rs` thin.
- Share versions, edition, MSRV and lints through the workspace.
- Make features additive and use `dep:` for optional dependencies.
- Commit `Cargo.lock` and build with `--locked` in CI.

Don't:

- Restructure crates or move files without the plan asking.
- Put `[profile]` sections in member crates.
- Use an API newer than `rust-version`.
- Add a feature that removes or changes behaviour.

## 10. Checklist

- [ ] New code lives in the library crate; the binary only wires things together.
- [ ] New members inherit `edition`, `rust-version`, `license` and `[lints]` from the workspace.
- [ ] New dependencies are declared in `[workspace.dependencies]` and opted into with `workspace = true`.
- [ ] Features are additive, use `dep:`, and the crate builds with `--no-default-features` and `--all-features`.
- [ ] No API or syntax newer than `rust-version`.
- [ ] `rust-toolchain.toml` unchanged unless the plan asked for a toolchain bump.
- [ ] `Cargo.lock` is committed and only changed on purpose; CI uses `--locked`.
