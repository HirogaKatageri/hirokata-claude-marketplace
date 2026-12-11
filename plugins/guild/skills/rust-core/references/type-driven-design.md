# Type-Driven Design

**Contents**

- Newtypes
- Parse, don't validate
- Secret values
- Enums instead of flags
- State machines with enums
- Typestate
- Builders
- `#[non_exhaustive]`
- Use the standard types that already encode rules
- Conversions as the boundary
- Do / Don't
- Checklist

Use the type system so that wrong code does not compile. Check a value once, at the edge,
and give it a type that proves the check happened. Model states with enums so impossible
combinations cannot exist.

## Newtypes

A newtype is a struct with one field. It costs nothing at run time and gives a plain value a
meaning the compiler can check.

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct UserId(u64);

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct OrderId(u64);

fn cancel(order: OrderId, by: UserId) { /* ... */
}

// cancel(user_id, order_id); // error: arguments swapped, types do not match
```

Use newtypes for:

- **IDs**, so a `UserId` cannot be passed where an `OrderId` is expected.
- **Units**: `Meters(f64)`, `Cents(i64)`, `Millis(u64)`. Never money as `f64`; use integer
  minor units or a decimal crate the project already uses.
- **Validated values**: `Email`, `NonEmptyString`, `Port`.
- **Secrets**: a `Debug` impl that prints `"***"` so the value never reaches a log.
- **The orphan rule**: to implement a foreign trait for a foreign type.

Keep the field private so the only way in is your constructor.

## Parse, don't validate

Do not pass a `String` around and re-check it in every function. Parse it once into a type
that can only hold valid values. After that, functions that take the type do not need to
check again.

```rust
use std::fmt;

#[derive(Debug, thiserror::Error)]
pub enum EmailError {
    #[error("email is empty")]
    Empty,
    #[error("email must contain exactly one `@`")]
    BadFormat,
    #[error("email is longer than 254 characters")]
    TooLong,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Email(String);

impl Email {
    pub fn parse(raw: &str) -> Result<Self, EmailError> {
        let trimmed = raw.trim();
        if trimmed.is_empty() {
            return Err(EmailError::Empty);
        }
        if trimmed.len() > 254 {
            return Err(EmailError::TooLong);
        }
        let mut parts = trimmed.split('@');
        let (Some(local), Some(domain), None) = (parts.next(), parts.next(), parts.next()) else {
            return Err(EmailError::BadFormat);
        };
        if local.is_empty() || domain.is_empty() {
            return Err(EmailError::BadFormat);
        }
        Ok(Self(trimmed.to_ascii_lowercase()))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for Email {
    type Error = EmailError;
    fn try_from(value: String) -> Result<Self, Self::Error> {
        Self::parse(&value)
    }
}

impl fmt::Display for Email {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

fn send_welcome(to: &Email) {
    // No checks needed: an Email is always valid.
    let _ = to.as_str();
}
```

With serde, `#[serde(try_from = "String")]` runs the same check during deserialization, so
an invalid value never enters the program (see `guild:rust-backend`).

Getting the inner value out:

- `as_str()` / `as_ref()` for a borrow.
- `into_inner(self)` for the owned value.
- Implement `Deref` **only** for smart-pointer-like wrappers. Using `Deref` to "inherit"
  methods leaks the inner type's whole API and weakens the guarantee.

## Secret values

```rust
pub struct ApiKey(String);

impl ApiKey {
    pub fn new(value: String) -> Self {
        Self(value)
    }
    pub fn expose(&self) -> &str {
        &self.0
    }
}

impl std::fmt::Debug for ApiKey {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("ApiKey(***)")
    }
}
```

If the project already uses the `secrecy` crate, use its `SecretString` instead.

## Enums instead of flags

A struct with booleans and optional fields allows combinations that make no sense. An enum
lists only the valid ones.

```rust
// Don't: what does `is_paid: true, paid_at: None` mean?
// struct Invoice { is_paid: bool, paid_at: Option<Timestamp>, refund_reason: Option<String> }

pub struct Timestamp(i64);

pub enum InvoiceStatus {
    Draft,
    Sent { sent_at: Timestamp },
    Paid { paid_at: Timestamp },
    Refunded { paid_at: Timestamp, reason: String },
}
```

Now each state carries exactly the data it needs, and `match` forces every caller to handle
every state. When you add a state, the compiler shows every place to update. Avoid a `_ =>`
arm on your own enums for this reason.

Replace `bool` parameters with two-variant enums. `connect(Mode::Secure)` reads better than
`connect(true)`.

## State machines with enums

Transitions as methods that consume the old state and return the new one:

```rust
#[derive(Debug)]
pub enum Job {
    Queued { id: u64 },
    Running { id: u64, attempt: u32 },
    Done { id: u64 },
    Failed { id: u64, error: String },
}

impl Job {
    pub fn start(self) -> Result<Job, Job> {
        match self {
            Job::Queued { id } => Ok(Job::Running { id, attempt: 1 }),
            Job::Failed { id, .. } => Ok(Job::Running { id, attempt: 2 }),
            other => Err(other), // invalid transition: give the value back
        }
    }
}
```

Use this when the state is decided at run time (loaded from a database, for example).

## Typestate

When the order of steps is fixed and known at compile time, encode the state as a type
parameter. Calling a method in the wrong state does not compile.

```rust
use std::marker::PhantomData;

pub struct Unauthenticated;
pub struct Authenticated;

pub struct Session<State> {
    user: Option<String>,
    _state: PhantomData<State>,
}

impl Session<Unauthenticated> {
    pub fn new() -> Self {
        Session {
            user: None,
            _state: PhantomData,
        }
    }

    pub fn login(self, user: String) -> Session<Authenticated> {
        Session {
            user: Some(user),
            _state: PhantomData,
        }
    }
}

impl Default for Session<Unauthenticated> {
    fn default() -> Self {
        Self::new()
    }
}

impl Session<Authenticated> {
    pub fn user(&self) -> &str {
        self.user.as_deref().unwrap_or_default()
    }

    pub fn logout(self) -> Session<Unauthenticated> {
        Session {
            user: None,
            _state: PhantomData,
        }
    }
}

// Session::new().user(); // error: no method `user` on Session<Unauthenticated>
```

Better still, put state-specific data in the state type itself so no `Option` is needed:

```rust
pub struct LoggedIn {
    user: String,
}
pub struct Anonymous;

pub struct Client<S> {
    base_url: String,
    state: S,
}

impl Client<Anonymous> {
    pub fn login(self, user: String) -> Client<LoggedIn> {
        Client {
            base_url: self.base_url,
            state: LoggedIn { user },
        }
    }
}

impl Client<LoggedIn> {
    pub fn user(&self) -> &str {
        &self.state.user
    }
}
```

Use typestate for builders with required fields, connection setup, and protocol handshakes.
Do not use it when the state comes from data at run time; use an enum then. Too many states
make the types hard to read.

## Builders

For structs with many optional settings. Required values go in `new`; optional ones get
chained setters.

```rust
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct RetryPolicy {
    max_attempts: u32,
    base_delay: Duration,
    jitter: bool,
}

pub struct RetryPolicyBuilder {
    max_attempts: u32,
    base_delay: Duration,
    jitter: bool,
}

impl RetryPolicy {
    pub fn builder(max_attempts: u32) -> RetryPolicyBuilder {
        RetryPolicyBuilder {
            max_attempts,
            base_delay: Duration::from_millis(100),
            jitter: true,
        }
    }
}

impl RetryPolicyBuilder {
    pub fn base_delay(mut self, d: Duration) -> Self {
        self.base_delay = d;
        self
    }
    pub fn jitter(mut self, on: bool) -> Self {
        self.jitter = on;
        self
    }
    pub fn build(self) -> RetryPolicy {
        RetryPolicy {
            max_attempts: self.max_attempts,
            base_delay: self.base_delay,
            jitter: self.jitter,
        }
    }
}
```

For a small struct with public fields, `..Default::default()` struct update syntax is enough.

## `#[non_exhaustive]`

On a public enum or struct, it tells other crates "more variants or fields may come".
They must add a `_ =>` arm and cannot build the struct with a literal. Use it on public
error enums and config structs in libraries. Do not use it inside an application: there you
want the compiler to flag every match when a variant is added.

## Use the standard types that already encode rules

| Rule | Type |
|---|---|
| Never zero | `NonZeroU32`, `NonZero<u64>` (also makes `Option<NonZero<..>>` the same size) |
| File system paths (may not be UTF-8) | `PathBuf` / `Path`, not `String` |
| Durations | `std::time::Duration`, never bare `u64` seconds |
| Fixed length | `[T; N]`; `<[T; N]>::try_from(slice)` to convert |
| Cannot happen | `!` (never type, nameable since Rust 1.100), or `std::convert::Infallible` on older toolchains |
| Shared ownership | `Arc<T>` rather than an ID you look up in a global |

```rust
use std::num::NonZeroU32;

pub struct PageSize(NonZeroU32);

impl PageSize {
    pub fn new(n: u32) -> Option<Self> {
        NonZeroU32::new(n).map(Self)
    }
}
```

## Conversions as the boundary

- `From<T>`: conversions that always succeed.
- `TryFrom<T>`: conversions that validate. This is where "parse, don't validate" lives.
- `FromStr`: text input, so `"8080".parse::<Port>()` works.

Do the conversion at the edge (HTTP handler, CLI argument parsing, config loading). Inside
the program, pass the rich types.

## Do / Don't

Do:

- Wrap IDs, units and validated strings in newtypes with private fields.
- Parse untrusted input into typed values at the boundary, once.
- Use enums with data for states; match them exhaustively.
- Use typestate for fixed, compile-time step orders.
- Hide secrets behind a type with a redacted `Debug`.

Don't:

- Pass `String`, `u64` or `bool` where a domain type would prevent a mix-up.
- Use `Deref` to forward a newtype's inner API.
- Mirror an enum with booleans and `Option` fields.
- Add `_ =>` arms to matches on your own enums.
- Represent money as `f64`.

## Checklist

- [ ] IDs of different entities have different types.
- [ ] Untrusted input is converted to validated types at the edge, not checked repeatedly.
- [ ] No struct allows a combination of fields that has no meaning.
- [ ] Matches on in-crate enums have no catch-all arm.
- [ ] Public library enums that may grow are `#[non_exhaustive]`.
- [ ] Secrets have a redacted `Debug` and no `Display`.
- [ ] Newtype fields are private; constructors enforce the rules.
