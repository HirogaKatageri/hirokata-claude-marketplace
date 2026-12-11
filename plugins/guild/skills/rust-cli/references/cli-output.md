# CLI output

**Contents**

- Exit codes
- Errors for humans
- stdout vs stderr
- Human vs machine output
- Colors and NO_COLOR
- Progress bars and spinners
- Checklist

How a command-line program reports results: exit codes, error messages, which stream gets
what, output for people and for scripts, colors and progress. For stdin, prompts, Ctrl-C and
config files, see `cli-input-and-environment.md`.

Latest checked (December 2026): anstream 1.0.1, owo-colors 4.4.2, indicatif 0.18.6,
serde 1.0.230, serde_json 1.0.157, human-panic 2.0.8. If the project pins older versions,
check `Cargo.lock` and follow those crates' docs.

## Exit codes

A script only sees your exit code. Make it mean something.

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | General failure (the operation did not work) |
| `2` | Usage error: bad flags or arguments. clap uses this automatically |
| `3`+ | Tool-specific, documented outcomes (for example "check found problems") |
| `130` | Stopped by Ctrl-C (128 + signal number 2, the shell convention) |

Rules:

- Return `std::process::ExitCode` from `main`. Rust then runs destructors and flushes
  buffers before exiting.
- Do not call `std::process::exit` outside `main`. It skips destructors, so a `BufWriter`
  may lose data and temp files may stay behind.
- A "check" style command (lint, diff, verify) should exit non-zero when it finds
  problems, so CI fails. Document which code.
- Some tools use the BSD `sysexits` codes (64–78). Follow the project if it already does;
  otherwise keep the small table above.

Map typed errors to codes in one place:

```rust
use std::process::ExitCode;

#[derive(Debug, thiserror::Error)]
enum CliError {
    #[error("{0} problem(s) found")]
    ProblemsFound(usize),
    #[error("interrupted")]
    Interrupted,
    #[error(transparent)]
    Other(#[from] anyhow::Error),
}

impl CliError {
    fn exit_code(&self) -> ExitCode {
        match self {
            CliError::ProblemsFound(_) => ExitCode::from(3),
            CliError::Interrupted => ExitCode::from(130),
            CliError::Other(_) => ExitCode::FAILURE,
        }
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            // `{:#}` on anyhow prints the whole cause chain on one line.
            match &err {
                CliError::Other(inner) => eprintln!("error: {inner:#}"),
                other => eprintln!("error: {other}"),
            }
            err.exit_code()
        }
    }
}

fn run() -> Result<(), CliError> {
    Ok(())
}
```

## Errors for humans

- Start with `error:` and say what failed, then why, then what to do:
  `error: could not read config /home/a/.config/tool/config.toml: invalid type at line 3`.
- Add context at each layer with `anyhow::Context`:
  `.with_context(|| format!("reading {}", path.display()))`.
- Print with `{:#}` (one line, full chain) or iterate `err.chain()` for one cause per
  line. Never print `{:?}` of an error to users unless they asked for `--verbose`.
- Use `Path::display()` for paths in messages.
- Panics are bugs. Optionally use `human-panic` (if the project has it) to print a short
  "please report this" message instead of a backtrace for release builds.

Error type design (`thiserror` vs `anyhow`) is in `guild:rust-core`.

## stdout vs stderr

| stdout | stderr |
|---|---|
| The result the user asked for | Logs and `tracing` output |
| Tables, lists, JSON | Progress bars and spinners |
| File contents for `> file` | Warnings, errors, hints |
| | Prompts and confirmations |

Test: `mytool list > out.txt` must put only the list in `out.txt`, with everything else
still visible on the terminal.

Set up `tracing` to write to stderr (details in `guild:rust-observability`):

```rust
fn init_logging(verbose: u8) {
    let level = match verbose {
        0 => tracing::Level::WARN,
        1 => tracing::Level::INFO,
        2 => tracing::Level::DEBUG,
        _ => tracing::Level::TRACE,
    };
    tracing_subscriber::fmt()
        .with_max_level(level)
        .with_writer(std::io::stderr)
        .init();
}
```

### Fast output and broken pipes

`println!` locks stdout on every call and panics if the reader goes away
(`mytool list | head -1`). For lots of output, lock once, buffer, and treat a broken pipe
as a normal end:

```rust
use std::io::{self, BufWriter, Write};

fn print_lines(lines: &[String]) -> io::Result<()> {
    let stdout = io::stdout().lock();
    let mut out = BufWriter::new(stdout);
    for line in lines {
        writeln!(out, "{line}")?;
    }
    out.flush()
}

fn main() -> std::process::ExitCode {
    let lines = vec!["a".to_string(), "b".to_string()];
    match print_lines(&lines) {
        Ok(()) => std::process::ExitCode::SUCCESS,
        // The reader closed the pipe (for example `| head`). That is not an error.
        Err(e) if e.kind() == io::ErrorKind::BrokenPipe => std::process::ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            std::process::ExitCode::FAILURE
        }
    }
}
```

Do not reset the `SIGPIPE` signal handler with `libc`; that needs `unsafe`, which is
forbidden.

## Human vs machine output

- Default output is for people: aligned columns, short words, color on a terminal.
- Offer `--json` (or `--format json|table`) for scripts. Derive `serde::Serialize` on an
  output struct made for this purpose — not on internal types, so refactors do not
  change the output.
- For long or streaming results, offer JSON Lines (one JSON object per line) so readers
  can process as they go.
- The JSON shape is a public API: add fields freely, never rename or remove without a
  major version or a `"version"` field.
- No color codes, progress or log lines inside JSON output. They go to stderr anyway.
- Errors can also be JSON when `--json` is set (for example `{"error": "..."}` on
  stderr), but keep the exit code as the main signal.

```rust
use serde::Serialize;

#[derive(Debug, Serialize)]
struct WidgetOut<'a> {
    name: &'a str,
    size: u64,
}

fn print_json(widgets: &[WidgetOut<'_>]) -> anyhow::Result<()> {
    let stdout = std::io::stdout().lock();
    serde_json::to_writer_pretty(stdout, widgets)?;
    println!();
    Ok(())
}
```

## Colors and NO_COLOR

Color helps people and breaks scripts and log files. Rules:

- Color only when the stream is a terminal.
- Respect `NO_COLOR` (any non-empty value turns color off, see no-color.org) and
  `CLICOLOR_FORCE` (forces color on).
- Offer `--color auto|always|never`; the flag wins over the environment.
- Never use color as the only signal. `error:` must be readable without red.

`anstream` does this for you: its `println!`, `eprintln!`, `stdout()` and `stderr()`
strip ANSI codes when the target is not a terminal or the environment says no color.
Pair it with `owo-colors` or `anstyle` for the styling.

```rust
use anstream::{eprintln, println};
use owo_colors::OwoColorize;

#[derive(Debug, Clone, Copy, clap::ValueEnum)]
enum ColorWhen {
    Auto,
    Always,
    Never,
}

fn apply_color_choice(when: ColorWhen) {
    let choice = match when {
        ColorWhen::Auto => return, // keep anstream's detection
        ColorWhen::Always => anstream::ColorChoice::Always,
        ColorWhen::Never => anstream::ColorChoice::Never,
    };
    choice.write_global();
}

fn report(ok: bool) {
    if ok {
        println!("{} all checks passed", "ok:".green());
    } else {
        eprintln!("{} 2 checks failed", "error:".red().bold());
    }
}
```

clap colors its own help separately; it already respects `NO_COLOR` and terminals.
To check for a terminal yourself, use `std::io::IsTerminal`:
`std::io::stdout().is_terminal()`. Do not add `atty` (unmaintained) or `is-terminal`
(replaced by the standard library since Rust 1.70).

## Progress bars and spinners

Use `indicatif`. It draws to stderr, so stdout stays clean.

```rust
use std::io::IsTerminal;

use indicatif::{ProgressBar, ProgressStyle};

fn make_bar(len: u64, quiet: bool) -> anyhow::Result<ProgressBar> {
    if quiet || !std::io::stderr().is_terminal() {
        return Ok(ProgressBar::hidden());
    }
    let style =
        ProgressStyle::with_template("{spinner} [{elapsed_precise}] {wide_bar} {pos}/{len} {msg}")?;
    Ok(ProgressBar::new(len).with_style(style))
}

fn process(files: &[std::path::PathBuf], quiet: bool) -> anyhow::Result<()> {
    let bar = make_bar(files.len() as u64, quiet)?;
    for file in files {
        bar.set_message(file.display().to_string());
        // Print a line without tearing the bar.
        bar.suspend(|| eprintln!("processing {}", file.display()));
        bar.inc(1);
    }
    bar.finish_and_clear();
    Ok(())
}
```

- indicatif already hides its bar when stderr is not a terminal (or `TERM` is `dumb`), so
  piped output and CI logs stay clean. The `is_terminal` check above only makes that
  explicit; `--quiet` is the case you must handle yourself.
- Use `bar.suspend(|| ...)` or `bar.println(...)` to print while a bar is visible.
- Use a spinner (`ProgressBar::new_spinner()` + `enable_steady_tick`) when the length is
  unknown.
- Bars are for work longer than about a second. Do not add one to fast commands.
- With `tracing`, logs and bars can fight over stderr. Keep logs quiet by default or
  suspend the bar while logging.

## Checklist

- [ ] Exit codes: `0` success, `1` failure, `2` usage, documented extras, `130` on Ctrl-C.
- [ ] No `std::process::exit` outside `main` (except the forced second Ctrl-C).
- [ ] stdout holds only results; logs, progress, prompts and errors go to stderr.
- [ ] `| head` does not panic.
- [ ] `--json` output comes from a dedicated `Serialize` type and has a test.
- [ ] Color is off when piped and with `NO_COLOR`; `--color` overrides.
- [ ] Progress is hidden when stderr is not a terminal or with `--quiet`.
