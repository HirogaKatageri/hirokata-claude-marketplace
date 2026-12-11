# Testing CLIs

**Contents**

- Two layers of tests
- Cargo setup
- assert_cmd basics
- predicates
- Files and directories: assert_fs and tempfile
- Isolate the environment
- Testing JSON output
- Snapshot testing with insta
- File-driven tests with trycmd
- Choosing a tool
- Do / don't
- Checklist

How to test a command-line program: test the logic as functions, then run the real
binary in integration tests and check its exit code, stdout, stderr and the files it
writes. Snapshot tests keep help text and output from changing by accident.

Latest checked (December 2026): assert_cmd 2.2.2, predicates 3.1.4, assert_fs 1.1.4,
tempfile 3.27.0, insta 1.49.0 (and cargo-insta 1.49.0), insta-cmd 0.7.0, trycmd 1.2.1,
snapbox 1.2.2, serde_json 1.0.157. assert_cmd 2.2 and trycmd 1.2 need Rust 1.85+. General
testing (unit tests, proptest, nextest, coverage) is in `guild:rust-testing`; this file
covers what is special about CLIs. Check `Cargo.lock` and use the test tools the project
already has before adding any.

## Two layers of tests

1. **Unit tests of the logic.** Keep `main` thin so `run` and the functions behind it can
   be called directly. Pass the output writer in so tests can capture it.
2. **Integration tests of the binary** in `tests/`. They run the compiled program like a
   user would. They catch wiring mistakes: wrong exit code, output on the wrong stream,
   help text, argument parsing.

Write writers-as-parameters so layer 1 is easy:

```rust
use std::io::Write;

pub fn list(names: &[&str], out: &mut impl Write) -> std::io::Result<()> {
    for name in names {
        writeln!(out, "{name}")?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::list;

    #[test]
    fn lists_each_name_on_its_own_line() {
        let mut out = Vec::new();
        list(&["a", "b"], &mut out).unwrap();
        assert_eq!(String::from_utf8(out).unwrap(), "a\nb\n");
    }
}
```

## Cargo setup

```toml
[dev-dependencies]
assert_cmd = "2.2"
predicates = "3.1"
assert_fs = "1.1"
insta = "1.49"
serde_json = "1"
```

## assert_cmd basics

Locate the binary with `cargo_bin_cmd!` (added in assert_cmd 2.1.0). It reads the path
Cargo gives integration tests at compile time, so it also works with a custom Cargo
`build-dir`. On assert_cmd older than 2.1, use `Command::cargo_bin("mytool")?` (which 2.1.0
deprecated and 2.1.3 partly un-deprecated; follow what the project uses).

```rust
// tests/cli.rs
use assert_cmd::cargo::cargo_bin_cmd;
use predicates::prelude::*;

#[test]
fn help_succeeds() {
    cargo_bin_cmd!("mytool")
        .arg("--help")
        .assert()
        .success()
        .stdout(predicate::str::contains("Usage:"));
}

#[test]
fn unknown_flag_is_a_usage_error() {
    cargo_bin_cmd!("mytool")
        .arg("--no-such-flag")
        .assert()
        .code(2)
        .stdout(predicate::str::is_empty())
        .stderr(predicate::str::contains("unexpected argument"));
}

#[test]
fn missing_file_fails_with_clear_message() {
    cargo_bin_cmd!("mytool")
        .args(["check", "does-not-exist.toml"])
        .assert()
        .failure()
        .stderr(predicate::str::starts_with("error:"))
        .stderr(predicate::str::contains("does-not-exist.toml"));
}

#[test]
fn reads_stdin() {
    cargo_bin_cmd!("mytool")
        .arg("count")
        .write_stdin("one\ntwo\nthree\n")
        .assert()
        .success()
        .stdout("3\n");
}
```

What to cover for each command:

- Success: exit `0` and the expected stdout.
- Usage error: exit `2`, nothing on stdout.
- Runtime failure: non-zero exit, `error:` on stderr, nothing half-written.
- stdout holds only data: check `stderr` separately so logs did not leak into stdout.

Useful `assert_cmd::Command` methods: `arg`, `args`, `env`, `env_remove`,
`current_dir`, `write_stdin`, `timeout`. Useful asserts: `success`, `failure`, `code`,
`stdout`, `stderr`. A plain `&str` passed to `stdout`/`stderr` means "exactly equal".

## predicates

Common matchers (`use predicates::prelude::*;`):

| Matcher | Checks |
|---|---|
| `predicate::str::contains("x")` | Substring |
| `predicate::str::starts_with("x")` | Prefix |
| `predicate::str::is_empty()` | Empty output |
| `predicate::str::is_match(r"v\d+\.\d+")?` | Regex (returns `Result`) |
| `predicate::str::diff("expected")` | Equality with a readable diff on failure |
| `predicate::path::exists()` / `missing()` | File presence (with assert_fs) |
| `.not()`, `.and(...)`, `.or(...)` | Combine matchers |

## Files and directories: assert_fs and tempfile

Never write test files into the repo or a fixed `/tmp` path. Each test gets its own
temporary directory, deleted at the end.

```rust
use assert_cmd::cargo::cargo_bin_cmd;
use assert_fs::prelude::*;
use predicates::prelude::*;

#[test]
fn converts_input_to_output() -> Result<(), Box<dyn std::error::Error>> {
    let temp = assert_fs::TempDir::new()?;
    let input = temp.child("input.txt");
    input.write_str("hello\n")?;
    let output = temp.child("out.txt");

    cargo_bin_cmd!("mytool")
        .arg("convert")
        .arg(input.path())
        .arg("--output")
        .arg(output.path())
        .assert()
        .success();

    output.assert(predicate::path::exists());
    output.assert("HELLO\n");
    temp.close()?; // reports cleanup errors instead of ignoring them
    Ok(())
}
```

- `TempDir::new()` + `child(...)` + `write_str` / `touch` / `copy_from` build fixtures.
- `child.assert(...)` takes a predicate or a `&str` for exact contents.
- Use plain `tempfile::tempdir()` when the project has `tempfile` and not `assert_fs`.
- Keep larger fixtures in `tests/fixtures/` and copy them into the temp dir with
  `temp.copy_from("tests/fixtures/basic", &["*"])?` so tests never edit them.

## Isolate the environment

The binary under test reads environment variables and config files. Control them on the
child process, never in the test process:

```rust
use assert_cmd::cargo::cargo_bin_cmd;

#[test]
fn uses_config_from_env_path() -> Result<(), Box<dyn std::error::Error>> {
    let temp = assert_fs::TempDir::new()?;
    let config = temp.path().join("config.toml");
    std::fs::write(&config, "jobs = 2\n")?;

    cargo_bin_cmd!("mytool")
        .arg("show-config")
        .env("MYTOOL_CONFIG", &config)
        .env("NO_COLOR", "1")
        .env_remove("MYTOOL_TOKEN")
        // Point user directories at the temp dir so the developer's real config
        // is never read.
        .env("HOME", temp.path())
        .env("XDG_CONFIG_HOME", temp.path())
        .assert()
        .success()
        .stdout(predicates::str::contains("jobs = 2"));
    Ok(())
}
```

- `std::env::set_var` is `unsafe` in edition 2024 and races with other tests running in
  parallel. Do not use it. `.env(...)` on the child is safe.
- Avoid `env_clear()` unless needed; on Windows the child then lacks variables like
  `SystemRoot` and may fail for unrelated reasons.
- Output in tests is not a terminal, so colors and progress bars should already be off.
  To test colored output, pass `--color always` and assert on the ANSI codes or snapshot.

## Testing JSON output

Parse it instead of comparing strings, so key order and whitespace do not matter:

```rust
use assert_cmd::cargo::cargo_bin_cmd;

#[test]
fn list_json_has_names() -> Result<(), Box<dyn std::error::Error>> {
    let output = cargo_bin_cmd!("mytool").args(["list", "--json"]).output()?;
    assert!(output.status.success());

    let value: serde_json::Value = serde_json::from_slice(&output.stdout)?;
    let names: Vec<&str> = value
        .as_array()
        .ok_or("expected a JSON array")?
        .iter()
        .filter_map(|w| w["name"].as_str())
        .collect();
    assert_eq!(names, ["alpha", "beta"]);
    Ok(())
}
```

## Snapshot testing with insta

Snapshots store the expected output in a file next to the test. When output changes, the
test fails and you review the diff with `cargo insta review` (install `cargo-insta`).
Good for help text, tables and error messages — anything long that people read.

```rust
use assert_cmd::cargo::cargo_bin_cmd;

#[test]
fn help_text() -> Result<(), Box<dyn std::error::Error>> {
    let output = cargo_bin_cmd!("mytool").arg("--help").output()?;
    insta::assert_snapshot!(String::from_utf8(output.stdout)?);
    Ok(())
}
```

Snapshotting the whole command run with `insta-cmd` (records args, exit code, stdout and
stderr in one snapshot), if the project uses it:

```rust
use std::process::Command;

use insta_cmd::{assert_cmd_snapshot, get_cargo_bin};

#[test]
fn list_output() {
    assert_cmd_snapshot!(Command::new(get_cargo_bin("mytool")).arg("list"));
}
```

Unstable output (times, temp paths, versions) breaks snapshots. Replace it with filters
(needs insta's `filters` feature):

```rust
#[test]
fn timing_line_is_stable() {
    let text = "done in 132ms at /tmp/.tmpA1b2/out.txt";
    insta::with_settings!({
        filters => vec![
            (r"\d+ms", "[DURATION]"),
            (r"/tmp/\.tmp\w+", "[TEMP]"),
        ],
    }, {
        insta::assert_snapshot!(text);
    });
}
```

Rules:

- Commit the `.snap` files. Review every snapshot change like code.
- Never accept snapshots blindly (`cargo insta accept`) without reading the diff.
- In CI, plain `cargo test` fails on a mismatch; insta detects CI and does not accept
  new snapshots there. Set `INSTA_UPDATE=no` in CI if you want to be explicit.
- Snapshot the help of every subcommand: it is the cheapest way to see accidental
  changes to the public interface.

## File-driven tests with trycmd

`trycmd` reads test cases from files: a command, its expected output, and optional input
files. It suits tools with many commands, and can test the examples in your README so the
docs never go stale.

```rust
// tests/cli_tests.rs
#[test]
fn cli_tests() {
    trycmd::TestCases::new()
        .case("tests/cmd/*.toml")
        .case("README.md");
}
```

A `.toml` case, `tests/cmd/list.toml`, with the expected output in
`tests/cmd/list.stdout` next to it:

```toml
bin.name = "mytool"
args = ["list"]
```

A Markdown case (in `README.md` or `tests/cmd/*.md`): `$` starts a command, `? <status>`
sets the expected exit status, and the lines after are the expected output.

````markdown
```console
$ mytool list
alpha
beta

$ mytool --no-such-flag
? 2
error: unexpected argument '--no-such-flag' found
...
```
````

- `...` on a line matches any lines; `[..]` matches part of a line. Use them for
  unstable parts.
- Update expected files with `TRYCMD=overwrite cargo test --test cli_tests`, then review
  the git diff.
- A case can have an `*.in/` directory of input files; `*.out/` holds the expected
  files after the run.
- `snapbox` is the lower-level library trycmd is built on; use it directly only if the
  project already does.

## Choosing a tool

| Need | Use |
|---|---|
| A few targeted checks (exit code, "contains") | `assert_cmd` + `predicates` |
| Long human-readable output, help text | `insta` (with `insta-cmd` if present) |
| Many commands, README examples as tests | `trycmd` |
| Files in and out | `assert_fs` (or `tempfile`) with any of the above |

Pick one snapshot tool per project. Do not add `trycmd` to a project that uses `insta`
for the same job, or the other way round.

## Do / don't

Do:

- Test the binary for every subcommand at least once.
- Assert on both stdout and stderr, and on the exit code.
- Use temp dirs and child-process env variables for isolation.
- Snapshot help text and error messages.
- Keep each test fast; integration tests build the binary once and reuse it.

Don't:

- Write to the real home directory, config dir or the repo in tests.
- Call `std::env::set_var` (it is `unsafe` in edition 2024).
- Compare JSON as strings.
- Depend on test order, wall clock time or network access.
- Use `sleep` to wait for a child; use `.timeout(...)` to bound a hang instead.

## Checklist

- [ ] Logic is unit tested through functions that take a writer.
- [ ] Each subcommand has an integration test for success and for failure.
- [ ] A usage-error test checks exit code `2` and empty stdout.
- [ ] Tests use temp dirs and `.env(...)` on the child; no `set_var`, no real home dir.
- [ ] `--json` output is parsed and checked.
- [ ] Help text is covered by a snapshot or a trycmd case; snapshot files are committed.
- [ ] Unstable values in snapshots are filtered.
- [ ] `cargo test` (or `cargo nextest run`) passes locally and on every CI platform.
