# Ownership, Borrowing and Lifetimes

**Contents**

- The three rules
- Moves, copies and clones
- Choosing parameter types
- Returning data
- Lifetimes
- Common borrow checker errors and fixes
- Smart pointers
- Interior mutability
- Self-referential data
- Do / Don't
- Checklist

How Rust decides who owns a value, who may read it, and who may change it. Most compile
errors in new Rust code come from here. Fix the shape of the code; do not reach for
`.clone()` or `unsafe` to silence the compiler.

## The three rules

1. Every value has exactly one owner. When the owner goes out of scope, the value is dropped.
2. You may have **many shared borrows** (`&T`) **or one mutable borrow** (`&mut T`), never both
   at the same time.
3. A borrow must not outlive the value it points to.

"At the same time" means while the borrow is still used later. The compiler tracks the last
use of each borrow (non-lexical lifetimes), not the closing brace.

```rust
let mut v = vec![1, 2, 3];
let first = &v[0]; // shared borrow starts
println!("{first}"); // last use: borrow ends here
v.push(4); // fine: no live shared borrow
```

## Moves, copies and clones

- Assigning or passing a non-`Copy` value **moves** it. The old name can no longer be used.
- `Copy` types (integers, `bool`, `char`, `&T`, small tuples of `Copy`) are copied bit for bit.
- `.clone()` makes an explicit, possibly costly, deep copy.

```rust
let name = String::from("ada");
let moved = name; // name is moved
// println!("{name}");     // error: borrow of moved value
let copy = moved.clone(); // two owners now, two allocations
```

Clone when you truly need two independent owners. Cheap clones are fine: `Arc::clone(&a)`
only bumps a counter. Write `Arc::clone(&a)` rather than `a.clone()` so readers see it is cheap.

## Choosing parameter types

| Need | Parameter type |
|---|---|
| Read a string | `&str` |
| Read a list | `&[T]` |
| Read a path | `impl AsRef<Path>` or `&Path` |
| Change in place | `&mut T` / `&mut [T]` |
| Keep it (store in a struct) | `T` (owned), or `impl Into<String>` for convenience |
| Maybe keep, maybe not | `Cow<'_, str>` |
| Any sequence of items | `impl IntoIterator<Item = T>` |

```rust
use std::borrow::Cow;

fn normalize(input: &str) -> Cow<'_, str> {
    if input.contains(' ') {
        Cow::Owned(input.replace(' ', "_")) // allocate only when needed
    } else {
        Cow::Borrowed(input)
    }
}

struct User {
    name: String,
}

impl User {
    fn new(name: impl Into<String>) -> Self {
        Self { name: name.into() } // caller can pass &str or String
    }
}
```

Do not take `&String`, `&Vec<T>` or `&Box<T>`. They add a layer and reject other inputs.

## Returning data

- Return owned values (`String`, `Vec<T>`) from functions that create data.
- Return references only when they point into an argument (usually `&self`).
- You can never return a reference to a local variable.

```rust
// Wrong: returns a reference to a local that is dropped.
// fn greeting() -> &str { let s = String::from("hi"); &s }

fn greeting() -> String {
    String::from("hi")
}

struct Config {
    host: String,
}

impl Config {
    fn host(&self) -> &str {
        &self.host // borrows from self: fine
    }
}
```

## Lifetimes

A lifetime names how long a borrow is valid. Most of the time **elision** fills them in:

1. Each reference parameter gets its own lifetime.
2. If there is exactly one input lifetime, outputs use it.
3. If there is `&self` or `&mut self`, outputs use the lifetime of `self`.

Write lifetimes only when elision cannot decide:

```rust
fn longest<'a>(a: &'a str, b: &'a str) -> &'a str {
    if a.len() >= b.len() { a } else { b }
}
```

Structs that hold references need a lifetime parameter. Prefer owning the data unless the
struct is a short-lived view (a parser over an input buffer, for example).

```rust
struct Parser<'src> {
    input: &'src str,
    pos: usize,
}

impl<'src> Parser<'src> {
    fn next_word(&mut self) -> Option<&'src str> {
        let rest = self.input.get(self.pos..)?;
        let rest = rest.trim_start();
        if rest.is_empty() {
            return None;
        }
        let start = self.input.len() - rest.len();
        let end = rest.find(' ').map_or(self.input.len(), |i| start + i);
        self.pos = end;
        self.input.get(start..end)
    }
}
```

Notes:

- Use `'_` to say "some elided lifetime" where a type needs one: `Cow<'_, str>`, `Parser<'_>`.
  Since Rust 1.89 the `mismatched_lifetime_syntaxes` lint warns when a hidden lifetime in a
  return type links to an explicit one; write `'_` to make it visible.
- `'static` means "can live for the whole program", not "lives forever". An owned `String`
  satisfies `T: 'static` because it holds no borrows.
- `T: 'static` bounds (common in `tokio::spawn`, see `guild:rust-async`) mean "own your data".
  Move owned values or `Arc`s into the task.

## Common borrow checker errors and fixes

**"cannot borrow `x` as mutable because it is also borrowed as immutable"**

```rust
// Problem: `last` is still used after `push` needs a mutable borrow.
// let last = items.last().unwrap();
// items.push(0);          // error: `items` is borrowed by `last`
// println!("{last}");

fn duplicate_last(items: &mut Vec<u32>) {
    if let Some(&last) = items.last() {
        // copy the value out, borrow ends
        items.push(last);
    }
}
```

**Borrowing two fields at once.** The compiler can split borrows of different fields
inside one function, but not through a method that borrows all of `self`.

```rust
struct Game {
    players: Vec<String>,
    log: Vec<String>,
}

impl Game {
    fn announce(&mut self) {
        // Fine: disjoint fields borrowed directly.
        for p in &self.players {
            self.log.push(format!("{p} joined"));
        }
    }
}
```

If you call `self.helper()` inside the loop, the whole `self` is borrowed. Fix it by making
the helper a free function that takes only the fields it needs.

**Two mutable elements of one slice.**

```rust
fn swap_scores(scores: &mut [u32], a: usize, b: usize) {
    scores.swap(a, b); // built-in for the simple case
}

fn add_into(values: &mut [u32], from: usize, to: usize) -> Option<()> {
    let [src, dst] = values.get_disjoint_mut([from, to]).ok()?; // Rust 1.86+
    *dst += *src;
    Some(())
}
```

On older toolchains, use `split_at_mut`.

**Moving out of a `&mut` or a struct field.**

```rust
use std::mem;

struct Buffer {
    pending: Vec<String>,
    state: Option<String>,
}

impl Buffer {
    fn drain(&mut self) -> Vec<String> {
        mem::take(&mut self.pending) // leaves an empty Vec behind
    }

    fn finish(&mut self) -> Option<String> {
        self.state.take() // leaves None behind
    }

    fn swap_state(&mut self, next: String) -> Option<String> {
        self.state.replace(next) // puts `next` in, returns the old value
    }
}
```

**Changing an enum in place based on its current value.** Take it out, compute, put it back:

```rust
enum Conn {
    Idle,
    Open(String),
    Closed,
}

fn close(conn: &mut Conn) {
    *conn = match std::mem::replace(conn, Conn::Closed) {
        Conn::Open(_addr) => Conn::Closed,
        other => other,
    };
}
```

## Smart pointers

| Type | Use it for |
|---|---|
| `Box<T>` | One owner, value on the heap. Recursive types, large values, `Box<dyn Trait>` |
| `Rc<T>` | Many owners, **one thread**. Read-only sharing |
| `Arc<T>` | Many owners, **across threads**. Read-only sharing |
| `Weak<T>` | A non-owning back-reference that breaks `Rc`/`Arc` cycles |

`Rc` and `Arc` give shared (read-only) access. To change the inner value, combine them with
interior mutability.

## Interior mutability

Change data behind a shared reference, with the safety check moved to run time.

| Type | Threads | Notes |
|---|---|---|
| `Cell<T>` | one | `get`/`set` for `Copy` values; `Cell::update` (1.88) |
| `RefCell<T>` | one | `borrow()`/`borrow_mut()`; panics on a conflicting borrow |
| `Mutex<T>` | many | one reader or writer at a time |
| `RwLock<T>` | many | many readers or one writer |
| `AtomicU64` and friends | many | lock-free counters and flags |
| `OnceLock<T>` / `LazyLock<T>` | many | set once, then read |

```rust
use std::sync::{Arc, Mutex};
use std::thread;

fn count_in_threads() -> u64 {
    let total = Arc::new(Mutex::new(0u64));
    let handles: Vec<_> = (0..4)
        .map(|_| {
            let total = Arc::clone(&total);
            thread::spawn(move || {
                let mut guard = total.lock().expect("lock poisoned");
                *guard += 1;
            }) // guard dropped at end of closure
        })
        .collect();
    for h in handles {
        h.join().expect("thread panicked");
    }
    // Edition 2024 drops tail-expression temporaries (the guard) before locals (`total`).
    *total.lock().expect("lock poisoned")
}
```

Keep lock scopes short. Never hold a `std::sync::Mutex` guard across an `.await`; see
`guild:rust-async` for async locks.

For a simple counter, an atomic is lighter than a mutex:

```rust
use std::sync::atomic::{AtomicU64, Ordering};

static REQUESTS: AtomicU64 = AtomicU64::new(0);

fn record() -> u64 {
    REQUESTS.fetch_add(1, Ordering::Relaxed) + 1
}
```

## Self-referential data

A struct cannot safely hold a reference into its own fields. Do not reach for `unsafe` or
`Pin` tricks. Instead:

- Store **indices or ranges** into an owned buffer, and slice at use time.
- Split into two values: an owner and a borrowing view created when needed.
- Use an arena of `Vec<Node>` with `usize` IDs for graphs and trees with parent links.

```rust
struct Document {
    text: String,
    words: Vec<std::ops::Range<usize>>, // ranges, not &str
}

impl Document {
    fn word(&self, i: usize) -> Option<&str> {
        let range = self.words.get(i)?.clone();
        self.text.get(range)
    }
}
```

## Do / Don't

Do:

- Take `&str` / `&[T]` / `&T` when you only read.
- Copy small values out of a borrow before you mutate.
- Use `mem::take`, `mem::replace` and `Option::take` to move out of `&mut`.
- Use `Arc<Mutex<T>>` or atomics for shared mutable state across threads.
- Use indices or arenas for graphs.

Don't:

- Clone to silence the borrow checker without understanding why it complained.
- Return references to locals.
- Put lifetimes on structs that could simply own their data.
- Use `Rc<RefCell<T>>` everywhere as a default; it hides design problems and panics at run time.
- Use `unsafe`, raw pointers or `transmute` to "fix" a borrow error.

## Checklist

- [ ] Parameters borrow (`&str`, `&[T]`) unless the function stores the value.
- [ ] Every `.clone()` is needed and cheap or justified.
- [ ] No explicit lifetimes where elision would work; `'_` where a hidden lifetime appears.
- [ ] No lock guard held longer than needed (and never across `.await`).
- [ ] No `Rc`/`RefCell` used where plain ownership would do.
- [ ] No self-referential structs; indices or ranges instead.
- [ ] No `unsafe`.
