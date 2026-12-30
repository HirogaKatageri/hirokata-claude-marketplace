# Configuration and Outgoing Clients

**Contents**

- Configuration
- Secrets
- Outgoing HTTP with reqwest
- Checklist

How a service reads its settings and secrets, and how it calls other services safely.
Latest checked (December 2026): config 0.15.27, secrecy 0.10.3, reqwest 0.13.6,
dotenvy 0.15.7 (last release 2023), figment 0.11.0 (2026-12-27). Check
`Cargo.lock`; if the project already loads config a certain way, keep it.

## Configuration

### Rules

1. **Load once, at startup, into one typed struct.** Handlers read `state.config`, never
   `std::env::var`.
2. **Fail fast.** A missing or invalid setting stops the process at startup with a message
   that names the setting. Never fall back to a silent default for something required
   (database URL, signing key).
3. **Layer sources**: built-in defaults, then an optional file, then environment variables.
   Later sources win. Environment variables are how containers and platforms pass settings.
4. **Secrets come from the environment or a secret store**, never from a file committed to
   git, and are wrapped in `SecretString`.
5. **Validate after loading.** Parse URLs, check ranges, check that dependent settings
   agree.

### Typed config with the `config` crate

```rust
use secrecy::SecretString;
use serde::Deserialize;
use std::net::SocketAddr;

#[derive(Debug, Deserialize)]
pub struct Config {
    pub listen_addr: SocketAddr,
    pub database: DatabaseConfig,
    pub billing: BillingConfig,
    #[serde(default)]
    pub cors_origins: Vec<String>,
}

#[derive(Debug, Deserialize)]
pub struct DatabaseConfig {
    pub url: SecretString,
    #[serde(default = "default_max_connections")]
    pub max_connections: u32,
}

#[derive(Debug, Deserialize)]
pub struct BillingConfig {
    pub base_url: url::Url,
    pub api_key: SecretString,
    #[serde(default = "default_timeout_ms")]
    pub timeout_ms: u64,
}

fn default_max_connections() -> u32 {
    10
}
fn default_timeout_ms() -> u64 {
    5_000
}

impl Config {
    pub fn load() -> anyhow::Result<Self> {
        let cfg = config::Config::builder()
            .set_default("listen_addr", "0.0.0.0:8080")?
            .add_source(config::File::with_name("config/default").required(false))
            .add_source(
                config::Environment::with_prefix("APP")
                    .prefix_separator("_")
                    .separator("__")
                    .list_separator(",")
                    .with_list_parse_key("cors_origins")
                    .try_parsing(true),
            )
            .build()?
            .try_deserialize::<Config>()?;
        cfg.validate()?;
        Ok(cfg)
    }

    fn validate(&self) -> anyhow::Result<()> {
        anyhow::ensure!(
            self.database.max_connections > 0,
            "APP_DATABASE__MAX_CONNECTIONS must be > 0"
        );
        anyhow::ensure!(
            self.billing.timeout_ms <= 60_000,
            "APP_BILLING__TIMEOUT_MS must be <= 60000"
        );
        Ok(())
    }
}
```

- With this setup, `APP_DATABASE__URL` sets `database.url`. Double underscore separates
  nesting; single underscore after the prefix.
- `secrecy` needs its `serde` feature to deserialize `SecretString`. `url` needs `serde`.
- `#[derive(Debug)]` is safe here because `SecretString`'s `Debug` prints `[REDACTED]`.
- Check the `config` builder methods against the installed version's docs; the option
  names above are from 0.15.

### When the project uses `figment`

Keep it; do not move a project between `figment` and `config` unasked. In 0.11 the same
layering reads:

```rust
use figment::{
    providers::{Env, Format, Toml},
    Figment,
};

pub fn load() -> figment::Result<Config> {
    Figment::new()
        .merge(Toml::file("config/default.toml")) // skipped when missing
        .merge(Env::prefixed("APP_").split("__").ignore_empty(true))
        .extract()
}
```

- Needs the `toml` feature. `json` and `yaml` are features too; `Env` needs none.
- A file path that is relative is also searched for in parent directories. Turn that off
  with `.search(false)`, and fail on a missing file with `.required(true)` (both 0.11).
- `ignore_empty(true)` (0.11) treats `APP_DATABASE__URL=` as unset, so the file value
  stays.
- `Env` parses values, so a digits-only secret arrives as a number and fails to
  deserialize into a string. `.parser(|v| v.into())` (0.11) keeps every value a string;
  then call `extract_lossy()`, or number and `bool` fields fail instead.
- Also new in 0.11: `Env::try_parser()`, key paths given as a sequence
  (`["hosts", "example.com"]`), array indexes in key paths (`"pies.0.name"`), `dict!`,
  the `Named` provider, `Error::origins()` and the `preserve_order` feature.

#### figment 0.10 to 0.11

Upgrade only when the plan asks. 0.11 declares no `rust-version`, so check what its
features bring in against the project's MSRV: `yaml` uses `serde-saphyr` 3, which needs
Rust 1.89, and `toml` uses `toml_edit` 0.25.

Changes that stop the build, or warn:

| In 0.10 | In 0.11 |
|---|---|
| Features `parse-value`, `pear` | Remove them; `env` can go too, it does nothing now |
| Feature `serde_yaml` | Feature `yaml` |
| `Dict` is `BTreeMap<String, Value>` | `Dict` is its own type: convert with `.into()`, build with `figment::util::dict!` |
| `error.metadata`, `error.profile` | `error.origins()`: each `Origin` has `metadata` and `profile` |
| `match error.kind` | `match &error.kind`, with a catch-all arm (`Kind` is `#[non_exhaustive]` and gained `FileNotFound`) |
| `provider.key = Some("a.b".into())` on `Serialized` | `provider = provider.key("a.b")` |
| `Toml::file_exact(p)`, `Data::file_exact(p)` | Deprecated: `Toml::file(p).search(false).required(true)` |
| `Jail` closures return `figment::Result<()>` | `Result<(), Box<dyn std::error::Error>>`: drop the written return type, `Err(e.into())` |
| `toml::de::Error`, `serde_yaml::Error` from `Format` | `toml_edit::de::Error`, `serde_saphyr::Error` |

**Changes with no compile error or warning.** Check each against the code, and test them:

- `extract_inner::<Option<T>>()` on a missing key returns `Ok(None)`, not `MissingField`.
- In key paths, `a..b` now has an empty middle key, `pies.0.name` indexes into an array,
  and a `.` in an enum variant name is no longer a separator.
- `MissingField` from `find_value("a.b")` names `b`; the whole path is in `error.path`.
- A relative `Data::file()` path is resolved when the provider is added to the figment,
  not when `file()` is called.
- `Env::split`, `map`, `filter` and `filter_map` keep an earlier `lowercase(false)`.
- A variable set to `[ ]` is an empty array, not `[""]`.
- The default `Env` parser trims surrounding whitespace even when parsing fails.

Sources: [figment CHANGELOG](https://github.com/SergioBenitez/Figment/blob/v0.11.0/CHANGELOG.md),
[`Cargo.toml`](https://github.com/SergioBenitez/Figment/blob/v0.11.0/Cargo.toml).

### Plain environment variables

For small services, `std::env::var` in one `load()` function is fine and needs no crate:

```rust
fn required(name: &str) -> anyhow::Result<String> {
    std::env::var(name).map_err(|_| anyhow::anyhow!("missing required env var {name}"))
}

let port: u16 = std::env::var("PORT")
    .ok()
    .map(|p| p.parse())
    .transpose()?
    .unwrap_or(8080);
let database_url = SecretString::from(required("DATABASE_URL")?);
```

### Local `.env` files

`dotenvy::dotenv().ok();` at the top of `main` loads a `.env` file in development. Rules:

- `.env` is in `.gitignore`. Commit a `.env.example` with fake values instead.
- Real environment variables win over the file (dotenvy does not overwrite them).
- Do not depend on `.env` in production. If the project wants it only in debug builds, gate
  the call with `#[cfg(debug_assertions)]`.
- `std::env::set_var` is `unsafe` in edition 2024. Never call it; pass values in through
  config instead. In tests, build the `Config` struct directly.

## Secrets

Use `secrecy` 0.10:

```rust
use secrecy::{ExposeSecret, SecretString};

let api_key: SecretString = SecretString::from(raw_key);
println!("{api_key:?}"); // prints a redacted placeholder
let header_value = format!("Bearer {}", api_key.expose_secret()); // explicit, greppable
```

- `expose_secret()` is the only way to read the value. Call it at the last moment, right
  where the secret is used, and never pass the result to a logger.
- The memory is zeroed on drop.
- Do not derive `Serialize` on config structs. Do not log the config at startup; log the
  non-secret fields one by one.
- Mark outgoing auth headers as sensitive so `Debug` output of the request hides them:
  `let mut v = HeaderValue::from_str(..)?; v.set_sensitive(true);`.
- Rotate without restart only if the project needs it: hold the secret in
  `Arc<RwLock<SecretString>>` or reload through the secret store's client. Otherwise a
  restart on rotation is simpler and fine.
- Secret files (Docker and Kubernetes secrets mounted as files): read the path from an
  env var like `APP_DB_PASSWORD_FILE` and load the file contents into a `SecretString`.

## Outgoing HTTP with reqwest

### reqwest 0.12 to 0.13

- rustls is now the default TLS backend (aws-lc crypto provider), with the platform's
  certificate verifier. The old `rustls-tls` feature is now `rustls`.
- `RequestBuilder::query()` and `.form()` are behind the `query` and `form` features,
  which are **off by default**. Enable them if you use them.
- `json` is still a feature you must enable.
- Many TLS builder methods got clearer names (`tls_backend_rustls()` over
  `use_rustls_tls()`); old names still work.

### Build one client, reuse it

`reqwest::Client` holds a connection pool. Creating one per request throws the pool away
and repeats DNS and TLS handshakes. Build it once and store it in `AppState`; `clone()` is
cheap.

```rust
use std::time::Duration;

pub fn http_client() -> reqwest::Result<reqwest::Client> {
    reqwest::Client::builder()
        .user_agent(concat!(
            env!("CARGO_PKG_NAME"),
            "/",
            env!("CARGO_PKG_VERSION")
        ))
        .connect_timeout(Duration::from_secs(3))
        .timeout(Duration::from_secs(10)) // whole request, including the body
        .pool_idle_timeout(Duration::from_secs(90))
        .build()
}
```

- `timeout` covers the entire request. Override it per request with
  `RequestBuilder::timeout(d)` for calls known to be slow.
- `connect_timeout` alone is not enough; a server can accept and then never answer.
- `read_timeout(d)` limits each wait for the next part of the response, not the whole
  request. Use it for large or streamed downloads, where one total `timeout` would cut off
  a healthy transfer. From 0.13.6 the pause while your code handles a chunk does not count;
  0.13.5 counted it.
- A different upstream with different needs gets its own client, configured for it.

### reqwest 0.13.6

Behaviour that changes on upgrade:

- `build()` returns an error for a proxy it cannot use, such as
  `Proxy::all("ftp://proxy.example")`. Propagate it at startup.
- `Proxy::custom(..).no_proxy(..)` now applies the exclusion list. Before, those hosts
  still went through the proxy.
- A `retry::for_host` or `retry::Builder::scoped` policy no longer retries a request
  outside its scope, or counts it against the budget. Before, such a request could be
  retried once.
- reqwest now uses `tower-http` 0.7. A service still on 0.6 builds both versions.

New `ClientBuilder` options:

- `no_decompression()` turns off every response decompression, for code that forwards
  bodies unchanged. An `Accept-Encoding` header you set yourself is kept.
- `tcp_linger(d)` sets `SO_LINGER` on TCP connections. Leave it unless a measured problem
  needs it.
- `http2_header_table_size(n)` and `http2_max_concurrent_streams(n)` (`http2` feature).

Source: [reqwest 0.13.6](https://github.com/seanmonstar/reqwest/releases/tag/v0.13.6).

### A typed client per upstream

Wrap each upstream in a small struct. Handlers then call methods, not URLs.

```rust
use secrecy::{ExposeSecret, SecretString};
use serde::{Deserialize, Serialize};

#[derive(Clone)]
pub struct BillingClient {
    http: reqwest::Client,
    base: url::Url,
    api_key: std::sync::Arc<SecretString>,
}

#[derive(Serialize)]
struct ChargeRequest<'a> {
    customer_id: &'a str,
    amount_cents: i64,
}

#[derive(Deserialize)]
pub struct Charge {
    pub id: String,
    pub status: String,
}

#[derive(Debug, thiserror::Error)]
pub enum BillingError {
    #[error("billing request failed")]
    Http(#[from] reqwest::Error),
    #[error("invalid billing url")]
    Url(#[from] url::ParseError),
}

impl BillingClient {
    pub async fn charge(
        &self,
        customer_id: &str,
        amount_cents: i64,
        idem_key: &str,
    ) -> Result<Charge, BillingError> {
        let url = self.base.join("v1/charges")?;
        let charge = self
            .http
            .post(url)
            .bearer_auth(self.api_key.expose_secret())
            .header("Idempotency-Key", idem_key)
            .json(&ChargeRequest {
                customer_id,
                amount_cents,
            })
            .send()
            .await?
            .error_for_status()?
            .json::<Charge>()
            .await?;
        Ok(charge)
    }
}
```

- `error_for_status()` turns 4xx and 5xx into errors. Without it, a 500 with an HTML body
  fails later with a confusing JSON error.
- Map upstream failures to your own error (502 Bad Gateway or 503) in `AppError`. Do not
  pass the upstream's message to your client.
- `Url::join` treats a base without a trailing slash as a file: `https://x/api` joined with
  `v1` gives `https://x/v1`. Store base URLs with a trailing slash.
- `reqwest::Error` can include the URL. If URLs carry secrets (tokens in query strings),
  call `err.without_url()` before logging.

### Retries

Retry only when it is safe and likely to help.

- **Safe**: the request is idempotent (GET, PUT, DELETE, or a POST with an
  `Idempotency-Key` the upstream honours).
- **Likely to help**: connection errors, timeouts, 429, 502, 503, 504. Never retry other
  4xx; they will fail again.
- **Bounded**: 2 or 3 attempts, exponential backoff with jitter, and honour `Retry-After`.
- **Within a deadline**: the total time across retries must fit inside the caller's
  timeout.

reqwest 0.12.23 and later have built-in retry policies, with a retry budget (by default
about 20% extra load) so retries cannot multiply an outage:

```rust
let retry = reqwest::retry::for_host(billing_host.clone()) // String from config
    .max_retries_per_request(2)
    .classify_fn(|req_rep| match (req_rep.method(), req_rep.status()) {
        (&reqwest::Method::GET, Some(s)) if s.is_server_error() => req_rep.retryable(),
        _ => req_rep.success(),
    });

let client = reqwest::Client::builder()
    .timeout(Duration::from_secs(10))
    .retry(retry)
    .build()?;
```

Check the `reqwest::retry` docs for the installed version; this API is new. If the project
needs backoff control or uses an older reqwest, write a small loop:

```rust
async fn get_with_retry(
    client: &reqwest::Client,
    url: url::Url,
) -> reqwest::Result<reqwest::Response> {
    let mut delay = Duration::from_millis(200);
    let mut attempt = 0;
    loop {
        attempt += 1;
        let result = client
            .get(url.clone())
            .send()
            .await
            .and_then(|r| r.error_for_status());
        match result {
            Ok(resp) => return Ok(resp),
            Err(e) if attempt < 3 && is_retryable(&e) => {
                tokio::time::sleep(delay).await;
                delay *= 2;
            }
            Err(e) => return Err(e),
        }
    }
}

fn is_retryable(e: &reqwest::Error) -> bool {
    e.is_timeout()
        || e.is_connect()
        || e.status()
            .is_some_and(|s| s.is_server_error() || s.as_u16() == 429)
}
```

Add jitter (a random part of `delay`) when many instances retry at once. If the project uses
`reqwest-middleware` with `reqwest-retry`, or `backon`, use those instead of a new loop.

### Other outgoing-call rules

- Propagate the request id and trace context to upstreams; see `guild:rust-observability`.
- Limit response size for untrusted upstreams: check `content_length()` and read with a
  cap, rather than `bytes()` on an unknown body.
- Calls to user-supplied URLs need SSRF protection (server-side request forgery: tricking
  the server into calling internal addresses). See `security.md`.
- Test clients against a mock server (for example `wiremock` 0.6); see
  `guild:rust-testing`.

## Checklist

- [ ] All settings load once at startup into a typed struct, and are validated.
- [ ] Missing required settings stop startup with a message naming the variable.
- [ ] Every secret is a `SecretString`; no config struct derives `Serialize`; nothing
      logs `expose_secret()`.
- [ ] `.env` is git-ignored; `.env.example` lists every variable with fake values.
- [ ] One `reqwest::Client` per upstream, built at startup, stored in state.
- [ ] Every client has `connect_timeout` and `timeout`.
- [ ] Responses go through `error_for_status()`; upstream errors map to 502/503.
- [ ] Retries only for idempotent requests, bounded, with backoff, inside the deadline.
- [ ] reqwest features (`json`, `query`, `form`) match the methods used.
