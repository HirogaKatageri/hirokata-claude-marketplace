# Exporting traces with OpenTelemetry

**Contents**

- Versions: read this first
- Cargo setup
- Building the pipeline
- Resource attributes
- Environment variables
- Sampling
- Special span fields
- Context propagation over HTTP
- Trace ids in logs
- Flush on shutdown
- Logs and metrics through OTel
- Testing
- Checklist

OpenTelemetry (OTel) is the vendor-neutral standard for traces, metrics and logs. The OTLP
protocol (OpenTelemetry Protocol) sends them to a collector, Jaeger, Grafana Tempo, Honeycomb,
Datadog and others. In Rust you keep writing `tracing` spans; the `tracing-opentelemetry`
layer turns them into OTel spans.

## Versions: read this first

The OTel crates still change their API in most minor releases (0.x). Code written for one
version often does not compile on the next.

Latest checked (December 2026):

| Crate | Version | Notes |
|---|---|---|
| `opentelemetry` | 0.33.1 | API: traits, `global`, `KeyValue`, propagation traits. |
| `opentelemetry_sdk` | 0.33.1 | `SdkTracerProvider`, `Resource`, samplers, `TraceContextPropagator`. Crate name uses an underscore. |
| `opentelemetry-otlp` | 0.33.1 | OTLP exporter. Logs and metrics exporters declared stable in 0.33.1; trace exporter still beta. |
| `opentelemetry-http` | 0.33.1 | `HeaderExtractor` / `HeaderInjector` for `http` 1.x header maps. |
| `tracing-opentelemetry` | 0.34.0 | Pairs with `opentelemetry` 0.33. Its version is **one ahead** of the OTel crates. |

Rules:
- All `opentelemetry*` crates in one build must share the same minor version (all 0.33),
  and `tracing-opentelemetry` must be the release built for that minor version. A mismatch
  compiles to confusing "trait not implemented" errors, because two copies of the traits exist.
- Check the project's `Cargo.lock` (`cargo tree -i opentelemetry`) and follow the API of the
  installed version. Read the examples on docs.rs **for that exact version**.
- Do not upgrade these crates unless the plan asks. If it does, read every CHANGELOG in between.

Recent breaking changes worth knowing (from the CHANGELOGs):
- 0.28+: providers are `SdkTracerProvider` / `SdkMeterProvider`, resources are built with
  `Resource::builder()`, and the old `opentelemetry_otlp::new_pipeline()` is gone. Exporters
  are built with `SpanExporter::builder().with_http()` or `.with_tonic()`. Old blog posts
  that use `new_pipeline()` or `install_batch(runtime::Tokio)` are out of date.
- `tracing-opentelemetry` 0.32: `OpenTelemetrySpanExt::set_parent` returns a `Result`;
  `otel.status_message` became `otel.status_description`; code location attributes were
  renamed to `code.file.path` / `code.line.number`.
- `opentelemetry-otlp` 0.33: export retries are on by default (up to 3 retries for HTTP 429,
  502, 503, 504); the `retry` module became private, use `opentelemetry_otlp::RetryPolicy`.

## Cargo setup

```toml
[dependencies]
opentelemetry = "0.33"
opentelemetry_sdk = "0.33"
opentelemetry-otlp = "0.33"          # default features: http-proto + blocking reqwest client
opentelemetry-http = "0.33"          # only if you propagate context over HTTP yourself
tracing-opentelemetry = "0.34"
tracing-subscriber = { version = "0.3", features = ["env-filter", "json"] }
```

Transport choice:
- **HTTP/protobuf** (default features, port 4318). No extra features needed. The exporter
  builds its blocking HTTP client on its own thread, so it is safe inside a tokio runtime.
- **gRPC** (port 4317): add `features = ["grpc-tonic"]`. Needs a running tokio runtime when
  the exporter is built. Add a TLS feature (`tls-ring`, `tls-aws-lc`, `tls-webpki-roots`,
  `tls-roots`) when the endpoint uses `https`.

## Building the pipeline

```rust
use opentelemetry::{KeyValue, global, trace::TracerProvider as _};
use opentelemetry_otlp::{Protocol, SpanExporter, WithExportConfig};
use opentelemetry_sdk::{Resource, propagation::TraceContextPropagator, trace::SdkTracerProvider};
use tracing_subscriber::{EnvFilter, Layer, fmt, layer::SubscriberExt, util::SubscriberInitExt};

pub fn init_telemetry() -> anyhow::Result<SdkTracerProvider> {
    // Endpoint, headers and timeout come from OTEL_EXPORTER_OTLP_* env vars when set.
    let exporter = SpanExporter::builder()
        .with_http()
        .with_protocol(Protocol::HttpBinary)
        .build()?;

    let resource = Resource::builder()
        .with_service_name(env!("CARGO_PKG_NAME"))
        .with_attribute(KeyValue::new("service.version", env!("CARGO_PKG_VERSION")))
        .build();

    let provider = SdkTracerProvider::builder()
        .with_batch_exporter(exporter)
        .with_resource(resource)
        .build();

    global::set_text_map_propagator(TraceContextPropagator::new());
    global::set_tracer_provider(provider.clone());

    let otel_layer = tracing_opentelemetry::layer()
        .with_tracer(provider.tracer(env!("CARGO_PKG_NAME")))
        // The exporter's own HTTP/gRPC calls must not be traced, or they loop.
        .with_filter(EnvFilter::new(
            "info,h2=off,hyper=off,hyper_util=off,tonic=off,tower=off,reqwest=off,opentelemetry=off",
        ));

    let stdout_layer = fmt::layer()
        .json()
        .flatten_event(true)
        .with_filter(EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info")));

    tracing_subscriber::registry()
        .with(otel_layer)
        .with(stdout_layer)
        .init();

    Ok(provider)
}
```

Points to notice:
- `use opentelemetry::trace::TracerProvider as _;` brings the `.tracer(...)` method into scope.
- Use `with_batch_exporter` in services. `with_simple_exporter` exports each span
  synchronously and is only for tests and tiny tools.
- Per-layer filters (`Layer::with_filter`) let OTel and stdout use different levels.
  See `subscriber-setup.md`.
- `with_service_name` sets `service.name`. Without it, backends show `unknown_service`.

## Resource attributes

A **resource** describes *who* produced the telemetry. It is attached to every span and metric.

| Attribute | Example | Where it comes from |
|---|---|---|
| `service.name` | `billing-api` | Code, or `OTEL_SERVICE_NAME`. Required in practice. |
| `service.version` | `1.4.2` | `env!("CARGO_PKG_VERSION")` or a build id. |
| `deployment.environment.name` | `production` | Config or `OTEL_RESOURCE_ATTRIBUTES`. |
| `service.instance.id` | pod name | Platform env var. |

`Resource::builder()` already runs the environment detectors, so
`OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,team=billing`
are read for you. Use `Resource::builder_empty()` only when you must ignore the environment.
Constant names exist in `opentelemetry-semantic-conventions` (0.33.1) if the project uses it.

## Environment variables

Prefer configuration by standard env vars over hard-coded values, so operators can change the
target without a rebuild:

| Variable | Meaning |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Base URL, e.g. `http://otel-collector:4318`. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Full traces URL; overrides the base. |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `http/protobuf`, `http/json` or `grpc` (feature must be enabled). |
| `OTEL_EXPORTER_OTLP_HEADERS` | `api-key=...` for hosted backends. This is a secret: load it from the secret store, never log it. |
| `OTEL_TRACES_SAMPLER` / `OTEL_TRACES_SAMPLER_ARG` | e.g. `parentbased_traceidratio` and `0.1`. |
| `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` | Resource values. |

## Sampling

Tracing every request in a busy service is expensive. Sample in code or by env var:

```rust
use opentelemetry_sdk::trace::{Sampler, SdkTracerProvider};

let provider = SdkTracerProvider::builder()
    .with_sampler(Sampler::ParentBased(Box::new(Sampler::TraceIdRatioBased(
        0.1,
    ))))
    // ...
    .build();
```

`ParentBased` keeps the caller's decision: if the upstream service sampled the trace, this
service samples it too, so traces are not cut in half. Errors are not sampled specially by
this sampler; tail-based sampling ("keep all traces with errors") belongs in the collector.

## Special span fields

`tracing-opentelemetry` reads fields that start with `otel.`:

| Field | Effect |
|---|---|
| `otel.name` | Span name sent to OTel. Lets you use `"GET /users/{id}"` while the `tracing` name stays constant. |
| `otel.kind` | `"server"`, `"client"`, `"producer"`, `"consumer"` or `"internal"` (default). |
| `otel.status_code` | `"ok"` or `"error"`. |
| `otel.status_description` | Message for an error status. |

Other fields become span attributes. Use semantic convention names
(`http.request.method`, `http.route`, `http.response.status_code`, `url.path`,
`server.address`, `db.system.name`) so backends recognise them.

## Context propagation over HTTP

A distributed trace needs the trace id to travel between services. The W3C Trace Context
standard uses the `traceparent` header (and `tracestate`). `TraceContextPropagator` reads and
writes them.

**Incoming (axum server):** extract the parent from the request headers when the request span
is created.

```rust
use axum::{body::Body, http::Request};
use opentelemetry::global;
use opentelemetry_http::HeaderExtractor;
use tracing_opentelemetry::OpenTelemetrySpanExt;

pub fn make_request_span(req: &Request<Body>) -> tracing::Span {
    let parent = global::get_text_map_propagator(|p| p.extract(&HeaderExtractor(req.headers())));
    let span = tracing::info_span!(
        "http_request",
        otel.kind = "server",
        otel.name = tracing::field::Empty,
        http.request.method = %req.method(),
        url.path = %req.uri().path(),
        http.response.status_code = tracing::field::Empty,
    );
    let _ = span.set_parent(parent); // returns Result since tracing-opentelemetry 0.32
    span
}
```

Plug it into `tower_http::trace::TraceLayer::new_for_http().make_span_with(make_request_span)`
(see `guild:rust-backend` for middleware order). Record `otel.name` as
`"{method} {matched route}"` using axum's `MatchedPath` so names stay low-cardinality; never use
the raw path with ids in it.

**Outgoing (reqwest client):** inject the current context into the request headers.

```rust
use opentelemetry::global;
use opentelemetry_http::HeaderInjector;
use tracing_opentelemetry::OpenTelemetrySpanExt;

#[tracing::instrument(skip_all, fields(otel.kind = "client", url.full = %url))]
pub async fn get_json(client: &reqwest::Client, url: &str) -> reqwest::Result<serde_json::Value> {
    let mut headers = reqwest::header::HeaderMap::new();
    let cx = tracing::Span::current().context();
    global::get_text_map_propagator(|p| p.inject_context(&cx, &mut HeaderInjector(&mut headers)));
    client
        .get(url)
        .headers(headers)
        .send()
        .await?
        .error_for_status()?
        .json()
        .await
}
```

If the project already uses `reqwest-middleware` with `reqwest-tracing`, or another
propagation middleware, use that instead of hand-written injection. Check `Cargo.lock`.

For message queues, the same `inject_context` / `extract` calls work with any carrier that
implements `Injector` / `Extractor` (message headers, a `HashMap<String, String>`).

**Trust boundary:** for requests from the public internet, decide whether to trust an
incoming `traceparent`. Many teams start a new trace at the edge and only accept it from
internal callers.

## Trace ids in logs

Put the trace id in JSON logs so a log line links to its trace:

```rust
use opentelemetry::trace::TraceContextExt;
use tracing_opentelemetry::OpenTelemetrySpanExt;

let trace_id = tracing::Span::current()
    .context()
    .span()
    .span_context()
    .trace_id();
tracing::info!(%trace_id, "payment accepted");
```

Often this is done once, in the request span, by recording a `trace_id` field after
`set_parent`.

## Flush on shutdown

The batch exporter holds spans in memory and sends them every few seconds. If the process
exits without a shutdown, the last spans are lost, which are often the ones around a crash.

```rust
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let provider = init_telemetry()?;

    let result = run_server().await; // returns after graceful shutdown (see guild:rust-async)

    // shutdown() blocks while it flushes. Run it off the async worker threads.
    tokio::task::spawn_blocking(move || {
        if let Err(err) = provider.shutdown() {
            eprintln!("telemetry shutdown failed: {err}");
        }
    })
    .await?;

    result
}
```

- Calling `shutdown()` directly in async code blocks a worker thread for the whole flush.
  With the gRPC (tonic) exporter on a single-threaded runtime it is worse: the export cannot
  make progress, so `shutdown()` waits for its 5-second timeout and the spans are lost.
- `provider.force_flush()` sends what is buffered without shutting down (useful in CLIs
  before a long idle wait, or in tests).
- `provider.shutdown_with_timeout(Duration)` bounds the wait.
- Use `eprintln!` here: the tracing pipeline is being torn down.
- Keep the provider handle in `main`. Do not rely on `Drop` ordering.
- Short-lived CLIs: call `shutdown` before exiting, including on error paths; otherwise most
  spans never leave the process.

## Logs and metrics through OTel

- `tracing-opentelemetry` exports **traces** (and, with its `metrics` feature, metrics from
  specially named events). It does not export logs. For OTel logs, the separate crate
  `opentelemetry-appender-tracing` (0.33.1) exists; most teams keep logs on stdout as JSON and
  link them by trace id instead.
- For OTel metrics, see `metrics.md`.

## Testing

- To assert on spans, use `opentelemetry_sdk::trace::InMemorySpanExporter` (behind the
  `testing` feature, as a dev-dependency) with `with_simple_exporter`, so spans are
  exported synchronously. Read them back with `exporter.get_finished_spans()`. The type name
  has moved between versions (it is `InMemorySpanExporter` in 0.33); confirm it on docs.rs
  for the installed version.
- Most tests do not need OTel at all. Test behaviour; keep telemetry init out of library code.

## Checklist

- [ ] All `opentelemetry*` crates share one minor version and `tracing-opentelemetry` matches it.
- [ ] Code follows the docs.rs examples for the installed versions, not an old blog post.
- [ ] `service.name` and `service.version` are set; environment comes from config or env vars.
- [ ] Batch exporter in services; endpoint and headers come from `OTEL_EXPORTER_OTLP_*`.
- [ ] The OTel layer filters out the exporter's own crates (`hyper`, `h2`, `tonic`, `reqwest`, `opentelemetry`).
- [ ] `TraceContextPropagator` is set; incoming requests extract, outgoing requests inject.
- [ ] Span names are low-cardinality; ids live in attributes.
- [ ] `provider.shutdown()` runs on every exit path, off the async worker threads.
- [ ] OTLP headers (API keys) are treated as secrets.
