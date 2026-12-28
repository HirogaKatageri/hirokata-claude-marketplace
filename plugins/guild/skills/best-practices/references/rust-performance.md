# Rust — Performance

**Contents**

- 1. Measure first
- 2. Avoid premature optimisation
- 3. Cheap wins that are always fine
- 4. Allocation avoidance
- 5. `Cow`: borrow when you can, own when you must
- 6. `Arc`, `Rc` and `clone`
- 7. Choosing collections
- 8. Bounds checks without `unsafe`
- 9. Release profile
- 10. Build-time performance
- 11. Do / Don't
- 12. Checklist

How to make Rust code fast without guessing: measure first, cut allocations, choose the right ownership and collection, and tune the release profile. All of it in safe Rust.

The project's existing patterns and profile settings win. Change performance-sensitive code only when the plan names a goal (a latency, a throughput, a memory limit) or a measurement shows a problem.

How to write and run benchmarks (criterion, divan) and profilers is in `guild:rust-testing`. Async-specific performance (blocking the runtime, task counts, `spawn_blocking`, rayon) is in `guild:rust-async`.

Versions: Rust 1.101.0 stable (December 2026). `strip` profile key since Rust 1.59; `debug = "line-tables-only"` since 1.71; `std::hint::black_box` since 1.66.

## 1. Measure first

Rules:

1. **Have a number before you change anything.** A benchmark, a profile, a load-test result or a production metric. Reason: intuition about hot spots is usually wrong, and an unmeasured "optimisation" often makes code slower or harder to read.
2. **Measure release builds.** Debug builds can be 10–100 times slower and have different hot spots. `cargo bench` and `cargo build --release` use the optimised profile.
3. **Change one thing at a time** and measure again. Keep the change only if the number moved by more than the noise.
4. **Profile before micro-benchmarking.** A profiler shows where time goes in the real workload; a micro-benchmark only tells you about one function.
5. **Record the before and after numbers** in the plan log or the commit message.

A profiling profile that keeps symbols:

```toml
# Cargo.toml (root)
[profile.profiling]
inherits = "release"
debug = "line-tables-only"   # file and line info for the profiler, small binary
strip = false
```

```sh
cargo build --profile profiling
# then a sampling profiler on the binary, for example:
samply record ./target/profiling/my-service
# or: cargo flamegraph --profile profiling --bin my-service
```

Use whichever profiler the project or the machine already has. Do not install system tools without asking.

## 2. Avoid premature optimisation

Clear code first. These are not reasons to optimise:

- "It allocates." One allocation per request is nothing next to a database round trip.
- "`clone()` is slow." Cloning a small `String` once is cheap. Cloning a large `Vec` in a loop is not. Measure.
- "`dyn Trait` is slow." Dynamic dispatch costs a few nanoseconds. It matters only in tight inner loops.

Where time usually goes in backend and command-line Rust, from most to least common:

1. I/O: network round trips, database queries (N+1 queries), unbuffered file reads and writes.
2. Blocking the async runtime (see `guild:rust-async`).
3. Serialisation of large payloads.
4. Allocation and copying in hot loops.
5. Algorithm choice (quadratic loops over large inputs).
6. Everything else.

Fix the top of the list first.

## 3. Cheap wins that are always fine

These keep code clear and are worth doing by default:

- **Buffer I/O.** Wrap `File` in `BufReader` / `BufWriter`. Lock stdout once in loops.

```rust
use std::io::{self, BufWriter, Write};

fn print_lines(lines: &[String]) -> io::Result<()> {
    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    for line in lines {
        writeln!(out, "{line}")?;
    }
    out.flush()
}
```

- **Pre-size collections** when the size is known: `Vec::with_capacity(n)`, `String::with_capacity(n)`, `HashMap::with_capacity(n)`.
- **Use iterators** instead of index loops. They skip bounds checks safely and compose without temporary `Vec`s.
- **Do not `collect()` just to iterate again.** Chain the iterator.
- **Borrow in parameters** (`&str`, `&[T]`) so callers do not allocate (see `rust-api-design.md`).
- **Reuse buffers in loops:** `buf.clear()` keeps the capacity.
- **Write into a buffer** with `write!` instead of building many `format!` strings and joining them.

## 4. Allocation avoidance

When a profile shows allocation in a hot path:

| Pattern | Instead |
|---|---|
| `s.to_string()` to compare | Compare `&str` directly |
| `format!` in a loop | `write!(&mut buf, ...)` into one reused `String` |
| `Vec<String>` built then joined | Write straight into the output |
| `x.clone()` to satisfy the borrow checker | Restructure to borrow; or `Arc`; or `std::mem::take` |
| Returning `Vec<T>` that callers just iterate | Return `impl Iterator<Item = T>` |
| Many small `String`s that never change | `Box<str>` (one word smaller) or `Arc<str>` if shared |
| Parsing that copies every field | `serde` borrowing: `&'de str` / `Cow<'de, str>` fields with `#[serde(borrow)]` |
| Small vectors that are almost always ≤ N items | An array, or `smallvec`/`arrayvec` if the project has them; measure first |

`std::mem::take` moves a value out and leaves `Default` behind, with no clone:

```rust
fn drain_names(names: &mut Vec<String>) -> Vec<String> {
    std::mem::take(names)
}
```

## 5. `Cow`: borrow when you can, own when you must

`Cow<'a, T>` ("clone on write") holds either a borrow or an owned value. Use it when most inputs pass through unchanged and only some need a new allocation.

```rust
use std::borrow::Cow;

/// Replaces tabs with four spaces, allocating only if there is a tab.
fn expand_tabs(input: &str) -> Cow<'_, str> {
    if input.contains('\t') {
        Cow::Owned(input.replace('\t', "    "))
    } else {
        Cow::Borrowed(input)
    }
}
```

Use it for return values and struct fields on hot paths. Do not use it everywhere: it adds a lifetime and a branch, and it is noise when the value is always owned.

## 6. `Arc`, `Rc` and `clone`

| Need | Use |
|---|---|
| One owner | Plain value, moved |
| Short-lived read access | `&T` |
| Shared, read-only, across threads or tasks | `Arc<T>` (cloning bumps a counter) |
| Shared, read-only text or bytes | `Arc<str>`, `Arc<[T]>`, or `bytes::Bytes` (already used by hyper and axum) |
| Shared and mutable across tasks | `Arc<Mutex<T>>` / `Arc<RwLock<T>>`; see `guild:rust-async` for which mutex |
| Shared within one thread | `Rc<T>` (not `Send`; never in async server code) |

Rules:

- **Write `Arc::clone(&x)`, not `x.clone()`,** for reference-counted pointers. Reason: it shows the reader this is a cheap pointer copy, not a deep clone. Clippy's `clone_on_ref_ptr` (restriction) enforces it.
- **Put large shared state in `Arc` once** (for example, axum `State`). Do not clone the inner data per request.
- **`Arc<String>` is two allocations;** prefer `Arc<str>`.
- **Do not reach for `Arc<Mutex<_>>` first.** Message passing or owning the data in one task is often simpler and faster.

## 7. Choosing collections

| Need | Collection | Note |
|---|---|---|
| A list, push at the end, iterate | `Vec<T>` | The default. Fastest for most sizes because memory is contiguous |
| Queue, push and pop at both ends | `VecDeque<T>` | — |
| Lookup by key, order does not matter | `HashMap<K, V>` | Default hasher resists hash-flooding attacks; keep it for untrusted keys |
| Lookup by key, keys are trusted, hot path | `HashMap` with a faster hasher (`rustc-hash`, `foldhash`) | Only for keys an attacker cannot choose; measure first |
| Sorted keys, range queries | `BTreeMap<K, V>` | — |
| Keep insertion order | `indexmap::IndexMap` | Common in the tree already (serde_json, many others) |
| Set membership | `HashSet` / `BTreeSet` | Same rules as the maps |
| Priority queue | `BinaryHeap<T>` | Max-heap; wrap in `Reverse` for min |
| Small, fixed number of items | Array `[T; N]` | No heap allocation |
| Linked list | Almost never | `Vec` or `VecDeque` is faster for nearly every workload |

For a small number of items (say, under 20), a linear search over a `Vec` is often faster than a `HashMap`. Measure before switching.

## 8. Bounds checks without `unsafe`

`unsafe` is forbidden, so `get_unchecked` is not an option. It is rarely needed:

- Iterators (`iter`, `zip`, `chunks_exact`, `windows`) have no per-item bounds checks.
- One `assert!(i < v.len())` or a slice like `let v = &v[..n];` before a loop often lets the compiler remove the checks inside it.
- Slice patterns (`if let [a, b, rest @ ..] = s`) check the length once.

```rust
fn dot(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}
```

## 9. Release profile

Default `release` is already `opt-level = 3`. Common additions, in the root `Cargo.toml`:

```toml
[profile.release]
lto = "thin"          # link-time optimisation across crates; "fat" (or true) is slower to build, sometimes faster to run
codegen-units = 1     # better optimisation, slower build
strip = "symbols"     # smaller binary; keep symbols in a separate profile for profiling
# debug = "line-tables-only"   # if you want readable backtraces in production
```

Rules:

- **Change profiles only when the plan asks** or the project has a measured reason. Reason: longer build times affect everyone.
- **Measure each setting.** `lto` and `codegen-units = 1` usually help 0–20% and can double link time.
- **`panic = "abort"`: be careful in services.** With `abort`, a panic in any tokio task kills the whole process instead of only that task. Use it for small command-line tools only if the project wants smaller binaries.
- **Keep debug info for production profiling** if the team profiles in production: `debug = "line-tables-only"` and `strip = false`.
- **`opt-level = "s"` or `"z"`** only for size-constrained targets.
- `target-cpu=native` makes binaries that may crash on other machines. Do not use it for anything deployed elsewhere.
- **`trim-paths`** (Cargo 1.101+) is about privacy and reproducible builds, not speed: see `rust-project-layout.md`.
- **Global allocator:** a different allocator (for example `mimalloc` or `tikv-jemallocator`) can help allocation-heavy services. It is a dependency decision (see `rust-dependencies.md`) and must be measured.

### Per-function hints

Add one only when a benchmark or profile shows it helps. Each is a hint the compiler may ignore.

- **`#[optimize(size)]`, `#[optimize(speed)]`, `#[optimize(none)]`** (Rust 1.101+) set the goal for one function; closures inside it inherit it. `size` and `speed` do not turn optimisation on in a build with `opt-level = 0`. `none` cannot be combined with `#[inline]` on the same function ([Reference change](https://github.com/rust-lang/reference/pull/2278)).
- **`#[inline]` on an `async fn` or async closure** applies to the generated `poll` function from Rust 1.101, not to the function that creates the future ([rust#149245](https://github.com/rust-lang/rust/pull/149245)). Measure again after upgrading if a hot path relies on it.
- **`#[inline(always)]` with `#[target_feature]`** compiles from Rust 1.101 (before, it was an error). A compiler built with LLVM older than 23 treats it as plain `#[inline]` ([rust#162460](https://github.com/rust-lang/rust/pull/162460)).

## 10. Build-time performance

Slow builds slow the team. Cheap fixes:

- Fewer dependencies and fewer features (see `rust-dependencies.md`).
- Split a large crate in a workspace so changes rebuild less.
- Avoid heavy generic code in public APIs when a `&dyn Trait` would do.
- `cargo build --timings` shows which crates take longest.
- In dev, `[profile.dev.package."*"] opt-level = 1` (or higher) speeds up tests that run heavy dependencies, at the cost of a slower first build.

## 11. Do / Don't

Do:

- Start from a measurement and record before and after numbers.
- Buffer I/O, pre-size collections, reuse buffers, use iterators.
- Use `Cow` where most values pass through unchanged.
- Use `Arc::clone(&x)` for shared ownership and `Arc<str>` over `Arc<String>`.
- Benchmark with `std::hint::black_box` on inputs and outputs (see `guild:rust-testing`).

Don't:

- Optimise without a number.
- Use `unsafe` for speed. It is forbidden, and safe iterators are usually as fast.
- Swap to a faster hasher for keys that come from users.
- Turn on `panic = "abort"` in a tokio service without understanding it.
- Benchmark debug builds.

## 12. Checklist

- [ ] There is a measured reason for every performance change, with before and after numbers.
- [ ] Measurements used release (or a release-based profiling) builds.
- [ ] No `unsafe` was introduced for speed.
- [ ] I/O is buffered; no `format!` or `clone()` in hot loops without reason.
- [ ] Shared data uses `Arc` (cloned with `Arc::clone`), not repeated deep clones.
- [ ] Collections match the access pattern; faster hashers only for trusted keys.
- [ ] Release profile changes were asked for and measured.
- [ ] Code is still readable; any non-obvious optimisation has a comment with the measurement.
