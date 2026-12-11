# Unit and Integration Tests

**Contents**

- Where tests live
- Naming and shape
- Fixtures and test data
- Do / don't
- Checklist

How to lay out tests, name them and build test data. For fakes, `mockall` and async tests,
see `test-doubles-and-async.md`.

Checked against Rust 1.100.1, edition 2024 (December 2026).
Always use the versions in the project's `Cargo.lock`.

## Where tests live

| Kind | Location | Can see | Use for |
|---|---|---|---|
| Unit test | `#[cfg(test)] mod tests` at the bottom of the same file | Private items too | One function or type, edge cases, error paths |
| Integration test | `tests/*.rs` or `tests/<name>/main.rs` | Only the public API | How callers use the crate, end to end |
| Doc test | ` ``` ` blocks in `///` comments on public items | Only the public API | Showing and checking usage examples |

### Unit tests

```rust
pub fn slugify(title: &str) -> String {
    title
        .split_whitespace()
        .map(str::to_lowercase)
        .collect::<Vec<_>>()
        .join("-")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn joins_words_with_hyphens() {
        assert_eq!(slugify("Hello Big World"), "hello-big-world");
    }

    #[test]
    fn collapses_repeated_spaces() {
        assert_eq!(slugify("  a   b "), "a-b");
    }

    #[test]
    fn empty_title_gives_empty_slug() {
        assert_eq!(slugify(""), "");
    }
}
```

`#[cfg(test)]` means the module is compiled only for `cargo test`. Test-only helpers and
dev-dependencies stay out of the release build.

### Integration tests

Each file directly in `tests/` is compiled as its **own crate and its own binary**. With many
files, linking gets slow. Prefer one binary with modules:

```text
tests/
  it/
    main.rs        // mod users; mod orders; mod common;
    users.rs
    orders.rs
    common/mod.rs  // shared helpers
```

```rust
// tests/it/main.rs
mod common;
mod orders;
mod users;
```

```rust
// tests/it/users.rs
use crate::common::test_config;
use my_crate::users::register;

#[test]
fn registers_a_new_user() -> anyhow::Result<()> {
    let config = test_config();
    let user = register(&config, "ana@example.com")?;
    assert_eq!(user.email(), "ana@example.com");
    Ok(())
}
```

- Shared helpers go in `tests/common/mod.rs` (or `tests/it/common/mod.rs`). A plain
  `tests/common.rs` would be treated as its own empty test binary.
- Integration tests import the crate by name. They **cannot** import from a binary-only crate.
  Keep `main.rs` thin: parse arguments, build config, call `my_crate::run(config)`.
- Unused helpers in `common` trigger `dead_code` warnings in some binaries. Use them, or
  remove them. Do not silence the lint unless told to.

### Doc tests

Doc tests show real usage and fail when the example goes stale.

```rust
/// Parses a duration like `"5s"` or `"250ms"`.
///
/// ```
/// use std::time::Duration;
/// use my_crate::parse_duration;
///
/// assert_eq!(parse_duration("5s")?, Duration::from_secs(5));
/// assert!(parse_duration("five").is_err());
/// # Ok::<(), my_crate::ParseError>(())
/// ```
pub fn parse_duration(input: &str) -> Result<std::time::Duration, ParseError> {
    // ...
}
```

- A line starting with `# ` runs but is hidden from the rendered docs. The last line
  `# Ok::<(), E>(())` lets the example use `?`.
- Fence attributes: ` ```no_run ` (compile, do not run: network or file access),
  ` ```should_panic `, ` ```compile_fail ` (proves misuse does not compile), ` ```ignore `
  (avoid; it hides rot), ` ```text ` (not Rust).
- Run with `cargo test --doc`. `cargo-nextest` does not run doc tests.
- Doc tests run only for library crates.

## Naming and shape

- Name the behaviour, in snake_case, as a sentence: `returns_not_found_for_unknown_id`,
  `retries_twice_before_failing`. No `test_` prefix needed; the `#[test]` attribute says it.
- Group with nested modules when a type has many cases: `mod parse { mod errors { ... } }`.
- Arrange, act, assert. Leave a blank line between the three parts.
- One behaviour per test. Several asserts are fine when they check one outcome.

### Assertions

```rust
assert_eq!(actual, expected); // shows both values on failure
assert!(matches!(err, ParseError::Empty)); // check an enum variant
assert!(msg.contains("timeout"), "got: {msg}"); // custom message
```

- Put `actual` first and `expected` second, and keep that order everywhere in the project.
- For errors, match the variant, not the `Display` text. Text changes; variants are the
  contract.
- Use `pretty_assertions` (1.4.1) only if the project already uses it; it gives a diff for
  large structs.

### Results and panics

```rust
#[test]
fn reads_config() -> anyhow::Result<()> {
    let dir = tempfile::tempdir()?; // tempfile, if the project has it
    let path = dir.path().join("app.toml");
    std::fs::write(&path, "port = 8080")?;

    let config = load_config(&path)?;

    assert_eq!(config.port, 8080);
    Ok(())
}

#[test]
#[should_panic(expected = "index out of range")]
fn panics_on_bad_index() {
    Grid::new(2, 2).cell(5, 5);
}
```

- Return `Result` so setup can use `?`. A test that returns `Err` fails with the error.
- Always give `#[should_panic]` an `expected` text. Without it, any panic passes.
- Prefer returning and checking an error over `#[should_panic]` for anything a caller can
  handle.

### Slow or special tests

```rust
#[test]
#[ignore = "needs a running Docker daemon"]
fn full_stack_smoke() { /* ... */
}
```

Run them with `cargo test -- --ignored` (only ignored) or `--include-ignored` (all). Always
give the reason.

## Fixtures and test data

Build test data with small functions, not copy-pasted literals.

```rust
#[cfg(test)]
pub(crate) mod fixtures {
    use super::*;

    pub fn user() -> User {
        User {
            id: 1,
            email: "ana@example.com".into(),
            active: true,
        }
    }

    pub fn inactive_user() -> User {
        User {
            active: false,
            ..user()
        }
    }
}
```

- One "valid" fixture, plus small changes with struct update syntax (`..user()`), keeps each
  test focused on the one field it cares about.
- For complex types, a test builder (`UserBuilder::new().email("x").build()`) is fine. Keep it
  under `#[cfg(test)]` or in `tests/common`.
- Files used by tests go in `tests/fixtures/` and are found with
  `concat!(env!("CARGO_MANIFEST_DIR"), "/tests/fixtures/input.json")`. Never use a path
  relative to the current directory; the runner may start elsewhere.
- Temporary files go in `tempfile::tempdir()`, which is cleaned up on drop.

### Table tests

Plain Rust works for a list of cases:

```rust
#[test]
fn parses_known_units() {
    let cases = [("5s", 5_000), ("250ms", 250), ("2m", 120_000)];
    for (input, expected_ms) in cases {
        let got = parse_duration(input).unwrap().as_millis();
        assert_eq!(got, expected_ms, "input: {input}");
    }
}
```

If the project already uses `rstest` (0.29.1) or `test-case` (3.4.1), use them so each case
reports on its own:

```rust
use rstest::rstest;

#[rstest]
#[case("5s", 5_000)]
#[case("250ms", 250)]
fn parses_known_units(#[case] input: &str, #[case] expected_ms: u128) {
    assert_eq!(parse_duration(input).unwrap().as_millis(), expected_ms);
}
```

Do not add either crate only for this.

## Do / don't

**Do**

- Write the failing test first when fixing a bug; it proves the fix.
- Cover the error paths, not just the happy path.
- Keep tests deterministic: fixed seeds, fixed clocks, fixed data.
- Delete tests that no longer describe real behaviour.

**Don't**

- Don't sleep to wait for something.
- Don't use real network services, real wall-clock time or fixed ports.
- Don't make a private item `pub` only to test it. Test it from its own module's unit tests.
- Don't silence lints in test code; `cargo clippy --all-targets` checks tests too.

## Checklist

- [ ] Unit tests sit in `#[cfg(test)] mod tests` beside the code; integration tests use only
      the public API.
- [ ] Each test name states one behaviour; error paths are covered.
- [ ] Public items have doc examples, and `cargo test --doc` passes.
- [ ] `cargo clippy --all-targets -- -D warnings` and the full test run pass.
