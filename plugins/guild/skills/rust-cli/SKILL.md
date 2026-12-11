---
name: rust-cli
description: >
  Rust command-line tools reference for the guild's developer-rust agent, loaded on demand
  when the work touches a command-line interface (CLI) or internal tooling. Covers clap
  derive (subcommands, value enums, environment fallbacks, help text, shell completions),
  exit codes, stdout vs stderr, human vs machine output and --json, colors and NO_COLOR,
  progress bars, reading stdin, Ctrl-C and signals, config files and directories, the
  cargo xtask pattern, cross-platform paths, distributing binaries, and testing CLIs with
  assert_cmd, predicates, assert_fs, insta and trycmd. Trigger phrases include "rust cli",
  "clap", "subcommand", "command-line flag", "exit code", "--json output", "progress bar",
  "NO_COLOR", "read from stdin", "ctrl-c handler", "config file location", "cargo xtask",
  "assert_cmd", "trycmd", "snapshot cli output", "shell completions".
user-invocable: false
---

# Rust CLI — command-line tools and internal tooling

How to build command-line programs that behave well for people and for scripts: clear
arguments, honest exit codes, clean output streams, and tests that run the real binary.

Related skills (load them instead of repeating their content here):

- `guild:rust-core` — error types (`thiserror` / `anyhow`), ownership, type design.
- `guild:rust-async` — tokio, cancellation, graceful shutdown for async CLIs.
- `guild:rust-testing` — unit tests, proptest, insta in general, nextest, coverage.
- `guild:rust-observability` — `tracing` setup, log levels, what never to log.
- `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages) — lints, workspace layout, release profile, deprecations.

## Supported versions

Latest checked (December 2026, from crates.io and static.rust-lang.org):

| Item | Latest checked | Notes |
|---|---|---|
| Rust stable | 1.100.1 | Edition 2024 needs Rust 1.85+ |
| clap | 4.6.10 | 4.6 raised its minimum supported Rust version (MSRV) to 1.85 |
| clap_complete | 4.6.12 | Dynamic completions need the `unstable-dynamic` feature |
| clap_mangen | 0.3.4 | Man pages from a clap `Command` |
| anstream / anstyle | 1.0.1 / 1.0.15 | Color output that respects the terminal and `NO_COLOR` |
| owo-colors | 4.4.2 | Color methods on strings |
| indicatif | 0.18.6 | Progress bars and spinners (MSRV 1.85) |
| directories / dirs | 6.0.0 / 7.0.0 | Platform config and data directories |
| toml | 1.2.3 | Config file parsing |
| ctrlc | 3.5.4 | Ctrl-C handler for sync programs |
| tokio | 1.54.1 | `tokio::signal` for async programs |
| assert_cmd | 2.2.2 | `cargo_bin_cmd!` added in 2.1.0 |
| predicates | 3.1.4 | Matchers for output |
| assert_fs / tempfile | 1.1.4 / 3.27.0 | Temporary files and directories in tests |
| insta / insta-cmd | 1.49.0 / 0.7.0 | Snapshot testing; `insta-cmd` snapshots a command run |
| trycmd / snapbox | 1.2.1 / 1.2.2 | File-driven CLI tests |
| cargo-dist (`dist`) | 0.34.0 | Release builds and installers |

**The project always wins.** Before writing code:

1. Read `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml` and `rust-version` (the MSRV).
2. Use only the crates and versions already there, and only APIs those versions have.
   If a crate is older than the table above, follow its own docs, not this skill.
3. Follow the patterns already in the codebase (how it parses args, prints errors, names
   subcommands, lays out tests). Consistency beats this skill's defaults.
4. Never upgrade or swap a crate (for example `structopt` → clap derive) unless the plan
   asks for it.

Default stack when nothing is chosen yet: `clap` (derive) + `anyhow` for the binary,
`thiserror` for any library crate, `anstream` for color, `indicatif` for progress,
`directories` for paths, `toml` + `serde` for config, `assert_cmd` + `predicates` +
`assert_fs` + `insta` for tests.

## No unsafe

`unsafe` code is forbidden. CLI work sometimes reaches for it — do the safe thing:

- Signals: use `ctrlc` or `tokio::signal`, never raw `libc::signal`.
- Terminal checks: use `std::io::IsTerminal` (Rust 1.70+), not `libc::isatty`.
- Environment in tests: `std::env::set_var` is `unsafe` in edition 2024. Set variables on
  the child process instead: `cmd.env("KEY", "value")`.
- Broken pipes: handle `io::ErrorKind::BrokenPipe`, do not reset `SIGPIPE` with `libc`.

## The rules that matter most

1. **Parse with clap derive.** One `#[derive(Parser)]` struct for global flags, one
   `#[derive(Subcommand)]` enum for commands, `#[derive(ValueEnum)]` for fixed choices.
   Doc comments become help text. Add `#[command(version, about)]`.
2. **Keep `main` thin.** `main` parses, calls `run(cli) -> anyhow::Result<()>`, and maps
   the result to an exit code. All logic lives in functions you can test without a
   process.
3. **Exit codes are an API.** `0` success, `1` general failure, `2` usage error (clap does
   this for you). Return `std::process::ExitCode`; avoid `std::process::exit` deep in the
   code because it skips destructors (buffers may not flush).
4. **stdout is for data, stderr is for people.** Results go to stdout. Logs, progress,
   warnings, prompts and errors go to stderr. A user must be able to pipe stdout into
   another tool with nothing else mixed in.
5. **Offer machine output.** Give a `--json` flag (or `--format json`) for anything a
   script may read. Keep that shape stable; treat changes as breaking.
6. **Color only for a terminal.** Use `anstream` so color is stripped when output is not a
   terminal or when `NO_COLOR` is set. Offer `--color auto|always|never`.
7. **Errors for humans.** Print `error: <what went wrong>` plus the cause chain
   (`{:#}` on an `anyhow::Error`) to stderr. Say what the user can do next. No panics,
   no `Debug` dumps for expected failures.
8. **Config precedence:** command-line flag > environment variable > project config file >
   user config file > built-in default. Document it in `--help`.
9. **Handle Ctrl-C.** Stop cleanly, remove partial files, exit with `130`.
10. **Test the real binary.** Integration tests run the built program with `assert_cmd`
    and check exit code, stdout and stderr. Snapshot help text so changes are reviewed.

## Most common mistakes

| Mistake | Fix |
|---|---|
| Printing logs or progress with `println!` | Use `eprintln!`, `tracing` to stderr, or `indicatif` (draws to stderr) |
| `unwrap()` / `expect()` on user input or files | Return an error with context: `.with_context(\|\| format!("reading {}", path.display()))` |
| `fn main() -> anyhow::Result<()>` with no exit code control | Fine for small tools; for real CLIs map errors to `ExitCode` yourself |
| `std::process::exit` inside library code | Return an error; only `main` decides the exit code |
| Colors always on, garbage in log files | `anstream::println!` / `anstream::stdout()` and a `--color` flag |
| Panic "failed printing to stdout: Broken pipe" under `\| head` | Write with `writeln!` and treat `BrokenPipe` as a normal exit |
| Building paths with `"/"` and `format!` | `Path::join`, `PathBuf`; never assume `/` or `\` |
| Hard-coded `~/.config/app` | `directories::ProjectDirs` (follows each platform's rules) |
| Changing `--json` field names freely | Version the output or add fields only |
| Tests that call `std::env::set_var` | `cmd.env(...)` on the child process (and it is `unsafe` in 2024) |
| A `build.rs` for work that could be a normal function or an xtask | Keep build scripts for what only a build script can do |

## Minimal shape of a CLI

```rust
use std::process::ExitCode;

use anyhow::Context;
use clap::{Parser, Subcommand};

/// Manage widgets.
#[derive(Debug, Parser)]
#[command(version, about)]
struct Cli {
    /// Print more detail to stderr.
    #[arg(short, long, global = true)]
    verbose: bool,

    #[command(subcommand)]
    command: Command,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// List all widgets.
    List {
        /// Print JSON instead of a table.
        #[arg(long)]
        json: bool,
    },
}

fn main() -> ExitCode {
    let cli = Cli::parse(); // exits with code 2 and a usage message on bad input
    match run(cli) {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("error: {err:#}");
            ExitCode::FAILURE
        }
    }
}

fn run(cli: Cli) -> anyhow::Result<()> {
    match cli.command {
        Command::List { json } => {
            let widgets = load_widgets().context("could not load widgets")?;
            if json {
                println!("{}", serde_json::to_string(&widgets)?);
            } else {
                for w in &widgets {
                    println!("{w}");
                }
            }
        }
    }
    Ok(())
}

fn load_widgets() -> anyhow::Result<Vec<String>> {
    Ok(vec!["alpha".into(), "beta".into()])
}
```

## Reference files

Read only the file the current work needs.

| File | Read it when |
|---|---|
| `references/clap-and-arguments.md` | Adding or changing flags, options, subcommands, value enums, env fallbacks, help text, validation, shell completions or man pages |
| `references/cli-output.md` | Choosing exit codes, writing error messages, deciding what goes to stdout or stderr, adding `--json`, handling colors and `NO_COLOR`, or showing progress bars |
| `references/cli-input-and-environment.md` | Reading stdin, asking for confirmation, handling Ctrl-C and signals, or loading config files and directories |
| `references/internal-tooling.md` | Building a `cargo xtask`, a workspace helper tool, a `build.rs`, handling cross-platform paths and line endings, or shipping binaries to users |
| `references/testing-clis.md` | Writing tests that run the binary: `assert_cmd`, `predicates`, temporary files with `assert_fs` / `tempfile`, snapshot tests with `insta` / `insta-cmd` or `trycmd` |

## Done checklist

- [ ] `--help` and `--version` work and read well; every flag has a doc comment.
- [ ] Bad input exits `2` with a clear message; failures exit non-zero; success exits `0`.
- [ ] stdout carries only results; everything else is on stderr.
- [ ] Output piped to a file has no color codes; `NO_COLOR=1` turns color off.
- [ ] `--json` (if offered) is valid JSON and covered by a test.
- [ ] Ctrl-C leaves no half-written files.
- [ ] No `unwrap()` on user input, no `unsafe`, no `std::process::exit` outside `main`.
- [ ] Integration tests run the binary and cover success, failure and help output.
- [ ] `cargo clippy --all-targets -- -D warnings` and `cargo test` pass.
