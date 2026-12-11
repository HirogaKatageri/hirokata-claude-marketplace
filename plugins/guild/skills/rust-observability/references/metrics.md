# Metrics

**Contents**

- The three instrument types
- The `metrics` facade
- Prometheus exporter
- OpenTelemetry metrics
- Naming
- Labels and cardinality
- RED and USE, in plain words
- Where to record
- Testing
- Checklist

Logs and traces tell you about one request. **Metrics** are numbers added up over time:
requests per second, error rate, latency percentiles, queue depth. They are cheap to store,
fast to query, and they are what alerts should be built on.

Two common stacks in Rust:

| Stack | Use when |
|---|---|
| `metrics` facade + `metrics-exporter-prometheus` | The platform scrapes Prometheus `/metrics` endpoints. Simple, small, fast. |
| OpenTelemetry metrics (`opentelemetry` + `opentelemetry_sdk` + `opentelemetry-otlp`) | The project already exports traces with OTel and wants one pipeline (push over OTLP). |

**The project wins.** If one of these is in `Cargo.lock`, use it. Do not add the second.

Latest checked (December 2026): `metrics` 0.25.1, `metrics-exporter-prometheus` 0.19.0
(both need Rust 1.85+), `opentelemetry` / `opentelemetry_sdk` / `opentelemetry-otlp` 0.33.1.

`metrics` 0.25 (November 2026) changed label internals: `IntoLabels::into_labels()` returns
`LabelSet` and `Key::labels()` returns `metrics::Labels`. Code that only uses the
`counter!` / `gauge!` / `histogram!` macros is not affected. `metrics-exporter-prometheus`
0.19 requires `metrics` 0.25, so the two must be upgraded together.

## The three instrument types

| Type | Goes | Example | Question it answers |
|---|---|---|---|
| Counter | Only up | `http_requests_total` | How many? How fast (rate)? |
| Gauge | Up and down | `db_pool_connections_in_use` | How much right now? |
| Histogram | Records each value into buckets | `http_request_duration_seconds` | How long / how big, at the 50th, 95th, 99th percentile? |

Do not record latency as a gauge or an average; averages hide slow requests. Use a histogram.

## The `metrics` facade

Like `tracing`, `metrics` is a facade: libraries call the macros, and the application installs
one **recorder** (exporter). With no recorder installed, the macros do almost nothing.

```rust
use metrics::{counter, gauge, histogram};
use std::time::Instant;

pub async fn handle_order(region: &'static str) -> Result<(), OrderError> {
    let start = Instant::now();
    let result = place_order().await;

    let outcome = if result.is_ok() { "ok" } else { "error" };
    counter!("orders_total", "region" => region, "outcome" => outcome).increment(1);
    histogram!("order_duration_seconds", "region" => region).record(start.elapsed().as_secs_f64());
    result
}

pub fn on_queue_change(depth: usize) {
    gauge!("order_queue_depth").set(depth as f64);
}
```

Describe metrics once at startup, so the exporter can print `# HELP` lines and units:

```rust
use metrics::{Unit, describe_counter, describe_histogram};

pub fn describe_metrics() {
    describe_counter!("orders_total", "Orders placed, by region and outcome.");
    describe_histogram!(
        "order_duration_seconds",
        Unit::Seconds,
        "Time to place an order."
    );
}
```

For metrics on a hot path, keep the handle instead of looking it up every call:
`let c = counter!("orders_total", "region" => "eu"); c.increment(1);`. Handles are cheap to
clone.

## Prometheus exporter

`metrics-exporter-prometheus` default features include an HTTP listener and push-gateway
support. Two ways to expose `/metrics`:

**1. Its own listener on a separate port** (keeps metrics off the public API port). Inside a
tokio runtime it spawns the listener there; outside one it starts a small runtime on a
background thread.

```rust
use metrics_exporter_prometheus::PrometheusBuilder;

fn init_metrics() -> anyhow::Result<()> {
    PrometheusBuilder::new()
        .with_http_listener(([0, 0, 0, 0], 9000))
        .install()?; // also spawns the upkeep task
    Ok(())
}
```

**2. A route on your axum router** (one port, you control auth and middleware):

```rust
use axum::{Router, routing::get};
use metrics_exporter_prometheus::{Matcher, PrometheusBuilder, PrometheusHandle};
use std::time::Duration;

fn init_metrics() -> anyhow::Result<PrometheusHandle> {
    let handle = PrometheusBuilder::new()
        .set_buckets_for_metric(
            Matcher::Suffix("_seconds".into()),
            &[
                0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0,
            ],
        )?
        .install_recorder()?;

    // install_recorder does NOT start upkeep; without it, histogram memory grows.
    let upkeep = handle.clone();
    tokio::spawn(async move {
        let mut tick = tokio::time::interval(Duration::from_secs(5));
        loop {
            tick.tick().await;
            upkeep.run_upkeep();
        }
    });
    Ok(handle)
}

fn metrics_router(handle: PrometheusHandle) -> Router {
    Router::new().route("/metrics", get(move || std::future::ready(handle.render())))
}
```

Notes:
- Without buckets, histograms are rendered as Prometheus **summaries** (quantiles computed in
  the process). Summaries cannot be added up across instances. Set buckets with
  `set_buckets` or `set_buckets_for_metric` so they are real histograms.
- Pick buckets around your service level objective (SLO). If the target is "95% under
  300 ms", have bucket edges near 0.25 and 0.5.
- `with_recommended_naming(true)` (0.18+) adds `_total` to counters and unit suffixes
  automatically. If you turn it on, do not also add `_total` yourself. Follow whatever the
  project already does.
- `add_global_label("service", "billing")` adds a label to every metric. Prometheus usually
  adds `job` and `instance` itself, so only add what it does not know.
- Do not expose `/metrics` on the public internet. Bind a separate port or protect the route.

## OpenTelemetry metrics

When the project already uses OTel (see `opentelemetry.md`):

```rust
use opentelemetry::{KeyValue, global};
use opentelemetry_otlp::{MetricExporter, Protocol, WithExportConfig};
use opentelemetry_sdk::{Resource, metrics::SdkMeterProvider};

fn init_meter_provider(resource: Resource) -> anyhow::Result<SdkMeterProvider> {
    let exporter = MetricExporter::builder()
        .with_http()
        .with_protocol(Protocol::HttpBinary)
        .build()?;
    let provider = SdkMeterProvider::builder()
        .with_periodic_exporter(exporter) // pushes every 60 s by default (OTEL_METRIC_EXPORT_INTERVAL)
        .with_resource(resource)
        .build();
    global::set_meter_provider(provider.clone());
    Ok(provider)
}

/// Build instruments once (at startup) and keep them, for example in axum state.
#[derive(Clone)]
pub struct OrderMetrics {
    orders: opentelemetry::metrics::Counter<u64>,
    duration: opentelemetry::metrics::Histogram<f64>,
}

impl OrderMetrics {
    pub fn from_global_meter() -> Self {
        let meter = global::meter("billing");
        Self {
            orders: meter
                .u64_counter("orders")
                .with_description("Orders placed")
                .build(),
            duration: meter.f64_histogram("order.duration").with_unit("s").build(),
        }
    }

    pub fn record(&self, region: &'static str, seconds: f64) {
        let attrs = [KeyValue::new("region", region)];
        self.orders.add(1, &attrs);
        self.duration.record(seconds, &attrs);
    }
}
```

- OTel naming uses dots and units as metadata (`http.server.request.duration`, unit `s`).
  Prometheus-style names use underscores and unit suffixes. Do not mix the two styles in one
  service.
- Call `provider.shutdown()` on exit (off the async threads, as in `opentelemetry.md`), or the
  last interval is lost.

## Naming

- Lowercase `snake_case` for Prometheus: `<namespace>_<what>_<unit>`, for example
  `billing_http_requests_total`, `billing_http_request_duration_seconds`.
- Base units: **seconds** (not milliseconds) and **bytes**. Record `as_secs_f64()`.
- Counters end in `_total` (unless the exporter adds it for you).
- The name says what is measured; labels say which slice. Not `orders_eu_total` and
  `orders_us_total`, but `orders_total{region="eu"}`.
- A metric name must keep one type and one set of label keys for its whole life.

## Labels and cardinality

Each unique combination of label values is a separate time series. **Cardinality** is the
number of those combinations. High cardinality is the most common way to break a metrics
system: memory grows, queries slow down, and hosted backends bill per series.

Safe labels have a small, fixed set of values:
- HTTP method, matched route template (`/users/{id}`, never `/users/42`), status class or code,
  outcome (`ok`/`error`), region, dependency name.

Never use as labels:
- User ids, emails, request ids, trace ids, session ids, raw URLs or paths, IP addresses,
  error messages, timestamps, anything from user input.

Rules:
- Normalise unbounded values into a fixed set before using them: map an error to its kind
  (`"timeout"`, `"not_found"`), not its message.
- Multiply it out before adding a label: 10 routes x 5 methods x 8 status codes x 3 regions
  = 1,200 series per metric per instance. That is fine; adding `user_id` is not.
- Per-request detail belongs in traces and logs, which are made for high cardinality.

## RED and USE, in plain words

Two short lists that tell you which metrics to add first.

**RED: for anything that serves requests** (HTTP handlers, gRPC methods, queue consumers):
- **Rate**: how many requests per second. A counter, e.g. `http_requests_total`.
- **Errors**: how many of those failed. The same counter with an `outcome` or `status` label,
  or a separate errors counter.
- **Duration**: how long they took. A histogram, e.g. `http_request_duration_seconds`.

With these three per route you can answer "is the service healthy for users?".

**USE: for resources the service depends on** (connection pools, worker threads, queues,
memory, disk):
- **Utilisation**: how busy the resource is. Gauge, e.g. connections in use / pool size.
- **Saturation**: how much work is waiting because the resource is full. Gauge or histogram,
  e.g. queue depth, time waiting for a pool connection.
- **Errors**: how often the resource failed. Counter, e.g. connection errors.

With these you can answer "why is it slow?". RED shows the symptom; USE often shows the cause.

A typical backend service starts with:
- RED per route (often from one middleware layer, not in each handler).
- Database pool: connections in use, idle, wait time (sqlx `PgPool::size()` and
  `num_idle()` read into gauges on an interval).
- Background jobs: jobs started, failed, duration; queue depth.
- Outgoing calls: RED per dependency.

## Where to record

- Record RED in one tower middleware so every route is covered the same way (see
  `guild:rust-backend`). Label by `MatchedPath`, not the raw URI.
- Record business metrics (orders placed, emails sent) in the domain code, once, where the
  outcome is known.
- In libraries, use only the `metrics` facade (or the OTel API crate). Never install a recorder.

## Testing

- `metrics-util` (0.21.0, built for `metrics` 0.25) provides a `DebuggingRecorder` (default
  `debugging` feature) you can install locally in a test to read back values. Use
  `metrics::with_local_recorder` so tests do not fight over a global recorder:

  ```rust
  use metrics_util::debugging::{DebugValue, DebuggingRecorder};

  #[test]
  fn counts_orders() {
      let recorder = DebuggingRecorder::new();
      let snapshotter = recorder.snapshotter();
      metrics::with_local_recorder(&recorder, || {
          metrics::counter!("orders_total", "region" => "eu").increment(2);
      });
      let snapshot = snapshotter.snapshot().into_vec();
      let (key, _unit, _description, value) = &snapshot[0];
      assert_eq!(key.key().name(), "orders_total");
      assert_eq!(value, &DebugValue::Counter(2));
  }
  ```
- At minimum, test that the `/metrics` route returns 200 and contains your metric names.

## Checklist

- [ ] Uses the metrics stack already in the project; only one recorder is installed, in `main`.
- [ ] RED metrics exist for each served endpoint; USE metrics for pools and queues.
- [ ] Latency is a histogram in seconds with buckets near the SLO, not a gauge or average.
- [ ] Names are `snake_case`, have base units, counters end in `_total` (once).
- [ ] No label can take unbounded values (no ids, paths, emails, messages).
- [ ] Upkeep runs when using `install_recorder` / `build_recorder`.
- [ ] `/metrics` is not exposed publicly.
- [ ] OTel meter provider is shut down on exit.
