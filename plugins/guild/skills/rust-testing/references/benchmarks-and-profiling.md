# Benchmarks and Profiling

**Contents**

- The method
- Choosing a benchmark crate
- `black_box`
- criterion
- divan
- Profiling CPU time
- Profiling memory with dhat
- Do / don't
- Checklist

How to prove code is fast enough, find where time and memory go, and show that a change
helped.

Checked against `criterion` 0.8.2, `divan` 0.1.21, `dhat` 0.3.3, `flamegraph`
(cargo-flamegraph) 0.6.15 and `samply` 0.13.1 (December 2026). Use the benchmark crate the
project already has. Add one only when the plan has a performance goal.

## The method

1. **Write down the goal.** "Parse a 10 MB file in under 200 ms", "no allocation per
   request". Without a target you cannot say DONE.
2. **Benchmark the current code** and save it as a baseline.
3. **Profile** to find where the time or memory actually goes. Guesses are usually wrong.
4. **Change one thing**, then benchmark against the baseline.
5. **Keep the change only if the numbers improve** beyond noise and the tests still pass.
   Log the before and after numbers in the plan's work log.

For what to change once you know the hot spot (allocations, `Cow`, `Arc`, release profile),
see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages).

## Choosing a benchmark crate

| | `criterion` | `divan` |
|---|---|---|
| Statistics | Detailed, with confidence intervals and change detection | Simple, fast |
| Baselines | Saves and compares named baselines | No built-in baseline comparison |
| Parameters | `benchmark_group` + `BenchmarkId` | `#[divan::bench(args = [...])]` |
| Allocation counts | No | Yes, with `AllocProfiler` |
| Async | `to_async` with the `async_tokio` feature | Build a runtime yourself |
| Choose when | You need before/after proof (most plans) | Quick comparisons, or allocation counts |

If the project already uses one, use that one.

## `black_box`

The compiler is very good at deleting work whose result is unused, or computing it ahead of
time when the input is a constant. `std::hint::black_box` hides a value from the optimiser.

```rust
use std::hint::black_box;

b.iter(|| parse(black_box(input))); // input cannot be constant-folded
// the returned value is consumed by `iter`
```

- Wrap **inputs** in `black_box`. Return the result from the closure (criterion and divan
  consume it), or wrap it in `black_box` too.
- `criterion::black_box` is deprecated since criterion 0.6. Use `std::hint::black_box`
  (stable since Rust 1.66).

## criterion

```toml
[dev-dependencies]
criterion = { version = "0.8", features = ["html_reports"] }

[[bench]]
name = "parse"
harness = false     # criterion provides its own main
```

```rust
// benches/parse.rs
use std::hint::black_box;

use criterion::{BatchSize, BenchmarkId, Criterion, Throughput, criterion_group, criterion_main};
use my_crate::parse;

fn bench_parse(c: &mut Criterion) {
    let input = include_str!("../tests/fixtures/large.json");
    c.bench_function("parse large.json", |b| b.iter(|| parse(black_box(input))));
}

fn bench_sort_sizes(c: &mut Criterion) {
    let mut group = c.benchmark_group("sort");
    for size in [100u64, 10_000, 1_000_000] {
        let data: Vec<u64> = (0..size).rev().collect();
        group.throughput(Throughput::Elements(size));
        group.bench_with_input(BenchmarkId::from_parameter(size), &data, |b, data| {
            b.iter_batched(
                || data.clone(), // setup, not timed
                |mut v| {
                    v.sort_unstable();
                    v
                },
                BatchSize::SmallInput,
            );
        });
    }
    group.finish();
}

criterion_group!(benches, bench_parse, bench_sort_sizes);
criterion_main!(benches);
```

- Benchmarks in `benches/` can use only the crate's **public** API, like integration tests.
- `iter_batched` keeps setup (cloning, building input) out of the measurement. Use it
  whenever the routine consumes or mutates its input.
- `Throughput` makes reports show elements or bytes per second, which is easier to compare
  across sizes.
- Load fixtures with `include_str!` / `include_bytes!` or before the loop. Never read files
  inside `iter`.

### Async benchmarks

```toml
criterion = { version = "0.8", features = ["async_tokio"] }
```

```rust
fn bench_handler(c: &mut Criterion) {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let app = rt.block_on(build_test_app());
    c.bench_function("get /health", |b| {
        b.to_async(&rt).iter(|| async { app.health().await })
    });
}
```

criterion 0.8 dropped async-std support. Only tokio (and the futures executor) remain.

### Comparing baselines

```bash
git switch main
cargo bench --bench parse -- --save-baseline main

git switch my-branch
cargo bench --bench parse -- --baseline main
```

criterion prints the change and whether it is statistically significant ("Performance has
improved" / "regressed" / "No change in performance detected"). Reports are in
`target/criterion/` (open `report/index.html` with `html_reports`).

- Run only the benchmarks you need: `cargo bench --bench parse -- 'sort/'` filters by name.
- Use the same machine, power settings and build profile for both runs. Close heavy
  programs.
- Treat changes under a few percent as noise unless they repeat.
- Do not gate shared CI on wall-clock benchmark numbers; shared runners are too noisy. Use CI
  to check benchmarks still compile: `cargo bench --no-run`.

## divan

```toml
[dev-dependencies]
divan = "0.1"

[[bench]]
name = "sort"
harness = false
```

```rust
// benches/sort.rs
fn main() {
    divan::main();
}

#[divan::bench(args = [100, 10_000, 1_000_000])]
fn sort_unstable(bencher: divan::Bencher, size: usize) {
    bencher
        .with_inputs(|| (0..size).rev().collect::<Vec<usize>>())
        .bench_values(|mut v| {
            v.sort_unstable();
            v
        });
}

#[divan::bench]
fn parse_large() -> my_crate::Document {
    my_crate::parse(std::hint::black_box(include_str!(
        "../tests/fixtures/large.json"
    )))
    .unwrap()
}
```

Count allocations by installing divan's profiling allocator in the bench file:

```rust
#[global_allocator]
static ALLOC: divan::AllocProfiler = divan::AllocProfiler::system();
```

The output then shows allocation counts and bytes per iteration next to the timings. This is
the quickest way to prove "this path no longer allocates".

## Profiling CPU time

Profile an optimised build **with debug symbols**, or the profile shows addresses instead of
function names. Add a profile once:

```toml
# Cargo.toml (workspace root)
[profile.profiling]
inherits = "release"
debug = true
```

### Flamegraphs with cargo-flamegraph

```bash
cargo install flamegraph

# A binary
CARGO_PROFILE_RELEASE_DEBUG=true cargo flamegraph --bin my-server -- --config dev.toml

# A criterion benchmark (pass --bench to criterion so it runs in bench mode)
CARGO_PROFILE_RELEASE_DEBUG=true cargo flamegraph --bench parse -- --bench 'parse large'
```

- Writes `flamegraph.svg`. Wide boxes are where time goes. Look for wide boxes you did not
  expect: hashing, cloning, formatting, allocation (`malloc`, `alloc::`).
- On Linux it uses `perf`. You may need `perf` installed and a lower
  `kernel.perf_event_paranoid` setting; ask the user before changing system settings.
- Profile a run long enough to collect samples (several seconds at least).

### samply

`samply` records a profile and opens it in the Firefox Profiler in your browser, with a call
tree, a flame graph and a timeline per thread. It works on Linux and macOS without extra
setup on most machines.

```bash
cargo install --locked samply
cargo build --profile profiling --bin my-server
samply record ./target/profiling/my-server --config dev.toml
```

Use `samply` when you want to explore interactively, see per-thread timelines (useful for
async runtimes), or compare call trees. Use a flamegraph SVG when you want one file to attach
to a report.

For async code, a wide `tokio` runtime frame on top of your code is normal. Look below it for
your own functions. To find tasks that block the runtime, see `guild:rust-async`.

## Profiling memory with dhat

`dhat` replaces the global allocator and records every allocation with its call stack. It
answers "who allocates the most", "how many allocations per request", and "what is the peak
heap size".

Keep it behind a Cargo feature so it never ships:

```toml
[features]
dhat-heap = ["dep:dhat"]

[dependencies]
dhat = { version = "0.3", optional = true }

[profile.release]
debug = 1   # line tables, so dhat can name call sites (or use the profiling profile)
```

```rust
// src/main.rs
#[cfg(feature = "dhat-heap")]
#[global_allocator]
static ALLOC: dhat::Alloc = dhat::Alloc;

fn main() -> anyhow::Result<()> {
    #[cfg(feature = "dhat-heap")]
    let _profiler = dhat::Profiler::new_heap();

    my_crate::run()
}
```

```bash
cargo run --release --features dhat-heap -- --config dev.toml
```

On exit (when `_profiler` drops) it prints a summary and writes `dhat-heap.json`. Open it in
the online DHAT viewer (https://nnethercote.github.io/dh_view/dh_view.html) to sort call sites by
bytes, blocks or peak.

### Heap usage tests

dhat can also assert on allocation counts, so a "zero allocations" fix cannot quietly
regress. Put **each heap test in its own integration test file** (one test per file): it replaces
the global allocator for the whole test binary, only one dhat profiler may run per process,
and parallel tests in the same process would add their allocations to the count.

```rust
// tests/heap.rs
#[global_allocator]
static ALLOC: dhat::Alloc = dhat::Alloc;

#[test]
fn tokenize_does_not_allocate_per_token() {
    let _profiler = dhat::Profiler::builder().testing().build();
    let input = "a b c d e f g h";

    let count = my_crate::tokenize(input).count();

    let stats = dhat::HeapStats::get();
    dhat::assert_eq!(count, 8);
    dhat::assert!(stats.total_blocks <= 1);
}
```

- Use `dhat::assert!` / `dhat::assert_eq!` inside a testing profiler; they make sure the
  profile data is saved before failing.
- The optimiser can remove unused allocations in release builds, so a test may pass in
  debug and fail in release. Wrap values in `std::hint::black_box` when that matters.

## Do / don't

**Do**

- Benchmark realistic input sizes and shapes, taken from production when possible.
- Save a baseline before you change code.
- Profile with debug symbols on an optimised build.
- Log the before and after numbers, and the machine they ran on.

**Don't**

- Don't benchmark or profile a debug build.
- Don't optimise without a profile showing the hot spot.
- Don't leave `dhat` or a profiling allocator enabled by default.
- Don't trust a single run; repeat when the change is small.
- Don't reach for `unsafe` (unchecked indexing, `get_unchecked`) for speed. It is forbidden;
  use iterators, slices and bounds the compiler can see.

## Checklist

- [ ] The plan's performance goal is written down with a number.
- [ ] A baseline was saved before the change and compared after it.
- [ ] Inputs use `std::hint::black_box`; setup is outside the timed closure.
- [ ] A profile (flamegraph, samply or dhat) backs the change, not a guess.
- [ ] Profiling tools sit behind features or separate profiles and are off by default.
- [ ] `cargo bench --no-run` passes, so benches keep compiling.
- [ ] Before and after numbers are logged.
