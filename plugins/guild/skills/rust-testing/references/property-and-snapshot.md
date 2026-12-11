# Property Tests and Snapshot Tests

**Contents**

- proptest
- insta snapshots
- Do / don't
- Checklist

Two tools that catch what hand-written examples miss:

- **Property tests** (`proptest`) generate hundreds of random inputs and check that a rule
  always holds. When one fails, proptest shrinks it to the smallest failing input.
- **Snapshot tests** (`insta`) save the full output of a function to a file and compare
  against it on every run. Good for large or structured output that is tedious to assert by
  hand.

Checked against `proptest` 1.12.0, `insta` 1.49.0 and `cargo-insta` 1.49.0 (December 2026).
Use the versions in the project's `Cargo.lock`. Add either crate only when the plan needs it.

## proptest

```toml
[dev-dependencies]
proptest = "1"
```

### A first property

```rust
#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    proptest! {
        #[test]
        fn encode_then_decode_round_trips(input in any::<Vec<u8>>()) {
            let encoded = encode(&input);
            prop_assert_eq!(decode(&encoded)?, input);
        }

        #[test]
        fn slug_never_contains_spaces(title in ".{0,64}") {
            prop_assert!(!slugify(&title).contains(' '));
        }
    }
}
```

- Inside `proptest!`, use `prop_assert!` and `prop_assert_eq!`, not `assert!`. They return
  an error instead of panicking, which gives cleaner shrinking and messages.
- The body may use `?`; errors convert into a test failure.
- A string literal used as a strategy (`".{0,64}"`) is a regular expression the generated
  strings match.

### Good properties to look for

| Property | Example |
|---|---|
| Round trip | `parse(format(x)) == x`, `decode(encode(x)) == x` |
| Never panics | Any input to a parser returns `Ok` or `Err`, never a panic |
| Invariant holds | A sorted output is sorted and has the same length |
| Two ways agree | Fast path gives the same answer as a simple reference version |
| Idempotent | `normalize(normalize(x)) == normalize(x)` |

Do not re-implement the function inside the test. That checks nothing.

### Strategies

A strategy describes how to generate values.

```rust
use proptest::prelude::*;

// Ranges and built-in types
let small = 0u32..100;
let anything = any::<i64>();

// Collections
let names = prop::collection::vec("[a-z]{1,12}", 0..10);

// Choose between options
let status = prop_oneof![Just(Status::Active), Just(Status::Suspended)];

// Transform a value
let even = (0u32..1000).prop_map(|n| n * 2);

// Filter (use sparingly; too many rejections makes proptest give up)
let non_zero = any::<i32>().prop_filter("non-zero", |n| *n != 0);
```

Build domain types with `prop_compose!`:

```rust
prop_compose! {
    fn arb_user()(
        id in 1u64..1_000_000,
        email in "[a-z]{1,10}@[a-z]{1,10}\\.com",
        active in any::<bool>(),
    ) -> User {
        User { id, email, active }
    }
}

proptest! {
    #[test]
    fn serialized_user_round_trips(user in arb_user()) {
        let json = serde_json::to_string(&user)?;
        let back: User = serde_json::from_str(&json)?;
        prop_assert_eq!(back, user);
    }
}
```

- Prefer `prop_map` over `prop_filter`: build valid values instead of throwing away invalid
  ones.
- For a type used in many tests, implementing `Arbitrary` (or using the `proptest-derive`
  crate, if the project has it) lets you write `any::<User>()`.

### Configuration

```rust
proptest! {
    #![proptest_config(ProptestConfig::with_cases(64))]

    #[test]
    fn expensive_property(x in any::<u32>()) { /* ... */ }
}
```

- The default is 256 cases per test. Lower it for slow properties; raise it in a nightly CI
  job with the `PROPTEST_CASES` environment variable.
- Keep each case fast. A property test that takes a minute will get ignored.

### The regressions file

When a property fails, proptest saves the failing seed to a file under
`proptest-regressions/` (next to `src/`, mirroring the source file path, for example
`proptest-regressions/parser.txt`). On every later run, those seeds are tried first.

- **Commit the `proptest-regressions/` files.** They turn a lucky random failure into a
  permanent regression test for everyone.
- Never delete an entry to make a test pass. Fix the bug.
- Once fixed, you may also copy the shrunk input into a normal `#[test]` with a clear name,
  so the case is readable.

### Async code in a property

`proptest!` bodies are synchronous. Build a small runtime inside:

```rust
proptest! {
    #[test]
    fn store_round_trips(user in arb_user()) {
        let rt = tokio::runtime::Builder::new_current_thread().enable_all().build()?;
        rt.block_on(async {
            let store = FakeStore::default();
            store.save(&user).await.unwrap();
            assert_eq!(store.find(user.id).await.unwrap(), Some(user.clone()));
        });
    }
}
```

## insta snapshots

```toml
[dev-dependencies]
insta = { version = "1", features = ["json", "redactions"] }   # only the features you use
```

Install the review tool once: `cargo install cargo-insta`.

### Snapshot macros

| Macro | Input | Feature |
|---|---|---|
| `assert_snapshot!` | Anything that is `Display` (strings, rendered output) | none |
| `assert_debug_snapshot!` | Anything that is `Debug` | none |
| `assert_json_snapshot!` | Anything that is `serde::Serialize` | `json` |
| `assert_yaml_snapshot!` | Anything that is `serde::Serialize` | `yaml` |

```rust
#[test]
fn renders_invoice() {
    let invoice = fixtures::invoice();
    insta::assert_snapshot!(render_invoice(&invoice));
}

#[test]
fn error_report_shape() {
    insta::assert_debug_snapshot!(validate(&bad_input()).unwrap_err());
}
```

- Snapshots are saved in a `snapshots/` folder next to the test file, as
  `<module>__<test_name>.snap`. **Commit them.** They are the expected output.
- Inline snapshots keep short output in the test: `insta::assert_snapshot!(out, @"hello");`.
  `cargo insta review` fills in the literal for you.
- Name snapshots explicitly when a test has more than one:
  `insta::assert_snapshot!("empty_cart", render(&cart));`.

### The review loop

1. Run the tests: `cargo insta test` (or `cargo test`). New or changed output is written as
   `.snap.new` files (or pending inline changes), and the test fails.
2. Review: `cargo insta review`. It shows a diff for each one; accept or reject.
3. Or in one step: `cargo insta test --review`.
4. Clean up snapshots no test uses any more: `cargo insta test --unreferenced=delete`.

**Read every diff before accepting.** A snapshot change is a behaviour change. Accepting
blindly (`cargo insta accept` without looking) turns a regression into the new "expected".

In CI, snapshots must never be written. insta detects common CI environments and does not
write; set `INSTA_UPDATE=no` to be sure. A missing or changed snapshot then fails the build.

### Redactions

Output with ids, timestamps or random values changes every run. Replace those parts before
comparing. Redactions work with the serde-based macros (`json`, `yaml`) and need the
`redactions` feature.

```rust
#[test]
fn created_user_response() {
    let response = create_user_response();

    insta::assert_json_snapshot!(response, {
        ".id" => "[id]",
        ".created_at" => "[timestamp]",
        ".items[].id" => "[item-id]",
        ".tags" => insta::sorted_redaction(),
    });
}
```

Selector syntax:

| Selector | Matches |
|---|---|
| `.key` or `["key"]` | One field |
| `[0]`, `[1:3]`, `[]` | One array item, a slice, every item |
| `.*` | Every key at this depth |
| `.**` | Any depth (only once per selector) |

Helpers:

- `insta::sorted_redaction()` sorts a map or list, for output whose order is not stable
  (a `HashMap`).
- `insta::rounded_redaction(3)` rounds floats to 3 places.
- `insta::dynamic_redaction(|value, _path| ...)` lets you check the value and then replace
  it, for example assert that it is a valid UUID and return `"[uuid]"`:

```rust
insta::assert_json_snapshot!(user, {
    ".id" => insta::dynamic_redaction(|value, _path| {
        assert!(uuid::Uuid::parse_str(value.as_str().unwrap()).is_ok());
        "[uuid]"
    }),
});
```

For many tests sharing the same redactions, set them once with settings:

```rust
let mut settings = insta::Settings::clone_current();
settings.add_redaction(".created_at", "[timestamp]");
settings.bind(|| {
    insta::assert_json_snapshot!(create_user_response());
});
```

### Filters for plain text

For `assert_snapshot!` on text (logs, command-line output), redactions do not apply. Use
regular-expression filters, which need the `filters` feature:

```rust
insta::with_settings!({
    filters => vec![
        (r"\d+ms", "[duration]"),
        (r"/tmp/[^\s]+", "[tmp-path]"),
    ]
}, {
    insta::assert_snapshot!(run_report());
});
```

### When to snapshot, and when not

**Good fits:** rendered templates, error reports, command-line help and output, JSON API
response shapes, generated code, `Debug` of a parsed syntax tree.

**Poor fits:** a single number or boolean (use `assert_eq!`), output that is mostly random,
huge binary blobs, anything you would not read in a review.

## Do / don't

**Do**

- Pick properties that describe the contract, not the algorithm.
- Commit `proptest-regressions/` and `snapshots/`.
- Keep snapshots small and focused: one concern per snapshot.
- Redact or filter every unstable value.

**Don't**

- Don't use `assert!` inside `proptest!`; use `prop_assert!`.
- Don't lean on `prop_filter` to reject most inputs.
- Don't accept snapshot changes you did not read.
- Don't let CI write snapshots.

## Checklist

- [ ] Each property states a real rule (round trip, invariant, agreement, no panic).
- [ ] Strategies build valid values with `prop_map` / `prop_compose!` rather than heavy
      filtering.
- [ ] Any new `proptest-regressions/` files are committed.
- [ ] Snapshot files are committed and every diff was reviewed in `cargo insta review`.
- [ ] Ids, timestamps, paths and durations are redacted or filtered.
- [ ] CI runs with `INSTA_UPDATE=no` (or relies on insta's CI detection).
- [ ] Only the `insta` features in use are enabled.
