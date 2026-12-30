# CLI input and environment

**Contents**

- Reading stdin
- Prompts and confirmation
- Ctrl-C and signals
- Config files and directories
- Checklist

How a command-line program takes input and fits its environment: reading stdin, asking for
confirmation, handling Ctrl-C and signals, and finding config files. For exit codes, streams,
`--json`, colors and progress, see `cli-output.md`.

Latest checked (December 2026): ctrlc 3.5.4, tokio 1.55.1, directories 6.0.0, dirs 7.0.0,
toml 1.2.3, serde 1.0.230, tempfile 3.27.0, dialoguer 0.12.1. If the project pins older
versions, check `Cargo.lock` and follow those crates' docs.

## Reading stdin

Common conventions: a file argument of `-` means stdin, and no file argument with piped
input also means stdin.

```rust
use std::fs::File;
use std::io::{self, BufRead, BufReader, IsTerminal, Read};
use std::path::Path;

use anyhow::{Context, bail};

fn open_input(path: Option<&Path>) -> anyhow::Result<Box<dyn BufRead>> {
    match path {
        Some(p) if p != Path::new("-") => {
            let file = File::open(p).with_context(|| format!("opening {}", p.display()))?;
            Ok(Box::new(BufReader::new(file)))
        }
        _ => {
            let stdin = io::stdin();
            if path.is_none() && stdin.is_terminal() {
                bail!("no input: pass a file or pipe data into stdin");
            }
            Ok(Box::new(stdin.lock()))
        }
    }
}

fn read_all(path: Option<&Path>) -> anyhow::Result<String> {
    let mut text = String::new();
    open_input(path)?.read_to_string(&mut text)?;
    Ok(text)
}
```

- Stream line by line (`for line in reader.lines()`) for large input instead of reading
  everything into memory.
- If stdin is a terminal and you need input, say so instead of hanging silently.
- Input may not be UTF-8. Read bytes (`read_to_end`, `split(b'\n')`) when that matters.

## Prompts and confirmation

- Only prompt when stdin and stderr are terminals. In a script there is no one to answer.
- Every prompt needs a flag that answers it (`--yes`, `--force`), so scripts can run.
- Destructive actions with no terminal and no `--yes` should fail with a clear message,
  not proceed.
- Use `dialoguer` if the project has it; otherwise a simple `read_line` from stdin with
  the question on stderr is enough.

## Ctrl-C and signals

On Ctrl-C: stop work, remove partial output, exit `130`. A second Ctrl-C should exit at
once.

Synchronous programs, with `ctrlc` (enable the `termination` feature to also catch
`SIGTERM`):

```rust
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

fn install_ctrlc() -> anyhow::Result<Arc<AtomicBool>> {
    let stop = Arc::new(AtomicBool::new(false));
    let flag = Arc::clone(&stop);
    ctrlc::set_handler(move || {
        if flag.swap(true, Ordering::SeqCst) {
            // Second Ctrl-C: give up right away.
            std::process::exit(130);
        }
        eprintln!("\nstopping... press Ctrl-C again to force");
    })?;
    Ok(stop)
}

fn work(stop: &AtomicBool, items: &[u32]) -> Result<(), &'static str> {
    for _item in items {
        if stop.load(Ordering::SeqCst) {
            return Err("interrupted"); // caller cleans up and exits 130
        }
        // ... do one unit of work ...
    }
    Ok(())
}
```

Async programs, with tokio:

```rust
async fn run_until_ctrl_c() -> anyhow::Result<()> {
    tokio::select! {
        result = do_work() => result,
        _ = tokio::signal::ctrl_c() => {
            eprintln!("\nstopping...");
            Err(anyhow::anyhow!("interrupted"))
        }
    }
}

async fn do_work() -> anyhow::Result<()> {
    Ok(())
}
```

`select!` drops the losing future, so `do_work` must be cancel safe. Cancellation safety,
`CancellationToken` and graceful shutdown are in `guild:rust-async`.

Write files atomically so an interrupt never leaves half a file: write to a temp file in
the same directory, then rename.

```rust
use std::io::Write;
use std::path::Path;

fn write_atomic(path: &Path, bytes: &[u8]) -> anyhow::Result<()> {
    let dir = path.parent().unwrap_or(Path::new("."));
    let mut tmp = tempfile::NamedTempFile::new_in(dir)?;
    tmp.write_all(bytes)?;
    tmp.persist(path)?; // rename; the temp file is deleted if we never get here
    Ok(())
}
```

## Config files and directories

Precedence, highest first:

1. Command-line flag
2. Environment variable (`MYTOOL_...`)
3. Project config (for example `./mytool.toml`, found by walking up from the current dir)
4. User config (platform config directory)
5. Built-in default

Find platform directories with `directories::ProjectDirs`. It follows each platform's
rules: XDG on Linux (`~/.config/mytool`), `~/Library/Application Support/...` on macOS,
`%APPDATA%\...` on Windows.

```rust
use std::path::PathBuf;

use anyhow::Context;
use serde::Deserialize;

#[derive(Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct FileConfig {
    endpoint: Option<String>,
    jobs: Option<usize>,
}

#[derive(Debug)]
struct Config {
    endpoint: String,
    jobs: usize,
}

fn user_config_path() -> Option<PathBuf> {
    directories::ProjectDirs::from("dev", "Example", "mytool")
        .map(|dirs| dirs.config_dir().join("config.toml"))
}

fn load_file(path: &std::path::Path) -> anyhow::Result<FileConfig> {
    match std::fs::read_to_string(path) {
        Ok(text) => toml::from_str(&text).with_context(|| format!("parsing {}", path.display())),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(FileConfig::default()),
        Err(e) => Err(e).with_context(|| format!("reading {}", path.display())),
    }
}

/// `flag_*` values come from clap, which already applied the env fallback.
fn resolve(flag_endpoint: Option<String>, flag_jobs: Option<usize>) -> anyhow::Result<Config> {
    let file = match user_config_path() {
        Some(path) => load_file(&path)?,
        None => FileConfig::default(),
    };
    Ok(Config {
        endpoint: flag_endpoint
            .or(file.endpoint)
            .unwrap_or_else(|| "https://api.example.com".to_string()),
        jobs: flag_jobs.or(file.jobs).unwrap_or(4),
    })
}
```

- A missing config file is normal; a broken one is an error that names the file.
- `deny_unknown_fields` catches typos; drop it if the project wants forward
  compatibility with newer config keys.
- Some CLI users expect `~/.config/mytool` on macOS too. If the project wants that, use
  `etcetera` (if present) or check `XDG_CONFIG_HOME` first; follow what the project does.
- Offer `--config <path>` to override the location, and a way to print the path in use
  (`mytool config path`).
- Use `toml` for config people edit. Its default features include `from_str`; check the
  project did not turn default features off.
- Keep secrets out of config files committed to git. Prefer env variables or the OS
  keychain.
- Bigger layered setups may use `figment` or `config` if the project already does. `figment` 0.11
  behaves differently from 0.10: see `guild:rust-backend` (`configuration-and-clients.md`).

## Checklist

- [ ] Prompts have a `--yes` style flag; no prompt when not interactive.
- [ ] Ctrl-C cleans up; files are written atomically.
- [ ] Config precedence is flag > env > project file > user file > default, and errors
      name the file.
