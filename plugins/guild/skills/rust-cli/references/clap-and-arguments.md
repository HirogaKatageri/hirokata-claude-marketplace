# clap and arguments

**Contents**

- Cargo setup
- The four derives
- Argument kinds
- Validation
- Value enums
- Subcommands
- Environment variable fallbacks
- Help text
- Verbosity flags
- Shell completions
- Testing the definition
- Do / don't
- Checklist

How to define a command-line interface with clap's derive API: arguments, subcommands,
fixed choices, environment fallbacks, help text, validation and shell completions.

Latest checked: clap 4.6.10, clap_complete 4.6.12, clap_mangen 0.3.4,
clap-verbosity-flag 3.0.4 (December 2026). clap 4.6 needs Rust 1.85+. If the project is on
an older clap 4.x, the derive attributes below all exist in 4.x; check `Cargo.lock` for
anything marked "since". If the project still uses `structopt` or clap 2/3, follow what is
there and do not migrate unless the plan asks (see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages),
`references/rust-deprecations.md`).

## Cargo setup

```toml
[dependencies]
clap = { version = "4.6", features = ["derive", "env", "wrap_help"] }
```

- `derive` — the `Parser`, `Subcommand`, `Args` and `ValueEnum` derives.
- `env` — the `#[arg(env = "...")]` fallback. Without it the attribute does not compile.
- `wrap_help` — wraps help text to the terminal width. Optional.

## The four derives

| Derive | Use it for |
|---|---|
| `Parser` | The top-level struct. Gives you `Cli::parse()` and `Cli::try_parse_from(...)` |
| `Subcommand` | An enum where each variant is a subcommand |
| `Args` | A struct of arguments you reuse with `#[command(flatten)]` |
| `ValueEnum` | An enum of fixed choices for one argument (`--format json\|table`) |

## Argument kinds

The Rust type decides how an argument behaves. Pick the type first.

```rust
use std::path::PathBuf;

use clap::{ArgAction, Parser};

#[derive(Debug, Parser)]
#[command(version, about, long_about = None)]
struct Cli {
    /// Input file. Positional because it has no `short` or `long`.
    input: PathBuf,

    /// Optional output file. `Option` means "may be absent".
    #[arg(short, long, value_name = "FILE")]
    output: Option<PathBuf>,

    /// A flag: present means true.
    #[arg(long)]
    dry_run: bool,

    /// Repeatable: -v, -vv, -vvv.
    #[arg(short, long, action = ArgAction::Count)]
    verbose: u8,

    /// Many values: --tag a --tag b.
    #[arg(long = "tag")]
    tags: Vec<String>,

    /// A default value shown in --help.
    #[arg(long, default_value_t = 4)]
    jobs: usize,
}
```

Rules:

- Use `PathBuf` for paths, never `String`. Paths need not be valid UTF-8.
- Use `Option<T>` when "not given" means something different from any default.
- Use `default_value_t` for typed defaults so `--help` shows them.
- Typed fields (`u16`, `usize`, `PathBuf`) are parsed and checked by clap for free.

## Validation

Let clap reject bad input before your code runs. Clap then exits with code `2` and a
clear message.

```rust
use clap::Parser;

fn parse_port(s: &str) -> Result<u16, String> {
    let port: u16 = s.parse().map_err(|_| format!("`{s}` is not a number"))?;
    if port == 0 {
        return Err("port must be 1 or higher".to_string());
    }
    Ok(port)
}

#[derive(Debug, Parser)]
struct Cli {
    /// Port to listen on.
    #[arg(long, value_parser = parse_port)]
    port: u16,

    /// Retries between 0 and 10.
    #[arg(long, default_value_t = 3, value_parser = clap::value_parser!(u8).range(0..=10))]
    retries: u8,
}
```

Relationships between arguments:

```rust
use clap::{Args, Parser};

#[derive(Debug, Parser)]
struct Cli {
    #[command(flatten)]
    target: Target,

    /// Skip confirmation. Cannot be used with --interactive.
    #[arg(long, conflicts_with = "interactive")]
    yes: bool,

    #[arg(long)]
    interactive: bool,

    /// Needs --output to be set.
    #[arg(long, requires = "output")]
    overwrite: bool,

    #[arg(long)]
    output: Option<String>,
}

/// Exactly one of --all or --name.
#[derive(Debug, Args)]
#[group(required = true, multiple = false)]
struct Target {
    #[arg(long)]
    all: bool,

    #[arg(long)]
    name: Option<String>,
}
```

## Value enums

Use `ValueEnum` for any argument with a fixed set of choices. Clap lists the choices in
`--help` and suggests the closest one on a typo.

```rust
use clap::{Parser, ValueEnum};

#[derive(Debug, Clone, Copy, PartialEq, Eq, ValueEnum)]
enum Format {
    /// Aligned columns for people.
    Table,
    /// One JSON document for scripts.
    Json,
    /// One JSON object per line.
    #[value(name = "jsonl")]
    JsonLines,
}

#[derive(Debug, Parser)]
struct Cli {
    /// Output format.
    #[arg(long, value_enum, default_value_t = Format::Table)]
    format: Format,
}
```

Variant names become kebab-case by default (`JsonLines` → `json-lines`); use
`#[value(name = "...")]` to pick another spelling.

## Subcommands

```rust
use std::path::PathBuf;

use clap::{Args, Parser, Subcommand};

#[derive(Debug, Parser)]
#[command(version, about, propagate_version = true)]
struct Cli {
    /// Config file to use instead of the default.
    #[arg(long, global = true, env = "MYTOOL_CONFIG")]
    config: Option<PathBuf>,

    #[command(subcommand)]
    command: Command,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// Create a new project.
    Init(InitArgs),
    /// Manage remotes.
    #[command(subcommand)]
    Remote(RemoteCommand),
    /// Print shell completions to stdout.
    Completions {
        #[arg(value_enum)]
        shell: clap_complete::Shell,
    },
}

#[derive(Debug, Args)]
struct InitArgs {
    /// Directory to create the project in.
    #[arg(default_value = ".")]
    path: PathBuf,
}

#[derive(Debug, Subcommand)]
enum RemoteCommand {
    /// Add a remote.
    Add { name: String, url: String },
    /// Remove a remote.
    #[command(alias = "rm")]
    Remove { name: String },
}
```

Rules:

- Use a separate `Args` struct per subcommand once it has more than two or three fields.
  Then `fn init(args: InitArgs)` is easy to test.
- `global = true` makes a flag usable after any subcommand (`tool init --config x`).
- `propagate_version = true` gives every subcommand `--version`.
- Make the subcommand required (plain `Command`, not `Option<Command>`) unless running
  with no subcommand has a clear meaning.
- Shared arguments (for example `--json`, `--quiet`) go in one `Args` struct and are
  pulled in with `#[command(flatten)]`.
- clap 4.6.7+ has `#[command(defer = true)]` to build large subcommand trees lazily. Only
  use it if startup time is measured and the project is on 4.6.7 or later.

## Environment variable fallbacks

`#[arg(long, env = "MYTOOL_TOKEN")]` reads the variable when the flag is absent. The flag
always wins. `--help` shows the variable name.

- Prefix every variable with the tool name (`MYTOOL_...`) to avoid clashes.
- For secrets, add `hide_env_values = true` so `--help` never prints the value.
- Prefer environment variables or files over flags for secrets: flags show up in shell
  history and in process lists.

```rust
#[derive(Debug, clap::Parser)]
struct Cli {
    /// API token. Prefer the environment variable over the flag.
    #[arg(long, env = "MYTOOL_TOKEN", hide_env_values = true)]
    token: String,
}
```

## Help text

- The first line of a doc comment is the short help (`-h`). The rest of the comment is
  the long help (`--help`).
- `#[command(about)]` with no value uses the crate description; `version` uses the crate
  version.
- `value_name = "FILE"` makes usage lines readable.
- `after_help = "Examples:\n  mytool init ./app"` adds examples. Examples are the most
  read part of help — add them.
- `hide = true` hides internal or deprecated flags without breaking scripts.
- Keep help lines short, start with a verb or noun, and end without a period for
  consistency with clap's own text (or match the project's existing style).

## Verbosity flags

`clap-verbosity-flag` adds `-v` / `-q` with a log level. Use it if the project already
does; otherwise a `u8` count field (above) is enough. Hook the level into the `tracing`
filter (see `guild:rust-observability`).

## Shell completions

Static completions with `clap_complete`. Ship them as a subcommand so users can install
them with one line.

```rust
use std::io;

use clap::CommandFactory;
use clap_complete::{Shell, generate};

fn print_completions(shell: Shell) {
    let mut cmd = Cli::command();
    let name = cmd.get_name().to_string();
    generate(shell, &mut cmd, name, &mut io::stdout());
}
```

Users then run, for example, `mytool completions zsh > ~/.zfunc/_mytool`.

- `clap_complete::generate_to` writes files at build or release time (use it in an
  xtask, see `internal-tooling.md`, not in `build.rs`).
- Dynamic completions (`clap_complete::env::CompleteEnv`) need the `unstable-dynamic`
  feature. Do not add an unstable feature unless the plan asks.
- Man pages: `clap_mangen::Man::new(Cli::command()).render(&mut writer)?` — also from an
  xtask.

## Testing the definition

Clap can check the whole definition for mistakes (duplicate names, bad `requires`):

```rust
#[cfg(test)]
mod tests {
    use clap::{CommandFactory, Parser};

    use super::{Cli, Command};

    #[test]
    fn cli_definition_is_valid() {
        Cli::command().debug_assert();
    }

    #[test]
    fn parses_list_with_json() {
        let cli = Cli::try_parse_from(["mytool", "list", "--json"]).unwrap();
        assert!(matches!(cli.command, Command::List { json: true }));
    }
}
```

`try_parse_from` returns an error instead of exiting, so it is safe in tests.

## Do / don't

Do:

- Use derive, doc comments for help, and typed fields.
- Use `ValueEnum` for fixed choices and `PathBuf` for paths.
- Keep flag names stable; add new ones rather than renaming.
- Add an alias (`#[arg(alias = "old-name")]`) when you must rename.
- Use `--` to let users pass values that start with `-` (clap handles it).

Don't:

- Parse `std::env::args()` by hand.
- Use the builder API in a project that uses derive (or mix them without reason).
- Add short flags for rare options — short letters run out fast.
- Make a positional argument and a flag mean the same thing.
- Put secrets in default values or print them in `--help`.

## Checklist

- [ ] `Cli::command().debug_assert()` test exists and passes.
- [ ] Every argument and subcommand has a doc comment.
- [ ] Fixed choices use `ValueEnum`; paths use `PathBuf`.
- [ ] Env fallbacks are prefixed with the tool name; secret values are hidden.
- [ ] Conflicts and requirements are declared in clap, not checked by hand later.
- [ ] `--help` has at least one example for the main commands.
- [ ] Renamed flags keep an alias.
- [ ] Completions are reachable (subcommand or release artifact) if the tool is for people.
