---
name: rust-observability
description: >
  Rust observability reference for the guild's developer-rust agent, loaded on demand when the
  work touches logging, tracing, metrics or health checks. Covers tracing spans and events,
  #[instrument], structured fields, tracing-subscriber setup (EnvFilter, RUST_LOG, JSON
  output, test subscribers), OpenTelemetry export (tracing-opentelemetry, opentelemetry-otlp,
  context propagation, flush on shutdown), metrics (metrics crate, Prometheus exporter,
  OpenTelemetry metrics, labels and cardinality, RED/USE), request ids, what never to log,
  redaction, sampling, and health and readiness endpoints. Trigger phrases include "rust
  logging", "rust tracing", "tracing span", "#[instrument]", "tracing-subscriber", "RUST_LOG",
  "EnvFilter", "json logs", "opentelemetry rust", "otlp", "distributed tracing", "traceparent",
  "prometheus metrics rust", "metrics crate", "cardinality", "RED metrics", "redact secrets",
  "health check", "readiness probe".
user-invocable: false
---

# Rust observability

Observability means a person can answer "what is this program doing, and why?" from its
output alone, without adding code and redeploying. In Rust that output is three things:

- **Logs** (events): single moments, from `tracing` macros.
- **Traces** (spans): timed units of work that nest and cross service boundaries.
- **Metrics**: numbers added up over time, for dashboards and alerts.

Plus **health endpoints**, so the platform knows whether to send traffic or restart.

## Check the project first

Before writing any observability code:

1. Read `Cargo.toml` and `Cargo.lock` (`cargo tree -i tracing-subscriber`,
   `cargo tree -i opentelemetry`, `cargo tree -i metrics`). Use the crates and versions that
   are installed, and only the APIs those versions have.
2. Read `rust-toolchain.toml` and the `rust-version` field (the minimum supported Rust
   version, MSRV). `metrics` 0.25 and `metrics-exporter-prometheus` 0.19 need Rust 1.85+.
3. Find the existing subscriber init (search for `tracing_subscriber::registry`, `fmt::init`,
   `.init()`), the metrics recorder install, and any health routes. Extend them. Never add
   a second init.
4. Copy the project's field names, span names, metric names and log levels.
5. Never upgrade or swap these crates unless the plan asks. The OpenTelemetry crates in
   particular break their API in most minor releases.

## Supported versions

Latest checked (December 2026, from crates.io and the crate sources):

| Crate | Version | Notes |
|---|---|---|
| Rust stable | 1.100.1 | Examples use edition 2024. |
| `tracing` | 0.1.44 | Stable 0.1 line; `tracing-attributes` 0.1.31. |
| `tracing-subscriber` | 0.3.23 | `env-filter` and `json` are opt-in features. |
| `tracing-appender` | 0.2.5 | Optional: files and non-blocking writers. |
| `opentelemetry`, `opentelemetry_sdk`, `opentelemetry-otlp`, `opentelemetry-http` | 0.33.1 | Must all share one minor version. |
| `tracing-opentelemetry` | 0.34.0 | Built for `opentelemetry` 0.33 (its number is one ahead). |
| `metrics` | 0.25.1 | Label internals changed in 0.25; the macros did not. |
| `metrics-exporter-prometheus` | 0.19.0 | Requires `metrics` 0.25. |
| `tower-http` | 0.7.1 | `TraceLayer`, request id, sensitive headers. |
| `secrecy` | 0.10.3 | Optional: secret wrapper types. |

If the project is on older versions, follow them. If you cannot confirm an API for the
installed version, read docs.rs for that exact version before writing code.

## Rules that matter most

1. **Libraries emit, binaries install.** Library crates depend only on `tracing` (and the
   `metrics` facade). Only `main` installs a subscriber, a metrics recorder and an
   OpenTelemetry provider, once, before anything else runs.
2. **One span per unit of work** (request, job, message, CLI command), with its ids as
   fields. Events inside it inherit those fields.
3. **Structured fields, constant messages.** `info!(order_id, "order placed")`, not
   `info!("order {order_id} placed")`.
4. **Never hold `span.enter()` across `.await`.** Use `#[instrument]` or `.instrument(span)`.
   Wrap every `tokio::spawn` future with `.instrument(...)` or `.in_current_span()`.
5. **`#[instrument(skip_all, fields(...))]`** wherever arguments can be large or sensitive.
   By default `#[instrument]` records every argument with `Debug`.
6. **Log an error once**, where it is handled, under the field name `error`. Do not log and
   return.
7. **Nothing secret or personal in telemetry.** Wrap secrets in a redacting type at the edge.
   See `references/logging-hygiene.md`.
8. **Metrics labels have a small, fixed set of values.** No ids, emails, raw paths or error
   messages as labels.
9. **Flush on exit.** Shut down the OpenTelemetry providers on every exit path, or the last
   spans are lost.
10. **Liveness checks nothing external; readiness checks dependencies** with a short timeout.

## Default setup for a new service

When the project has nothing yet and the plan asks for observability, the default is:

- `tracing` + `tracing-subscriber` with `EnvFilter` (honours `RUST_LOG`, default `info`).
- JSON output in production, readable text locally (chosen by config or an env var).
- `tower_http::trace::TraceLayer` for request spans and a request id layer (see
  `guild:rust-backend` for middleware order).
- Prometheus metrics with RED per route, only if the plan asks for metrics; OpenTelemetry
  export only if the plan or the platform asks for it.
- `/livez` and `/readyz` routes.

For a CLI: `tracing` + `tracing-subscriber` writing to **stderr**, level from a `-v` flag or
`RUST_LOG`. No metrics, no OTel unless asked. See `guild:rust-cli`.

## Common mistakes

| Mistake | Fix |
|---|---|
| Calling `.init()` twice (main plus a helper or a test): panic. | One init in `main`; tests use `try_init()` or a scoped subscriber. |
| `features = ["env-filter"]` missing, `EnvFilter` not found. | Add the feature. |
| `RUST_LOG=my-crate=debug` matches nothing. | Use underscores: `my_crate=debug`. |
| `let _g = span.enter();` then `.await`. Events land in the wrong span. | `.instrument(span)` or `#[instrument]`. |
| `tokio::spawn(fut)` loses the request context. | `tokio::spawn(fut.in_current_span())`. |
| `#[instrument]` on a login handler logs the password. | `skip_all` plus explicit `fields`. |
| `#[derive(Debug)]` on a config with a password, then `debug!(?config)`. | `SecretString` or a `Redacted<T>` field. |
| OTel crates on mixed minor versions: "trait not implemented". | Align all `opentelemetry*` crates and `tracing-opentelemetry`. |
| Copying `opentelemetry_otlp::new_pipeline()` from an old blog post. | Use the exporter builder API of the installed version. |
| Exporter's own HTTP calls traced, causing a feedback loop. | Filter `hyper`, `h2`, `tonic`, `reqwest`, `opentelemetry` off the OTel layer. |
| Last spans missing after a crash or CLI exit. | `provider.shutdown()` on every exit path. |
| `user_id` or raw URL as a metric label. | Route template and fixed enums only; ids go in traces. |
| Latency as a gauge or average. | Histogram in seconds with buckets near the target. |
| `install_recorder()` without upkeep: histogram memory grows. | Spawn a loop calling `handle.run_upkeep()`. |
| Liveness probe checks the database: every instance restarts in a loop. | Dependencies only in readiness. |
| `pretty()` or `trace` level in production. | JSON at `info`, raise levels per module. |
| CLI logs to stdout and breaks piping. | `.with_writer(std::io::stderr)`. |

## Reference files

Read the file that matches the work. Do not load them all.

| File | Read it when |
|---|---|
| `references/tracing.md` | Adding or reviewing spans, events, levels, `#[instrument]`, fields, error recording, async and spawned-task context. |
| `references/subscriber-setup.md` | Writing or changing the subscriber init in `main`: registry and layers, `EnvFilter`/`RUST_LOG`, JSON versus text, per-layer filters, logs in tests. |
| `references/opentelemetry.md` | Exporting traces over OTLP, resource attributes, sampling, `traceparent` propagation over HTTP, trace ids in logs, flush on shutdown, version matching. |
| `references/metrics.md` | Adding counters, gauges or histograms; the Prometheus exporter or OTel metrics; naming, labels and cardinality; which metrics to add first (RED and USE). |
| `references/logging-hygiene.md` | Anything that may log user data, secrets, headers or bodies; redaction types; volume and sampling; request ids; health and readiness endpoints; reviewing a change for leaks. |

## Related skills

- `guild:rust-backend`: axum middleware order, `TraceLayer` placement, request id layers,
  configuration and secrets loading.
- `guild:rust-async`: graceful shutdown (where the telemetry flush belongs), `spawn_blocking`,
  task structure.
- `guild:rust-cli`: stdout versus stderr, verbosity flags.
- `guild:rust-testing`: testing code that logs, snapshot tests, test setup helpers.
- `guild:rust-core`: error types (`thiserror`, `anyhow`) whose messages end up in logs.

## Before saying the work is done

- [ ] Followed the crates, versions and patterns already in the project.
- [ ] One subscriber init in `main`; libraries install nothing.
- [ ] Every request, job or command has a span with its ids; spawned tasks keep context.
- [ ] No secrets or personal data in logs, spans, metric labels, error messages or health responses.
- [ ] Metric names and labels are low-cardinality and follow the project's naming.
- [ ] Telemetry providers are flushed on shutdown.
- [ ] Health endpoints follow the liveness/readiness split.
- [ ] `cargo clippy --all-targets` and the tests pass with no new warnings.
