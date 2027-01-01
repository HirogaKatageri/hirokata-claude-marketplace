# Error Handling

**Contents**

- Which tool when
- The `?` operator
- Library errors with thiserror
- Application errors with anyhow
- Converting between error types at boundaries
- Option handling
- Panics
- Errors and logging
- Result in `main` and tests
- Do / Don't
- Checklist

Rust has no exceptions. A function that can fail returns `Result<T, E>`. A value that may be
missing is `Option<T>`. A bug that should never happen is a `panic!`. Pick the right one and
make errors easy to act on.

Versions checked (December 2026): `thiserror` 2.0.30, `anyhow` 1.0.106. Use the versions in
the project's `Cargo.lock`.

## Which tool when

| Situation | Use |
|---|---|
| Library crate, or a module whose callers branch on the failure kind | `thiserror` enum |
| Application binary (`main`, CLI command, background job) | `anyhow::Result` with `.context()` |
| Value may legitimately be absent | `Option<T>` |
| Broken invariant, programmer error | `panic!`, `unreachable!`, `expect("why this holds")` |
| Tests | `unwrap()` / `expect()` are fine; or return `anyhow::Result<()>` |

A service (axum) usually has both: typed errors in the domain layer, mapped to HTTP responses
at the edge. That mapping lives in `guild:rust-backend`. Exit codes and human-readable CLI
errors live in `guild:rust-cli`.

## The `?` operator

`?` returns early with the error, converting it with `From::from` on the way out.

```rust
use std::fs;
use std::io;

fn read_port(path: &str) -> Result<u16, io::Error> {
    let text = fs::read_to_string(path)?;
    let port = text
        .trim()
        .parse::<u16>()
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    Ok(port)
}
```

`?` also works on `Option` inside a function that returns `Option`. It does **not** mix:
convert with `.ok_or(...)` / `.ok_or_else(...)` or `.ok()`.

## Library errors with thiserror

Define one error enum per module or per public operation family. Each variant is a case the
caller might handle differently.

```rust
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ConfigError {
    #[error("config file not found at {path}")]
    NotFound { path: String },

    #[error("could not read config file")]
    Io(#[from] std::io::Error),

    #[error("invalid value for `{key}`: {value}")]
    InvalidValue { key: String, value: String },

    #[error("config is not valid TOML")]
    Parse(#[source] toml::de::Error),
}
```

(The `toml` crate is only an example source error here; use whatever parser the project has.)

Attribute rules:

- `#[error("...")]` writes the `Display` text. Fields go in by name `{path}` or index `{0}`.
- `#[from]` generates `From<Source> for ConfigError`, so `?` converts automatically. It also
  marks the field as the `source()`. Only one variant may have `#[from]` for a given type.
- `#[source]` marks the cause without generating `From`. Use it when the same source type
  can mean different things and you want the caller to choose the variant with `map_err`.
- A generic error enum that boxes itself as its source (`Box<Self>` or `Option<Box<Self>>`)
  needs `thiserror` 2.0.30; earlier versions can fail to compile it with an overflow (E0275)
  ([issue #317](https://github.com/dtolnay/thiserror/issues/317),
  [2.0.29](https://github.com/dtolnay/thiserror/releases/tag/2.0.29),
  [2.0.30](https://github.com/dtolnay/thiserror/releases/tag/2.0.30)).
- `#[error(transparent)]` forwards `Display` and `source()` to the inner error. Use it for an
  "other" or wrapper variant.

```rust
#[derive(Debug, thiserror::Error)]
pub enum StoreError {
    #[error("record {0} not found")]
    NotFound(u64),

    #[error("a record with this key already exists")]
    Duplicate,

    #[error(transparent)]
    Database(#[from] DatabaseError),
}

#[derive(Debug, thiserror::Error)]
#[error("database unavailable")]
pub struct DatabaseError;
```

**Display text style:** lowercase, no trailing period, and do **not** repeat the source
error's text. Reporters (anyhow, tracing) print the chain of `source()` themselves.
Repeating it prints the same message twice.

```rust
// Don't: #[error("could not read config: {0}")] Io(#[from] io::Error),
// Do:
#[derive(Debug, thiserror::Error)]
pub enum LoadError {
    #[error("could not read config")]
    Io(#[from] std::io::Error),
}
```

### thiserror 1.x to 2.x

If the project is on 1.x, keep it unless the plan asks to upgrade. Breaking changes in 2.0:

- The crate that uses `#[derive(Error)]` must depend on `thiserror` **directly** (a re-export
  from another crate is not enough).
- Raw identifiers in format strings (`{r#type}`) are rejected; write `{type}`.
- Tuple variants cannot mix `{0}` with extra positional format arguments.
- New: `#[error(fmt = path)]` for out-of-line formatting, a `std` feature that can be turned
  off for `no_std`.

### Keep errors cheap and stable

- Box large variants (`Box<BigError>`) so `Result<T, E>` stays small. Clippy's
  `result_large_err` warns about this.
- Mark public error enums `#[non_exhaustive]` so adding a variant is not a breaking change.
- Do not expose a dependency's error type in your public API unless you are happy to make a
  breaking release when that dependency changes major version. Wrap it with `#[source]`
  in a variant you own.

## Application errors with anyhow

`anyhow::Error` holds any error plus a chain of context messages. Use it where nobody will
match on the error kind: the top of a binary, a command handler, a job.

```rust
use anyhow::{Context, Result, bail, ensure};
use std::path::Path;

fn load_settings(path: &Path) -> Result<String> {
    let text = std::fs::read_to_string(path)
        .with_context(|| format!("reading settings from {}", path.display()))?;
    ensure!(
        !text.trim().is_empty(),
        "settings file {} is empty",
        path.display()
    );
    if text.len() > 1_000_000 {
        bail!("settings file is too large ({} bytes)", text.len());
    }
    Ok(text)
}

fn main() -> Result<()> {
    let settings = load_settings(Path::new("settings.toml"))?;
    println!("{} bytes", settings.len());
    Ok(())
}
```

Notes:

- `.context("...")` takes a fixed message. `.with_context(|| ...)` builds it lazily; use it
  when the message calls `format!`.
- Context says **what you were doing**, not what went wrong. "reading settings from x.toml",
  not "failed".
- `anyhow!("...")` makes an ad hoc error. `bail!` returns it. `ensure!` checks a condition.
- Print the whole chain with `{:#}` (one line) or `{:?}` (multi-line, with backtrace if
  `RUST_BACKTRACE=1`). Returning `Result` from `main` uses the `{:?}` form.
- To branch on a specific cause: `err.downcast_ref::<std::io::Error>()`.
- `.context()` also works on `Option`: `map.get(k).context("missing key")?`.

Do not return `anyhow::Error` from a library's public API. Callers lose the ability to
match on the failure.

## Converting between error types at boundaries

Each layer translates errors into the vocabulary of the layer above. Keep the original as the
`source` so nothing is lost.

```rust
#[derive(Debug, thiserror::Error)]
pub enum SignupError {
    #[error("email is already registered")]
    EmailTaken,
    #[error("storage failed")]
    Storage(#[source] StoreError),
}

fn signup(email: &str) -> Result<(), SignupError> {
    match insert_user(email) {
        Ok(()) => Ok(()),
        Err(StoreError::Duplicate) => Err(SignupError::EmailTaken),
        Err(other) => Err(SignupError::Storage(other)),
    }
}

fn insert_user(_email: &str) -> Result<(), StoreError> {
    Ok(()) // stand-in for the real store call
}
```

`map_err` is the short form when every error maps the same way:

```rust
fn find(id: u64) -> Result<String, SignupError> {
    lookup(id).map_err(SignupError::Storage) // a tuple variant is a function
}

fn lookup(id: u64) -> Result<String, StoreError> {
    Err(StoreError::NotFound(id))
}
```

## Option handling

```rust
fn first_word(s: &str) -> Option<&str> {
    s.split_whitespace().next()
}

fn port_from_env() -> Result<u16, String> {
    let raw = std::env::var("PORT").map_err(|_| "PORT is not set".to_string())?;
    raw.parse()
        .map_err(|_| format!("PORT is not a number: {raw}"))
}
```

Combinators (`map`, `and_then`, `ok_or_else`, `unwrap_or_default`, `is_some_and`,
`is_none_or`) are listed in `modules-and-idioms.md`.

## Panics

Panic only for bugs, never for bad input or failed I/O.

- `expect("reason")` over `unwrap()`: the message should say **why it cannot fail**.
  `expect("regex is a valid literal")`, not `expect("failed")`.
- Indexing `v[i]`, slicing `&s[a..b]`, integer overflow in debug, and `RefCell` conflicts all
  panic. Use `get`, `checked_add`, `try_borrow` on untrusted values.
- A panic in a spawned thread or task does not crash the process by default; check the join
  result.
- Do not use `catch_unwind` for control flow.

Clippy lints that help (configure them as in `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages)):
`unwrap_used`, `expect_used` (for library code), `panic`, `indexing_slicing` (strict).

## Errors and logging

- Log an error **once**, where it is handled, not at every layer that passes it up.
- Log with the full chain: `let chain = format!("{err:#}"); tracing::error!(error = %chain, "job failed");`.
  Details in `guild:rust-observability`.
- Never put secrets or personal data in error messages; they end up in logs.

## Result in `main` and tests

```rust
fn main() -> anyhow::Result<()> {
    run()?;
    Ok(())
}

fn run() -> anyhow::Result<()> {
    Ok(())
}

#[cfg(test)]
mod tests {
    #[test]
    fn parses_port() -> anyhow::Result<()> {
        let port: u16 = "8080".parse()?;
        assert_eq!(port, 8080);
        Ok(())
    }
}
```

For specific exit codes, see `guild:rust-cli`.

## Do / Don't

Do:

- Use `thiserror` enums in libraries and `anyhow` + `.context()` in applications.
- Keep the source error attached with `#[from]` or `#[source]`.
- Write lowercase Display messages that do not repeat the source.
- Mark public error enums `#[non_exhaustive]`.
- Use `expect` with a reason for real invariants.

Don't:

- Return `Result<T, String>` or `Box<dyn Error>` from a public library API.
- Use `unwrap()` on user input, file contents, network data or environment variables.
- Log and then return the same error (it gets logged twice).
- Swallow errors with `let _ =` or `.ok()` unless dropping them is the intent; add a comment.
- Leak a dependency's error type through your public API by accident.

## Checklist

- [ ] Library code returns typed errors; application code adds context.
- [ ] Every `?` across a layer boundary converts to that layer's error type.
- [ ] No `unwrap()` / `expect()` on data from outside the program.
- [ ] Display messages are lowercase, short, and do not repeat the source.
- [ ] Public error enums are `#[non_exhaustive]` and do not expose unstable dependency types.
- [ ] Each error is logged once, at the place it is handled.
- [ ] The project's installed `thiserror` major version is respected.
