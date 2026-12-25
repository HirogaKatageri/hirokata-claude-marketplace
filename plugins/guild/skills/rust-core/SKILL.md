---
name: rust-core
description: >
  Rust core language reference for the guild's developer-rust agent, loaded on demand when the
  work touches the language itself rather than a framework. Covers ownership, borrowing and
  lifetimes, traits and generics, error handling with thiserror and anyhow, type-driven design
  (newtypes, enums, typestate), modules and visibility, iterators and Option/Result combinators,
  common idioms, the 2024 edition and minimum supported Rust version (MSRV), and the guild's
  no-unsafe policy with safe alternatives. Trigger phrases include "borrow checker", "lifetime
  error", "cannot borrow as mutable", "trait bound", "generic function", "impl Trait",
  "dyn Trait", "error type", "thiserror", "anyhow", "newtype", "typestate", "module layout",
  "pub(crate)", "iterator chain", "rust edition 2024", "unsafe", "forbid unsafe".
user-invocable: false
---

# Rust Core

The language rules every Rust change depends on: who owns data, how traits shape APIs, how
errors flow, how types make bad states impossible, and how code is laid out. Framework topics
live in other skills: async and tokio in `guild:rust-async`, axum services in
`guild:rust-backend`, command-line tools in `guild:rust-cli`, tests and benchmarks in
`guild:rust-testing`, logging and metrics in `guild:rust-observability`, lints, layout and
deprecated crates in `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).

## Supported Versions

Latest checked (December 2026):

- Rust stable **1.101.0** (2026-12-24).
- Rust **2024 edition** (stable since Rust 1.85, February 2025).
- `thiserror` **2.0.24** (2026-12-23). Major 2.x; 1.x code mostly works but see
  `references/error-handling.md`.
- `anyhow` **1.0.105** (2026-11-23).

Recent language features worth knowing, with the Rust version that made them stable:

| Feature | Stable in |
|---|---|
| `let ... else` | 1.65 |
| `async fn` and return-position `impl Trait` in traits | 1.75 |
| `LazyLock`, `LazyCell` (replace `lazy_static` / `once_cell`) | 1.80 |
| `#[expect(lint)]` | 1.81 |
| Rust 2024 edition, async closures | 1.85 |
| Trait upcasting (`&dyn Sub` to `&dyn Super`), `get_disjoint_mut`, `Vec::pop_if` | 1.86 |
| `Vec::extract_if`, precise capturing `use<..>` in trait `impl Trait` | 1.87 |
| Let chains (`if let A = x && cond`), 2024 edition only | 1.88 |
| `Result::flatten`, `_` for inferred const generic arguments | 1.89 |
| if-let guards in `match` arms, `cfg_select!` | 1.95 |
| `assert_matches!`, `debug_assert_matches!` | 1.96 |
| Never type `!` usable anywhere (e.g. `Result<T, !>`), `str::trim_prefix`, `Vec::from_fn`, `bool::toggle` | 1.100 |
| `#[optimize]`, `String::into_chars`, `Vec::try_remove`, slice `split_once` / `rsplit_once`, `CStr::display`, `field_with` and the other `fmt::Debug*` `_with` methods, `sync::SyncView` | 1.101 |

## The project always wins

Before writing any code:

1. Read `Cargo.toml` (and the workspace root `Cargo.toml`): `edition`, `rust-version`, the
   `[lints]` table, and which error crates are already in use.
2. Read `rust-toolchain.toml` if present. It pins the compiler the project builds with.
3. Read `Cargo.lock` for the exact crate versions.
4. **Never use a feature newer than `rust-version`.** If `rust-version = "1.85"`, you cannot
   use let chains (1.88) or if-let guards (1.95). Check the table above.
5. Follow the patterns already in the codebase: the error style, module layout, naming.
6. Never upgrade the edition, the MSRV, or swap crates unless the plan asks for it.

If the project has no `rust-version`, the toolchain file (or stable) is the limit.

## No unsafe — firm rule

`unsafe` code is **forbidden** in guild work. Never write an `unsafe` block, `unsafe fn`,
`unsafe impl`, or `#[unsafe(...)]` attribute. Never suggest one as a fix. If a task seems to
need it, stop and report that to the caller instead.

**Why:** `unsafe` turns off the checks that make Rust worth using. One wrong line causes
memory bugs that tests rarely catch. Almost every real need has a safe answer.

Lock it in at the crate root or workspace level, so the compiler enforces it:

```rust
// src/lib.rs or src/main.rs
#![forbid(unsafe_code)]
```

```toml
# Cargo.toml (workspace root) — preferred; see guild:best-practices → references/rust.md
[workspace.lints.rust]
unsafe_code = "forbid"
```

Safe alternatives to common `unsafe` reasons:

| You want to... | Do this instead |
|---|---|
| Index without bounds checks | `slice.get(i)` returning `Option`; iterate instead of indexing; let the optimizer remove checks |
| Move a value out of `&mut` | `std::mem::take(&mut x)` (leaves `Default`), `std::mem::replace(&mut x, new)`, `Option::take()` |
| Borrow two elements mutably | `slice.split_at_mut(i)`, `slice.get_disjoint_mut([i, j])` (1.86), `HashMap::get_disjoint_mut` |
| Share mutable state across threads | `Arc<Mutex<T>>`, `Arc<RwLock<T>>`, atomics (`AtomicU64`), channels |
| Shared mutation in one thread | `Cell<T>` for `Copy` values, `RefCell<T>` otherwise |
| Global or lazy static | `static X: LazyLock<T>`, `OnceLock<T>` — never `static mut` |
| Turn bytes into numbers | `u32::from_le_bytes(arr)`, `<[u8; 4]>::try_from(&buf[..4])`, `slice.as_chunks::<4>()` (1.88) |
| Turn bytes into a struct | Parse field by field with `from_le_bytes`, or use a safe parser crate the project already has; no `transmute`, no `bytemuck` casts |
| Get `&str` from bytes | `std::str::from_utf8(bytes)?` or `String::from_utf8_lossy` |
| Self-referential struct | Store indices or ranges instead of references; or own the data and borrow at use time |
| Call C code | Out of scope. Report it; do not write FFI |
| Uninitialized buffers | `vec![0u8; n]` or `Vec::with_capacity(n)` plus `extend` |

A dependency may use `unsafe` internally; that is fine. `forbid(unsafe_code)` only covers
your own crate.

## Rules that matter most

1. **Borrow, do not clone.** Take `&str`, `&[T]`, `&T` in parameters. Clone only when you
   truly need a second owner, and say why in a comment if it is not obvious.
2. **Accept general, return specific.** Parameters: `&str`, `&[T]`, `impl AsRef<Path>`,
   `impl IntoIterator<Item = T>`. Return types: concrete owned types (`String`, `Vec<T>`).
3. **Generics by default, `dyn` when you need a mixed collection or smaller code size.**
4. **Libraries use `thiserror` enums. Applications use `anyhow` at the top.** Never return
   `Box<dyn Error>` from a public library API.
5. **No `unwrap()` or `expect()` on input you do not control.** Use `?`. `expect("reason")`
   is fine for true invariants and in tests.
6. **Make invalid states unrepresentable.** Use enums, not booleans plus optional fields.
   Use newtypes for IDs and validated values.
7. **Keep visibility small.** Default to private, then `pub(crate)`, then `pub`.
8. **Prefer iterators to index loops.** They are clearer and avoid bounds checks.
9. **Use `let ... else` for early returns** and let chains (1.88+) for nested `if let`.
10. **Write no `unsafe`.** See above.

## Most common mistakes

- Holding a borrow across a call that needs `&mut self`: shorten the borrow by copying out
  the small value first, or restructure into two steps.
- Returning a reference to a local: return the owned value instead.
- `.clone()` sprinkled to silence the borrow checker: fix the ownership shape instead.
- `fn f(s: &String)` or `fn f(v: &Vec<T>)`: use `&str` and `&[T]`.
- `String` errors (`Result<T, String>`): use a typed error.
- `?` losing context in applications: add `.context("what we were doing")` with anyhow.
- `pub` on everything: hides what is the real API and blocks refactors.
- `impl Trait` in a public return type when the caller needs to name the type: return a
  concrete type or a `Box<dyn Trait>`.
- Unused `Result`: `let _ = write()` silently drops errors. Handle or propagate them.
- Using a feature newer than the project's `rust-version`.

## Reference index

Read only the file the work touches.

| File | Read it when |
|---|---|
| `references/ownership-and-borrowing.md` | A borrow checker or lifetime error, choosing `&T` vs `T` vs `Cow`, smart pointers (`Box`, `Rc`, `Arc`), interior mutability, moving out of structs |
| `references/traits-and-generics.md` | Designing a trait, generic bounds, `impl Trait` vs `dyn Trait`, associated types, blanket impls, standard traits to derive or implement, async fn in traits |
| `references/error-handling.md` | Defining error types, `thiserror` vs `anyhow`, `?` and `From`, adding context, panics vs errors, mapping errors at layer boundaries |
| `references/type-driven-design.md` | Newtypes, validated types ("parse, don't validate"), state machines with enums, typestate builders, `#[non_exhaustive]`, units and IDs |
| `references/modules-and-idioms.md` | Module layout, visibility, re-exports, iterators, `Option`/`Result` combinators, common idioms, 2024 edition changes, MSRV rules |

## Done checklist

- [ ] No feature used that is newer than `rust-version` / the pinned toolchain.
- [ ] No `unsafe` anywhere; `#![forbid(unsafe_code)]` or `unsafe_code = "forbid"` is in place.
- [ ] No `unwrap()` on input you do not control.
- [ ] Errors are typed (library) or carry context (application).
- [ ] Public items are the smallest set that works.
- [ ] `cargo build`, `cargo clippy --all-targets -- -D warnings` and `cargo test` pass.
