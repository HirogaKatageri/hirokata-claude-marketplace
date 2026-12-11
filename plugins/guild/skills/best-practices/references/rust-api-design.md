# Rust — API Design

**Contents**

- 1. Naming
- 2. Function signatures
- 3. Common traits
- 4. Conversions: `From`, `TryFrom`, `AsRef`
- 5. Constructors, `Default` and builders
- 6. Invariants and visibility
- 7. `#[non_exhaustive]` and sealed traits
- 8. Semver hazards
- 9. Do / Don't
- 10. Checklist

How to shape public Rust APIs so they are easy to use, hard to misuse and safe to evolve. Based on the Rust API Guidelines (<https://rust-lang.github.io/api-guidelines/>) and the Cargo SemVer reference (<https://doc.rust-lang.org/cargo/reference/semver.html>).

The project's existing API style wins. Apply these rules to new code and to code the plan asks you to change.

"Public" here means reachable from outside the crate. Inside a single binary crate, most of this still helps readability, but semver hazards (section 8) only matter for libraries other crates use.

## 1. Naming

Rust has strong naming conventions. Callers guess method names from them.

| Item | Case | Example |
|---|---|---|
| Types, traits, enum variants | `UpperCamelCase` | `HttpClient`, `Uuid` (acronyms are one word: `Uuid`, not `UUID`) |
| Functions, methods, modules, locals | `snake_case` | `parse_header` |
| Constants and statics | `SCREAMING_SNAKE_CASE` | `MAX_RETRIES` |
| Type parameters | short `UpperCamelCase` | `T`, `K`, `V`, `E` |
| Lifetimes | short lowercase | `'a`, `'de` |
| Cargo features | plain words, no `use-` or `with-` prefix | `serde`, not `use-serde` |

Conversion method prefixes tell the caller the cost and ownership:

| Prefix | Cost | Ownership | Example |
|---|---|---|---|
| `as_` | Free | borrowed → borrowed | `str::as_bytes` |
| `to_` | Expensive (may allocate) | borrowed → owned, or `Copy` → value | `str::to_owned`, `Path::to_path_buf` |
| `into_` | Variable | owned → owned (consumes `self`) | `String::into_bytes` |

Other rules:

- Getters have no `get_` prefix: `fn name(&self) -> &str`, not `get_name`. Exception: `get` when there is only one obvious thing to get, like `Cell::get`, or a lookup like `HashMap::get`.
- Mutable getter: `name_mut`.
- Iterator methods: `iter`, `iter_mut`, `into_iter`. Iterator types are named after the method: `Iter`, `IterMut`, `IntoIter`.
- Constructors: `new`, `with_capacity`, `from_parts`. Fallible constructors return `Result` and can still be called `new` or `try_new`, matching the codebase.
- Predicates start with `is_` or `has_`.
- Word order is consistent: `ParseIntError`, `ParseFloatError` — verb then object then `Error`.

Clippy checks many of these (`wrong_self_convention`, `module_name_repetitions` in the pedantic group).

## 2. Function signatures

Accept the most general input; return the most specific output.

```rust
use std::path::Path;

// Good: takes &str, &String, Box<str>... and any path-like value.
pub fn greet(name: &str) -> String {
    format!("Hello, {name}")
}

pub fn read_config(path: impl AsRef<Path>) -> std::io::Result<String> {
    std::fs::read_to_string(path.as_ref())
}
```

Do:

- Take `&str` over `&String`, `&[T]` over `&Vec<T>`, `impl AsRef<Path>` for paths. Clippy's `ptr_arg` flags the first two.
- Take ownership (`String`, `Vec<T>`) only when the function stores the value. Then let the caller decide whether to clone.
- Use `impl Into<String>` for a constructor that stores a string, so callers can pass `&str` or `String`.
- Return concrete types or `impl Iterator<Item = T>` instead of `Box<dyn Iterator>` when you can.
- Use `&mut self` methods over `self`-consuming ones unless the method really ends the value's life.

Don't:

- Use `bool` parameters that make calls unreadable (`connect(true, false)`). Use an enum or a builder.
- Return `Option<T>` when the caller needs to know why it failed. Return `Result<T, E>`.
- Over-generalise. A generic parameter that has one caller adds compile time and noise.

## 3. Common traits

Callers expect standard traits. Missing ones force wrappers.

Implement (usually with `derive`) whenever it makes sense:

- `Debug` — on every public type. Hide secrets with a manual impl (see `guild:rust-backend`).
- `Clone`, `Copy` (only for small plain data), `PartialEq`, `Eq`, `Hash`, `PartialOrd`, `Ord`.
- `Default` — when an obvious empty or default value exists.
- `Display` — for errors and for values users read.
- `serde::Serialize` / `Deserialize` — behind a `serde` feature in libraries.
- `Send` and `Sync` come automatically; keep them. An `Rc` or `RefCell` field silently removes them, which breaks async callers.

rustc's `missing_debug_implementations` (allow by default) and Clippy's `missing_trait_methods` (restriction group) help in libraries. Turn on `missing_debug_implementations` in published libraries.

## 4. Conversions: `From`, `TryFrom`, `AsRef`

Use the standard conversion traits instead of custom method names.

- Implement `From<A> for B` when the conversion cannot fail and loses nothing. You get `Into` for free. Never implement `Into` directly.
- Implement `TryFrom<A> for B` when it can fail. `TryInto` comes for free.
- Implement `AsRef<T>` for cheap borrowed views (`AsRef<str>`, `AsRef<[u8]>`, `AsRef<Path>`).
- Implement `FromStr` for parsing from text, so `"8080".parse::<Port>()` works.
- `From` for error types lets `?` convert errors. `thiserror`'s `#[from]` writes it for you.

```rust
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Port(u16);

#[derive(Debug, thiserror::Error)]
#[error("port must be between 1 and 65535, got {0}")]
pub struct InvalidPort(u32);

impl TryFrom<u32> for Port {
    type Error = InvalidPort;

    fn try_from(value: u32) -> Result<Self, Self::Error> {
        match u16::try_from(value) {
            Ok(p) if p != 0 => Ok(Self(p)),
            _ => Err(InvalidPort(value)),
        }
    }
}

impl From<Port> for u16 {
    fn from(port: Port) -> Self {
        port.0
    }
}

impl fmt::Display for Port {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.0.fmt(f)
    }
}
```

Don't:

- Implement `From` for a lossy or surprising conversion. Use a named method (`to_lossy_string`).
- Implement `Deref` to make a newtype "inherit" methods. `Deref` is for smart pointers. Expose the needed methods or an `as_inner(&self)`.

## 5. Constructors, `Default` and builders

Pick by the number of options:

| Situation | Use |
|---|---|
| 0–3 required values, no options | `new(a, b)` |
| Many optional settings with sensible defaults | `Default` plus struct update syntax, or a builder |
| Settings that need validation, or must be set in an order | A builder whose `build()` returns `Result` |

```rust
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct Client {
    timeout: Duration,
    retries: u32,
    user_agent: String,
}

#[derive(Debug, Clone)]
#[must_use = "a builder does nothing until you call `build`"]
pub struct ClientBuilder {
    timeout: Duration,
    retries: u32,
    user_agent: String,
}

impl Default for ClientBuilder {
    fn default() -> Self {
        Self {
            timeout: Duration::from_secs(30),
            retries: 3,
            user_agent: concat!(env!("CARGO_PKG_NAME"), "/", env!("CARGO_PKG_VERSION")).to_owned(),
        }
    }
}

impl ClientBuilder {
    pub fn timeout(mut self, timeout: Duration) -> Self {
        self.timeout = timeout;
        self
    }

    pub fn retries(mut self, retries: u32) -> Self {
        self.retries = retries;
        self
    }

    pub fn user_agent(mut self, ua: impl Into<String>) -> Self {
        self.user_agent = ua.into();
        self
    }

    pub fn build(self) -> Result<Client, BuildError> {
        if self.timeout.is_zero() {
            return Err(BuildError::ZeroTimeout);
        }
        Ok(Client {
            timeout: self.timeout,
            retries: self.retries,
            user_agent: self.user_agent,
        })
    }
}

#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum BuildError {
    #[error("timeout must be greater than zero")]
    ZeroTimeout,
}

impl Client {
    pub fn builder() -> ClientBuilder {
        ClientBuilder::default()
    }
}
```

Rules:

- Builder setters take `self` by value and return `Self`, so calls chain in one expression.
- Mark builders and pure functions whose result must be used with `#[must_use]`. Clippy's `must_use_candidate` (pedantic) suggests places.
- If `Default` exists, `new()` with no arguments should do the same thing (clippy `new_without_default`).
- A derive-based builder crate (for example `bon` or `typed-builder`) is fine if the project already uses one. Do not add one for a single type.

## 6. Invariants and visibility

- Keep fields private when the type has an invariant. A public field means any caller can break it.
- Use newtypes to make invalid states unrepresentable (`Email`, `NonEmptyVec`). See `guild:rust-core`.
- Default to private; widen to `pub(crate)`, then `pub`, only when needed. Use `pub(crate)` freely inside a crate.
- Re-export the public surface from `lib.rs` so callers write `mycrate::Client`, not `mycrate::client::inner::Client`.
- Do not expose types from a dependency in your public API unless you mean to tie your major version to theirs (see section 8).

## 7. `#[non_exhaustive]` and sealed traits

`#[non_exhaustive]` tells other crates the type may grow.

- On an enum: callers must add a `_ =>` arm, so adding a variant is not a breaking change.
- On a struct: callers cannot build it with a struct literal or destructure it without `..`, so adding a field is not breaking. Give it a constructor or builder.
- On a variant: callers cannot build that variant outside the crate.

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
#[non_exhaustive]
pub enum Format {
    Json,
    Yaml,
}
```

Use it on public error enums and on configuration or option structs. Do not use it on enums that are complete by nature (`Ordering`, `Direction { Up, Down }`), because it forces every caller to write a useless arm.

A sealed trait is public to use but cannot be implemented outside the crate. Then you can add methods later without breaking anyone.

```rust
mod private {
    pub trait Sealed {}
}

/// Formats a value for the wire. This trait is sealed.
pub trait WireFormat: private::Sealed {
    fn encode(&self) -> Vec<u8>;
}

pub struct Json;
impl private::Sealed for Json {}
impl WireFormat for Json {
    fn encode(&self) -> Vec<u8> {
        Vec::new()
    }
}
```

The `private` module is not reachable from outside, so nobody else can implement `Sealed`, so nobody else can implement `WireFormat`. Say "this trait is sealed" in its docs.

## 8. Semver hazards

For a published library, a breaking change needs a major version bump (or a minor bump before 1.0: `0.4 → 0.5`). The full list is in the Cargo SemVer reference. The common ones:

| Change | Breaking? | Why |
|---|---|---|
| Removing or renaming any public item | Yes | Callers no longer compile |
| Adding a variant to an exhaustive enum | Yes | Callers' `match` stops being exhaustive |
| Adding a public field to a struct with all-public fields and no `#[non_exhaustive]` | Yes | Struct literals stop compiling |
| Adding a private field to a struct that had only public fields | Yes | Same reason |
| Adding a method to a trait without a default body | Yes | Every implementor breaks |
| Adding a trait method with a default body | Usually no (possible name clash) | — |
| Adding a generic parameter without a default | Yes | Every use site must change |
| Tightening a bound (`T: Clone` → `T: Clone + Send`) | Yes | Some callers no longer qualify |
| A type stops being `Send`, `Sync` or `Unpin` (for example, an `Rc` field) | Yes | Async and threaded callers break |
| Making a public function `const` | No | — |
| Removing `const` from a function | Yes | — |
| Raising `rust-version` | Treated as minor by many projects; say it in the changelog | Older toolchains can no longer build |
| Upgrading a dependency whose types appear in your public API to a new major | Yes | Callers' types no longer match |
| Removing a Cargo feature | Yes | Callers that enabled it fail |
| Making a default feature non-default | Yes | Callers silently lose functionality |

Check with `cargo semver-checks` (0.52.0 checked December 2026) before releasing a library: `cargo semver-checks check-release`. It compares against the last published version on crates.io.

## 9. Do / Don't

Do:

- Return `Result<T, E>` with a typed, `#[non_exhaustive]` error enum from libraries.
- Implement `Debug` on every public type and `Display` + `std::error::Error` on every error.
- Accept borrowed, general inputs; return owned, concrete outputs.
- Seal traits you may need to extend.
- Write a doc example for every main entry point.

Don't:

- Panic in a library on bad input. Return an error. If a panic is part of the contract, document it under `# Panics`.
- Use `Box<dyn Error>` or `anyhow::Error` in a library's public API. Those are for applications.
- Expose dependency types publicly by accident (for example, returning `reqwest::Error`). Wrap them.
- Add `pub` just to make a test compile. Put the test in the same module or test the public surface.

## 10. Checklist

- [ ] Names follow the case rules and the `as_` / `to_` / `into_` convention; no `get_` getters.
- [ ] Inputs are borrowed and general (`&str`, `&[T]`, `impl AsRef<Path>`) unless stored.
- [ ] Every public type has `Debug`; common traits derived where they make sense.
- [ ] Conversions use `From` / `TryFrom` / `AsRef` / `FromStr`, not ad-hoc names.
- [ ] Types with invariants have private fields and validating constructors.
- [ ] Public enums and option structs that may grow are `#[non_exhaustive]`.
- [ ] Traits that may gain methods are sealed or have default bodies.
- [ ] No dependency types leak into the public API by accident.
- [ ] For a published library, `cargo semver-checks check-release` passes or the version bump matches.
- [ ] Every public item is documented, with `# Errors` and `# Panics` sections where they apply.
