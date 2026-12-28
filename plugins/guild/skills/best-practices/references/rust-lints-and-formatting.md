# Rust — Lints and Formatting

**Contents**

- 1. The three commands
- 2. Workspace `[lints]` table
- 3. Clippy lint groups
- 4. Suppressing a lint
- 5. rustc lints worth knowing
- 6. rustfmt
- 7. CI setup
- 8. Do / Don't
- 9. Checklist

How to configure rustc lints, Clippy, Cargo lints and rustfmt, how to run them in CI, and when a lint may be suppressed.

The project's existing `[lints]`, `clippy.toml` and `rustfmt.toml` win. Do not loosen them. Only tighten them when the plan asks.

Versions: Rust 1.101.0 stable (December 2026). `[lints]` table since Rust 1.74; `#[expect]` since 1.81; `style_edition` since 1.85; `build.warnings` since 1.97; `[lints.cargo]` since 1.100. If the MSRV is older than a feature, the feature may be ignored or rejected on that toolchain.

## 1. The three commands

Every change must pass these, with no warnings:

```sh
cargo fmt --all --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features
```

- `--all-targets` lints tests, benches, examples and build scripts too. Without it, test code rots.
- `--all-features` lints feature-gated code. If two features cannot be on together, run clippy once per valid feature set (or use `cargo hack --each-feature` if the project has it).
- `-- -D warnings` turns every warning into an error for this run only. Reason: warnings that do not fail CI are ignored.

Do not put `-D warnings` in `RUSTFLAGS` in CI. Changing `RUSTFLAGS` changes the build fingerprint, so Cargo recompiles everything, including dependencies. From Rust 1.97 you can set `CARGO_BUILD_WARNINGS=deny` (or `build.warnings = "deny"` in `.cargo/config.toml`) instead; it only affects lints in local packages and does not invalidate the cache. Keep `-- -D warnings` on the clippy line unless the project already switched.

## 2. Workspace `[lints]` table

Lints belong in `Cargo.toml`, not in `#![deny(...)]` at the top of `lib.rs`. Reason: one place, shared by every crate and every target.

Root `Cargo.toml`:

```toml
[workspace.lints.rust]
unsafe_code = "forbid"
missing_docs = "warn"            # libraries; drop for binary-only crates
unreachable_pub = "warn"
unused_qualifications = "warn"
missing_debug_implementations = "warn"
rust_2018_idioms = { level = "warn", priority = -1 }

[workspace.lints.clippy]
# Groups first, at lower priority, so single lints below can override them.
all = { level = "warn", priority = -1 }
pedantic = { level = "warn", priority = -1 }

# Pedantic lints that are usually more noise than help. Remove a line to opt in.
module_name_repetitions = "allow"
must_use_candidate = "allow"
missing_errors_doc = "warn"
missing_panics_doc = "warn"

# Restriction lints worth having in backend and CLI code.
unwrap_used = "warn"
expect_used = "warn"
panic = "warn"
todo = "warn"
unimplemented = "warn"
dbg_macro = "warn"
print_stdout = "warn"            # binaries that print on purpose: allow in the CLI output module
print_stderr = "warn"
allow_attributes_without_reason = "warn"
allow_attributes = "warn"
clone_on_ref_ptr = "warn"
get_unwrap = "warn"
unwrap_in_result = "warn"
exit = "warn"

[workspace.lints.cargo]          # Rust 1.100+
unused_dependencies = "warn"
```

Every member crate:

```toml
[lints]
workspace = true
```

Rules and reasons:

- **`unsafe_code = "forbid"`** is non-negotiable in the guild. `forbid` cannot be overridden by an inner `#[allow]`, unlike `deny`.
- **Groups need `priority = -1`.** Lints at the same priority have no guaranteed order, so a group could override your single-lint setting. Lower priority is applied first.
- **`lints.workspace = true` cannot be mixed with other entries** in the member's `[lints]`. If one crate needs a difference (for example, a binary that prints), use a module-level `#[expect(..., reason = "...")]` instead.
- **Cargo warns when a member forgets** `lints.workspace = true` (`cargo::missing_lints_inheritance`, Rust 1.100+).
- Set levels to `warn`, not `deny`, in `Cargo.toml`. CI turns warnings into errors. Reason: `deny` blocks local experiments and `cargo fix`.
- Single crate (no workspace): use `[lints.rust]` and `[lints.clippy]` directly in its `Cargo.toml`.

## 3. Clippy lint groups

| Group | Default | What it holds | Enable? |
|---|---|---|---|
| `correctness` | deny | Code that is wrong | Always on |
| `suspicious` | warn | Code that is likely wrong | Always on |
| `style` | warn | Non-idiomatic code | Always on |
| `complexity` | warn | Code that can be simpler | Always on |
| `perf` | warn | Code that is slower than it needs to be | Always on |
| `pedantic` | allow | Stricter, some false positives | Yes, at `warn`, with a few opt-outs |
| `nursery` | allow | New lints, may be buggy | No as a group; pick single lints if useful |
| `restriction` | allow | Bans language features; some contradict each other | Never as a group; pick single lints (section 2) |
| `cargo` | allow | `Cargo.toml` metadata for publishing | Published crates only |

`clippy::all` means the five default groups.

Useful `clippy.toml` settings:

```toml
# clippy.toml
allow-unwrap-in-tests = true
allow-expect-in-tests = true
allow-panic-in-tests = true
allow-dbg-in-tests = false
avoid-breaking-exported-api = true   # default; keeps clippy from suggesting breaking changes
```

Clippy reads the MSRV from `rust-version` in `Cargo.toml`, so it will not suggest APIs newer than your MSRV. Only set `msrv` in `clippy.toml` if it must differ.

## 4. Suppressing a lint

The order of preference:

1. **Fix the code.** Most lints are right.
2. **`#[expect(lint, reason = "...")]`** on the smallest item that needs it. It works like `allow`, but warns when the lint stops firing (`unfulfilled_lint_expectations`), so stale suppressions get cleaned up.
3. A config change in `Cargo.toml` or `clippy.toml`, only when the lint is wrong for the whole project, and only when the plan allows it.

Never:

- Add a bare `#[allow(...)]`. With `allow_attributes` and `allow_attributes_without_reason` on, clippy flags it.
- Suppress at module or crate level (`#![allow(...)]`) to fix one line.
- Suppress `unsafe_code`, `clippy::correctness` lints or compiler errors.
- Disable a lint to make CI green without telling the user. The guild's rule: lint errors and warnings are fixed, not disabled, unless the user explicitly says so.

```rust
#[expect(
    clippy::cast_possible_truncation,
    reason = "len is checked to be <= u16::MAX on the line above"
)]
fn frame_len(len: usize) -> u16 {
    len as u16
}
```

Better still, remove the need: `u16::try_from(len)` returns a `Result` and needs no suppression.

Common legitimate expectations:

| Lint | When it is fine | Reason text should say |
|---|---|---|
| `clippy::print_stdout` | The command-line output module | "this module is the CLI's stdout writer" |
| `clippy::expect_used` | An invariant the code guarantees, or startup config that must exist | The invariant |
| `clippy::too_many_arguments` | Rarely; prefer a parameter struct | Why a struct would be worse |
| `clippy::large_enum_variant` | The large variant is the common one | That it was measured |
| `dead_code` | Feature-gated code, fields read only through `Debug` | Which feature or reader |

## 5. rustc lints worth knowing

- `unsafe_code` — forbid (see above).
- `missing_docs` — every public item documented. Libraries only.
- `unreachable_pub` — `pub` items that cannot be reached from outside should be `pub(crate)`.
- `unused_qualifications` — removes `std::mem::take` when `take` is imported.
- `rust_2018_idioms` — a group; catches elided lifetimes in paths like `Formatter` without `<'_>`.
- `let_underscore_drop` — `let _ = guard;` drops at once, which is rarely what you want. Allow by default.
- `let_underscore_drop_guard` (Rust 1.101+) — `let _ = ...` or `_ = ...` on a `std::mem::DropGuard` runs its closure at once. Deny by default; bind it to a named variable such as `_guard` ([lint docs](https://doc.rust-lang.org/stable/rustc/lints/listing/deny-by-default.html#let-underscore-drop-guard)).
- `unused_crate_dependencies` — noisy (it fires per target); prefer Cargo's `unused_dependencies` (Rust 1.100+) or `cargo machete` (see `rust-dependencies.md`).
- `rustdoc::broken_intra_doc_links` — on by default; keep it at warn and fail `cargo doc` in CI.

## 6. rustfmt

Use default rustfmt settings unless the project has a `rustfmt.toml`. Reason: every Rust developer can read default-formatted code, and there is nothing to argue about.

A minimal `rustfmt.toml`, if one is needed:

```toml
# rustfmt.toml
style_edition = "2024"
max_width = 100              # the default; change only if the project already did
use_field_init_shorthand = true
use_try_shorthand = true
```

Rules:

- **Only stable options.** `imports_granularity`, `group_imports`, `wrap_comments` and many others are nightly-only. On stable they print a warning and do nothing. Do not add them unless the project already formats with nightly (`cargo +nightly fmt`).
- **`style_edition`** controls formatting style. It defaults to the crate's `edition`. Edition 2024 style sorts names in "version sort" order (`u8` before `u16`), so a project moving to 2024 sees a one-time reformat. Do that reformat in its own commit.
- **Run `cargo fmt --all`** before every commit. Never hand-format.
- **`#[rustfmt::skip]`** only on hand-aligned tables or matrices, with a comment saying why.
- Code inside doc comments is only formatted with the nightly option `format_code_in_doc_comments`. On stable, keep doc examples tidy by hand.

## 7. CI setup

A minimal GitHub Actions job (adapt to the project's CI):

```yaml
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: dtolnay/rust-toolchain@stable
        with:
          components: rustfmt, clippy
      - uses: Swatinem/rust-cache@v2
      - run: cargo fmt --all --check
      - run: cargo clippy --all-targets --all-features --locked -- -D warnings
      - run: cargo test --all-targets --all-features --locked
      - run: cargo test --doc --all-features --locked
      - run: cargo doc --no-deps --all-features --locked
        env:
          RUSTDOCFLAGS: -D warnings
```

- `--locked` fails if `Cargo.lock` is out of date. Reason: CI must build exactly what was reviewed.
- If `rust-toolchain.toml` exists, `rustup` uses it automatically; the toolchain action only needs to install components.
- Add an MSRV job (`cargo +<msrv> check --all-targets --locked`) when the project declares `rust-version`.
- Pin action versions to whatever the project already uses; check the action's own releases before naming a version.

## 8. Do / Don't

Do:

- Keep lint config in the workspace `[lints]` table.
- Run clippy with `--all-targets --all-features -- -D warnings`.
- Use `#[expect]` with a reason for every suppression.
- Let `cargo clippy --fix` and `cargo fmt` do mechanical changes, then review the diff.

Don't:

- Enable `clippy::restriction` or `clippy::nursery` as whole groups.
- Put `#![deny(warnings)]` in source. It breaks builds when a new toolchain adds a lint.
- Use nightly-only rustfmt options on a stable project.
- Suppress a lint to finish faster.

## 9. Checklist

- [ ] `cargo fmt --all --check` passes.
- [ ] `cargo clippy --all-targets --all-features -- -D warnings` passes.
- [ ] `unsafe_code = "forbid"` is set at workspace level and every member has `lints.workspace = true`.
- [ ] Clippy groups in `[lints.clippy]` use `priority = -1`.
- [ ] No new `#[allow]`; every new suppression is `#[expect(..., reason = "...")]` on the smallest scope.
- [ ] No lint was loosened or disabled without the user's explicit permission.
- [ ] `rustfmt.toml` uses only stable options (or the project formats with nightly on purpose).
- [ ] `cargo doc --no-deps` builds with no warnings.
