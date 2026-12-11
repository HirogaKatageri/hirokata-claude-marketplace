# Traits and Generics

**Contents**

- Generic functions and bounds
- Static dispatch vs dynamic dispatch
- `impl Trait` in return position
- Associated types vs generic parameters
- Traits as seams for testing
- Async functions in traits
- Standard traits to derive or implement
- Blanket implementations and the orphan rule
- Extension traits
- Sealed traits
- Closures as parameters
- Const generics
- Do / Don't
- Checklist

Traits describe what a type can do. Generics let one function or type work with many types
that share a trait. Together they are how Rust code stays reusable without a runtime cost.

## Generic functions and bounds

```rust
use std::fmt::Display;

fn describe<T: Display>(item: &T) -> String {
    format!("item: {item}")
}

// Same thing with `impl Trait` in argument position: shorter, but the caller
// cannot name T with turbofish (`describe::<u32>`).
fn describe_short(item: &impl Display) -> String {
    format!("item: {item}")
}
```

Move long bound lists to a `where` clause:

```rust
use std::collections::HashMap;
use std::hash::Hash;

fn count<I, K>(items: I) -> HashMap<K, usize>
where
    I: IntoIterator<Item = K>,
    K: Eq + Hash,
{
    let mut counts = HashMap::new();
    for k in items {
        *counts.entry(k).or_insert(0) += 1;
    }
    counts
}
```

Put bounds on **functions and impls**, not on struct definitions. A bound on the struct forces
every user to repeat it, even code that does not need it.

```rust
// Don't: struct Cache<K: Eq + Hash, V> { ... }
struct Cache<K, V> {
    map: std::collections::HashMap<K, V>,
}

impl<K: Eq + std::hash::Hash, V> Cache<K, V> {
    fn get(&self, key: &K) -> Option<&V> {
        self.map.get(key)
    }
}
```

## Static dispatch vs dynamic dispatch

| | Generics / `impl Trait` | `dyn Trait` |
|---|---|---|
| How the call is made | Compiled once per concrete type (monomorphized) | Through a vtable pointer at run time |
| Speed | Fastest, can inline | One indirect call |
| Binary size | Grows with each type used | One copy |
| Mixed types in one collection | No | Yes: `Vec<Box<dyn Trait>>` |
| Trait requirements | Any trait | Trait must be dyn-compatible |

Default to generics. Use `dyn Trait` when you need a list of different types, a plugin
registry, or to cut compile time and code size in a large generic tree.

```rust
trait Shape {
    fn area(&self) -> f64;
}

struct Circle(f64);
struct Square(f64);

impl Shape for Circle {
    fn area(&self) -> f64 {
        std::f64::consts::PI * self.0 * self.0
    }
}
impl Shape for Square {
    fn area(&self) -> f64 {
        self.0 * self.0
    }
}

fn total_area(shapes: &[Box<dyn Shape>]) -> f64 {
    shapes.iter().map(|s| s.area()).sum()
}
```

**Dyn-compatible** (formerly "object safe") traits: no generic methods, no `Self` in
argument or return position (except behind `&self` / `Box<Self>`), no associated consts.
Mark a method `where Self: Sized` to keep it on the trait but leave it out of the vtable.

**Trait upcasting** (Rust 1.86+): `&dyn Sub` coerces to `&dyn Super` when `trait Sub: Super`.
On older toolchains add an `fn as_super(&self) -> &dyn Super` method.

## `impl Trait` in return position

Return a type without naming it. Good for iterators and closures.

```rust
fn evens(limit: u32) -> impl Iterator<Item = u32> {
    (0..limit).filter(|n| n % 2 == 0)
}
```

All return paths must produce the **same** concrete type. For different types, return an
enum or `Box<dyn Trait>`.

In the 2024 edition, a return-position `impl Trait` captures **all** generic and lifetime
parameters in scope by default. If the returned value does not borrow an argument, say so
with precise capturing `use<..>` (Rust 1.82+; in trait definitions 1.87+):

```rust
// The iterator does not borrow `data`, so it should not be tied to its lifetime.
fn lengths(data: &[String]) -> impl Iterator<Item = usize> + use<> {
    let lens: Vec<usize> = data.iter().map(String::len).collect();
    lens.into_iter()
}
```

## Associated types vs generic parameters

- **Associated type**: one natural output per implementing type. `Iterator::Item`.
- **Generic parameter**: a type may implement the trait many times. `From<T>`.

```rust
trait Repository {
    type Item;
    type Id;
    fn find(&self, id: &Self::Id) -> Option<Self::Item>;
}
```

## Traits as seams for testing

Put an external dependency (clock, store, HTTP client) behind a small trait so tests can pass
a fake. Keep the trait narrow: only the methods the caller uses. Test doubles are covered in
`guild:rust-testing`.

```rust
use std::time::SystemTime;

pub trait Clock {
    fn now(&self) -> SystemTime;
}

pub struct SystemClock;

impl Clock for SystemClock {
    fn now(&self) -> SystemTime {
        SystemTime::now()
    }
}

pub struct TokenIssuer<C: Clock> {
    clock: C,
}

impl<C: Clock> TokenIssuer<C> {
    pub fn new(clock: C) -> Self {
        Self { clock }
    }

    pub fn issued_at(&self) -> SystemTime {
        self.clock.now()
    }
}
```

## Async functions in traits

Native `async fn` in traits is stable since Rust 1.75. Prefer it over the `async-trait` crate
for new code (see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages) for deprecations), unless the project already
uses `async-trait` or needs `dyn Trait` with async methods.

```rust
trait UserStore {
    async fn get(&self, id: u64) -> Option<String>;
}
```

Two limits to know:

- Traits with `async fn` are **not dyn-compatible**. For `Box<dyn UserStore>`, keep
  `async-trait` or return `Pin<Box<dyn Future<Output = T> + Send + '_>>` by hand.
- The returned future has no `Send` bound by default. If callers spawn it on a multi-threaded
  runtime, declare the method with an explicit `Send` future. On a `pub` trait, rustc warns
  about plain `async fn` (`async_fn_in_trait`) for this reason, so use this form there:

```rust
use std::future::Future;

pub trait UserStore: Send + Sync {
    fn get(&self, id: u64) -> impl Future<Output = Option<String>> + Send;
}

pub struct MemoryStore;

impl UserStore for MemoryStore {
    async fn get(&self, id: u64) -> Option<String> {
        // async fn satisfies the impl Future
        Some(format!("user-{id}"))
    }
}
```

More on `Send` and tasks: `guild:rust-async`.

## Standard traits to derive or implement

Derive what is cheap and makes sense. For public types, the Rust API Guidelines ask for the
common ones eagerly (see `guild:best-practices` (`references/rust.md` and its `rust-*.md` pages)).

| Trait | Derive when |
|---|---|
| `Debug` | Almost always. Hand-write it to hide secrets |
| `Clone` | The type can be duplicated |
| `Copy` | Small, plain data with no heap (IDs, small enums). Adding it later is fine; removing it breaks users |
| `PartialEq`, `Eq` | Equality makes sense (`Eq` not for floats) |
| `PartialOrd`, `Ord` | There is a natural order |
| `Hash` | Used as a map key; must agree with `Eq` |
| `Default` | There is an obvious empty value |
| `serde::Serialize` / `Deserialize` | Crosses a wire or file boundary (see `guild:rust-backend`) |

Implement by hand:

- `Display` for user-facing text.
- `From<T>` for lossless conversions. You get `Into` for free. Never implement `Into` directly.
- `TryFrom<T>` for conversions that can fail (validation). You get `TryInto` for free.
- `AsRef<T>` for cheap reference conversions.
- `FromStr` to support `"...".parse::<T>()`.

```rust
use std::fmt;
use std::str::FromStr;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Region {
    Eu,
    Us,
}

impl fmt::Display for Region {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Region::Eu => "eu",
            Region::Us => "us",
        })
    }
}

impl FromStr for Region {
    type Err = String;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s {
            "eu" => Ok(Region::Eu),
            "us" => Ok(Region::Us),
            other => Err(format!("unknown region: {other}")),
        }
    }
}
```

(In real code use a typed error instead of `String`; see `error-handling.md`.)

## Blanket implementations and the orphan rule

**Orphan rule:** you may implement a trait for a type only if your crate defines the trait or
the type. To add a foreign trait to a foreign type, wrap the type in a newtype (see
`type-driven-design.md`).

Blanket impls cover every type that meets a bound. Use them sparingly in libraries: they block
users from writing their own impls later.

```rust
pub trait Describe {
    fn describe(&self) -> String;
}

impl<T: std::fmt::Debug> Describe for T {
    fn describe(&self) -> String {
        format!("{self:?}")
    }
}
```

## Extension traits

Add methods to a type you do not own. Name them `<Type>Ext`.

```rust
pub trait StrExt {
    fn is_blank(&self) -> bool;
}

impl StrExt for str {
    fn is_blank(&self) -> bool {
        self.trim().is_empty()
    }
}
```

## Sealed traits

Stop other crates from implementing a public trait, so you can add methods later without a
breaking change.

```rust
mod private {
    pub trait Sealed {}
}

pub trait Format: private::Sealed {
    fn extension(&self) -> &'static str;
}

pub struct Json;
impl private::Sealed for Json {}
impl Format for Json {
    fn extension(&self) -> &'static str {
        "json"
    }
}
```

## Closures as parameters

| Trait | Closure may | Callable |
|---|---|---|
| `Fn` | read captured values | many times, shared |
| `FnMut` | change captured values | many times, exclusively |
| `FnOnce` | consume captured values | once |

Ask for the **least** demanding trait the function needs: `FnOnce` if you call it once,
`FnMut` if in a loop, `Fn` only if you share it.

```rust
fn retry<T, E>(mut attempts: u32, mut op: impl FnMut() -> Result<T, E>) -> Result<T, E> {
    loop {
        match op() {
            Ok(v) => return Ok(v),
            Err(e) if attempts <= 1 => return Err(e),
            Err(_) => attempts -= 1,
        }
    }
}
```

Async closures (`async || { ... }`) and the `AsyncFn`, `AsyncFnMut`, `AsyncFnOnce` traits
are stable since Rust 1.85.

## Const generics

Use a constant as a generic parameter. Good for fixed-size arrays.

```rust
fn sum<const N: usize>(values: [u32; N]) -> u32 {
    values.iter().sum()
}

fn all_false<const LEN: usize>() -> [bool; LEN] {
    [false; _] // `_` infers the length from the return type (Rust 1.89+)
}
```

## Do / Don't

Do:

- Use generics by default and `dyn Trait` for mixed collections.
- Put bounds on impls and functions, not on structs.
- Keep traits small and focused on what the caller needs.
- Implement `From` / `TryFrom` / `FromStr` / `Display` instead of ad hoc methods.
- Use native `async fn` in traits on Rust 1.75+ unless you need `dyn`.

Don't:

- Write a trait with one implementation "just in case". Add it when a second one (or a test
  fake) appears.
- Implement `Into` directly; implement `From`.
- Make huge generic trees that slow compile time; box at a boundary instead.
- Add blanket impls to public traits without thinking about future users.

## Checklist

- [ ] Each trait has a reason: two implementations, a test seam, or a shared API.
- [ ] Bounds are on impls/functions; `where` clauses for long lists.
- [ ] `dyn` traits are dyn-compatible; `where Self: Sized` on methods that are not.
- [ ] Public types derive `Debug` and the other standard traits that make sense.
- [ ] Async trait methods have a `Send` future when they will be spawned.
- [ ] Closure parameters ask for the least demanding `Fn*` trait.
- [ ] No feature newer than the project's `rust-version` (upcasting 1.86, `use<..>` 1.82).
