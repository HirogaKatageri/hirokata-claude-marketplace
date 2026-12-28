# Rust — Dependencies and Supply Chain

**Contents**

- 1. Before adding a crate
- 2. Adding a crate correctly
- 3. Feature hygiene
- 4. Unused dependencies
- 5. `cargo-deny`
- 6. `cargo-audit`
- 7. Other supply-chain tools
- 8. Upgrading dependencies
- 9. Do / Don't
- 10. Checklist

How to choose crates, keep features minimal, find unused dependencies, and check advisories, licences and sources with `cargo-deny` and `cargo-audit`.

The project's existing dependencies win. Do not add, remove, upgrade or swap a crate unless the plan asks. If the plan needs something new, follow section 1 and say in your report which crate you chose and why.

Versions checked on crates.io (December 2026): `cargo-deny` 0.22.3, `cargo-audit` 0.23.0, `cargo-machete` 0.10.1, `cargo-shear` 1.14.1, `cargo-udeps` 0.1.61 (needs nightly), `cargo-vet` 0.10.5. Cargo's built-in `unused_dependencies` lint needs Rust 1.100+.

## 1. Before adding a crate

Ask in this order. Stop at the first "yes".

1. **Is it in std?** Many old crates are now in std: `LazyLock`, `OnceLock`, `IsTerminal`, `available_parallelism`, `File::lock`, `cfg_select!`. See `rust-deprecations.md`.
2. **Is it already in `Cargo.lock`?** A crate already in the tree (even transitively) costs almost nothing extra to use directly at the same major version.
3. **Is it the guild default for this job?** tokio, axum, tower, tower-http, serde, tracing, thiserror, anyhow, sqlx, reqwest, clap. Use them unless the project chose something else.
4. **Is it a few lines?** Write them. A 20-line helper is cheaper than a dependency.
5. **Otherwise, evaluate a new crate** with the table below.

| Check | Good sign | Warning sign |
|---|---|---|
| Maintenance | Release or commit in the last year; issues answered | Archived repo; "unmaintained" RustSec advisory |
| Adoption | Many reverse dependencies on crates.io; used by known projects | A fork of a fork with few users |
| Version | 1.x, or 0.x with a stable API history | Frequent breaking 0.x bumps |
| Safety | `#![forbid(unsafe_code)]` or small, audited `unsafe` | Large `unsafe` with no explanation |
| Dependencies | Few, with optional features | Pulls a large tree for a small job |
| Licence | MIT, Apache-2.0, BSD, ISC, Zlib, Unicode | GPL/AGPL in a closed product; no licence |
| MSRV | `rust-version` ≤ yours | Requires a newer compiler than your MSRV |
| Docs | docs.rs builds, examples present | No docs, failing docs.rs build |

Useful commands:

```sh
cargo info serde_json          # metadata, features, rust-version (Rust 1.82+)
cargo tree -i some-crate       # who pulls this crate in
cargo tree -d                  # duplicate versions
cargo tree -e features -i tokio  # which features are on, and who turned them on
```

The policy for `unsafe` in dependencies: the guild forbids `unsafe` in our code. Dependencies may use it (std does), but prefer crates that keep it small and documented. Never vendor or copy `unsafe` code into the project.

## 2. Adding a crate correctly

```sh
cargo add serde_json --no-default-features --features std
```

In a workspace, add it to `[workspace.dependencies]` in the root and `serde_json.workspace = true` in the member (see `rust-project-layout.md`).

Rules:

- **Version requirement: major, or major.minor for 0.x.** `serde = "1"`, `axum = "0.8"`. Reason: Cargo's default caret rules allow compatible updates; the lock file pins the exact version.
- **Never use `*`** as a version. `cargo-deny` bans wildcards, and crates.io rejects them.
- **Turn off default features** for crates with heavy defaults, then enable only what you use. Typical candidates: `tokio`, `reqwest`, `sqlx`, `chrono`, `clap` (keep `std`, `help`, `usage`, `error-context` if you turn defaults off).
- **Git and path dependencies** only for workspace members or a short-lived fix. A git dependency must pin `rev = "..."`, not a branch. Reason: branches move; builds stop being reproducible.
- **`[dev-dependencies]` for test-only crates** (`proptest`, `insta`, `assert_cmd`, `wiremock`). They never ship.
- **`[build-dependencies]`** only if there is a `build.rs`. Avoid `build.rs` unless it is needed (code generation, linking).
- **Commit `Cargo.lock`** with the change, and review what new crates entered it.

## 3. Feature hygiene

Every enabled feature is code compiled and shipped. Check what you actually turned on:

```sh
cargo tree -e features -p my-crate
```

- Prefer `tokio = { version = "1", default-features = false, features = ["rt-multi-thread", "macros", "net", "time", "signal"] }` over `features = ["full"]` in libraries. `full` is acceptable in an application binary if the project already uses it.
- TLS: pick one stack. The guild prefers rustls (pure Rust, no system OpenSSL). Do not enable both rustls and native-tls.
- Features unify across the graph: if any crate turns a feature on, everyone gets it. `cargo tree -e features -i <crate>` shows who turned it on.

## 4. Unused dependencies

Unused dependencies cost build time and widen the attack surface.

| Tool | How it works | Toolchain | Notes |
|---|---|---|---|
| Cargo `unused_dependencies` lint | Built into Cargo, `[lints.cargo]` | Stable, Rust 1.100+ | Checks `[dependencies]` and `[build-dependencies]` only, not `[dev-dependencies]`; path dependencies not checked by default |
| `cargo machete` | Searches source text for crate names | Stable | Fast, no build; can miss macro-only use or renamed crates |
| `cargo shear` | Parses source; also finds misplaced dependencies | Stable | Can fix automatically with `--fix` |
| `cargo udeps` | Uses compiler output | Nightly only | Most accurate; slow |

Rules:

- On Rust 1.100+ the lint is on (`warn`) by default; fix every `cargo::unused_dependencies` warning.
- Otherwise run `cargo machete` (or the tool the project already uses) before finishing a change that touched dependencies.
- False positives: a crate needed only to turn on a feature of a transitive dependency. Mark it the way the tool documents (`[package.metadata.cargo-machete] ignored = ["crate"]` for machete), with a comment saying why. For Cargo's lint, the documented workaround for a pinned transitive version is to move it under `[target.'cfg(false)'.dependencies]`.
- Also look for dependencies that only tests use; move them to `[dev-dependencies]`.

## 5. `cargo-deny`

One tool for four checks: advisories (security and maintenance), licences, bans (duplicates, banned crates) and sources (registries and git).

```sh
cargo install --locked cargo-deny
cargo deny init          # writes a commented deny.toml
cargo deny check         # all checks
cargo deny check advisories licenses
```

A starting `deny.toml` for a service:

```toml
[graph]
all-features = true

[advisories]
# "workspace" (default) reports unmaintained crates you depend on directly.
unmaintained = "workspace"
unsound = "all"
yanked = "deny"
ignore = [
    # Every ignore needs a reason and should expire.
    # { id = "RUSTSEC-0000-0000", reason = "not reachable: we never call X", expiry = "2027-03-01" },
]

[licenses]
confidence-threshold = 0.93
allow = [
    "MIT",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Zlib",
    "Unicode-3.0",
]

[bans]
multiple-versions = "warn"
wildcards = "deny"
deny = [
    { crate = "openssl", use-instead = "rustls", reason = "the guild uses rustls" },
]

[sources]
unknown-registry = "deny"
unknown-git = "deny"
```

Rules:

- **Advisories always fail CI.** A vulnerability advisory is never ignored without a written reason and an `expiry`. Reason: an ignore without an expiry is forgotten forever.
- **Do not edit `deny.toml` to make a check pass** unless the plan allows it. Report the finding instead.
- **Licences: allow-list, not deny-list.** Add a licence only after checking it is acceptable for the product. Copyleft licences (GPL, AGPL, LGPL, MPL) need the user's decision.
- **`multiple-versions = "warn"`** is realistic for services; duplicates are common (for example, two `windows-sys` versions). Use `skip` with a reason for known ones. Use `"deny"` only if the project is already clean.
- Old config keys `vulnerability`, `notice` and `severity-threshold` were removed and now error; the `version` key is no longer used. Package specs use `crate = "name@version"`, not separate `name` and `version` keys.

## 6. `cargo-audit`

`cargo audit` checks `Cargo.lock` against the RustSec advisory database. `cargo deny check advisories` does the same job; use whichever the project already uses, not both in CI.

```sh
cargo install --locked cargo-audit
cargo audit
cargo audit --deny warnings      # also fail on unmaintained and yanked
```

When an advisory appears:

1. Read it: which versions, which function, is our code reachable?
2. If a fixed version exists and is compatible: `cargo update -p <crate> --precise <fixed-version>`.
3. If the fix needs a major upgrade or a swap, stop and report. That is a plan decision.
4. If unreachable and no fix exists, propose an ignore with the reason and an expiry date.

"Unmaintained" advisories are not vulnerabilities, but they mean no more fixes. Note them and suggest the replacement from `rust-deprecations.md`.

## 7. Other supply-chain tools

- **`cargo vet`** — records human audits of each dependency version. Use it if the project already does.
- **Minimum publish age** (Rust 1.100+) — `.cargo/config.toml` `[registry] global-min-publish-age = "7 days"` makes the resolver prefer versions published at least that long ago. Reason: gives the community time to catch a malicious release. Only set it if the plan asks.
- **Git fetches use the `git` command** (Cargo 1.101+) when `git` is installed, so SSH keys and other Git settings apply. Without `git`, Cargo warns and falls back to its built-in support, which may be removed later: keep `git` in build images that fetch over Git. `net.git-fetch-with-cli = false` in `.cargo/config.toml` turns it off ([cargo#17329](https://github.com/rust-lang/cargo/pull/17329), [cargo#17568](https://github.com/rust-lang/cargo/pull/17568)).
- **`cargo install --locked`** for every tool install. Reason: without `--locked`, Cargo may pick newer, untested dependency versions for the tool.

## 8. Upgrading dependencies

Only when the plan asks.

- Compatible updates: `cargo update` (or `-p <crate>`), run the full checks, commit the lock file alone.
- Major upgrades: one crate (or one family, like `axum` + `axum-extra`) per commit. Read the changelog first. Search the codebase for every API it lists as changed.
- Respect the MSRV. Resolver 3 helps, but check `cargo info <crate>` for the new version's `rust-version`.
- After the upgrade, run the senior review checklist in `rust.md`.

## 9. Do / Don't

Do:

- Check std and the existing lock file before adding a crate.
- Turn off default features on heavy crates.
- Run `cargo deny check` (or `cargo audit`) before finishing dependency changes.
- Give every advisory ignore a reason and an expiry.

Don't:

- Add a crate the plan did not ask for without saying so.
- Use `*`, branch-based git dependencies, or unpinned tools.
- Mix rustls and native-tls, or two async runtimes.
- Edit `deny.toml` or ignore an advisory just to make CI pass.

## 10. Checklist

- [ ] Every new crate was needed (not in std, not a few lines) and was asked for or justified in the report.
- [ ] Version requirements are `"1"` or `"0.x"` style; no `*`; git dependencies pin a `rev`.
- [ ] Default features off where heavy; only needed features on.
- [ ] Test-only crates are in `[dev-dependencies]`.
- [ ] No unused dependencies (Cargo lint, `cargo machete` or `cargo shear`).
- [ ] `cargo deny check` or `cargo audit` passes; any ignore has a reason and an expiry.
- [ ] Licences of new crates are on the allow-list.
- [ ] `Cargo.lock` changes contain only what you expected.
