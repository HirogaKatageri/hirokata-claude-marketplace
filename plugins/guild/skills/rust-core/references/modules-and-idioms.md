# Modules, Idioms, Editions and MSRV

**Contents**

- Module layout
- Visibility
- Iterators
- Option and Result combinators
- Control-flow idioms
- Everyday idioms
- Rust 2024 edition
- Minimum supported Rust version (MSRV)
- Do / Don't
- Checklist

How to lay code out, what to make public, and the everyday idioms that make Rust read well.
Ends with the 2024 edition changes and the rules for the minimum supported Rust version
(MSRV). Workspace and crate layout, lints and rustfmt live in `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).

## Module layout

Prefer the modern file layout: `foo.rs` next to a `foo/` folder. Avoid new `mod.rs` files
unless the project already uses them; then stay consistent.

```text
src/
  lib.rs          // mod config; mod store;
  config.rs
  store.rs        // mod postgres; mod memory;
  store/
    postgres.rs
    memory.rs
```

```rust
// src/lib.rs
#![forbid(unsafe_code)]

mod config;
mod store;

pub use config::Config; // public API, flat and easy to import
pub use store::{Store, StoreError};
```

Rules:

- Group code by **feature or domain** (`orders`, `billing`), not by kind (`models`, `utils`).
- `lib.rs` holds the logic. `main.rs` stays thin: parse input, build things, call the library.
  This makes the logic testable from `tests/` (see `guild:rust-testing`).
- Keep the public API flat with `pub use` re-exports, so users write `mycrate::Config`, not
  `mycrate::config::types::Config`.
- Avoid glob imports (`use foo::*`) except for a crate's `prelude` and `use super::*` in tests.
- Import paths: `crate::` for your own crate, `super::` only for the parent. Group `use`
  lines as std, external crates, then local; rustfmt orders inside groups.

## Visibility

Start private. Widen only when something outside needs it.

| Modifier | Visible to |
|---|---|
| (none) | the current module and its children |
| `pub(super)` | the parent module |
| `pub(crate)` | the whole crate |
| `pub(in crate::a::b)` | that module path |
| `pub` | everyone, if every parent module is reachable too |

- In a binary crate, use `pub(crate)` for items shared across modules. `pub` there means the
  same thing but suggests a public API that does not exist.
- The `unreachable_pub` lint flags `pub` items that are not reachable from outside.
- Struct fields are private by default. Keep them private on types with rules (see
  `type-driven-design.md`); public fields are fine on plain data (config, DTOs).
- Test-only helpers: `#[cfg(test)]` items or a `pub(crate)` helper module.

## Iterators

Iterators are lazy. Nothing runs until something consumes them (`collect`, `sum`, `for`,
`count`, `last`, `find`).

```rust
let names: Vec<&str> = vec!["ada", "grace", "", "linus"];

// iter(): &T   iter_mut(): &mut T   into_iter(): T (consumes the collection)
let upper: Vec<String> = names
    .iter()
    .filter(|n| !n.is_empty())
    .map(|n| n.to_uppercase())
    .collect();
```

Useful adaptors and consumers:

| Need | Use |
|---|---|
| Transform and drop `None`s | `filter_map` |
| Flatten nested lists | `flat_map`, `flatten` |
| Index alongside the item | `enumerate` |
| Walk two lists together | `zip` |
| First match | `find`, `position`, `find_map` |
| Any / all | `any`, `all` |
| Totals | `sum`, `product`, `count`, `min_by_key`, `max_by_key` |
| Fold with early exit | `try_fold`, `try_for_each` |
| Fixed windows over a slice | `windows(n)`, `chunks(n)`, `array_windows::<N>()` (1.94), `as_chunks::<N>()` (1.88) |
| Look at the next item | `peekable` with `peek`, `next_if` |
| Build from a closure | `std::iter::from_fn`, `std::iter::successors` |
| Repeat a value n times | `std::iter::repeat_n` (1.82) |
| Remove matching items and keep them | `Vec::extract_if` (1.87), `HashMap::extract_if` (1.88) |
| Remove matching items | `retain`, `retain_mut` |

**Collect into `Result` to stop at the first error:**

```rust
fn parse_all(raw: &[&str]) -> Result<Vec<u32>, std::num::ParseIntError> {
    raw.iter().map(|s| s.parse::<u32>()).collect()
}
```

**Collect into a map:**

```rust
use std::collections::HashMap;

let by_len: HashMap<usize, Vec<&str>> =
    ["a", "bb", "cc"]
        .into_iter()
        .fold(HashMap::new(), |mut m, w| {
            m.entry(w.len()).or_default().push(w);
            m
        });
```

Pre-size when you know the length: `Vec::with_capacity(n)`, or let `collect` do it from the
iterator's size hint. Prefer iterators over `for i in 0..v.len()` index loops: no bounds
checks, no off-by-one bugs.

Implement `Iterator` for your own types by writing only `next`. All adaptors come for free.

## Option and Result combinators

| Goal | Option | Result |
|---|---|---|
| Change the inner value | `map` | `map`, `map_err` |
| Chain another fallible step | `and_then` | `and_then` |
| Fallback value | `unwrap_or(v)`, `unwrap_or_else(f)`, `unwrap_or_default()` | same |
| Fallback option/result | `or`, `or_else` | `or_else` |
| Convert | `ok_or(e)`, `ok_or_else(f)` | `ok()`, `err()` |
| Test with a condition | `is_some_and(f)`, `is_none_or(f)` (1.82) | `is_ok_and(f)`, `is_err_and(f)` |
| Keep if condition holds | `filter(f)` | |
| Borrow the inside | `as_ref()`, `as_deref()`, `as_mut()` | `as_ref()`, `as_deref()` |
| Take out, leave `None` | `take()`, `take_if(f)` (1.80) | |
| Replace | `replace(v)`, `insert(v)`, `get_or_insert_with(f)` | |
| Flip `Option<Result>` | `transpose()` | `transpose()` |
| Flatten | `flatten()` | `flatten()` (1.89) |
| Side effect | `inspect(f)` | `inspect`, `inspect_err` |

```rust
fn display_name(nick: Option<&str>, full: &str) -> String {
    nick.filter(|n| !n.trim().is_empty())
        .map_or_else(|| full.to_string(), str::to_string)
}

fn timeout_secs(raw: Option<&str>) -> Result<Option<u64>, std::num::ParseIntError> {
    raw.map(str::parse).transpose()
}
```

Use combinators for one or two steps. For longer logic, a `match` or `let ... else` is
easier to read.

## Control-flow idioms

**`let ... else`** for "get it or leave":

```rust
fn user_id(header: Option<&str>) -> Result<u64, &'static str> {
    let Some(raw) = header else {
        return Err("missing header");
    };
    let Ok(id) = raw.parse::<u64>() else {
        return Err("header is not a number");
    };
    Ok(id)
}
```

**Let chains** (Rust 1.88+, 2024 edition only) replace nested `if let`:

```rust
fn admin_email(user: Option<&User>) -> Option<&str> {
    if let Some(u) = user
        && u.is_admin
        && let Some(email) = u.email.as_deref()
    {
        return Some(email);
    }
    None
}

struct User {
    is_admin: bool,
    email: Option<String>,
}
```

**if-let guards in `match`** (Rust 1.95+):

```rust
fn classify(input: &str) -> &'static str {
    match input {
        "" => "empty",
        s if let Ok(n) = s.parse::<i64>()
            && n < 0 =>
        {
            "negative number"
        }
        s if s.parse::<i64>().is_ok() => "number",
        _ => "text",
    }
}
```

**`matches!`** for a quick boolean test; **`assert_matches!`** (Rust 1.96+) in tests. `assert_matches!` is
not in the prelude: import it with `use std::assert_matches;`.

```rust
let is_vowel = matches!(c, 'a' | 'e' | 'i' | 'o' | 'u');
```

## Everyday idioms

- **Entry API** for maps: `*counts.entry(key).or_insert(0) += 1;`
- **`mem::take` / `Option::take`** to move out of `&mut` (see
  `ownership-and-borrowing.md`).
- **Inline format arguments:** `format!("{name} is {age}")`, not `format!("{} is {}", name, age)`.
- **Shadowing** to change a value's type while keeping its name:
  `let port: u16 = port.parse()?;`
- **`Default` + struct update:** `Config { verbose: true, ..Default::default() }`.
- **`impl Into<String>` / `impl AsRef<Path>`** in constructors for caller convenience.
- **`#[must_use]`** on functions whose return value is the whole point (builders, pure
  functions returning new values).
- **`#[expect(lint, reason = "...")]`** (1.81) instead of `#[allow]` when silencing a lint
  locally; it warns when the lint no longer fires. Only add it when the plan or reviewer
  allows silencing; the default is to fix the lint.
- **Lazy statics:** `static RE: LazyLock<Regex> = LazyLock::new(|| ...);` (1.80). No
  `lazy_static!`, no `once_cell` in new code; see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).
- **Arrays from a function:** `std::array::from_fn(|i| i * 2)`; for a `Vec`, `(0..n).map(f).collect()`
  (or `Vec::from_fn(n, |i| ...)`, new in 1.100).
- **Prefix handling:** `strip_prefix` returns `Option`; `trim_prefix` (1.100) returns the
  string unchanged when the prefix is missing.
- **`bool::toggle()`** (1.100) instead of `flag = !flag`.
- **Removing by an index that may be out of range:** `Vec::try_remove(i)` (1.101) returns
  `None`; `Vec::remove` panics.
- **Splitting a slice once:** `split_once(|x| ..)` / `rsplit_once(..)` (1.101) take a
  predicate and return the parts before and after the matching element, without it.
- **Owned `char` iterator:** `s.into_chars()` (1.101) takes the `String`, so the iterator
  can be returned without borrowing from a local.
- **`vec![x; n]`**, never `std::vec::from_elem` (deprecated in 1.101).
- **Hiding a secret in a hand-written `Debug`:** `.field_with("token", |f| f.write_str("<redacted>"))`
  (1.101) prints your text in place of the value.
- **Early returns** over deep nesting. Keep the happy path at the left margin.
- **`Self`** inside `impl` blocks instead of repeating the type name.
- **Sorting:** `sort_unstable` / `sort_unstable_by_key` unless you need stable order.

## Rust 2024 edition

Stable since Rust 1.85 (February 2025). Set with `edition = "2024"` in `Cargo.toml`. Crates
on different editions work together. Do not change a crate's edition unless the plan asks.
To migrate: `cargo fix --edition`, then change the field, then `cargo build` and review.

Changes that affect everyday code:

| Change | What it means |
|---|---|
| `impl Trait` return types capture all in-scope lifetimes | Use `+ use<..>` to capture fewer (see `traits-and-generics.md`) |
| `if let` temporaries drop before `else` | A lock guard in `if let x = m.lock()...` no longer lives into `else`; fixes deadlocks |
| Tail expression temporaries drop before locals | `*mutex.lock().unwrap()` as a block's last expression now compiles |
| Let chains allowed (1.88+) | Only in 2024-edition crates |
| `std::env::set_var` / `remove_var` are `unsafe` | Never call them. Pass config explicitly; in tests, inject values instead of mutating the environment |
| `static mut` references are denied | Use atomics, `Mutex`, `OnceLock` / `LazyLock` |
| `unsafe extern`, `#[unsafe(no_mangle)]`, `unsafe_op_in_unsafe_fn` warns | Not relevant: guild code has no `unsafe` |
| Never type fallback is `!` | Rarely matters; affects code that ignores a generic return value. Since Rust 1.100 this applies to every edition |
| `gen` is a reserved keyword | Rename identifiers called `gen` (or write `r#gen`) |
| `Future` and `IntoFuture` in the prelude | No `use std::future::Future;` needed |
| `Box<[T]>` iterates by value | `boxed_slice.into_iter()` yields `T` |
| `expr` macro fragment also matches `const {}` and `_` | Use `expr_2021` for the old behavior |
| Cargo resolver 3 is the default | Dependency resolution prefers versions compatible with `rust-version` |
| rustfmt style edition 2024 | Version-aware sorting; formatting may change after migration |
| Rustdoc merges doctests | Faster doc tests; a doctest that depends on running alone may need `standalone_crate` |

## Minimum supported Rust version (MSRV)

The MSRV is the oldest compiler a crate promises to build on. It is set in `Cargo.toml`:

```toml
[package]
edition = "2024"
rust-version = "1.88"   # 2024 edition needs at least 1.85
```

Rules:

1. **Read it before writing code.** Every feature, std API and dependency version must work
   on that compiler. The `SKILL.md` table lists when recent features became stable. For any
   std API not listed, check the "Stable since" note on docs.rs/doc.rust-lang.org.
2. Clippy reads `rust-version` and will not suggest APIs newer than it.
3. Cargo's resolver 3 (default on the 2024 edition) picks dependency versions that support
   `rust-version` when possible. Adding a new dependency can still raise the effective MSRV:
   check the dependency's own `rust-version`.
4. Verify on the MSRV when the toolchain is installed: `cargo +1.88 check --all-targets`.
   If the project uses `cargo-msrv` or a CI job for it, run that.
5. Do not raise the MSRV as a side effect. If a task truly needs a newer compiler, report it
   so the plan can decide.
6. `rust-toolchain.toml` pins the compiler used to **build** the project; it may be newer
   than the MSRV. The MSRV is still the limit for library crates others depend on.
7. Applications that only ship binaries often track latest stable. Follow what the project
   states.

## Do / Don't

Do:

- Group modules by feature and keep `main.rs` thin.
- Start private; re-export the public API flat from `lib.rs`.
- Use iterator chains, `collect::<Result<_, _>>()`, and the entry API.
- Use `let ... else`, and let chains / if-let guards when the MSRV allows.
- Check every new API against `rust-version`.

Don't:

- Create a `utils` or `common` grab-bag module.
- Make items `pub` in a binary crate.
- Write `for i in 0..v.len()` when an iterator works.
- Call `std::env::set_var` (it is `unsafe` in the 2024 edition).
- Change the edition or MSRV without being asked.

## Checklist

- [ ] New modules follow the project's layout style (`foo.rs` + `foo/`, or `mod.rs` if
      the project uses it).
- [ ] Visibility is the narrowest that works; no stray `pub` in binaries.
- [ ] Index loops replaced by iterators where it reads better.
- [ ] Long combinator chains rewritten as `match` / `let ... else` for clarity.
- [ ] Every std API and language feature used is stable on the project's `rust-version`.
- [ ] No `std::env::set_var`, no `static mut`.
- [ ] `cargo build`, `cargo clippy --all-targets` and `cargo test` pass.
