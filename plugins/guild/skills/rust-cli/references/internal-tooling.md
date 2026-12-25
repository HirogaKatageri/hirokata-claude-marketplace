# Internal tooling

**Contents**

- The cargo xtask pattern
- Small workspace tools
- Build scripts, sparingly
- Cross-platform paths
- Line endings and text
- Distributing binaries
- Checklist

How to build tools for the team inside a Rust project: the `cargo xtask` pattern, small
workspace tools, build scripts (and when not to write one), cross-platform paths and
line endings, and shipping binaries.

Latest checked (December 2026): clap 4.6.10, clap_complete 4.6.12, clap_mangen 0.3.4,
xshell 0.2.7, duct 1.1.2, camino 1.2.6, walkdir 2.5.1, which 8.0.6, cargo-dist 0.34.0
(the tool's binary is called `dist`), cargo-binstall 1.30.0, cargo-zigbuild 0.25.0,
cross 0.2.5 (last release February 2023 — check it still fits before adding it). Always
check `Cargo.toml` and `Cargo.lock` first and reuse what the workspace already has.

## The cargo xtask pattern

`xtask` is a normal binary crate in the workspace that holds project automation:
generating code, building release artifacts, running checks in order. It replaces shell
scripts and Makefiles with Rust, so it runs the same on Linux, macOS and Windows and
needs nothing but `cargo`.

Layout:

```text
.
├── Cargo.toml          # workspace
├── .cargo/
│   └── config.toml     # the `cargo xtask` alias
├── crates/
│   └── mytool/
└── xtask/
    ├── Cargo.toml
    └── src/main.rs
```

`.cargo/config.toml`:

```toml
[alias]
xtask = "run --package xtask --"
```

Now `cargo xtask dist` runs `xtask/src/main.rs` with `dist` as its argument.

`xtask/Cargo.toml`:

```toml
[package]
name = "xtask"
version = "0.0.0"
edition = "2024"
publish = false

[dependencies]
anyhow = "1"
clap = { version = "4.6", features = ["derive"] }

[lints]
workspace = true
```

`xtask/src/main.rs`:

```rust
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode};

use anyhow::{Context, bail};
use clap::{Parser, Subcommand};

#[derive(Debug, Parser)]
#[command(about = "Project automation")]
struct Cli {
    #[command(subcommand)]
    task: Task,
}

#[derive(Debug, Subcommand)]
enum Task {
    /// Run formatting, lints and tests like CI does.
    Ci,
    /// Generate shell completions and man pages into target/dist.
    Dist,
}

fn main() -> ExitCode {
    match run(Cli::parse()) {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("xtask error: {err:#}");
            ExitCode::FAILURE
        }
    }
}

fn run(cli: Cli) -> anyhow::Result<()> {
    let root = workspace_root();
    match cli.task {
        Task::Ci => {
            cargo(&root, &["fmt", "--all", "--check"])?;
            cargo(
                &root,
                &[
                    "clippy",
                    "--workspace",
                    "--all-targets",
                    "--",
                    "-D",
                    "warnings",
                ],
            )?;
            cargo(&root, &["test", "--workspace"])?;
        }
        Task::Dist => dist(&root)?,
    }
    Ok(())
}

/// The workspace root is the parent of the xtask crate.
fn workspace_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("xtask lives one level below the workspace root")
        .to_path_buf()
}

fn cargo(root: &Path, args: &[&str]) -> anyhow::Result<()> {
    // Use the same cargo that runs us, not whatever is first on PATH.
    let cargo = std::env::var_os("CARGO").unwrap_or_else(|| "cargo".into());
    eprintln!("$ cargo {}", args.join(" "));
    let status = Command::new(cargo)
        .args(args)
        .current_dir(root)
        .status()
        .with_context(|| format!("starting cargo {}", args.join(" ")))?;
    if !status.success() {
        bail!("cargo {} failed with {status}", args.join(" "));
    }
    Ok(())
}

fn dist(root: &Path) -> anyhow::Result<()> {
    let out = root.join("target").join("dist");
    std::fs::create_dir_all(&out)?;
    // Generate completions and man pages from the real CLI definition here,
    // e.g. clap_complete::generate_to and clap_mangen::Man (see below).
    eprintln!("wrote artifacts to {}", out.display());
    Ok(())
}
```

Rules:

- `publish = false`, and keep xtask out of `default-members` so `cargo build` at the root
  does not build it.
- Keep its dependencies small; it compiles on every first run.
- Print each command before running it (`$ cargo ...`), so failures are easy to follow.
- Check the exit status of every child process. A silent failure is the worst outcome.
- Use the `CARGO` environment variable to call cargo; it points at the cargo running
  the xtask.
- The `.expect` in `workspace_root` is fine: it is a fact about the repo layout, not user
  input. Avoid `unwrap`/`expect` for anything that depends on the environment.

### Generating completions and man pages in xtask

To reuse the real CLI definition, move the `Cli` struct into the tool's library crate
(`mytool::cli::Cli`) and depend on it from xtask:

```rust
use std::path::Path;

use clap::{CommandFactory, ValueEnum};
use clap_complete::{Shell, generate_to};

fn write_completions_and_man(out: &Path) -> anyhow::Result<()> {
    let mut cmd = mytool::cli::Cli::command();
    for &shell in Shell::value_variants() {
        generate_to(shell, &mut cmd, "mytool", out)?;
    }
    let man = clap_mangen::Man::new(cmd);
    let mut buffer: Vec<u8> = Vec::new();
    man.render(&mut buffer)?;
    std::fs::write(out.join("mytool.1"), buffer)?;
    Ok(())
}
```

### Running other programs

- `std::process::Command` is enough for most tasks. Pass arguments as separate items,
  never through a shell string, so spaces and quotes in paths are safe.
- `xshell` (`cmd!(sh, "cargo test {args...}")`) or `duct` make pipelines shorter. Use
  them only if the workspace already does.
- Use `which::which("tool")` to give a clear error ("install X first") when an external
  program is missing.
- Never build a command from untrusted input through `sh -c`.

## Small workspace tools

For a tool the team runs (a data fixer, a generator, an admin CLI):

- Put it in `crates/<name>` or `tools/<name>` with `publish = false`.
- Split it into `lib.rs` (logic, tested) and `main.rs` (argument parsing and exit codes).
- Give it the same `[lints] workspace = true` and CI as the rest of the code.
- Default to read-only or `--dry-run`; require `--apply` or `--yes` for changes.
- Admin tools that touch production need logging of who ran what (see
  `guild:rust-observability`) and never print secrets.

## Build scripts, sparingly

`build.rs` runs before every compile of its crate. It slows builds, runs on the build
machine (not the target), and is easy to make flaky.

Use a build script only for what it alone can do:

- Compiling or linking C code (`cc`) — only if the project already depends on it.
- Code generation that must track an input file (for example protobuf with
  `tonic-build` / `prost-build`).
- Embedding build information (git hash, build date) via `cargo:rustc-env=`.

Do not use it for: completions, man pages, release packaging, downloading files, or
anything that needs the network. Put those in xtask.

When you do write one:

```rust
// build.rs
fn main() {
    // Rerun only when this file changes, not on every source change.
    println!("cargo::rerun-if-changed=proto/service.proto");

    let hash = std::process::Command::new("git")
        .args(["rev-parse", "--short", "HEAD"])
        .output()
        .ok()
        .filter(|o| o.status.success())
        .and_then(|o| String::from_utf8(o.stdout).ok())
        .unwrap_or_else(|| "unknown".to_string());
    println!("cargo::rustc-env=GIT_HASH={}", hash.trim());
}
```

- Always emit `rerun-if-changed` (or `rerun-if-env-changed`). Without it, cargo reruns
  the script whenever any file in the package changes.
- The `cargo::` prefix (two colons) needs Rust 1.77+. On an older MSRV use the
  `cargo:` single-colon form.
- Write generated files only under `OUT_DIR`, never into `src/`.
- `OUT_DIR` is for the build script and compiling the crate. Read it with `env!("OUT_DIR")`,
  not `std::env::var` at run time: from Cargo 1.101 `cargo run` no longer sets it.
- Do not fail the build when optional info (like git) is missing; fall back.
- Read it in code with `env!("GIT_HASH")`.

## Cross-platform paths

- Use `Path` and `PathBuf`, and `Path::join`. Never build paths with `format!("{a}/{b}")`.
- Do not assume paths are UTF-8. Use `path.display()` for messages and keep `OsStr` /
  `OsString` when passing paths on. If the project needs UTF-8 paths everywhere, it may
  use `camino::Utf8PathBuf`; follow it.
- Home and config directories: `directories` or `dirs`, never `$HOME` by hand (Windows
  has no `HOME` by default). `std::env::home_dir` had its Windows behaviour fixed in
  Rust 1.85 and is no longer deprecated in recent releases; check the std docs for the
  project's toolchain, and on an older MSRV use `dirs::home_dir`.
- Executables end in `.exe` on Windows. Use `std::env::consts::EXE_SUFFIX` when you build
  a file name.
- Comparing paths: canonicalize both (`std::fs::canonicalize`) or compare components.
  On Windows, `canonicalize` returns `\\?\` paths; strip that only for display (or use
  `dunce` if the project has it).
- Case sensitivity differs: macOS and Windows file systems are usually case insensitive.
- Walk directories with `std::fs::read_dir` or `walkdir`; skip symlink loops
  (`walkdir` does by default with `follow_links(false)`).
- Temporary files: `tempfile`, never a fixed path in `/tmp`.

## Line endings and text

- Git on Windows may check files out with CRLF (`\r\n`). Do not compare text with
  `split('\n')` and expect no `\r`. Use `str::lines()`, which strips a trailing `\r`.
- When you write files, write `\n` unless the format or the project says otherwise.
- Add a `.gitattributes` rule (`* text=auto eol=lf`, or per-file rules) if tests compare
  checked-in snapshot files; otherwise Windows CI fails on line endings.
- Snapshot tools (`insta`, `trycmd`) normalize newlines; still be careful with your own
  string comparisons.

## Distributing binaries

Pick by audience:

| Audience | Way to ship |
|---|---|
| Rust developers | `cargo install mytool` from crates.io, or `cargo install --git ...` |
| People without Rust | Prebuilt binaries on GitHub Releases, installer scripts, Homebrew |
| Fast installs | `cargo binstall mytool` downloads prebuilt binaries if they exist |
| The team only | A CI artifact, or `cargo install --path crates/mytool --locked` |

- `cargo-dist` (`dist init`, then `dist build` / CI) generates a release workflow,
  archives, checksums and installers. Use it if the project already does, or the plan
  asks for release automation.
- Always build releases with `--locked` so `Cargo.lock` is respected.
- Cross-compiling: `cargo-zigbuild` or `cross` (container based). Prefer native CI
  runners per platform when available (Linux, macOS, Windows); they avoid most surprises.
- Fully static Linux binaries: the `x86_64-unknown-linux-musl` target. Watch for crates
  that need OpenSSL; prefer `rustls` features (see `guild:rust-backend` for `reqwest`).
- Release profile settings (`lto`, `codegen-units`, `strip`) are in
  `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).
- Show the version and git hash in `--version` so bug reports name the exact build.
- Publish checksums with every artifact.

## Checklist

- [ ] Automation lives in `xtask` (aliased in `.cargo/config.toml`), not in shell scripts.
- [ ] Every child process exit status is checked and commands are printed before running.
- [ ] No arguments are passed through a shell string.
- [ ] Any `build.rs` emits `rerun-if-changed`, writes only to `OUT_DIR`, and has no
      network access.
- [ ] Paths use `Path`/`PathBuf`/`join`; no hand-built separators; no `$HOME` lookups.
- [ ] Text comparisons survive CRLF; `.gitattributes` covers snapshot files.
- [ ] Release builds use `--locked`; artifacts have checksums.
- [ ] The tool's CI runs on every platform it claims to support.
