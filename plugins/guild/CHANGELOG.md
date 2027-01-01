# Changelog

All notable changes to the Guild Plugin will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **On sources.** This file was reconstructed from the marketplace
> [root CHANGELOG](../../CHANGELOG.md) and the git history, because the guild plugin shipped
> without a changelog of its own through v7.0.0. The root file carries the long-form rationale for
> the v5–v7 entries; this one is the guild-scoped record. Six versions — 1.6.2, 1.8.0, 1.8.1,
> 1.8.2, 3.0.0 and 3.3.0 — were never written up anywhere and are reconstructed from their release
> commits; they are marked *(from commit)*.
>
> **The marketplace has never cut a git tag**, so no version here corresponds to a tagged release.

---

## [Unreleased]

### Changed
- **Svelte and Rust references refreshed to the releases up to 2027-01-01 (checked 2027-01-01).**
  Where this entry and the ones below give different versions or rules, this one is current.
  - **SvelteKit 3.7.1.** The version gates list what older versions do differently: server-only
    imports in web workers and on Windows, `build.cssCodeSplit: false`, `match` / `resolve` /
    `asset` on the server, `paths.base` and `./$types` without TypeScript. `match` is now described.
  - **Adapters.** adapter-node 6.0.9 (`SOCKET_PATH` wins over `PORT`, invalid `XFF_DEPTH` stops the
    server, HTTP/2 `:authority`), adapter-bun 1.1.0 (precompressed files in executables, `PORT`
    checked, open `buildOptions`), adapter-static 4.0.3 and adapter-vercel 7.0.6 (Vercel paths),
    and `createEnv` from adapter-server 0.3.0 for adapter authors.
  - **`sv` 1.13.0.** `sv migrate package-4`, with what it changes and what it leaves to do by hand.
  - **better-auth 1.7.32.** Email OTP `verifyEmail`, empty `adapter.delete` and captcha
    `endpoints` changes to check on an upgrade from 1.7.29.
  - **Rust versions.** thiserror 2.0.30 (generic errors that box themselves as their source),
    anyhow 1.0.106 (`FusedIterator` for `Chain`), jiff 1.2.0, chrono 0.4.46, serde-saphyr 3.2.0,
    async-trait 0.1.96 and cargo-llvm-cov 0.9.4. Only the thiserror one changes a rule.
  - **Checked.** Release notes, pull requests, tagged docs and source, npm and crates.io. Nothing
    was run or compiled.
  - **Left out.** The other SvelteKit 3.7.1 fixes and speed-ups, which no page describes, and
    `eslint-plugin-svelte` 3.26.0 and `@playwright/test` 1.66.1 (no page names their versions).
  - Sources: [kit 3.7.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.1),
    [sv 1.13.0](https://github.com/sveltejs/cli/releases/tag/sv%401.13.0),
    [anyhow 1.0.106](https://github.com/dtolnay/anyhow/releases/tag/1.0.106),
    [jiff changelog](https://github.com/BurntSushi/jiff/blob/master/CHANGELOG.md),
    and the links in each page.
- **Svelte and Rust references refreshed to the releases up to 2026-12-31 (checked 2026-12-31).**
  Where this entry and the ones below give different versions or rules, this one is current.
  - **Svelte 5.64.0.** `svelte-core` adds `$derived.deep.by`, with the form to use on 5.63. The
    version gates add it, and that `<progress>`, `<meter>` and `<li>` given a `null` or `undefined`
    `value` in the browser got `0` before 5.64.
  - **bits-ui 2.24.5.** `minDays` and `maxDays` on the range calendar and date range picker count
    calendar days.
  - **Versions.** thiserror 2.0.28 (format bounds, format argument names, a duplicate `where`
    clause and `#[backtrace]` forwarding in enums) and serde_json 1.0.158 (`Some` map keys in
    `to_value`, the recursion limit after an error) change no rule.
  - **Checked.** Against the published `svelte@5.64.0` type declarations, tagged docs, release
    notes, pull requests and tag comparisons. Nothing was run or compiled: `svelte@5.64.0` is
    newer than the local npm release-age setting allows.
  - **Left out.** The other Svelte 5.64.0 fixes (including `fromStore` with RxJS-style stores,
    which no page describes), uuid 1.30.1 (no page names a uuid version) and
    `eslint-plugin-svelte` 3.25.0 (no page names it).
  - Sources: [svelte 5.64.0](https://github.com/sveltejs/svelte/releases/tag/svelte%405.64.0),
    [bits-ui 2.24.5](https://github.com/huntabyte/bits-ui/releases/tag/bits-ui%402.24.5),
    [thiserror 2.0.28](https://github.com/dtolnay/thiserror/releases/tag/2.0.28),
    [thiserror #484](https://github.com/dtolnay/thiserror/pull/484),
    [serde_json 1.0.158](https://github.com/serde-rs/json/releases/tag/v1.0.158).
- **Svelte and Rust references refreshed to the releases up to 2026-12-29 (checked 2026-12-30).**
  Where this entry and the ones below give different versions or rules, this one is current.
  - **Svelte 5.63.1.** `fromAction` now calls the action's `update` when a `$state` argument is
    mutated in place, with a `$state.snapshot` step for older versions. New in the pages:
    `a11y_role_supports_aria_props` for attributes a role prohibits, `perf_avoid_nested_class` in
    `.svelte.js` / `.svelte.ts`, `<a>` with a dynamic `id` or `name`, the
    `directive_invalid_shorthand` compile error, and the server render of `defaultValue` /
    `defaultChecked`.
  - **reqwest 0.13.6.** The new `ClientBuilder` options, `read_timeout` no longer counting pauses
    between body reads, `build()` failing on an unusable proxy, `Proxy::custom` respecting
    `no_proxy()`, retry scopes and `tower-http` 0.7.
  - **figment 0.11.0.** The pages said 0.10.19 was the last release, from 2024. `rust-backend` now
    has a layering example, the main new features and the migration from 0.10, including the
    changes that give no compile error.
  - **Libraries.** bits-ui 2.24.4 (Escape handled by a child, form and date field behaviour, the
    experimental agent subpath) and `@tanstack/svelte-query` 6.4.15 (`setQueryData` with the
    experimental query persister).
  - **Versions.** tokio 1.55.1, thiserror 2.0.27 (2.0.25 to 2.0.27 fix format parsing) and
    cargo-nextest 0.9.155 change no rule.
  - **Checked.** With the published crates: figment's `required`, `ignore_empty`, `parser`,
    `extract_lossy`, `Option` extraction, key paths and `dict!`, and reqwest's proxy build error,
    `no_decompression` and `tcp_linger`. The `fromAction` difference and its workaround were run on
    Svelte 5.59.2. Nothing was run on Svelte 5.63.1 (the local npm release-age setting), bits-ui or
    TanStack Query. The other statements come from release notes, changelogs, pull requests and
    tagged source. The other examples on the pages were not recompiled.
  - **Left out.** The remaining Svelte 5.63.1 fixes (hydration, `svelte:boundary`, springs,
    transitions, media bindings and server rendering of `class` and `<option>`) and the tokio 1.55.1
    fixes change no rule in the pages. figment states no minimum Rust version.
  - Sources: [svelte 5.63.1](https://github.com/sveltejs/svelte/releases/tag/svelte%405.63.1),
    [reqwest 0.13.6](https://github.com/seanmonstar/reqwest/releases/tag/v0.13.6),
    [figment CHANGELOG](https://github.com/SergioBenitez/Figment/blob/v0.11.0/CHANGELOG.md),
    [tokio 1.55.1](https://github.com/tokio-rs/tokio/releases/tag/tokio-1.55.1),
    [thiserror 2.0.27](https://github.com/dtolnay/thiserror/releases/tag/2.0.27),
    [cargo-nextest 0.9.155](https://github.com/nextest-rs/nextest/releases/tag/cargo-nextest-0.9.155),
    [bits-ui CHANGELOG](https://github.com/huntabyte/bits-ui/blob/main/packages/bits-ui/CHANGELOG.md),
    [query-core CHANGELOG](https://github.com/TanStack/query/blob/main/packages/query-core/CHANGELOG.md).
- **Rust and Vite references refreshed to the releases up to 2026-12-24 (checked 2026-12-25).**
  Where this entry and the ones below give different versions or rules, this one is current.
  - **Rust 1.101.0.** New in the pages: `#[optimize]`, the `let_underscore_drop_guard` lint (deny by
    default), inline attributes on `async fn` applying to `poll`, `#[inline(always)]` with
    `#[target_feature]`, `String::into_chars`, `Vec::try_remove`, slice `split_once` / `rsplit_once`,
    `field_with` and the other `fmt::Debug*` `_with` methods, `CStr::display`, `sync::SyncView`,
    `build.profile` / `install.profile`, `trim-paths`, Cargo fetching with the `git` command,
    `OUT_DIR` no longer reaching `cargo run`, the `std::vec::from_elem` deprecation, and the
    `#[cfg]` on expressions, match guard and `windows-gnu` compatibility notes.
  - **`trim-paths` needs the newer Cargo.** Cargo 1.100.1 fails to parse a manifest that sets it, so
    the page says to add it only when the MSRV and pinned toolchain are 1.101+.
  - **Versions.** Vite 8.4.6 (patch fixes) and thiserror 2.0.24 (accepts whitespace in a format
    specification) change no rule.
  - **Checked.** The new std APIs, `#[optimize]`, the two lints, `OUT_DIR`, `build.profile` and the
    `trim-paths` error were tried with a 1.101.0 toolchain. The `git` fetch default, `install.profile`,
    the `async fn` inline change and the `#[cfg]`, `windows-gnu` and match guard notes come from the
    release notes, docs and pull requests only. The other examples on the pages were not recompiled.
    The other packages in the Svelte version table are unchanged on npm.
  - **Left out.** The release notes' WebAssembly, foreign function ABI, raw pointer, `NonZero`,
    funnel shift, Windows process and rustdoc items, and the new `const fn` collection lengths: no
    page covers them. Vite 8.5.0 is a beta. The pages name no `uuid` version, and `testcontainers`
    0.29.2 is already current.
  - Sources: [Rust 1.101.0 release notes](https://github.com/rust-lang/rust/releases/tag/1.101.0),
    [Vite changelog](https://github.com/vitejs/vite/blob/main/packages/vite/CHANGELOG.md),
    [thiserror 2.0.24](https://github.com/dtolnay/thiserror/releases/tag/2.0.24).
- **Svelte and Rust references refreshed to the releases up to 2026-12-23 (checked 2026-12-23).**
  Where this entry and the ones below give different versions or rules, this one is current.
  - **SvelteKit 3.7.0.** `enhance` from `$app/forms` is an attachment: `{@attach enhance()}` and
    `{@attach enhance(submit)}`. `use:enhance` and `fromAction(enhance)` warn
    `enhance_action_deprecated` in dev. Examples and migration steps are updated; older Kit keeps the
    old forms. Superforms 3.1.0 has its own `enhance`, still wrapped with `fromAction`, and causes the
    Kit warning from inside the library. Stale client issues on `form.for(key)` with a preflight
    schema are fixed.
  - **adapter-cloudflare 10.1.0** forwards `inspectorPort` to the Cloudflare Vite plugin.
  - **axum-extra 0.12.7** keeps the most specific of several same-named cookies, and signed and
    private jars can unset an invalid cookie.
  - **tracing-appender 0.2.6** documents that the rolling appender constructors panic.
  - **thiserror 2.0.23** (2.0.22 and 2.0.23 fix format argument handling).
  - **Left out.** The new examples were not compiled; the behaviour was read from the published
    packages and tagged source.
  - Sources: [`@sveltejs/kit` 3.7.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.0),
    [adapter-cloudflare 10.1.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-cloudflare%4010.1.0),
    [axum-extra 0.12.7](https://github.com/tokio-rs/axum/releases/tag/axum-extra-v0.12.7),
    [tracing-appender changelog](https://github.com/tokio-rs/tracing/blob/main/tracing-appender/CHANGELOG.md),
    [thiserror 2.0.22](https://github.com/dtolnay/thiserror/releases/tag/2.0.22),
    [2.0.23](https://github.com/dtolnay/thiserror/releases/tag/2.0.23).
- **Svelte and Rust references refreshed to the releases up to 2026-12-22 (checked 2026-12-22).**
  Where this entry and the two below give different versions or rules, this one is current.
  - **Versions.** Svelte 5.63.0, SvelteKit 3.6.0, `sv` 1.12.1, Vite 8.4.5,
    `@sveltejs/vite-plugin-svelte` 7.4.0, `svelte-check` 4.8.2, `@sveltejs/package` 4.0.1,
    TypeScript 7.1.2, adapter-node 6.0.8, adapter-bun 1.0.4, adapter-static 4.0.2,
    adapter-cloudflare 10.0.2, adapter-netlify 7.1.2, tokio 1.55.0.
  - **Svelte 5.62 deprecations**, each with its warning and a migration step: legacy mode, `use:`,
    `class:`, `{@const}` in runes mode, `{#await}` with `experimental.async`, `EventDispatcher`,
    `on:` element properties, `hydrate`'s `events`, `compatibility.componentApi`, `SvelteComponent`,
    `parse`'s `filename` and legacy AST.
  - **Pages that taught a deprecated form are fixed.** Form examples (`form-actions.md`,
    `lib-superforms.md`) use `{@attach fromAction(enhance)}`; the markup page uses `{@attach}`. An
    inline submit function type-checked through `fromAction`, a pre-typed `SubmitFunction` variable
    did not (checked with Svelte 5.59.1 and Kit 3.4.0, the newest the local npm release-age setting
    allowed), so the pages say to write it inline.
  - **Corrected: `flushSync` in `$effect`.** Since 5.61.1 it warns in dev, and is ignored with
    `experimental.async`. The earlier entry below said `$effect` is exempt. Svelte's own warning text
    in 5.63.0 still says so; PR [#19649](https://github.com/sveltejs/svelte/pull/19649) and its code
    say otherwise. A standalone `$effect.root` is exempt.
  - **New APIs.** `$state.deep`, `$derived.deep`, `onAnimationFrame`, `$state` / `$derived` in
    computed class fields, the `a11y_autoplay` warning, `builder.root`, `sv migrate class` and
    `sv migrate typescript-7`, and tokio 1.55's `select!` `#[cfg]` branches, `blocking_*_owned`,
    `SetOnce::get_mut`, `Interval::deadline` and `TcpListener::take_error`.
  - **Libraries.** `svelte-advanced` describes `@sveltejs/package` 4 (`dist/src`, `dist/types`, no
    preprocessors, Node `^24.22.0 || >=26.9.0`) and how to move from 3.
  - **Tokio 1.55.** `full` no longer enables `parking_lot` (Rust 1.95+ with it);
    `tokio::io::simplex` is deprecated for `tokio_util::io::simplex::new`, which returns the writer
    first.
  - **Left out.** New examples were not compiled against Svelte 5.63 or tokio 1.55; the behaviour was
    read from the tagged source. Vite 8.4.4 and 8.4.5, `@sveltejs/vite-plugin-svelte` 7.4.0 (a
    `compiler` option), the `svelte-language-server` and `svelte2tsx` releases, `sv` 1.10.1 and 1.12.1
    fixes and the remaining Svelte and Kit patch fixes change no rule in the pages.
  - Sources: [svelte 5.61.1](https://github.com/sveltejs/svelte/releases/tag/svelte%405.61.1),
    [5.62.0](https://github.com/sveltejs/svelte/releases/tag/svelte%405.62.0),
    [5.63.0](https://github.com/sveltejs/svelte/releases/tag/svelte%405.63.0),
    [`@sveltejs/kit` 3.6.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.6.0),
    [`@sveltejs/package` 4.0.0](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fpackage%404.0.0),
    [4.0.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fpackage%404.0.1),
    [sv 1.11.0](https://github.com/sveltejs/cli/releases/tag/sv%401.11.0),
    [1.12.0](https://github.com/sveltejs/cli/releases/tag/sv%401.12.0),
    [1.12.1](https://github.com/sveltejs/cli/releases/tag/sv%401.12.1),
    [vite 8.4.4](https://github.com/vitejs/vite/releases/tag/v8.4.4),
    [8.4.5](https://github.com/vitejs/vite/releases/tag/v8.4.5),
    [svelte-check 4.8.2](https://github.com/sveltejs/language-tools/releases/tag/svelte-check%404.8.2),
    [tokio 1.55.0](https://github.com/tokio-rs/tokio/releases/tag/tokio-1.55.0), npm and crates.io.
- **Svelte references refreshed to Svelte 5.61.0 and `sv` 1.10.0 (checked 2026-12-13).**
  - **Svelte 5.61.0.** `svelte-versions.md` states 5.61.0 (5.60.2 before) and `svelte-check` 4.8.0
    (4.7.9 before). `$state.eager(...)` (5.61+) now reads the latest value inside an effect teardown,
    where a plain read gives the value from before the change that re-ran the effect:
    `svelte-core` (`$effect`) and `svelte-advanced` (async section) say so with an example.
    `flushSync` is called out as an avoid pattern: `svelte-core`, `svelte-advanced`, the new row in
    `svelte-deprecations.md` and a new section in `svelte-migrations.md` say that 5.61 warns
    (`flush_sync_ignored`, dev mode) when it runs while Svelte is updating (in a derived, a fork,
    a teardown, a component or branch constructor, or a render effect: template updates,
    `$effect.pre`, an action's `update`), that Svelte 6 will make it a no-op there (its callback still
    runs), and that the fix is to call it from an event handler or other imperative code. Also added:
    `fork().commit()` rejects with `fork_timing` inside an effect or while state changes are pending,
    and a nested `$effect.root` in a block is detached, not destroyed, when the block re-runs.
  - **`sv` 1.10.0.** The pages state `sv` 1.10.0 (1.9.0 before). The `sveltekit-adapter` add-on uses
    `@sveltejs/adapter-cloudflare` v10 and its `cfTarget` option is removed
    (`svelte-deprecations.md` section 7, `adapters.md`, `svelte-build-deploy`). With `better-auth` it
    also adds the D1 `DB` binding to `cloudflare.config.ts`.
  - **Corrected.** `svelte-advanced` said that with `experimental.async` on, `flushSync` "cannot be
    called inside an effect". The Svelte warning text says ordinary `$effect` callbacks and
    `$effect.root` are exempt, and PR #19647 says `flushSync` inside `$effect` is still under
    discussion, so the line now lists the positions the warning names. The brief for this change
    asked to avoid `flushSync` inside effects; that part is not in the official sources and was left out.
  - **Left out because it could not be confirmed, or changes no rule.** "`sv migrate` requires
    svelte 5.59.2 or newer": PR #1544 raises the `svelte` dependency of `sv` itself (and a test
    snapshot), and the `sv migrate` docs state no such requirement for a project, so no rule was
    written. The `sv` option-value fix for values containing `:` (`url:https://example.com`), the
    `sv` next-steps fix, the `Component` `Bindings` generic and other Svelte 5.61.0 fixes change no
    rule in the pages. `svelte-check` 4.8.0's experimental TypeScript 7.1 support is not described;
    the pages keep "TypeScript 7.0 is not supported".
  - **Unchanged on npm and static.rust-lang.org (2026-12-13), so their pages keep their earlier
    "checked" date:** SvelteKit 3.5.2, Vite 8.4.2, `@sveltejs/vite-plugin-svelte` 7.3.3, adapter-auto
    10.0.0, adapter-cloudflare 10.0.0, adapter-node 6.0.7, adapter-static 4.0.1, adapter-vercel 7.0.5
    and adapter-netlify 7.1.1. No skill file changed its own version.
  - **Rust crates (crates.io, 2026-12-13).** Rust 1.100.1 is unchanged. `tokio` is 1.54.2 (a patch
    release with runtime panic-safety fixes; MSRV still 1.85), so every page that listed 1.54.1 now
    says 1.54.2. `testcontainers` is 0.29.2 and `testcontainers-modules` 0.16.0, which now depends on
    `testcontainers` 0.29.2, so the "version trap" in `rust-testing` is rewritten: each modules release
    is built for one core version (0.15.0 uses 0.27, 0.16.0 uses 0.29), and 0.29 needs Rust 1.89+. The
    page example (`Postgres::default().with_tag(..).start().await`, `get_host`,
    `get_host_port_ipv4`) was compiled against 0.16.0 and 0.29.2 (not run, no Docker). Also
    `cargo-llvm-cov` 0.9.4, `dialoguer` 0.12.1, `cargo-vet` 0.10.5 and `tracing-attributes` 0.1.32.
    The other crates in the version tables of the Rust pages were re-checked and did not change. Left out: `serde-saphyr` 3.0.0 (2026-12-06; 3.1.0
    is out on GitHub), a new major version whose breaking changes were not reviewed, so
    `rust-deprecations.md` keeps "2.2.0 checked" and `rust-project-layout.md` keeps `version = "2"`.
    Sources: [tokio 1.54.2](https://github.com/tokio-rs/tokio/releases/tag/tokio-1.54.2), the
    [testcontainers 0.28 to 0.29 migration guide](https://github.com/testcontainers/testcontainers-rs/blob/0.29.2/docs/migration/0.28-to-0.29.md),
    the [testcontainers-modules 0.16.0 release](https://github.com/testcontainers/testcontainers-rs-modules-community/releases/tag/v0.16.0)
    and crates.io.
  - Sources: [`svelte@5.61.0`](https://github.com/sveltejs/svelte/releases/tag/svelte%405.61.0) with
    PRs [#19500](https://github.com/sveltejs/svelte/pull/19500),
    [#19532](https://github.com/sveltejs/svelte/pull/19532),
    [#19647](https://github.com/sveltejs/svelte/pull/19647),
    [#19657](https://github.com/sveltejs/svelte/pull/19657) and
    [#19659](https://github.com/sveltejs/svelte/pull/19659), the Svelte
    [`$effect` docs](https://github.com/sveltejs/svelte/blob/svelte%405.61.0/documentation/docs/02-runes/04-%24effect.md)
    and [client warnings](https://github.com/sveltejs/svelte/blob/svelte%405.61.0/packages/svelte/messages/client-warnings/warnings.md),
    [`sv@1.10.0`](https://github.com/sveltejs/cli/releases/tag/sv%401.10.0) with PRs
    [#1533](https://github.com/sveltejs/cli/pull/1533) and
    [#1544](https://github.com/sveltejs/cli/pull/1544), the
    [`sveltekit-adapter` add-on docs](https://github.com/sveltejs/cli/blob/sv%401.10.0/documentation/docs/30-add-ons/45-sveltekit-adapter.md),
    [`svelte-check@4.8.0`](https://github.com/sveltejs/language-tools/releases/tag/svelte-check%404.8.0),
    npm and static.rust-lang.org.
- **Svelte and Rust references refreshed to the releases of 2026-12-14 (checked 2026-12-15).**
  `best-practices/references/svelte-versions.md`, `svelte-deprecations.md` and
  `svelte-build-deploy/references/adapters.md` now state SvelteKit 3.5.3 (3.5.2 before), Vite 8.4.3
  (8.4.2) and adapter-cloudflare 10.0.1 (10.0.0). The `adapter-cloudflare` section of `adapters.md`
  has a new bullet, "Dev platform proxy" (10.0.1+). Per the
  [adapter-cloudflare 10.0.1 changelog](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fadapter-cloudflare%4010.0.1)
  and its pull requests [#17954](https://github.com/sveltejs/kit/pull/17954) and
  [#18008](https://github.com/sveltejs/kit/pull/18008), the adapter does not start the platform proxy
  in `vite dev` when `worker` is `false`, and starts a new proxy when the dev server restarts because
  `cloudflare.config.ts` or the environment a declared secret is read from changed (for example an
  edited `.env` file loaded by a Vite plugin). Before 10.0.1 the proxy was kept across restarts, so only
  stopping and starting `vite dev` picked such a change up. The Rust pages now state `tracing` 0.1.45
  (0.1.44 before), `tracing-subscriber` 0.3.24 (0.3.23), `cargo-nextest` 0.9.154 (0.9.152),
  `cargo-binstall` 1.30.0 (1.29.0) and `cargo-zigbuild` 0.25.0 (0.24.1), re-checked on crates.io.
  Nothing else in them changed: Rust 1.100.1 and every other listed crate and npm package were
  re-checked and match the pages, apart from the releases of 2026-12-11 to 2026-12-13 that pull
  request #52 covers (Svelte 5.61.0, `sv` 1.10.0, `svelte-check` 4.8.0, tokio 1.54.2, testcontainers
  0.29.2, testcontainers-modules 0.16.0, `cargo-llvm-cov` 0.9.4, `dialoguer` 0.12.1, `cargo-vet`
  0.10.5, `tracing-attributes` 0.1.32). Left out because the pages say nothing the
  fixes change, or because it could not be confirmed: the SvelteKit 3.5.3 patch fixes
  ([release](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.5.3): `--mode` and
  `root` during route analysis, prerendering and `svelte-kit sync`; compiled param matcher validation
  during builds; hydration without waiting for `+error.svelte`; remote form, history, cookie path
  warning and client startup fixes); the Vite 8.4.3 fixes and features
  ([release](https://github.com/vitejs/vite/releases/tag/v8.4.3): `chunkImportMap.include`, glob parse
  errors, bundled dev, worker output per environment, escaped inline import maps), because no page
  covers those features; the adapter-cloudflare 10.0.1 deferred Wrangler imports, an internal change;
  the `tracing` 0.1.45 and `tracing-subscriber` 0.3.24 minimum Rust version of 1.71 and other changes
  ([tracing](https://github.com/tokio-rs/tracing/releases/tag/tracing-0.1.45),
  [tracing-subscriber](https://github.com/tokio-rs/tracing/releases/tag/tracing-subscriber-0.3.24)),
  which do not change a rule in the pages; the `cargo-nextest` 0.9.154 archive and schema changes
  ([release](https://github.com/nextest-rs/nextest/releases/tag/cargo-nextest-0.9.154)) and the
  `cargo-binstall` 1.30.0 signing and mirror features
  ([release](https://github.com/cargo-bins/cargo-binstall/releases/tag/v1.30.0)), for the same reason;
  `cargo-zigbuild` 0.25.0, whose release notes list only downloads, so the page changes the version
  and nothing else; and `walkdir` 3.1.1, a new major version (3.0.0 was published on 2026-12-08)
  whose changes were not reviewed, so the `rust-cli` page keeps 2.5.1. No skill file's own version
  changed, so no skill version is bumped. Sources: the releases linked above, npm, crates.io and
  static.rust-lang.org.
- **Svelte references refreshed to `sv` 1.9.0 (checked 2026-12-11).**
  `best-practices/references/svelte-versions.md` (where the versions now live), `svelte.md`,
  `svelte-deprecations.md` and `svelte-migrations.md` now state `sv` 1.9.0 (1.7.1 before). `sv` 1.9.0 adds the migrate task `const`, which turns
  `{@const x = y}` into `{const x = $derived(y)}`. The pages list it with the other codemods;
  the `{@const}` row in `svelte-deprecations.md` points to it, and `svelte-migrations.md` has a row
  in "Run the codemod first". Per the `sv migrate` docs it changes only components in runes mode and
  raises `svelte` in `package.json` to 5.56 when the range allows an older version. The declaration
  tag syntax and the legacy status of `{@const}` were already in the pages and are confirmed by the
  Svelte docs for [declaration tags](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/11-declaration-tags.md)
  (since 5.56) and [`{@const}`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/10-@const.md).
  `svelte.md` also says that after a task-based migration `sv` runs the project's `format` or `fmt`
  script and, since 1.8.0, no longer falls back to a `prettier` binary. Other `sv` 1.8.0 changes
  (a searchable community add-on list, `sideEffects` removed from the library template, the
  paraglide `url` strategy, no `esbuild` in pnpm `allowBuilds` on Vite 8+, and four migrate fixes) and
  `sv` 1.9.0's optional add-on display `name` do not change any rule in the pages and are not
  repeated. Svelte 5.60.2, SvelteKit 3.5.2, Vite 8.4.2, `@sveltejs/vite-plugin-svelte` 7.3.3,
  `svelte-check` 4.7.9, adapter-cloudflare and adapter-auto 10.0.0, Rust 1.100.1 and every crate in
  the `rust-backend` version table were re-checked on npm, crates.io and static.rust-lang.org and did
  not change, so their pages keep their earlier "checked" date. No skill file changed, so no skill
  version is bumped. Left out because it could not be confirmed from the docs: how the
  `@sveltejs/sv-utils` 1.2.0 change (`pm.allowBuilds`, `pm.version`, deprecated `pnpm` namespace)
  applies to add-on authors, since the `sv` docs this plugin links do not cover it. Sources: the
  [`sv@1.8.0`](https://github.com/sveltejs/cli/releases/tag/sv%401.8.0) and
  [`sv@1.9.0`](https://github.com/sveltejs/cli/releases/tag/sv%401.9.0) releases, the
  [`sv migrate` docs](https://github.com/sveltejs/cli/blob/main/documentation/docs/20-commands/40-sv-migrate.md),
  npm, crates.io and static.rust-lang.org.

## [13.0.1] - 2026-12-11

### Fixed
- **The reviewer can no longer write to Kumiai.** Its tools list only the Kumiai read tools
  (`get`, `list`, `read_view`) instead of every Kumiai tool, matching its rule that it never
  writes to the board.
- **`guild-workflow` rules no longer contradict each other.**
  - § 4 and the warehouse say the orchestrator moves a plan only for the moves
    `references/transitions.md` gives it (reset to open, finish a stuck plan, cancel, reopen).
  - `planning.md` says planning cancels or brings back plans, and moves every status § 4 allows.
  - § 2 no longer says a stage is never skipped: stage 1 (Recover) does not run while no skill
    builds.
  - § 4 holds the agent match tie-break; `planning.md` points to it.
  - The § 6 cancel row says when open issues become `wontfix` automatically.
- **§ 9 handles the argument.** No argument means "check in"; a question is answered from §§ 1 to 8
  without planning; anything else runs the planning steps.
- **Shorter `guild-workflow` description** (about 700 characters). It adds "approve a project",
  separates the skill from `guild:validate`, and loads before changes to how a skill or agent moves
  work rather than before any change.
- **Wording.** `setup.md` says where the roster is read and says "check in again" instead of "run
  this skill again"; `SKILL.md` writes `references/planning.md` in full; `validate`'s Linear setup
  step points to `references/setup.md`; the manifests name the developer, test-writer and librarian
  agents instead of "builder agents".

## [13.0.0] - 2026-12-11

### Changed
- **BREAKING: `guild:plan-goals-projects` is merged into `guild:guild-workflow`.** The workflow
  skill is now the one main skill. It holds the rules (stages, gates, who moves what, stops) and a
  new § 9 that sends planning requests to `references/planning.md`, which is the old
  `plan-goals-projects` page without its frontmatter. Its references (`setup.md`, `new-work.md`,
  `dispatch-prompts.md`, `board-sql.md`, `board-kumiai.md`, `board-linear.md`, `cancel.md`) moved
  to `skills/guild-workflow/references/`. The skill's description now carries the planning
  triggers ("check in", "plan a guild project", "new goal", ...) and `argument-hint: "[request]"`.
  Agents, warehouse, validate, the READMEs and `guild/expectations.md` now name
  `guild:guild-workflow`. No board changes.

### Removed
- **The `guild:plan-goals-projects` skill.** Say "check in" or "plan" as before:
  `guild:guild-workflow` runs the same steps.

### Fixed
- **Board upgrade text matches what the plugin does.** A local board at schema 11, 12 or 13 is a
  stop (upgrade it with guild plugin 11.6.1); `setup.md`, `planning.md`, the warehouse's `local.md`
  and the root README no longer say the plugin upgrades it.
- **Repository name.** `homepage`, `repository` and the install commands now use
  `HirogaKatageri/hirokata-claude-marketplace`.
- **Manifests.** The description says the reviewer runs in `guild:comprehensive-review`, and the
  stale `dashboard` keyword is removed. The marketplace version is 13.0.0.
- **Root README.** Removed the dead links to the migration guides and the eval script, the
  `guild:release` row and the `guild status` trigger, which no skill answers since 12.0.0.
- **Clearer paths.** References in `guild-workflow` that point to warehouse files now say so.

## [12.0.2] - 2026-12-11

### Fixed
- **The plugin holds only files the directory accepts.** The plugin directory refuses, from
  organizations that are not Verified, any file that is not Markdown, text, JSON, YAML or an image,
  and any file the plugin runs from a shell.
  - `schema.sql`, `expectations.md` and `expectations-fixtures.md` moved out of the plugin to
    `guild/` at the repository root. Local board setup and `guild:validate` download them from
    `https://raw.githubusercontent.com/HirogaKatageri/hirokata-claude-marketplace/main/guild/` into a scratch folder and run that copy, so they need network access.
  - `contract-gate.py` is removed. The Kumiai version rule it held is now written as steps in
    `warehouse/references/kumiai.md` section 0.6, with the same results and refusal messages.

## [12.0.1] - 2026-12-11

### Fixed
- **The plugin passes the directory check.** The plugin directory accepts `allowed-tools` entries
  other than `Read`, `Grep`, `Glob` and `LS` only from Verified organizations. The `allowed-tools`
  line is removed from `plan-goals-projects`, `warehouse` and `validate`. Their tools still work,
  but `tursodb`, `orca linear`, `awk`, `python3` and the Kumiai and Linear tools now ask for
  permission the first time, unless the user allows them in their own settings.

## [12.0.0] - 2026-12-11

### Fixed
- **`guild:validate` works again.** The expectation specs (`expectations.md`,
  `expectations-fixtures.md`, `expectations-linear.md`) now live in `skills/validate/references/`,
  and every link to the deleted `docs/` folder points there. The links to the removed migration
  guides now say to upgrade with guild plugin 11.6.1.
- **Paths in reference files.** `${CLAUDE_PLUGIN_ROOT}` is filled in only in `SKILL.md` and agent
  bodies, and is not set in Bash. The reference files that used it for `schema.sql` and
  `contract-gate.py` now build the path from the skill's base directory.
- **README.** The removed `guild:release` row and the migration-guide links are gone, and
  `guild:svelte-env-vars-check` is listed as a user audit skill.

### Changed
- **Board rules for agents are written once.** The rules every agent repeated for Kumiai and Linear
  now live in the warehouse skill's `references/role-common.md` and `references/role-builder.md`.
  Each agent points to them. The agent files went from about 26,000 to about 19,000 words.
- **`guild:validate` is split.** `SKILL.md` keeps the local board; the Kumiai and Linear procedures
  are in its `references/`. The text about the removed shift and release processes is gone.
- **Narrower triggers.** `plan-goals-projects` no longer fires on a bare "plan" or "let's get to
  work". `warehouse` no longer fires on bare "linear", "kumiai" or "tursodb". `review-lenses` is for
  the reviewer agent only. `verify-and-fix` needs an error or stack trace. Long descriptions are
  shorter and say what each skill is not for.
- **`developer-svelte` preloads less.** `guild:svelte-advanced` is loaded on demand. The Svelte
  version and experimental-flag tables have one copy, `best-practices/references/svelte-versions.md`.
  `svelte-build-deploy` and `svelte-env-vars-check` moved sections into their `references/`.
- **`plan-goals-projects` frontmatter.** `argument-hint` replaces the undocumented `arguments` list,
  and `allowed-tools` no longer allows every `orca` command.

### Added
- **The `guild:guild-workflow` skill.** One page that states the strict workflow the guild runs by,
  on every backend and in both check-in and shift: the chain of work, the twelve stages in order with
  the gate that must hold before each, the eight gates that never bend, who may write and move what,
  how a project is finished, what changes in a shift, the stops, the moves never allowed and a
  checklist before every move. `references/transitions.md` lists every allowed status move of each
  level and who makes it. It changes no other skill and no board: `guild:plan-goals-projects` says how
  the planning stages are done.

### Changed (BREAKING, 12.0.0)
- **The backend guides are instructive, with no examples.** `queries.md`, `schema.md`,
  `tursodb-gotchas.md`, `kumiai.md`, `linear.md`, `board-sql.md`, `board-kumiai.md` and
  `board-linear.md` are rewritten as one table per area: the table, view, tool or command to use,
  the fields it needs and its rules. Sample SQL, sample calls, sample answers and transcripts are
  gone; on a local board Claude writes the SQL from the table, columns and guard it is given.
  Section numbers cited by other files are kept. Together the eight files went from about 560 KB
  to about 230 KB.
- **The warehouse skill is a router.** `SKILL.md` reads the `backend:` line and names the one guide to
  load: the new `references/local.md` (connecting, schema version, the seven SQL rules), `kumiai.md`
  or `linear.md`. Only the rules shared by every backend stay in `SKILL.md` (who moves a status, the
  roster, the library). The brief trigger phrases are gone from its description.
- **The Linear helper scripts are replaced by instructions.** `linear_board.py`,
  `linear-setup-check.py`, `linear-recipe-check.py`, `linear-mcp-tools.json` and the two sample
  files are deleted. Claude now runs the setup check (`linear.md` 0.6) and works out the lists,
  brief facts, roll-up moves and breaches from the rows it reads (`linear.md` 1.8.1 to 1.8.4).
  The breach conditions live in the `Means:` lines of `docs/expectations-linear.md`.

### Changed (BREAKING, 12.0.0): one planning skill
- **`guild:check-in`, `guild:shift` and `guild:new-goal` are replaced by `guild:plan-goals-projects`.**
  It creates goals with the user, has the project-manager write projects and requirements and the
  strategist write plans, and puts each finished project in front of the user for one approval. It
  plans only: it never builds, reviews or documents, and it never moves a plan. Say "check in", "plan"
  or "new goal" to start it. The folder `skills/check-in` is renamed to `skills/plan-goals-projects`.
  new-goal's steps are now `references/new-work.md`.
- **The skill ships no scripts.** `roster.py` is replaced by a written rule: the roster is the agent
  types of the session, each with the `capabilities:` list of its agent file, and the agent that
  declares every capability of a plan with the fewest to spare covers it. The upgrade scripts
  (11 to 12, 12 to 13, 13 to 14) and the frozen `schema-v12.sql` and `schema-v13.sql` are removed:
  a board at version 11, 12 or 13 is a stop, and the user upgrades it with guild plugin 11.6.1.
- **The unattended mode is removed.** `guild:shift` and its automation reference are gone: only the
  user approves a project, and the project-manager always interviews the user.
- **Build, review and documentation have no skill for now.** The check-in references `execute.md`,
  `review.md`, `goals-and-wrap-up.md` and `define-and-approve.md` are removed (the last is folded into
  `SKILL.md`), and so are the build, review, fix, Send back, documentation and shift sections of
  `board-sql.md`, `board-kumiai.md`, `board-linear.md` and `dispatch-prompts.md`. The builder,
  reviewer and librarian agents stay. No board changes.

### Removed (BREAKING, 12.0.0)
- **The `guild:brief` and `guild:dashboard` skills are removed**, with their scripts
  (`brief.sql`, `dashboard.sql`, `dashboard-kumiai.py`, `dashboard-linear.py`), their trigger
  cases (`brief-status`, `linear-brief`) and the converter tests (`test_dashboard_linear.py`).
  The checks `B1`, `B2`, `D1` and `D2` go with them: `guild:validate` no longer offers the
  `brief` and `dashboard` processes, and sections 6 and 7 of `docs/expectations.md` say so. New
  boards no longer list `dashboard.html` in `.guild/.gitignore`. Nothing changes on the board:
  the view `v_brief` stays, because check-in and shift read it, and the `brief` and `rows`
  output of `linear_board.py` is unchanged.
- **The `evals/` folder is removed** (the board checks, the Linear unit tests, the trigger and
  behaviour cases and the saved results), with the plugin's `.gitignore`, which only ignored
  `evals/results/`. The reference sample `grammar-sample.json` moves to
  `skills/warehouse/scripts/fixtures/`, where `linear-recipe-check.py` reads it by default. The
  `README.md` loses its *Checks* section, and `docs/architecture.md` says the tests are gone.
- **The `guild:create-workflow` skill is removed**, with its references. It generated CI and
  script files and had no part in the guild's work. `README.md` and `docs/architecture.md` no
  longer list it.

### Changed
- **Svelte and Rust references refreshed to the releases of 2026-12-08 (checked 2026-12-09).**
  `developer-svelte`, `svelte-core`, `svelte-advanced`, `svelte-build-deploy`,
  `best-practices/references/svelte.md` and `svelte-deprecations.md` now state SvelteKit 3.5.2 and
  Vite 8.4.2 (Svelte 5.60.2 is unchanged). Kit 3.5.2 fixes early rejections of streamed data during
  hydration, client navigation and preloading; Vite 8.4.2 fixes import scanning in Svelte components
  with `#snippet`. **adapter-cloudflare 10.0.0 is a breaking release, and
  `svelte-build-deploy/references/adapters.md` now teaches it:** it needs Kit 3.4.0 or later, reads
  `cloudflare.config.ts` from the root of the Vite project instead of a Wrangler config file, drops
  the `config` option, replaces `platformProxy` with `persistState` and `remoteBindings`, and stores
  local binding data in `<path>/v3` in `vite dev` as well as `vite preview`. The page has a migration
  checklist (`cf migrate`, then `cf deploy`) and keeps a short section for projects still on 9.x.
  adapter-auto 10.0.0 needs Kit 3.4.0 or later and uses adapter-cloudflare 10.
  `svelte-deprecations.md` gets two rows in section 7 (Adapters). Cloudflare marks its `cf` CLI 1.0 as
  a release candidate, and adapter-cloudflare 10 depends on a release candidate of the Cloudflare Vite
  plugin; the page says so. Left out because it could not be confirmed: how `platformProxy.configPath`
  and `platformProxy.environment` map to the new options (the adapter docs do not say).
  `svelte-core`, `svelte-advanced` and `svelte-build-deploy` get patch bumps (1.1.3, 2.0.3, 2.0.3).
  The Rust pages follow `serde` 1.0.230 (1.0.229 is yanked on crates.io); Rust 1.100.1 and every other
  crate in the `rust-backend` version table were re-checked and did not change. Sources: the
  [`sveltejs/kit` releases](https://github.com/sveltejs/kit/releases) and PRs
  [#17707](https://github.com/sveltejs/kit/pull/17707), [#17899](https://github.com/sveltejs/kit/pull/17899)
  and [#17900](https://github.com/sveltejs/kit/pull/17900), the
  [Vite 8.4.2 release](https://github.com/vitejs/vite/releases/tag/v8.4.2), Cloudflare's
  [`cf` migration guide](https://developers.cloudflare.com/cf/wrangler/migrate/), npm, crates.io and
  static.rust-lang.org.
- **Svelte and Rust references refreshed to the releases of 2026-12-04 to 2026-12-07 (checked
  2026-12-08).** `developer-svelte`, `svelte-core`, `svelte-advanced`, `svelte-build-deploy`,
  `best-practices/references/svelte.md` and `svelte-deprecations.md` now state SvelteKit 3.5.1
  (Svelte 5.60.2 and Vite 8.4.1 are unchanged). 3.5.1 sends the correct `Content-Type` for assets
  read with `read` in dev. `svelte-build-deploy/references/adapters.md` follows adapter-node 6.0.7
  (static files up to 64 KiB are served without a stream), adapter-cloudflare 9.1.0 (`vite preview`
  now runs the built Worker in workerd with the Cloudflare Vite plugin, which replaces
  `wrangler dev` for testing a build) and adapter-netlify 7.1.1 (internal server files are written
  to `.netlify/v1/sveltekit`; nothing changes in user config). No release adds a deprecated pattern.
  `svelte-core`, `svelte-advanced` and `svelte-build-deploy` get patch bumps (1.1.2, 2.0.2, 2.0.2).
  The Rust pages follow `hyper` 1.13.1 and `serde_json` 1.0.157; Rust 1.100.1 and every other crate
  in the `rust-backend` version table were re-checked on crates.io and did not change. Sources:
  the [`sveltejs/kit` releases](https://github.com/sveltejs/kit/releases), npm and crates.io.

## [11.6.1] - 2026-12-11

The plugin's files now follow the Claude Code plugin rules (the plugin manifest reference, the skills
and subagents pages, and the Agent Skills best practices). No schema change, no contract change, nothing
to upgrade. `claude plugin validate` passes with no warning on the agents.

### Fixed
- **Two reference files loaded as agents.** Claude Code loads every `.md` file under `agents/`,
  subfolders included, so `agents/references/strategist-assurance.md` and `strategist-recruiting.md`
  showed up as the agents `guild:references:strategist-*`, with no frontmatter and every tool. They
  move to `skills/best-practices/references/`, and the strategist reads them by full path.
- **Six agents were told to load a skill they could not load.** `developer`, `test-writer`,
  `librarian`, `researcher`, `project-manager` and `strategist` had no `Skill` tool, so "load
  `guild:warehouse`" did nothing. All nine agents now preload `guild:warehouse` with `skills:`.
- **Paths that only worked from the plugin folder.** Links to `docs/...` and to other skills' files
  were read from the user's project. They now start with `${CLAUDE_PLUGIN_ROOT}`, and a skill names
  its own files with `${CLAUDE_SKILL_DIR}`. The validate skill reads `docs/expectations*.md` this way.
- **Release had no stop for Linear.** On `backend: linear` (or any unknown backend) `guild:release`
  now stops before any step, and says that release works on the local board and Kumiai only.
- **`docs/migration-v12-1.md` is renamed `docs/migration-v11-3.md`.** It describes plugin 11.3.0.

### Changed
- **Long skills keep their detail in reference files** (the 500-line limit of a `SKILL.md`):
  - `check-in` (931 to 437 lines): Step 1.1 moves to `references/setup.md`, Steps 2 and 3 to
    `define-and-approve.md`, Step 4 to `execute.md`, Steps 5.1 to 5.3 to `review.md`, Steps 7 and 8
    to `goals-and-wrap-up.md`, and dropped work to `cancel.md`. Each step keeps its heading and a
    short summary that says which file to read. The text moved word for word.
  - `svelte-core`, `svelte-advanced` and `svelte-build-deploy` move markup details, hooks and remote
    functions, and form actions into `references/`.
- **Every reference file over 100 lines starts with a contents list** (59 files).
- **Helper skills are hidden from the `/` menu** with `user-invocable: false`: `rust-*`, `svelte-core`,
  `svelte-advanced`, `svelte-build-deploy`, `review-lenses`, `warehouse` and `best-practices`. Claude
  still loads them.
- **Each agent description has an `<example>` block.**
- **The undocumented `version:` field is removed from every `SKILL.md`.** The plugin version lives in
  `plugin.json` only.
- `comprehensive-review` describes itself in the third person like the other skills.
- The plugin description is shorter, and the README shows the install line.
- `linear-recipe-check.py` and the dashboard scripts are executable. The recipe check also reads the
  Linear text of the new check-in reference files, and the tests follow the moved text.

## [11.6.0] - 2026-12-10

**The guild gets a third backend: Linear.** This is a minor release. `backend: linear` sits next to
`backend: local` and `backend: kumiai`: the board is a Linear team, kept in Linear itself, through
`orca linear` and the Linear MCP tools. **On the local board and on Kumiai there is nothing to do.** The
local board schema stays at version 14 and no table, view or trigger of `schema.sql` changed. Migration
note, with the steps for a Linear board: [`docs/migration-v11-6.md`](docs/migration-v11-6.md).

### Added
- **The Linear backend and its config keys.** `backend: linear` with a `linear:` block in
  `.guild/config.yaml`. `linear.team` is required and comes only from that file. The other keys name the
  team statuses, the label families and the Project status `In Review`, and all have defaults
  (`skills/warehouse/references/linear.md`, section 0.1). A `linear:` block with no `backend:` line is a
  stop. A user of the local board or of Kumiai sees one more unsigned server in `/mcp`, and no tool of it
  is called there.
- **The tool split.** `orca linear` does everything it can (issues, sub-issues, relations, comments on
  an issue, statuses, labels that exist). The Linear MCP tools are used only for Projects, Initiatives,
  Documents, creating a label, and comments and status updates on a Project or an Initiative.
- **The hosted Linear MCP server in `.mcp.json`** (`https://mcp.linear.app/mcp`), next to `kumiai`.
- **`skills/warehouse/references/linear.md`**, the Linear tool guide: the config reader, the three tool
  prefixes, the error table, the status and priority tables, the Guild record, the comment and Document
  title grammars, and one recipe for each guild operation. Where Linear cannot hold a fact alone (an
  event feed, plan capabilities, library tags and links, project order and stamps, the roll-up, per-person
  facts) it names the one agreed way to close the gap. Linear is the record: the guild keeps no mirror
  and no local state file.
- **The helper script `skills/warehouse/scripts/linear_board.py`.** Linear has no views, triggers or
  checks, so the script reads the Linear rows on standard input and prints the ready, blocked, running
  and stuck plans, the project and goal lists, the brief facts, the roll-up moves (which the orchestrator
  applies), 77 breach checks and the dashboard rows. It makes no call and writes nothing. The rules the
  database enforced are reported as breaches, never refused.
- **The setup check `skills/warehouse/scripts/linear-setup-check.py`.** It decides what a session lacks
  (Orca, Linear in Orca, the Linear MCP server, the team, the team statuses, the Project status
  `In Review`) and prints the exact message for each. It makes no call.
- **The recipe check `skills/warehouse/scripts/linear-recipe-check.py`** and its tool list
  `linear-mcp-tools.json`. It checks each recipe of `linear.md` against `orca agent-context --json`, the
  tool list and the helper's parsers, and makes no call.
- **Check-in and shift on Linear.** The new page `skills/check-in/references/board-linear.md` has one
  section for each step of the check-in, with the same headings as `board-kumiai.md`, plus *Roll up the
  status* and *Move comments*. The check-in and shift skills and `dispatch-prompts.md` get a Linear branch
  next to the Kumiai one. A first check-in with no config asks which backend and, for Linear, which team.
- **The nine agents on Linear.** Each agent file has an "On Linear" paragraph next to "On Kumiai", and
  its `tools` line adds the Linear MCP tools it needs for the three prefixes (reads only for the builders
  and the reviewer). The librarian writes Linear Documents, and `best-practices/references/librarian.md`
  has an "On Linear" section. The check `evals/linear/agent_files_check.py` fails when a tool list or a
  paragraph drifts from `linear.md`.
- **The warehouse, new-goal, brief, dashboard and validate on Linear.** Step 0 of the warehouse accepts
  `backend: linear`. `new-goal` writes a goal (an Initiative), a project or a requirement with the Linear
  recipes. `brief` and `dashboard` read the rows, run the helper script and show the same page; the
  dashboard has a new converter, `skills/dashboard/scripts/dashboard-linear.py`. `validate` runs the
  helper script's breach checks read-only and says what Linear cannot check.
- **Human review on Linear, as the Linear Project status `In Review`.** A reviewed and documented
  project waits for its owner in that status, with no label. The workspace needs the status: in Linear,
  Settings, Projects, Project statuses, add 'In Review' in the In Progress group. Setup cannot read the
  Project statuses, so the first write that sets it stops with a clear message when it is missing. The
  owner marks the project done by setting Completed, or sends it back by setting In Progress and writing
  a Project comment that starts with `Send back:` followed by the reason. The guild never moves a
  project out of `In Review`. Seen once in a real run: a Project was moved to `In Review` and back in
  one team of a real workspace, on a closed list of objects that the owner can remove, and read back each
  time. The Project statuses Planned, Completed and Canceled were not
  tried.
- **`docs/expectations-linear.md`**, one assertion for every breach of the helper script, with a test
  that fails when the page and the script disagree.
- **The sandbox setup, the real-run report and the free Linear evals** in `evals/linear/`.
  `sandbox-setup.md` is the one written setup that writes to Linear, on a closed list of objects that
  the owner can remove, in one team of a real workspace. It ran once for real on 2026-12-10: `sandbox-report.md` lists every object it made, and
  `open-facts.md` lists what the run settled and what stayed open. The run corrected `linear.md`, the
  recipes and the mock fixtures. The free runner `evals/linear/check.sh` ran 15 checks and all 15 passed:
  1273 unit tests (662 on the helper script), 93 mocked integration tests against a stub `orca`, a life
  walk of one project (35 tests), the agent-file check, the recipe check, a static check of two new
  trigger cases (`evals/triggers/linear-check-in` and `linear-brief`), and guards (no end-to-end test,
  no network, one team). No test calls Linear or Orca.
- **`docs/migration-v11-6.md`**, the one page for the Linear backend: who needs to act, what a Linear
  user must have, how to start, what Linear cannot hold alone, the tool split, human review and what is
  not supported.

### Changed
- **The team is the owner's setting, per repository, and no shipped file names a real one.** The Linear team
  key (and the status and label names that differ from team to team) is read from the `linear:` block of
  `.guild/config.yaml`, as before. The shipped agent files, `linear.md`, the scripts, the fixtures, the tests and
  the evals now use the made-up example key `ENG`, or read the key from the config. The sandbox run reads its team
  from `sandbox-config.yaml`, or from a private copy named by `GUILD_SANDBOX_CONFIG`, and `check.sh --guards` fails
  when a file of the run holds a real id, a Linear address with a workspace name, or a home path.
- **The reopen for fixes writes the requirement before the project** (`linear.md` 4.12 and `board-linear.md`
  *Reopen for fixes*). A stop between the two writes used to leave an In Progress project whose requirements were all
  Done, and the next roll-up finished it again. It now leaves a Completed project that the roll-up does not touch and
  that the script reports as `project-done-requirement-not-done`. A test covers both half states.
- **Project and Initiative statuses are confirmed.** A second sandbox run set the Project to Planned, Completed,
  Canceled, In Progress and Backlog, and the Initiative to Proposed, Active, Completed, Canceled and Planned. No
  write was refused. `linear.md` 0.5 and the fixtures record the answers (no real id).
- The shared text now knows the third backend: Step 0 of the warehouse accepts `linear`, the check-in,
  shift, new-goal, brief, dashboard and validate skills, `dispatch-prompts.md` and the nine agent files
  name it next to Kumiai, `plugins/guild/README.md`, the root `README.md` and `docs/architecture.md`
  say what Linear needs and what changes there, and the plugin description and keywords name Linear,
  Orca and Kumiai. **No local or Kumiai flow changed:** `schema.sql`, `board-sql.md`, `board-kumiai.md`,
  `kumiai.md` (except its version number) and the local and Kumiai migration notes are as they were.

### Not included
- Every `orca linear` step ran only against a stub: Orca for Linear was not connected in the real run.
  The Linear Documents (the librarian's recipes), `get_user`, the size limit of a Project description
  and the label fallback for a workspace with no Initiatives were not tried for real. No real project has
  run on Linear end to end. The two Linear trigger cases and the other model-driven evals are paid and
  were not run.
- Open for the owner: whether a cancelled goal should also get the Initiative status Canceled (an
  Initiative has that status), and the review findings that stay open as issues on the board.

### Not supported
- Importing a local or Kumiai board into Linear.
- Moving a Linear board to a local board or to Kumiai.
- A guard that refuses a status move made by hand in Linear. The check reports it afterwards.
- A full event history. There are only the move comments and Linear's own activity.

## [11.5.0] - 2026-12-08

The plugin follows Kumiai contract 4.2.0: **cancelling work now closes the issues of the cancelled work.**
This is a minor release for the plugin and a schema change for the local board (version 13 to version
14, no table or column changes). **On Kumiai there is nothing to do.** On a local board, accept the
upgrade that check-in offers: it backs the board up to `.guild/guild.v13.db` first. A plugin at
11.4.x keeps working against a 4.2.0 server, and plugin 11.5.0 keeps the 11.4 behaviour against a
server below 4.2.0. `for-human-review` stays a Kumiai-only status. Migration note:
[`docs/migration-v11-5.md`](docs/migration-v11-5.md).

### Added
- **A cancel closes the issues of the cancelled work.** When a project, requirement or plan is
  cancelled (and so a goal, through its projects), every issue that is `open` or `in-progress` and
  names that work becomes `wontfix` in the same step. Each gets the ordinary `moved` event and then a
  `closed` event `{reason, from, via, by}`; the reason reads `<KEY> was cancelled: <reason>`. The
  `cancelled` event counts them (`cascaded.issues`). A done issue, a `wontfix` issue, an issue linked
  only by `fix_plan_id` to a cancelled plan and an issue on a done project stay as they are, and a
  reopen of cancelled work reopens no issue. On Kumiai this is the server's rule from contract 4.2.0
  (`cascade.issues` in the result of a cancel); on a local board it is schema 14.
- **Close an issue with a reason, and reopen it.** On Kumiai 4.2.0 or later the guild uses
  `close_issue` (a reason of 1 to 500 characters is required) and `reopen_issue`. A local board does
  the same with a `close` request row and a `reopen` request row, in the same words
  (`skills/check-in/references/board-sql.md` and `board-kumiai.md`, section *Close or reopen an issue*).
  A reopen is refused while the issue's own work is cancelled, naming the row. A plain move to
  `wontfix` still works and writes a `closed` event with no reason.
- **Local schema 14 and `upgrade-13-to-14.sh`.** The script works on a copy, verifies it, backs the
  board up to `.guild/guild.v13.db` (never overwritten), closes the issues already open on cancelled
  work (actor `upgrade`, each with a reason that names the cancelled row) and swaps the copy in only
  when every check holds. A shift runs it without asking. `schema-v13.sql` is now a frozen copy of
  the old schema, and `upgrade-12-to-13.sh` still ends at version 13.
- **`issue-open-on-cancelled-work`** in `docs/expectations.md` (G5, local and Kumiai 4.2.0), and two
  local-only G9 breaches (`closed-event-without-move`, `wontfix-move-without-closed`). The S4 rule
  lets a shift close an issue it finds open on cancelled work, with a reason. New fixtures: the
  `cancelled` fixture shows the closed issues, `cancel-faults` the breaches, `version-13` the old
  version. `guild:validate` knows them.
- **Evals.** `evals/board/issue-close-check.sh` (a cancel at each level, the reason, close and reopen
  by hand, the guards, the breach and the G9 and S4 rules) and Part C of `evals/board/upgrade-check.sh`
  (the 13 to 14 upgrade, its refusals, an interrupted and a killed run, a broken copy of the plugin, and the
  chains 12 to 14 and 11 to 14). All free, no model.

### Changed
- **The contract gate prints two facts.** `contract-gate.py` prints `accept <finish-as> <close-as>`.
  The first word is as before; the second is `close-issue` from contract 4.2 on and `update-issue`
  before. Pages that read the first word are unchanged, and a minor it cannot read takes the safe side.
- The counts of open issues (check-in, brief, dashboard, release, review lenses, the librarian) say
  they drop by the issues a cancel closed, and no fix plan is written for a `wontfix` issue.
- The brief, dashboard and new-goal skills run on a version 13 board and say in one line that
  `/guild:check-in` upgrades it to 14. They still stop on version 12 and below.
- `evals/board/kumiai-41-check.sh` is renamed `kumiai-42-check.sh` and extended: the 4.2 gate table
  with mutants of the comparison, the shared close and reopen words of the two pages, the new shift
  rule and the local schema 14.
- The plugin version is 11.5.0 in every place that carries it. 11.4.1 stays as history.

### Fixed
- Check-in (Step 1.4) and the shift preflight now find an issue filed on cancelled work, which stays
  open and which every list hides, and close it with a reason. A local board reads
  `v_issue_cancelled_row`; Kumiai 4.2.0 or later reads the breach `issue-open-on-cancelled-work` of
  `check_invariants`.
- A stale close or reopen request no longer stops a later cancel. On a local board, a refused close
  or reopen leaves its request row behind; the cancel of that issue's work used to abort with "close
  needs a reason". The close and reopen guards now step aside for the update a cancel makes, the
  issue reads as closed by the cancel, and the closing issue deletes any `close` or `reopen` row that
  names it.

### Importing a schema 14 board into Kumiai
A schema 14 board has the tables of schema 13. Kumiai 4.2.0 reads schema 12 and 13 files only, so send
the rows to `import_guild` with `schema_version` 13. The server closes the issues on cancelled work
during the import anyway, so the result is the same as an upgraded board (`issues_closed` says how
many).

## [11.4.1] - 2026-12-07

A patch release. It fixes ISSUE-009, which the review of 11.4.0 found. There is no behaviour change
besides this, no schema change (the local schema stays at version 13) and nothing to upgrade by hand.
A local board and a Kumiai 4.0.0 server are not affected: they have no refused finishing call.

### Fixed
- **A project the owner sent back now gets its docs refreshed.** In 11.4.0 the guild skipped the
  librarian whenever the docs of a project already existed and read back. After a Send back that was
  wrong: the old docs described the first round, and the fix round ended with no new documentation.
  The librarian is now skipped only when the project has at least one doc, every doc has an
  `updated_at` at or after the project's `reviewed_at`, and the three reads read back. Then the guild
  retries the finishing call once. In every other case the librarian runs. A project the owner sent
  back always gets the librarian in its fix round. The rule is written once, in
  `skills/check-in/references/board-kumiai.md` (*Close the documentation*); check-in Steps 1.3 and 6,
  the shift table and `kumiai.md` 4.14 point to it. `evals/board/kumiai-42-check.sh` checks the rule.
- The plugin version is 11.4.1 in every place that carries it. 11.4.0 stays as history.

## [11.4.0] - 2026-12-07

The plugin learns the project status `for-human-review` that Kumiai 4.1.0 adds. This is a minor,
additive release: nothing is breaking. On a Kumiai server with contract 4.1 or later, a reviewed and
documented project now waits for its owner. **On a local board, and on a Kumiai 4.0.0 server,
nothing changes: the guild finishes a project as `done`, as before.** There is no schema 14: the
local schema stays at version 13 and `schema.sql` is unchanged, because no table changed. A Kumiai
3.x server is still refused. Migration note: [`docs/migration-v11-4.md`](docs/migration-v11-4.md).

### Added
- **One-call finishing into `for-human-review`.** On contract 4.1 or later, after review and
  documentation, the guild makes one `update_project` call that sets `status: for-human-review`
  and stamps `documented_at` together. It adds `pull_request_url` only when the owner gave an address
  the server accepts: https, a host, no space or control character, no `@` in the host and at most
  500 characters. An address that fails any part is left out and reported, never corrected. If the
  server refuses the call, the guild reports it and writes nothing else.
- **A refused finishing call is retried without a new librarian.** A refusal leaves the project
  `done` and reviewed with `documented_at` empty. When its docs already exist and read back, the next
  session makes the finishing call once more and does not write the docs again. A second refusal is
  reported in the server's words, with no fallback to a plain `documented_at` stamp. *(The rule for "docs already exist" was too wide: it is replaced by a time rule in
  11.4.1, see above.)*
- **Waiting and sent-back projects.** A waiting project is frozen: the guild adds no plan, spawns
  no agent for it and never moves it. The owner clears it with Mark done or Send back (a reason is
  required); the guild does neither.
- **A named Send back step.** Check-in Step 1.3 finds a project the owner sent back (*Projects the
  owner sent back*; a shift runs it too). The rule uses event ids only: the project is `in-progress`
  and not reviewed, and its latest `sent-back` event is newer than its latest `moved` event. The
  payload of the `moved` event is not read. The guild files the reason once as one open issue and
  runs one fix round, then finishes the project again. At the round cap (two review rounds) the
  guild runs no third review: it hands every open issue and the reason to the owner and does not loop.
- **Reading the status.** `guild:brief`, `guild:dashboard`, the check-in and shift reports and
  `guild:validate` show "N for review", the projects that wait and since when, and the dependents
  that stay blocked. The dashboard reads two optional files and adds `for_review` fields last, so
  its output on a 4.0.0 server is byte for byte as in 11.3.0. `guild:validate` reports the Kumiai
  breach `for-human-review-unsound`. There is no local invariant for it.
- **`skills/warehouse/scripts/contract-gate.py`.** One script reads the contract from `whoami` and
  prints `accept for-human-review`, `accept done` or `refuse <message>`. Numbers are compared as
  numbers (4.10.0 is later than 4.1.0). Every skill that calls `whoami` uses it. It reads the whole
  `whoami` result on stdin (`--json -`), so a server-controlled contract string is never placed
  inside a double-quoted shell argument.
- **`evals/board/kumiai-42-check.sh`.** A free, offline check of the gate table, the dashboard on
  4.0.0 and 4.1 data, the plugin text, the unchanged local board (`schema.sql` and schema version 13)
  and one version in every place. It needs no model and no server.
- `kumiai.md` 3.5, the section on a project that waits for human review.

### Changed
- **The 4.x gate now records whether the server takes the status.** It still accepts contract 4.x
  and refuses 3.x, and it now also says how this session finishes a project (`finish-as`): 4.1 or
  later gives `for-human-review`; 4.0.0, or a minor that cannot be read, gives `done`. The answer of
  the first `whoami` holds for the whole session and is read from nothing else.
- `kumiai.md` 4.27 (importing a local board) follows the 4.1 contract: a Kumiai 4.1 or later server
  reads schema 13 files and the `auto_close` switch. A waiting project imports as the file has it,
  and `pull_request_url` is never imported.
- The summary line for projects that wait reads "waiting for human review: {n}" on every page that
  states it.
- The plugin version is 11.4.0 in every place that carries it. 11.3.0 stays as history where it
  names the version that introduced something.

### Not changed
- **A local `tursodb` board, and a Kumiai 4.0.0 server:** a reviewed and documented project is
  finished as `done`. `schema.sql`, the check-in scripts, `board-sql.md`, `brief.sql` and
  `dashboard.sql` are as in 11.3.0.
- Nothing needs upgrading. There is no schema step and no data step.

### Not run
- The model-driven evals (`evals/board/run.sh`, `evals/triggers/`, `evals/behaviour/`) and any
  `check_invariants` call against a real Kumiai 4.1 server need a live model or server. They were
  not run and are not claimed as passed. The offline checks passed: `schema-check.sh`,
  `upgrade-check.sh` and `kumiai-42-check.sh`.

## [11.3.0] - 2026-12-06

The plugin follows the Kumiai guild contract 4.0.0 and adds the `cancelled` status. The local board
goes from schema version 12 to 13 (the plugin version, 11.3.0, and the schema version, 13, differ on
purpose: the schema version moves only when the board's tables change). Migration note:
[`docs/migration-v11-3.md`](docs/migration-v11-3.md).

### Breaking
- **The plugin refuses a Kumiai 3.x server.** The gate accepts contract 4.x only. With an older
  server, use a 4.x server or stay on plugin 11.2.
- **A local board needs the schema 13 upgrade before use.** Check-in offers it (a shift runs it)
  and backs the board up to `.guild/guild.v12.db` first. `schema.sql` must not be applied to a
  version 12 board before the upgrade. A board at version 11 is upgraded by hand with
  `upgrade-11-to-12.sh`, then by check-in.
- **Dropped work is cancelled with a reason, not renamed.** The old habit of renaming it with a
  `[DROPPED]` prefix, or of leaving it open, is gone from every skill and agent.
- **Work dropped with the old `[DROPPED]` prefix is live work after the upgrade.** Cancel it with a
  reason and take the prefix off: see *After the upgrade: work dropped with `[DROPPED]`* in
  [`docs/migration-v11-3.md`](docs/migration-v11-3.md).
- **Goals close by themselves.** A goal is closed by the board when every project is done or
  cancelled, at least one is done and every done project is documented, unless the goal's
  `auto_close` is false (a standing goal). Before, only a person closed a goal.
- **A done project goes back to `in-progress` before fix plans run**, clearing `reviewed_by`,
  `reviewed_at` and `documented_at`, on both backends (a plan cannot start in a done project).

### Added
- **The `cancelled` status** on goal, project, requirement and plan, with a reason of 1 to 500
  characters kept in the `cancelled` event. Cancelling a project cancels what is below it that is not
  done. A live row under a cancelled parent is refused. Cancelled work is reopened (`open`, or
  `draft` for a project, which needs approval again). The reason crosses on a local board as
  `guild_state` key `cancel`, written just before the status move.
- **`goal.auto_close`** (1 by default). `guild:new-goal` asks whether a goal is a standing goal, and
  `v_goals_complete` lists every complete goal that is still open with its switch.
- The view `v_cancel_request` and the `cancelled` counts in the progress views (`projects_cancelled`,
  `requirements_cancelled`, `plans_cancelled`). The local `v_brief` has 27 facts (a new
  `work_cancelled`); Kumiai has 26.
- `guild:brief` and `guild:dashboard` show "N cancelled" beside their counts and the reason of the
  latest cancels, and say a complete goal that is still open waits for the owner.
- `skills/check-in/scripts/upgrade-12-to-13.sh` and `.sql`, and `schema-v12.sql` (the frozen version
  12 schema that the by-hand 11-to-12 script applies).
- `kumiai.md` 4.24 to 4.27: cancel with a reason, reopen, the goal switch, and how to import a
  local board. New expectations for cancelled work (G5, G9 and the `cancel-faults`, `cancelled` and
  `version-12` fixtures).

### Changed
- **Schema version 13.** The upgrade rebuilds `goal`, `project`, `requirement` and `plan`, writes no
  event, closes no goal, and records itself in `guild_state` key `upgrade-v13`. The "without" views
  and the issue views leave out cancelled work.
- **Kumiai contract 4.0.0.** The gate says 4.x. A `CONFLICT` can also be a deadlock to retry
  (SQLSTATE 40P01 and 40001). `claim_plan` is refused on a done project. `update_goal` on an open
  goal changes nothing, and an in-progress goal is never moved back to `open`. `check_invariants`
  runs the processes `check-in`, `shift`, `brief` and `dashboard`.
- `guild:check-in` and `guild:shift`: Step 7 offers every complete goal that is still open to the
  owner, whatever its `auto_close` says (the board closes a goal only when a project changes, so a goal
  complete before the upgrade, or one that was reopened, waits for a hand close). A shift never closes
  or cancels anything, and lists the work it thinks was dropped.
- The agents tell their members that cancelled work is not work to do. Only the orchestrator and
  the user cancel or reopen work.
- `import_guild` into Kumiai reads `schema_version` 12 files. See the import part of `kumiai.md`
  (4.27) and the migration note.
- A further project status is planned for a later Kumiai version. This plugin does not use it, and
  its status lists do not name it.

### Removed
- The `release` process of `guild:validate`, the expectation Q2, and the call
  `check_invariants {"process": "release"}` from `guild:release`. The Kumiai server no longer has
  them.
- The `[DROPPED]` renaming of dropped work, and the rule that a goal is never closed by the board.
- A search of the whole plugin found no other leftover of the QA discipline: only history,
  tests of its removal, and ordinary words (such as test coverage of Rust code).

### Migration
- **Local boards at schema 12.** Run `/guild:check-in` and choose the upgrade, or run
  `bash "<plugin>/skills/check-in/scripts/upgrade-12-to-13.sh"` from the project root. To go back:
  `mv .guild/guild.v12.db .guild/guild.db`, and install plugin 11.2.
- **Standing goals.** After the upgrade every goal has `auto_close` 1. Set it to 0 on each goal that
  must never close by itself (`board-sql.md`, *Standing goal*).
- **Kumiai.** Use a 4.x server. For the server owner: the importer reads `schema_version` 12 only
  and does not read `auto_close` (ISSUE-075 of the Kumiai guild), so every imported goal gets true,
  and it is not said what the exporter writes for a plugin schema 13 board. The plugin goal table has
  `auto_close` now, so the importer can read it.

---

## [11.2.0] - 2026-12-06

The QA discipline and all end-to-end test creation are removed. The local board goes from schema
version 11 to 12 (the plugin version, 11.2.0, and the schema version, 12, differ on purpose: the schema
version moves only when the board's tables change). Migration note:
[`docs/migration-v11-2.md`](docs/migration-v11-2.md).

**Kumiai.** 11.2.0 works with Kumiai 3.x only. Kumiai is now 4.0.0, so Kumiai boards need guild 11.3.0 (coming).

### Removed
- The agents `qa-strategist` and `qa-tester`, the skills `guild:qa`, `guild:qa-artifacts` and
  `guild:qa-mindset`, and their best-practices pages `qa-strategist.md` and `qa-tester.md`.
- The Playwright end-to-end guidance: `lib-playwright.md`, the "Playwright (E2E)" section of
  `svelte.md` and the advice to cover routes with Playwright. Vitest browser mode stays.
- The coverage panels of `guild:brief` and `guild:dashboard`, and the `coverage` and `coverage_due`
  inputs of `dashboard-kumiai.py`.
- The `e2e` capability, expectation Q1 and the `qa` process of `guild:validate`.
- The tables `coverage`, `inspection` and `inspection_coverage`, the view `v_coverage_due`, their
  two triggers, the `inspected` event verb, and the `qa` issue source.

### Changed
- **Schema version 12.** `v_brief` has 26 facts (`coverage_due` is gone and the rest are renumbered).
  A fresh board is created at version 12. `schema.sql` must not be applied to a version 11 board
  before the upgrade.
- The three developers have one line about end-to-end specs: if a change touches behaviour an
  existing end-to-end spec covers, run it and report a failure like any failing test. They never
  write a new one. The strategist is told no plan ever needs an end-to-end test. The test-writer
  writes unit and integration tests only.
- Expectations G1, G2, G3, G9 and G11 follow schema 12. G11 accepts exactly the gap in the event ids
  that the upgrade records in `guild_state` key `upgrade-v12` (`event_gap`), and no other gap.
  Section 8 is now only the release section (Q2). A new `upgrade-gap` fixture shows it.
- `guild:check-in` offers the upgrade on a version 11 board, `guild:shift` runs it and reports it,
  and `guild:new-goal`, `guild:brief` and `guild:dashboard` stop with a message that points to
  check-in. A board below 11 is still a fresh start.
- The evals: `evals/board/schema-check.sh` expects version 12 and checks that the testing tables,
  view and triggers are absent and that a `qa` issue is refused. New `evals/board/upgrade-check.sh`
  with the frozen `evals/board/schema-v11.sql`.
- `check-in` writes `guild.v*` into `.guild/.gitignore` for new boards, and the upgrade adds it to an
  existing one, so the backup stays out of git.

### Fixed
- A shift no longer stops as dirty because of the upgrade's one `.gitignore` line. After the upgrade
  adds `guild.v*` to `.guild/.gitignore`, a shift that ended without a commit left that file changed,
  and the next shift stopped with reason `operator`. Now `guild:shift` and expectations section 5 share
  one exact command that counts only added `guild.v*` lines in that file as clean, the upgrade script
  prints one line when it changes the file, and `git show` (read only) joined the shift's allowed git
  commands (#41). Known gap: a CRLF checkout (`core.autocrlf=true`) still stops a shift. It fails safe.

### Migration
- **Local boards at schema 11.** Run `/guild:check-in` and choose **Upgrade to version 12**, or run
  `bash "<plugin>/skills/check-in/scripts/upgrade-11-to-12.sh"` from the project root. It backs the
  board up to `.guild/guild.v11.db` (never overwritten), keeps every `qa` issue as a `discovered`
  issue whose body starts with `Found by a QA pass. `, removes the testing tables and their events,
  and can be run again. To go back: `mv .guild/guild.v11.db .guild/guild.db`. A board below version 11
  is still a fresh start.
- **Kumiai boards (server contract 3.x) need nothing.** The Kumiai server (contract 3.0.0) is not
  changed and the contract gate stays 3.x. Kumiai is now 4.0.0, which 11.2.0 does not support: those
  boards need guild 11.3.0 (coming). The plugin no longer uses the Kumiai tools `upsert_coverage`, `create_inspection`,
  `update_inspection` and `set_inspection_verdict`, nor the view `v_coverage_due`, and files no
  issue with source `qa`. `import_guild` into Kumiai needs a schema version 11 file until the Kumiai
  server follows, so a local version 12 board cannot be imported as it is.

---

## [11.1.0] - 2026-12-05

The Kumiai backend returns, on top of version 11. `backend: kumiai` now runs every v11 skill against
the Kumiai MCP server (contract 3.0.0) instead of the local tursodb board. `backend: local` is
unchanged.

### Added
- **`backend: kumiai`** for guild 11. Check-in, shift, brief, dashboard, new-goal, release, qa,
  review-lenses and comprehensive-review each get a Kumiai path; the warehouse skill routes to it.
- `skills/warehouse/references/kumiai.md`, rewritten for schema 11 and contract 3.0.0: the tool
  prefixes, the workspace rule, the version check (`whoami`, contract 3.x), status words, errors
  and one recipe per v11 step. New tools `propose_project`, `approve_project` and `stop_project`;
  builders call `claim_plan`, `log_plan` and `finish_plan` themselves.
- `skills/check-in/references/board-kumiai.md`: every board write and read of check-in and shift as
  a tool call, under the same headings as `board-sql.md`.
- A Kumiai header and a tool table in `skills/check-in/references/dispatch-prompts.md`, and an
  "On Kumiai" block in each agent. The agents that touch the board get the three Kumiai tool
  prefixes in their `tools`.
- `.mcp.json` ships the `kumiai` server, so signing in with `/mcp` is enough.
- `skills/dashboard/scripts/dashboard-kumiai.py` prints the same keys as `dashboard.sql`.

### Changed
- `backend: kumiai` no longer stops check-in, shift, brief, dashboard, new-goal, release or qa.
- A Kumiai workspace of guild 10 is not converted: start a new workspace, or `import_guild` a
  version 11 file into an empty one. Contract 3.x is required; 2.x and 1.x are refused.

---

## [11.0.0] - 2026-12-05

A breaking redesign. No backward compatibility with version 10 or earlier. Migration note:
[`docs/migration-v11.md`](docs/migration-v11.md).

### Changed (BREAKING)
- **One approval per project.** `project.status` is now `draft`, `proposed`, `approved`,
  `in-progress`, `done`, with `approved_by` and `approved_at`. Plans have no approval.
- **One agent builds the whole project by default.** `project.shape` records `single`,
  `parallel` (plans with separate files and no dependency, at most four builders) or `workflow`
  (more than 12 plans or 4 capability groups, only after the user agrees).
- **Builders move the status of their own plans**, may change how they build inside a requirement,
  and stop the run only when a requirement is wrong: they file an `issue` with
  `source = 'requirement'`, running plans return to `open`, the project returns to `proposed`.
- **Review by a fresh reviewer who built nothing.** `guild:reviewer` is now Sonnet and reads the
  whole project through six lenses (one reviewer per lens only for a large project).
  `project.reviewed_by` is refused when it names a builder. One round of fix plans, with no new
  approval, then one more review.
- `developer-rust` (added in 10.1.0) now follows the same build procedure as `developer`: it moves its own plans, writes tests as part of every plan and can stop on a wrong requirement.
- The project manager sizes projects for one agent and splits one that would pass about half of a
  1M-token context. The strategist plans a whole project in one pass.
- Shift: may approve a project under rules, never one that came back from a stop. Budget is in
  projects (default 3) and minutes (default 120). One commit per built project.
- Schema 11, a fresh start: archive a version 10 board as `guild.v10.db`.

### Added
- `v_projects_to_propose`, `v_projects_proposed`, `v_projects_ready`, `v_issues_without_fix`,
  `v_plans_without_capabilities`, `v_review_conflicts`, `v_plans_out_of_turn`.
- Triggers that refuse a plan starting in an unapproved project and a self-review.
- `evals/board/schema-check.sh`: a free check of every rule on a scratch board.
- `docs/migration-v11.md`.

### Removed
- `plan.approval`, `approved_by`, `approved_at`, `plan.agent`, `plan_capability.required`, plan kind
  `test`, `project.isolation`, `project.worktree_path`, `goal_dependency`,
  `requirement_dependency`, `v_plans_pending_approval`.
- `guild:domain-software` and `domain:` in the config.
- `docs/v5-design.md`, `migrations/006` to `009`, the warehouse `templates/`, and the version 9
  `docs/expectations.md`, rewritten for version 11.
- The Kumiai backend is **not part of 11.0**. `backend: kumiai` stops check-in. It returns in 11.1.

## [10.1.0] - 2026-12-04

### Added
- **Svelte migration and library pages in `guild:best-practices`.** `references/svelte-migrations.md`
  shows before and after code for each deprecated pattern (Svelte 4 → 5, SvelteKit 2 → 3, the
  codemods, behaviour changes with no compile error). Nine `references/lib-*.md` pages cover
  shadcn-svelte, Bits UI, Tailwind CSS 4, Superforms, TanStack Query (v6), Drizzle ORM, Better Auth,
  Vitest (5.x) and Playwright, each checked against the library's current docs and version and
  citing its sources. `developer-svelte` reads the page for any of these libraries the project
  uses. The skill is now 1.4.0; `svelte-core`, `svelte-advanced`, `svelte-build-deploy` and
  `svelte-env-vars-check` get patch bumps for their new version lines.
- **`guild:best-practices`** — a router skill for best-practice references, loaded when the user
  asks for best or good practices, or what and why, for an area it covers. References:
  `references/testing.md` (stack-agnostic unit and integration tests — what to test, structure, the
  test-double boundary, data and isolation, suite speed, determinism, a finish checklist),
  `references/svelte.md` (Svelte 5 / SvelteKit 3 state, performance, accessibility, SEO,
  TypeScript, testing, error handling) and `references/svelte-deprecations.md`, plus one page per
  agent. Defers to `guild:qa` for e2e passes.

- **`developer-rust` agent: a senior Rust developer.** Builds backend services, command-line
  tools and internal tooling; never frontend, including WebAssembly user interfaces for the
  browser. Declares `implement`, `backend`, `rust` and `test-authoring`, so plans that prefer
  `rust` route to it while plain backend plans still go to `developer`. Writes its own unit
  tests, integration tests and benchmarks, and forbids `unsafe` code. Its craft lives in
  `best-practices/references/developer-rust.md`, like the other agents.
- **Six Rust reference skills, loaded on demand:** `rust-core`, `rust-async`, `rust-backend`,
  `rust-cli`, `rust-testing` and `rust-observability`. Unlike the Svelte skills they are not
  pre-loaded: the agent loads each one only when the plan touches its topic.
- **`guild:best-practices` gains Rust references:** `references/rust.md` (with a senior review
  checklist) and its sibling `rust-*.md` pages, including `rust-deprecations.md`. The skill is
  now 1.5.0.
- The strategist's capability table and `guild:domain-software` route Rust work with the
  `rust` preferred word.

### Changed
- **Svelte references refreshed to Svelte 5.60.2, SvelteKit 3.5.0 and Vite 8.4.1 (checked 2026-12-04).**
  Version lines in `developer-svelte` and the `svelte-*` skills, `references/svelte.md` and
  `svelte-build-deploy/references/adapters.md` now state the current releases and a new fact:
  SvelteKit 3 supports TypeScript `^6.0.0 || ^7.1.0`, so **TypeScript 7.0 is not supported**. The
  adapters page follows adapter-cloudflare 9 (Workers only: Pages, `fallback` and `routes` are
  gone; new `worker` option), adapter-auto 9 (builds for Workers), adapter-node 6.0.6 (`ORIGIN` is
  read again when `paths.origin` is unset), adapter-netlify 7.1 (`nodeVersion`), adapter-vercel 7.0.5
  and adapter-bun 1.0.3. `references/svelte.md` also covers the `experimental.customRenderer` flag
  (5.59), the async `getAbortSignal()` rule (5.58.1) and `{@debug}` being deprecated (5.60.1), and its
  Vitest example now awaits `render`, as Vitest 5 requires. `references/svelte-deprecations.md` gains
  the `{@debug}` row, the Kit 3 behaviour changes that give no compile error, the Cloudflare and
  adapter-auto changes, and resolves the `ORIGIN` question that was listed as unconfirmed.
  Every refreshed page ends with a Sources list.
- **Agent practices moved out of the agent files.** Nine agents (`developer`, `developer-svelte`,
  `librarian`, `project-manager`, `qa-strategist`, `qa-tester`, `researcher`, `strategist` and
  `test-writer`) carried their craft inline: the implementation principles, the test-design rules,
  the research method, the interview technique, the document-kind test, the plan-splitting rule.
  That text now lives in `skills/best-practices/references/<agent>.md`, and each agent file has a
  `Best Practices` section naming its page by `${CLAUDE_PLUGIN_ROOT}` path plus a pointer at each
  place the text used to be. Board mechanics (SQL, reporting, relay protocols, the `files` rule,
  `Do not`) stay in the agent files. The `reviewer` agent has no page: its procedure is
  `guild:review-lenses`.
  The two QA pages defer to `guild:qa-mindset` for the pillars, hybrid oracle and what-if catalog
  instead of repeating them, and the `test-writer` page defers to `testing.md` on test doubles.
- **`guild:svelte-best-practices` is now `guild:best-practices` → `references/svelte.md`.** The
  v2.0.0 content moved unchanged, minus its frontmatter; the skill name no longer exists. The
  deprecations log moved with it, from `svelte-best-practices/references/deprecations.md` to
  `best-practices/references/svelte-deprecations.md`, and `svelte-core`, `svelte-advanced`,
  `svelte-build-deploy` and `svelte-env-vars-check` link to the new path. `developer-svelte`
  preloads `guild:best-practices` in its place and reads the Svelte reference before writing code.

---

## [10.0.0] - 2026-11-19

### Changed (BREAKING)
- **Schema v10: plans are the unit of work.** The hierarchy is goal → project → requirement →
  plan, with status open / in-progress / done at every level and a separate plan `approval`
  (pending / approved / rejected). Tasks, `task_capability` and the execution graph
  (`graph_node`, `graph_edge`, gates) are removed. A requirement can have several plans; tests are
  their own `test` plans that depend on the build plan.
- **Capabilities sit on the plan** (`plan_capability`, required or preferred). `roster.py` matches
  them against the agents' `capabilities:` frontmatter to pick who runs the plan.
- **Failures and findings are issues.** A failed plan files an `execution` issue and stays
  in-progress (there is no failed status); out-of-scope finds are `discovered` issues. Open issues
  get fix plans, which still need approval.
- **Check-in rewritten:** approvals first (Approve / Deny / Review, where Review sends the plan
  back to the strategist with the user's feedback), then missing projects, requirements and plans
  are filled in parallel, then ready plans run until done. The user approves every plan.
- **Shift rewritten:** the orchestrator approves plans on its own, writes at most one fix plan
  per issue, commits on a `guild/shift-*` branch, never asks the user, and records its start and
  end on the board.
- **A finished project is reviewed, then documented** — the review files issues and never fixes;
  the librarian writes tagged docs linked in a doc-to-doc graph.
- **One reviewer agent.** `reviewer-architecture`, `reviewer-business-logic`,
  `reviewer-edge-case`, `reviewer-security` and `product-reviewer` become `agents/reviewer.md`
  (Haiku, read only), which preloads the new `skills/review-lenses/` skill. The orchestrator
  spawns one per lens and slice — requirements, business-logic, edge-cases and security per slice;
  architecture and audit per project; at most four slices — then merges duplicate findings and
  files them. The audit lens runs only the project's own checks. `comprehensive-review` uses the
  same reviewers for an on-demand review.
- **Removed:** `skills/new-requirement/`, `agents/test-planner.md`, and the old check-in
  references (task lifecycle, workflow compilation, state format, edge cases).
- **No migration.** A v9 board is not converted; v10 starts a fresh `.guild/guild.db`.

### Added
- **`skills/new-goal/`** — start a goal outside a check-in; check-in also starts one on an empty
  board.
- **`evals/`** — trigger cases and a planted-bug review case for `claude plugin eval`, and
  `evals/board/`, a `claude -p` harness that checks check-in approvals, plan execution and shifts
  against a seeded board. Every scenario passed 3 of 3 runs.

### Fixed
- **`roster.py` finds the plugin's own agents** when `CLAUDE_PLUGIN_ROOT` is unset, which it is
  inside Bash. Before, no plan could be matched to a guild agent.

### Known gaps
- The `warehouse`, `brief`, `dashboard`, `validate`, `domain-software` and QA skills, and the
  plugin README, still describe the v9 board.

---

## [9.5.0] - 2026-11-16

### Changed
- **The Svelte developer targets SvelteKit 3 and Svelte 5.57.** SvelteKit 3.0 shipped on 2026-10-01
  (latest 3.2.0); Svelte is at 5.57.3 and Svelte 6 is not released. `agents/developer-svelte.md`
  and the `svelte-core`, `svelte-advanced`, `svelte-best-practices`, `svelte-build-deploy` (with
  `references/adapters.md`) and `svelte-env-vars-check` skills were rewritten from the official
  docs, changelogs and npm, and each claim re-checked against them.
- **Every Svelte file starts with "Supported versions".** It names the targets, tells the agent to
  read `package.json` first and keep an older project's patterns (SvelteKit 2 stays on
  `svelte.config.js`, `$lib` and `$env/*`), and says nothing is upgraded and `sv migrate` is not
  run unless the task asks.
- **SvelteKit 3 is taught:** config in `sveltekit({...})` in `vite.config`, `#lib` with file
  extensions, `src/env.ts` with `defineEnvVars` and `$app/env/*`, `src/params.ts` with
  `defineParams`, `$app/state`, `refreshAll`, shallow `goto`, `snapshot()`, `error(status,
  message, props)`, external `redirect` with `{ external: true }`, `Response.json`, `handleError`
  receiving every error, the wider server-only rules, and the current adapters (new Bun adapter;
  Vercel edge runtime and Cloudflare `platform.env` removed).
- **Newer Svelte 5 features, each tagged with its version:** `createContext`, `{const}` / `{let}`
  declaration tags, class objects and arrays, `{@attach}` and `fromAction`, writable `$derived`,
  `$props.id()`, `Spring` / `Tween`, `$state.eager`.
- **Experimental features name their flag** (`compilerOptions.experimental.async`,
  `experimental.remoteFunctions` — which also needs the async flag — and
  `experimental.forkPreloads`) and are used only when the project already enables them.
- **`developer-svelte` validates more:** `sv check`, the official Svelte autofixer when available,
  and a scan for SvelteKit 2 leftovers on SvelteKit 3 projects.
- **`domain-software` routes the new SvelteKit 3 files** (`*.remote.*`, `vite.config.*`,
  `src/env.ts`, `src/params.ts`) to `developer-svelte`.

### Added
- **`skills/svelte-best-practices/references/deprecations.md`** — one log of every deprecated,
  removed and legacy Svelte and SvelteKit API: status, the version it changed in, the replacement,
  and the codemod task or compiler warning. It replaces the two partial old-to-new tables in
  `svelte-best-practices` and `svelte-build-deploy`. `developer-svelte` reads it before touching
  existing Svelte code, checks its own code against it, and records any deprecated call it leaves
  in place in its work log.

### Fixed
- Wrong advice in the old skills: remote functions need two flags, not one; `runtime: 'edge'` on
  Vercel; Cloudflare bindings from `platform.env`; `onNavigate` in `hooks.client.ts`; "don't
  reassign `$derived`"; the `$inspect(...).with` signature; global CSS `prefers-reduced-motion`
  stopping Svelte transitions.

---

## [9.4.0] - 2026-10-18

### Added
- **A second backend: Kumiai.** `backend: kumiai` in `.guild/config.yaml`, with `kumiai: {url,
  workspace}`, puts the board in a Kumiai workspace served as typed MCP tools by a server named
  `kumiai`, against `kumiaikata/docs/guild-contract.md` 1.0.0 — the whole warehouse, every view and
  the event feed, so a team reads the same board in the Kumiai UI. **`backend` absent means
  `local`**, and the local path is unchanged: every SQL block in every skill and agent stays as it
  was.
- **`skills/warehouse/references/kumiai.md`** — the kumiai-mode rules (workspace and actor on every
  call, server-generated keys, plain-JSON text so no hex, one call = one transaction, `read_view`
  for every `v_*` view, operator filters and paging, `expect_status` as the status guard, patch
  semantics, the error codes) and an operation map that mirrors `queries.md` section for section
  with a worked call for each, ending with a short list of known limits.
- **`guild:warehouse` reads the backend first.** Every board-touching skill and agent keeps its SQL
  as the local path and carries a compact pointer to the matching `kumiai.md` section.
- **First check-in asks which backend.** For `kumiai` it checks the server is connected (and gives
  the `claude mcp add --scope project` line when it is not), refuses a contract major version
  other than 1 via `whoami`, lets the user pick or create a workspace, and writes the config. No
  `schema.sql` is applied — Kumiai owns the schema.
- **Dispatch prompts name the backend**, and a subagent with no `mcp__kumiai__*` tool reports
  failed rather than falling back to `tursodb`.
- **`skills/dashboard/scripts/dashboard-kumiai.py`** assembles the dashboard's data island from
  tool rows with exactly `dashboard.sql`'s keys and field names, escaping `<`, `>` and `&`, so the
  page is identical on both backends.
- **`guild:validate` on kumiai calls `check_invariants`** (scoped to a requirement where a section
  is per-requirement) — `docs/expectations.md` runs server-side, release §9.a uses the
  `fingerprint` tool, and the dashboard and git assertions stay local, as do fixtures.

### Changed
- **Every board-touching agent grants `mcp__kumiai__*` in `tools:`**, and every skill that already
  pre-approved `Bash(tursodb *)` pre-approves `mcp__kumiai__*` beside it. Skills with no
  `allowed-tools:` line still have none, so local-mode permission prompts are unchanged. The grant
  is inert until a server named exactly `kumiai` is connected.
- **The server is not shipped in the plugin's `.mcp.json`.** A bundled OAuth server would prompt
  every local-mode user to authenticate; the user adds it per project instead. README → *Backends*.
- **Only the orchestrator changes a status — every status, no exceptions.** A member (strategist,
  qa-tester, librarian, …) reports the outcome in its final message and the skill that spawned it
  makes the move as `orchestrator`: the strategist reports `plan PLAN-NNN written`, each
  assurance skip (`skip REQ-NNN/<node>`) and each `doc <new> supersedes <old>`, and
  `guild:new-requirement` marks the plan `done`, skips the nodes and supersedes the docs; a
  qa-tester reports `BUG-NNN re-verified fixed` and `guild:check-in` / `guild:shift` / `guild:qa`
  closes the bug (and links a fix ticket / moves the bug to `fixing` when filing the fix); the
  librarian writes the new page and reports the supersession, and the orchestrator adds the
  `supersedes` edge and moves the old doc to `superseded` together. Members still write content
  rows (docs, bugs, findings, work logs, edges). `docs/expectations.md` §7 C.b
  (`status-moved-by-non-orchestrator`) is unscoped again — it reports a member's move on any
  subject, `plan`, `bug` and `doc` included. On Kumiai, `supersede_doc` accepts `new: {slug}` alone
  for the orchestrator's half.
- **The QA carrier requirement is created `todo`, then moved to `in-progress`**, so it has a
  `moved` event (G7 `no-moved-event`) instead of being born at its end state.
- **`guild:shift` §2.6 counts `node-moved` events for graph nodes** — the verb `trg_node_moved`
  writes — not `moved`, which only tickets and the direction carry.
- No schema change and no migration. **The Kumiai path has not been run against a live server.**

## [9.3.0] - 2026-10-07

### Changed
- **Testing and review are decided per piece of work, not assumed.** The strategist has a new
  **Step 3.7**: for each producing ticket it answers *can running something catch a defect here?*
  (`tests`, `checks` or `none`) and *would a second reader catch something the author could not?*
  (`full`, `focused` on named lenses, or `none`), and records the answer on the record. A run
  that wrote a research article is the case that prompted it: the template forced a test plan of
  22 checks and zero tests, an empty `test-write` anchor, and four code reviewers who returned zero
  findings.
- **A step the assessment rules out is `skipped`, never deleted.** `test-plan`, `test-write` and
  the four `review.*` nodes are kept in the graph with their edges and marked `skipped`, each with
  a `graph_deviation` row stating why. `done` and `skipped` both already counted as finished, so
  successors become ready with no edge rewritten and the node, edge and gate counts do not change.
  A skipped step gets no ticket. Verified against tursodb 0.7.2.
- **`review` is no longer a required node.** The required set is now `gate-plan`, `implement`,
  `gate-repairs` and `document`. Work that is security-relevant, touches stored or personal data,
  is hard to undo, or that the requirement asks to have reviewed is never skipped
  (`agents/references/strategist-assurance.md`).
- **The plan and every ticket brief carry an `## Assurance` section**, so the guild master reads
  what will and will not be tested and reviewed at `gate-plan`, and can change it before approving
  (`new-requirement` presents it and offers "approve, but change the assurance").
- **Domain profiles gain a sixth slot** — what needs tests and what needs review.
  `domain-software` answers it with a table by kind of deliverable. The profile is per project but
  the work is not, so a software project's article is decided as an article.
- **`test-planner` and the reviewers work only on the tickets that asked for them**, and a plan of
  checks only, with zero test-writer tickets, is now a stated, legitimate outcome.
- **`check-in` closes an anchor with no tickets as `skipped`**, and presents `gate-repairs` as a
  one-line confirmation when nothing was collected.

### Added
- **G8 `skipped-assurance-step-no-deviation`** — a skipped `test-plan`, `test-write` or `review`
  node with no `drop-node` or `reshape` deviation for its key. Verified to stay quiet with a reason
  recorded and to fire without one.

## [9.2.0] - 2026-09-20

### Removed
- **`guild:discuss` is gone.** It duplicated `new-requirement`'s interview, and its "Plan
  immediately" path spawned the strategist directly with a locally-generated requirement document
  rather than a board row — bypassing the requirement `strategist.md` expects to already exist
  (`SELECT body FROM requirement WHERE id='REQ-NNN'`, with the id already in its dispatch prompt).
  No other skill invoked it. Removed the skill and its catalog entries from both READMEs and
  `docs/architecture.md`'s file tree. `new-requirement` already does everything this did, correctly,
  so nothing replaces it.

### Changed
- **`new-requirement` interviews sequentially, not concurrently.** The project-manager and the
  strategist no longer run as a live 3-way with cross-talk; the project-manager interviews you to
  a finished requirement first, and the strategist plans from that requirement once it exists. The
  experimental team-mode interview scaffolding this replaced is gone. `README.md` and
  `docs/expectations.md` now describe the interview as sequential.
- **Fifteen agent files and nine skills load their playbooks on demand instead of upfront.**
  Shared and procedural content moved out of the agent definitions into `agents/references/`
  (`reviewer-shared`, `strategist-templates`, `strategist-graph-deviations`,
  `strategist-recruiting`, `project-manager-bugfix-tickets`), and out of `check-in`,
  `new-requirement`, `brief`, `dashboard`, `qa`, `qa-artifacts`, `shift`, `create-workflow` and
  `svelte-build-deploy` into per-skill `references/` and `scripts/` directories — `brief`'s and
  `dashboard`'s SQL now live in `scripts/*.sql` rather than inline in the skill body. Each file
  loads its own playbook up front and pulls in procedure detail only when it is needed; no skill
  or agent's observable behavior changes.

### Fixed
- **`comprehensive-review` under-reported its own findings.** The skill launches and describes
  five review agents (`product-reviewer`, `reviewer-business-logic`, `reviewer-edge-case`,
  `reviewer-architecture`, `reviewer-security`), but its two worked examples and
  `references/review-interpretation.md`'s closing summary still described four — the
  PR-readiness example even filed a CSRF finding under the edge-case reviewer's report instead of
  the security reviewer's. Both examples now carry a distinct Security Reviewer report and a
  matching Security row in the Review Dimensions Summary, the reference guide says "five
  perspectives," and `SKILL.md` no longer calls agent dispatch "the Task tool" (it's the `Agent`
  tool).

### Why this is a minor and not a major

Removing `guild:discuss` drops a public skill, but every board effect it produced — a requirement
row, a plan and downstream tickets — is exactly what `new-requirement` produces, and nothing
pinned a ticket, a migration or a schema object to `guild:discuss` the way v9.0.0's roster rename
did. The same reasoning that kept `guild:clear-board`'s removal (v8.1.0) a minor applies here:
no schema change, no action required of an existing board, and a documented equivalent path.

### Migration
**None.** `schema.sql` is unchanged and `schema_version` stays at **9** — a v9.0 board is already
a v9.2.0 board. What changed is which skills ship, how agents and skills load their own
documentation, and `new-requirement`'s interview mechanics.

---

## [9.1.1] - 2026-09-13

### Removed
- **`.guild/reviews/REQ-NNN.md`, the per-requirement review record.** `check-in` and `shift` wrote
  a dated markdown mirror of `v_open_findings` / `v_open_bugs` / `v_failed_tasks` at every
  `gate-repairs` gate. That data already lives in `review_finding`, `bug` and `work_log` rows;
  the gate decision is still gathered and presented exactly as before, only the disk copy is gone.
- **The per-requirement release snapshot**, `.guild/releases/{version}/REQ-NNN.md` and
  `RELEASE.md`, rendered by `guild:release` from the board at release time (and which copied the
  review record above into `REQ-NNN.review.md`). A release now only stamps `CHANGELOG.md` and
  records `guild_state['release:<version>']` — plans, tasks, work logs, findings and bugs stay on
  the board, which is the durable copy.

### Why
Both files were a second, disk-only answer to a question the database already answers, and a
review round or a release could drift from the board the moment someone hand-edited the markdown.
`guild.db` is the board; nothing needs a prose mirror to be auditable.

## [9.1.0] - 2026-09-08

### Changed
- **`architecture` splits into `planning` and `software-architecture`.** One word was doing two
  unrelated jobs. `strategist` now declares **`planning, software-architecture`** and
  `reviewer-architecture` declares **`review, software-architecture`**. The reviewer really does
  read software architecture, so the longer word is simply honest. The strategist needed the
  neutral one: 9.0.0 made it domain-driven — it loads a profile and its method knows nothing about
  code — and an agent declaring only a software capability cannot be matched from another domain.
  It keeps `software-architecture` alongside, because covering software architecture is true of it
  today.
- **`planning` completes a naming scheme the roster already had.** `test-planner` declares
  `test-planning` and `qa-strategist` declares `qa-planning`; the strategist was the one planner
  not following the pattern. A second domain adds its planner beside these rather than competing
  with `architecture`.

### Why this is a minor and not a major

**No ticket this plugin generates has ever required `architecture`.** The strategist and the
project-manager are spawned directly by `guild:new-requirement`, never dispatched through a
capability match, so their declared words are labels rather than routing keys — a real six-day,
94-ticket board demanded only `implement`, `backend`, `frontend`, `test-authoring`, `document`,
`review`, `test-planning` and `e2e`. Nothing on a board the guild built can be stranded by this.

The one board that could be is one where somebody hand-wrote a ticket requiring the old word:

```bash
printf "SELECT task_id, capability FROM task_capability WHERE capability = 'architecture';\n" \
  | tursodb -q -m list .guild/guild.db      # expect no rows
```

A row there means that ticket now matches nobody and goes `blocked` at dispatch, loudly, naming
the word. Relabel it `software-architecture` or `planning` as appropriate.

### Note
- **`requirements` is unchanged and still shared** by `project-manager` and `product-reviewer`.
  It is not a software word, so the argument above does not reach it.
- The 9.0.0 entry below says the capability words were unchanged and calls this an open question.
  That was true when it was written, and it stays as written.

---

## [9.0.0] - 2026-09-08

### Changed (BREAKING)
- **`product-owner` is now `project-manager`; `architect` is now `strategist`.** The roles are
  unchanged — the names were. "Product owner" and "architect" are software job titles, and the
  guild is meant to be a tool for assembling a team for any purpose, not a coding tool with a
  coding team in it. `project-manager` and `strategist` name what the roles actually do —
  gather what is wanted, and decide how the work is shaped — in words a marketing or strategy
  team would also recognise.
- **`subagent_type` changed with them**: `guild:product-owner` → `guild:project-manager`,
  `guild:architect` → `guild:strategist`. Any project pinning a ticket to `agent = 'architect'`
  or `'product-owner'` must repin it; nothing migrates a pin, and an unknown pin dispatches
  nobody. `SELECT id, agent FROM task WHERE agent IN ('architect','product-owner')` is the check.
- **Capability words are UNCHANGED** — `strategist` still declares `architecture` and
  `project-manager` still declares `requirements`. Renaming those would strand every
  `task_capability` row on every live board, and the capability vocabulary is a separate
  question from the roster's names. It is still an open one: `architecture` is a software word
  for what is really "how the work is shaped".

### Added
- **`skills/domain-software/` — the strategist's domain is now a profile it loads.** The
  strategist carried its method and its domain in one file, and the domain half was what made it
  a *software* planner rather than a planner. That half now lives in a skill answering five
  slots: what surveying the current state means, what two concurrent tickets contend for, which
  capabilities the work routes to, and what sections a plan and a ticket carry. `software`
  answers them with the codebase, file paths, `implement,backend` and friends, `## Codebase
  Analysis` and `## Files to Touch` — the same text as before, moved rather than rewritten.
- **`domain:` in `.guild/config.yaml`**, naming the profile. Absent means `software`, so every
  existing project is unaffected and no migration is needed. Another domain is a second
  `skills/domain-<name>/SKILL.md` and one line of config; the profile page carries a worked
  marketing example.

### Changed
- **The strategist's software knowledge moves into the profile — most of it.** Step 2 keeps the
  guild's own library and decision log (domain-free) and defers the rest to Slot 1. Step 3's
  disjointness rule now says "resources", with the profile saying what a resource is. Step 3.5
  keeps the capability *mechanism* and defers the routing table. The plan and ticket templates
  keep the sections every domain shares and mark where the profile's go.

  **Measured honestly, because the first number written here was wrong.** Counting concrete
  software specifics — `package.json`, `src/routes`, `svelte.config`, "Files to Touch" and the
  like — there were 64. Fifty-one now live in `skills/domain-software/`; **27 remain in the agent**
  as illustrative examples that make the capability match concrete. As a share of prose the file
  barely moved, 15% to 13%, because that counts mentions rather than swappable definitions. So the
  definitions are in one replaceable file and the agent still *reads* as software — and those 27
  are exactly what a second domain profile would expose.
- **`task.files` is documented as an opaque JSON array**, which it always was — it carries
  `CHECK (json_valid(files))` and no view in the schema parses it. A non-software domain puts its
  own resource handles in the same column and gets correct batching, a correct `implement`
  fan-out and a correct G9 audit with no schema change. The column keeps its misleading name for
  now; renaming it is a migration that buys nothing until a second domain exists.

### Fixed
- **Disambiguated `strategist` from `qa-strategist`.** The QA discipline already had a
  `qa-strategist`, and its documents referred to it in prose as "the strategist". With a
  top-level `strategist` now existing, those readings were ambiguous, so every bare mention in
  `skills/qa/`, `skills/qa-artifacts/`, `agents/qa-tester.md`, `agents/qa-strategist.md` and
  `templates/maintenance.md` is now written `qa-strategist` in full.

### Upgrading from 8.1.2

Nothing in the database changes — schema version stays 9 and there is no migration. Two things
in a project might:

```bash
# 1. Any ticket pinned to a renamed member. Repin it; an unknown pin dispatches nobody.
printf "SELECT id, agent FROM task WHERE agent IN ('architect','product-owner');\n" \
  | tursodb -q -m list .guild/guild.db

# 2. Any project-local or user-level agent file, skill or note that spawns them by name.
grep -rn 'guild:architect\|guild:product-owner' .claude/ ~/.claude/ 2>/dev/null
```

`event` rows recording work the old names did are left exactly as they are. They are the record
of what happened, and the guild does not rewrite history to match the present.

### Note
- **`CHANGELOG.md` and `docs/v5-design.md` were deliberately not rewritten.** Both are records of
  what was true when they were written, and the guild does not edit history to make the present
  tidy — the same rule that governs a superseded decision page. Entries below still say
  `architect` and `product-owner`, correctly.

---

## [8.1.2] - 2026-09-07

Seven defects found by running the guild against a real product for three days, then filed on
the plugin's own new board rather than on the product's. Six are fixed here; the seventh
(`migrations/007` sanctioning a `subject_type` that is no longer a table) is fixed as a G7
carve-out because rewriting those historical `event` rows would destroy the record 007
deliberately preserved.

### Added
- **`bug.fix_ref` and `review_finding.fix_ref`, and G6 now accepts either a fix task or a fix
  ref.** G6 flagged any defect marked `fixing`/`fixed` with no `fix_task_id`, which is right for
  work the guild did — and had no expression at all for a defect fixed by somebody committing
  directly, which is how most defects in a small repo actually get fixed. All three available
  encodings were wrong in a different way: `fixed` was true and breached G6, `wontfix` passed and
  was a lie, `open` passed and was also a lie. Two real boards paid for it — this plugin's own
  board carried a deliberate G6 breach on the two defects shipped in 8.1.1, and a product board
  still carries `wontfix` on a bug that was genuinely resolved by re-planning. Free text on
  purpose: a sha, a PR url and "shipped in 8.1.1" are all legitimate answers.
  **`migrations/009-a-fix-need-not-be-a-ticket.sql`, schema version 9.**
- **A seventh warehouse rule, and gotcha 9a: the SQL itself must not pass through a
  `%`-interpreting layer.** Rule 1 protects the DATA; nothing protected the QUERY. Guild SQL is
  full of `printf('%03d', …)` and `strftime(…)`, and a shell `printf` used to BUILD a statement
  eats those sequences before SQLite sees them. The write then succeeds, exit code 0, `RETURNING`
  prints a row, and the stored value is literally `TASK-%03d`. Only reading it back reveals it,
  and because ids are primary keys the *second* such write fails on a constraint pointing nowhere
  near the cause. A real board carries a `task:TASK-%03d` deletion event as permanent evidence.

### Fixed
- **`guild:brief` and `guild:check-in` opened every session on a FALSE precondition failure.**
  8.1.1 bumped the schema to version 8 and left the precondition asserting `version <> 7`, so
  both skills reported `schema-not-7|8` on any board actually running the current schema. Two
  other places in the same file already said 8; only the executable one was missed. The token is
  now named for the version it tests, so it cannot read as correct while testing the wrong number.
- **A test plan is never approved, and G6 demanded that it be.** `gate-plan` approves the
  architect's plan; the test-planner's is written by an agent afterwards, implementing a direction
  already ruled on. No node, no gate and no step in any skill ever approved one — so every
  test-writer ticket carrying a `plan_id` breached `task-built-on-unapproved-plan` the moment it
  moved, and **no documented write could clear it.** Observed twice on one board in a day. The
  clause is now scoped to `p.task_id IS NULL`, and the comment that claimed test plans were
  "approved at its own point" is corrected — there was no such point.
- **Closing a requirement flagged its just-written documentation as stale.** `document` runs last
  but still before the close, so the closing status event was always newer than the pages
  describing it: `docs_stale` grew by each requirement's whole doc set on close, and the freshest
  pages on the board were the ones reported. `v_doc_stale` now ignores the transition *into*
  `done`. A reopened requirement still goes stale, which is the case that means anything.
  Measured on a real board: 10 stale rows became 5, and the 5 that went were exactly the pages
  written minutes earlier.
- **`agents/architect.md` said four node keys were required; G8 asserts five.** `document` was
  missing from the enumeration — the sentence an architect reads when deciding whether a node may
  be dropped — while the same file's shape table already called it required.
- **`new-requirement`'s graph checklist could not catch a dropped required node.** Its catch-all
  only fired when NO `drop-node` deviation existed, but a deviation does not make dropping a
  required key legal — G8 fires regardless. Recording the reason correctly was what hid it. The
  row now names the whole required set and says so outright.
- **`migrations/007`'s deliberately-kept `event` rows no longer breach G7.** 007 dropped the
  `agent` and `capability_request` tables and kept their events on purpose — *"deleting them would
  be a lie about a board that really did recruit those members"* — but G7's exception list held
  only `'shift'` and called itself "the only one", so any board migrated from v6 reported
  `unknown-subject-type` forever while 007 said that was correct. Two of the plugin's own
  documents sanctioned opposite things. Both names are now carve-outs with 007's reasoning
  attached.
- **`standard.md`'s edge-INSERT count said six; there are seven.** Residue of the fix that added
  the `repair -> document` statement.

## [8.1.1] - 2026-09-03

### Removed
- **`guild:guild-status` is gone.** It was a deprecated alias kept alive only so the typed
  `/guild:guild-status` slash command still resolved to `guild:brief`. Its description had to
  spend a paragraph disclaiming the trigger phrases it deliberately did not claim, and that
  paragraph was loaded into the skill listing of every session to serve a command nobody types.
  Status requests already route to `guild:brief` by description; deleting the alias changes
  nothing about that and removes a skill's worth of description from every context window.
  **`docs/expectations.md` §10 went with it** — the section asserted the alias delegated
  correctly and measured the description collision it existed to avoid.
- **Version archaeology, from every file a member loads.** The agents, the skills, their
  references, the two working docs and the `schema.sql` comments carried a running commentary on
  what the plugin used to be: *"In v4 a bash guard refused you"*, *"this used to be
  `standard.yaml`"*, *"there is no spool file any more"*, *"the matcher was dropped in v7"*,
  *"before v8 a decision lived in plan prose"*. Every one of them stated a live rule and then
  explained a version the reader never ran. The rule survives in each case; the comparison does
  not. Four reviewer agents also carried a markdown findings template introduced as *"this is no
  longer written as markdown"* — a dead format shown for reference beside the SQL that replaced
  it. **The history is not lost: it is in this file and in the README**, which is where a reader
  looking for it goes.

### Changed
- **`docs/v6-architecture.md` → `docs/architecture.md`, rewritten as a description of the design
  rather than a comparison against v5.** §1 was "The pivot" — a section whose subject was the CLI
  it deleted. It now states what the schema is. §4's ten conventions are unchanged in substance
  and no longer framed as "these were bash guards in v5". §8 "What did not change" is gone: it
  only meant anything against a version nobody is running. `docs/v5-design.md` is **untouched**
  and still linked, from the header, as the record of how the data model was reasoned out.
- **`docs/expectations.md` renumbered: §11 → §10 (the maintenance cycle), §12 → §11 (the
  unattended shift)**, following §10's removal. Every cross-reference in `guild:qa`,
  `guild:shift`, `guild:validate` and the README moved with it. §8 is retitled from *"There is no
  board clear"* to *"The guild deletes nothing"* — the same assertions, stated as a rule rather
  than as the absence of a removed skill.
- **`guild:new-requirement` §1.5 "Do Not Offer to Clear the Board" is gone.** A section that
  existed to countermand a step no version of the skill still performs.
- **The plugin description no longer ends with the v6/v7 rewrite caveat**, which was 126
  characters of provenance in a field that loads on every session.

### Fixed
- **A graph is not a table, and the event saying so was dead.** `templates/standard.md` §6 and
  `maintenance.md` §7 told the architect to write an `instantiated` event with
  `subject_type = 'graph'`. That was correct in v5, where `subject_type` was a free-form label and
  `lib/graph.sh` read the same word back as its "already built?" guard. The v6 pivot deleted the
  CLI — taking that reader — and in the same commit taught `v_recent_activity` to resolve a title
  by matching `subject_type` against `sqlite_schema`. The write was ported into the templates
  verbatim and never re-derived, leaving a write with no read that also **fired G7's
  `unknown-subject-type`** and rendered a NULL-titled row in the activity feed. Nothing greps
  `instantiated`, no expectation asserts it, no fixture writes one, and the guard it once served
  now counts `graph_node` rows directly. **Both blocks are deleted**, each replaced by one line
  saying why no instantiation event is written.
- **`queries.md` §4 omitted the required `document` node.** Its `json_array` carried seven keys
  and no `document`, and its edge list no `repair → document` — but G8 asserts
  `dropped-required-node` over a set that includes it. A graph built by copying §4 shipped a
  requirement undocumented with nothing failing until a later check-in. The key and the edge are
  added, and the snippet is now labelled an illustration pointing at `templates/standard.md` §6 as
  the authority: a second copy of the key list is the drift this file warns about everywhere else.
- **`guild:validate shift` reported a false G7 failure after every unattended run.** The shift's
  own mandated first write uses `subject_type = 'shift'`, and there is no `shift` table — the same
  v5-label-vs-v6-table-name root cause as `'graph'`. Unlike `'graph'` this one is **live**: the
  shift section's window mechanism reads those events to find `t0` and `t1`. So G7 gains
  `AND e.subject_type <> 'shift'` and a third subtlety explaining that a shift is a *span of time*,
  not a row — it IS its `started` and `ended` events, and there is nothing else to point at. The
  exception is narrow and it is the only one: `'shiftt'` and `'graph'` both still fire. A `shift`
  table was considered and **deliberately deferred** — `inspection` is the same shape and has one,
  but that change wants evidence this plugin does not have, since no shift has ever run and the
  stop-reason vocabulary has never been produced by real work.
- **Four dead verbs in `schema.sql`'s `event` comment.** `requested`, `resolved`, `recruited` and
  `retired` were emitted by the `capability_request` and `agent` triggers, which went with the
  roster tables. No trigger has written them since. The comment now also records that
  `started`/`ended` are the shift's hand-written pair, emitted by no trigger.
- **Two prose references to things that are not there.** `expectations-fixtures.md` explained an
  absent `gaps` column in terms of `v_roster_gaps` and `capability_request`, neither of which
  exists. `templates/standard.md` called a skipped node "the graph's spelling of `task.waived`" —
  there is no such column; the real mechanism is `v_failed_tasks.waived`, computed from a
  `Skipped by user…` prefix on a work-log line, which the line now says along with which of the
  two spellings is sturdier.

## [8.1.0] - 2026-09-02

### Removed
- **`guild:clear-board` is gone, and nothing replaced it. The guild deletes no records.** The skill
  existed since v1.0.4 and its job was to empty the board in place, keeping a hand-maintained list
  of things that "outlive a board" — `coverage`, `doc`, `event`, and after v8 the `doc → doc` edges.
  That list was the tell. Every release added to it, because every release added another table whose
  whole purpose was remembering: `event` is written by triggers and is the guild's memory,
  `doc_revision` holds the body before every rewrite, `knowledge_edge` records which decision
  governed which requirement. A `DELETE` reaches through all of them at once — the row goes, and the
  record of why it was ever there goes with it — and the skill's own v8 change was a fresh clause to
  cut the library's edges *first* or breach G10. That is a great deal of care to spend on losing
  information on purpose.

  **Work is retired by status, not by deletion.** `done`, `cancelled`, `superseded`. A finished
  requirement costs nothing on the board — `v_next_task` only ever looks at open work — and it is
  the only thing that explains the release that shipped it.

### Added
- **G11 — nothing is deleted.** The eleventh global invariant, and the assertion that makes the
  rule enforceable rather than merely stated. `goal`, `project`, `requirement`, `plan`, `task` and
  `bug` each already carried an `AFTER DELETE` trigger writing an `event` row with
  `verb = 'deleted'`, so **the act writes its own evidence** and G11 simply reads it. No schema
  change was needed for this; the triggers were there before the rule was.

  **Its second clause is narrow on purpose.** An `unlinked` event is not automatically a breach:
  retiring a decision legitimately deletes and rewrites `doc → doc` edges. What separates the
  innocent case from the guilty one is the edge's *`to`* end, and `trg_edge_unlinked` writes only
  the *`from`* end into the subject columns — that end is a doc either way. The target is in
  `payload`, so the clause reads `json_extract(payload, '$.to_type') <> 'doc'`. An edge deleted out
  of the library is fine; an edge deleted out of the **work** is the shape a board clear made.

- **A fresh board is a fresh file** — `docs/expectations.md` §8 and the guild README. Move
  `guild.db` aside with a timestamp and apply `schema.sql` to a new one. The retired file stays on
  disk and stays readable, so every id in git history still resolves against the board it was
  written on.

  **What that costs is stated plainly rather than papered over.** The new board does *not* inherit
  the library, the coverage map or the event feed — those are in the retired file. Carrying them
  forward would mean `ATTACH`, which was tested and rejected: it is **experimental on tursodb
  0.7.2** and requires `--experimental-attach`, and the guild does not build a procedure on an
  experimental flag. Nothing is destroyed; nothing is migrated either.

### Changed
- **`docs/expectations.md` §8 keeps its number and loses its process.** Renumbering would have
  moved roughly ninety `§9`–`§13` cross-references for no reader's benefit, so §8 is now *There is
  no board clear*: the anti-expectations for the thing that no longer exists, the fresh-file
  procedure, and a pointer to G11 for the assertion.
- **`guild:new-requirement` no longer offers to clear the board** before adding work. A new
  requirement joins the board alongside whatever is already there, which is what a board is for.
- **`guild:release`** no longer defers a crowded board to `clear-board`'s question; there is no such
  question. **`guild:validate`** runs eleven invariants and its process table drops the
  `clear-board` row. **`guild:qa-artifacts`** describes `.guild/qa/` as outliving any one board
  rather than surviving a clear.
- **`references/queries.md` §7** replaces *"Do not `DELETE FROM agent`"* with the general rule.

### Fixed
- **Three v7 leftovers referencing the dropped `agent` table.** Two were the same stale advice —
  *"retire with `active = 0`"* — in `clear-board` (gone with the skill) and `references/queries.md`
  §7, both naming a table and a column that have not existed since v7.0.0. The third was live and
  broken: **`docs/expectations.md` §9.a carried `UNION ALL SELECT 'agent', COUNT(*) FROM agent`**,
  so the release fingerprint errored with `no such table: agent` on every board built since v7 —
  on *stdout*, where a member checking the exit code would never see it, and `tursodb` has no
  `-bail` so the script ran on and reported a fingerprint one line short. `doc_revision` and
  `knowledge_edge` take its place: a release must not touch those either, and unlike the roster
  they are actually in this database. Re-measured on the `messy` fixture — the documented
  `7c7`/`10c10` diff still holds exactly.
- **The README's upgrade section had not caught up with v8.** It listed migrations 006 and 007
  only, and said `schema.sql` seeds version **7**; it seeds **8**. The root README's version table
  still read guild 7.0.0.

### Migration
**None.** `schema.sql` is unchanged and `schema_version` stays at **8** — a v8 board is already a
v8.1 board. What changed is which skills ship and what the expectations assert.

**If your board ran `guild:clear-board` before v8.1, G11 will fire on it**, and that is correct: the
`deleted` events are a true record of something that happened. Scope the assertion with
`AND e.ts > '<upgrade timestamp>'` and say so in the report.

---

## [8.0.0] - 2026-09-02

### Added
- **The library becomes a knowledge graph.** `doc` was a flat pile: a slug, a title, a body and a
  source, with nothing pointing at anything. Three things it could not do, each of which cost
  something real. It could not say what a document was **for** — a domain rule, a subsystem
  walkthrough and an API lookup were the same kind of row. It could not hold a **decision** at
  all: architectural choices lived in `plan.body` prose and in `gate.decision` JSON, both attached
  to a ticket and both archived when the ticket closed, which made *"why is it like this"* the
  most expensive question the guild could be asked. And nothing related to anything, so nothing
  could be derived — not which shipped work was undocumented, not which page went stale when its
  subject moved, not what the project had decided and then un-decided.

  Three tables now, and the nodes are mostly rows the board already had:

  - **`doc`** gains `kind` (`business` · `technical` · `decision` · `research` · `runbook` ·
    `reference`), `status` (`draft` → `current` → `superseded` | `rejected`), `area` and
    `created_at`. One `status` vocabulary serves prose and ADRs both — for a decision, `draft`
    reads as *proposed* and `current` as *accepted*. **Superseded and rejected rows are never
    deleted**: they are how a project's evolution is read, and the options it did *not* take are
    half of why it looks the way it does.
  - **`knowledge_edge`** — typed, directed relations that may point at **any** board row, which
    is what makes this a graph over the work rather than a second database beside it.
    `describes` · `decides` (doc → work), `supersedes` · `refines` · `depends-on` · `contradicts`
    (doc → doc), `derived-from` (provenance) and `evidence-for` (a bug or finding backing a
    claim). The rel/type pairings are **CHECK constraints** — `supersedes` between two non-docs
    is refused by the engine.
  - **`doc_revision`** — the body before every change, written by `trg_doc_revised`. Documentation
    history needs no discipline from anybody, and it has **no foreign key to `doc` on purpose**:
    a revision must survive its document being deleted, or it is not history.

- **Seven views, and two of them make the library maintain itself.** `v_doc_stale` reports any
  page whose subject has an `event` newer than the page's own `updated_at` — documentation drift,
  derived from a record the board was already keeping, so nobody has to file a "docs are out of
  date" ticket. `v_undocumented_work` lists finished requirements nothing describes, in the same
  idiom `v_coverage_due` uses for quality. Alongside them: `v_knowledge_ref` (the polymorphic
  endpoint resolver the others stand on), `v_doc_current`, `v_doc_neighbors` (one hop, both
  directions), `v_decision_log` and `v_knowledge_dangling`. `v_brief` gains `docs_current`,
  `docs_stale` and `work_undocumented`.

- **A `document` node, and a `librarian` to run it.** The `standard` template's last node, after
  `repair` — so what gets written is what actually **shipped**, including the findings the guild
  master waived, which are among the most useful things a later reader can learn. `required: true`
  deliberately: a node that may be dropped is a node that gets dropped, and the cost is invisible
  for months and then enormous. The count arithmetic moves to **N + 10 nodes, 2N + 11 edges** —
  gates stay at exactly **2**, which was never negotiable.

- **The whole chain writes the graph now, not just the librarian.** The **architect** extracts each
  plan-time decision into a `decision` doc with a `decides` edge (step 4.5) and reads
  `v_decision_log` *before* designing, so it stops designing past commitments it did not know
  about; the **product-owner** records the domain rules an interview surfaces as `business` docs;
  the **researcher** tags its rows `research` and links them; **`reviewer-architecture`** now reads
  the decision log too, because code that quietly violates a recorded ADR is an architecture
  finding even when it matches the plan in front of it.

- **G10 — library integrity**, the tenth global invariant. `knowledge_edge` endpoints are
  polymorphic, so SQLite cannot `REFERENCES` either end and **G1 cannot cover them**. G10 stands
  in: every dangling edge, plus every `current` doc that something already claims to supersede.
  Writes take the shape the rest of the guild uses for referential safety —
  `INSERT … SELECT … FROM <target> WHERE id = …`, where the `FROM` clause *is* the check and a
  missing endpoint yields zero rows instead of a broken edge.

### Changed
- **`guild:clear-board` cuts the library's edges into the work, first.** There is no cascade — an
  edge has no foreign key — so a clear that left them behind would leave edges pointing at
  requirements it had just deleted, breaching G10 on the next validate. `doc → doc` edges survive,
  so the decision log and its chains come through a board reset intact. What is genuinely lost is
  provenance, and nothing can rescue that: a decision that governed `REQ-004` cannot say so once
  `REQ-004` is gone.
- **A release names the decisions it shipped and copies none of them.** Slugs, not bodies — a
  decision goes on evolving after the release that introduced it, and a frozen copy becomes a
  second answer to a settled question.
- **`guild:dashboard` gains a Decisions view and a Library view** (nine total). The decision view
  renders each supersession chain rather than a flat list, and draws a superseded ADR struck
  through instead of hiding it: the chain *is* the content.
- **`guild:brief` reports the library in the risk beat, last and never first.** A documentation
  gap blocks no ticket, and a count with no example is not a briefing.

### Migration
- **`migrations/008-the-library-becomes-a-graph.sql`**, then re-apply `schema.sql`. Schema version
  **7 → 8**.
- **Check `SELECT version FROM schema_version` reads 7 before running it.** A second run does
  **not** fail safely — it resets `kind`, `status`, `area` and `created_at` on every document. The
  rebuild ends in an unconditional `DROP TABLE doc` and **no guard inside the file can prevent
  that**, because a failing statement does not stop a tursodb script (there is no `-bail`). A
  `guild_state` tripwire makes a second run exit non-zero so you find out, but it tells you
  afterwards. The version check tells you beforehand, and the backup is what undoes it.
- **The backfill guesses two things and says so**: `created_at` copies `updated_at`, because the
  old row carried no birth date and inventing a plausible one is worse than a visibly wrong one;
  `kind` is `research` when `source = 'researcher'` and `reference` otherwise. Re-tag by hand
  afterwards — `SELECT slug, title, kind FROM doc ORDER BY kind, slug`.
- **No edges are invented.** An edge is an assertion about meaning and a script cannot make one, so
  every finished requirement appears in `v_undocumented_work` on the first read after upgrading.
  That number is the backlog becoming visible, not a fault.

### Verified
- Every construct against **tursodb 0.7.2**, including four the schema had not used before —
  `group_concat(col, sep)`, a `LEFT JOIN` onto a view, a correlated `NOT EXISTS` against a view
  built from `UNION ALL`, and `AFTER DELETE` triggers. All four now carry a row in §7 of
  `tursodb-gotchas.md`.
- Every new CHECK **rejects** its bad row (each rel/type pairing, self-edges, duplicate edges,
  unknown `kind`); `trg_doc_revised` snapshots on a real body change and correctly skips a no-op
  rewrite and a metadata-only update; `v_doc_stale` stays empty until its subject moves and fires
  the moment it does; `v_knowledge_dangling` reports all four broken ends of a deleted doc; G10
  fires on both clauses and clears when fixed; the migration round-trips a seeded v7 board with
  `PRAGMA integrity_check` clean, and the `document` node becomes ready even when `repair` is
  `skipped`.

### Fixed
- **README caught up with v7.** The file structure block still claimed `schema.sql` held
  *24 tables, 29 views, 45 triggers* — the v6.2 counts; it is **21 tables, 23 views, 40 triggers**.
  The validation section named invariant G5 *roster integrity*, which v7 replaced with
  *ticket routing*. Three passages still described a roster that syncs into the database
  ("syncs the roster from the agent files", "the roster sync picks it up", a capability gap
  surfacing in the brief's *Roster Gaps*) — all false since v7 dropped `v_roster_gaps` along with
  the tables; a gap now lands in `v_blocked_tasks` with `reason = 'status-blocked'`. The
  upgrade section documented only migration 006 and read `schema_version` as `5 → 6`, omitting
  007 and the move to `7`.

---

## [7.0.0] - 2026-09-02

### Removed
- **The roster leaves the database.** `agent`, `agent_capability` and `capability_request` are
  dropped. They were a **mirror** — every fact in them was already declared in the frontmatter of
  the member's own markdown file, and the SQL copy was the one that went stale. It was only ever as
  fresh as the last `sync-agents` somebody remembered to run, and it could only see the plugin's own
  `agents/` directory while the user has subagents from their project, their home directory and
  every other installed plugin.
- **Six views went with the tables.** `v_agent_eligible`, `v_agent_match` and `v_task_top_agent`
  were the matcher; `v_capability_vocabulary`, `v_capability_unknown` and `v_roster_gaps` were its
  audits.

### Changed
- **The matching rule moved into the dispatcher** (`guild:check-in` §3.3), unchanged: a pin wins
  outright and skips the match; otherwise eligible means the member's declared capabilities are a
  superset of the ticket's `required = 1` set, ranked by preferred-covered DESC, then fewest total
  capabilities ASC (a specialist beats a generalist), then name ASC for determinism.
  `skills/check-in/scripts/roster.py --covers implement,svelte` prints the eligible members,
  specialist first; no output is a roster gap.
- **`task_capability` stayed** — it records what the *work* needs, which is board data. What left is
  the claim to know who can do it.
- **`v_open_bounties` changed what it promises.** Its third condition used to be "somebody can take
  it", verified against the roster; it is now "the ticket asks for somebody" — a pin, or at least
  one capability row. A row there is a candidate for dispatch, not a guarantee of one.
- **`v_blocked_tasks` lost the `no-eligible-agent:rust,embedded` reason** it could no longer
  compute. A ticket nobody covers sits in the bounties once, and then **the dispatcher writes
  `status = 'blocked'`**. That write is load-bearing: no view derives it, so skipping it leaves a
  board on which nothing knows there is a gap, and a shift re-picks the same ticket all night. Read
  the gap as `SELECT id, who FROM v_blocked_tasks WHERE reason = 'status-blocked'`.
- **`task.claimed_by` lost its foreign key** to `agent(name)`, which required a table rebuild. It
  and `task.agent` are plain TEXT now, deliberately: a done task from months ago may name a member
  whose file is gone, and it still reads correctly.
- **Recruiting is writing a file, and nothing precedes it.** A `capability_request` row existed to
  admit a word to a vocabulary this database owned; once the vocabulary is "what the agent files
  declare", that row is bookkeeping about bookkeeping. The architect records a gap in the plan's
  Technical Decisions (which rides through `gate-plan`) and raises it live as
  `NEEDS INPUT: ROSTER GAP`. Creating the agent is still the guild master's call alone.
- **`docs/expectations.md` documents what it can no longer assert, as a trade rather than a quiet
  drop.** G5 became *ticket routing* — every open ticket pins a member or declares what it needs —
  and its seven roster clauses are replaced by `roster.py --covers`, run by the architect at plan
  time and the dispatcher at dispatch time. G9's serial check can now only report a member holding
  two in-flight tickets; whether that member is serial lives in frontmatter. §7 C.a keeps the pinned
  case and loses the capability path. §12.b's "a shift never recruited" is now
  `git status --porcelain agents/`.
- **Fixtures lost `00-roster.sql`**, because a seed script cannot fake a roster any more. `empty`
  now reads `21|23|40|7|0`; `messy` blocks `TASK-010` alongside `TASK-009` and its brief drops
  `roster_gaps` and `capability_unknown`. The §5.b roll call swapped `roster-gap`/
  `capability-unknown` for `blocked-needs`, fired off `v_blocked_tasks.who`, and still lands on
  exactly 27 rows.

### Fixed
- **`clear-board` never actually cleared a board that had an approved plan.** `plan.gate_node_id`
  (added in 6.2.0) points forward into `graph_node`, and the skill's delete script broke only the
  `plan.task_id`, `review_finding.fix_task_id` and `bug.fix_task_id` cycles. `DELETE FROM
  graph_node` failed the foreign key and every delete after it failed too — and because tursodb has
  no `-bail`, **the script ran to the end and reported a clear that had not happened.** One line
  (`UPDATE plan SET gate_node_id = NULL`) fixes it. Reproduces identically on 6.2.0.

### Migration
`migrations/007-roster-leaves-the-database.sql`, then re-apply `schema.sql`. **Order is not optional
and the migration is not idempotent.** It drops every view and trigger first — the
`ALTER TABLE … RENAME` in the `task` rebuild re-parses the whole schema, and `trg_requirement_moved`
reads `task`, so leaving it standing makes the rename fail and takes the `task` table with it —
then rebuilds `task` without the foreign key, drops the three tables, and stamps
`schema_version = 7`. `event` rows whose `subject_type` is `agent` or `capability_request` are
deliberately left alone: they are the record of a board that really did recruit those members, and
`v_recent_activity` resolves an unknown subject type to a blank title rather than failing.

### Verified
Run end to end against a populated v6 board: 21 tables, 23 views, 40 triggers, data and history
intact, `PRAGMA integrity_check` ok.

---

## [6.2.0] - 2026-09-02

### Changed (BREAKING)
- **`phase` becomes `project`.** The direction layer said *phase*, which means *stage*, and the
  table said the same thing structurally: `ordinal NOT NULL` and a `v_goal_progress` that reported
  exactly one "current phase" per goal. That shape could not express **a group of work that can run
  beside its siblings, or in its own git worktree**. `PHASE-NNN` is now `PROJ-NNN`, and
  `requirement.phase_id` is `requirement.project_id`.
- **Four new columns on `project`, and one that loosened.** `ordinal` is **nullable** — NULL means
  *unordered*, waits for nobody, and is not the same as *first*. `concurrent` (default `0`) says
  whether the project may run beside its siblings. `isolation` (`shared` | `worktree`, default
  `shared`) and `worktree_path` say **where** its tasks run; a table-level CHECK stops a `shared`
  project from carrying a path. `priority` (1–5) closes a gap every other level of the hierarchy
  had already closed. `body` was added for symmetry with `goal`, `requirement` and `task`.
- **The parallelism rule has exactly one definition: `v_projects_runnable`.** A project earns a
  place there by being `concurrent`, by being unordered, or by having every lower-ordinal
  *sequential* sibling done — a concurrent sibling never blocks a sequential one, because a project
  that opted out of the queue does not get to hold it. `v_project_progress` is the same list with
  counters and a `runnable` flag *derived from that view* rather than restated. `v_goal_progress`
  lost `current_phase_id`/`current_phase_title` and reports `projects_total`, `projects_done`,
  `projects_runnable` and a display-only `runnable_project_ids` instead.

### Added
- **`plan.status` and `plan.approval` are now two columns, because they were always two questions.**
  `status` (`todo → in-progress → done`) is the architect's drafting lifecycle: *is the document
  written?* `approval` (`pending → approved | rejected`, with `approved_by` and `approved_at`) is
  the user's ruling: *did anyone agree?* The old single column could not tell "finished writing,
  waiting on a person" from "agreed and building" — the most important distinction on the board.
  `gate_node_id` links a plan to the `gate-plan` node carrying the same decision, and
  `v_plans_pending_approval` is the queue.
- `check-in` and `shift` now stop for a pending plan approval **even when no gate row exists behind
  it** — a plan approved in conversation has no gate to surface it, and without that query it would
  be invisible.

### Known limits
Approving is **three writes** — the gate row, the graph node, and `plan.approval` — and the schema
does not keep them in sync. **Nothing creates, verifies or cleans up a worktree**; the column
records a decision, honouring it is the orchestrator's job. Both are listed in `schema.sql`'s
"what this file cannot enforce".

### Migration
`migrations/006-project-and-plan-approval.sql`, then re-apply `schema.sql`. **Not idempotent** — a
second run fails on `CREATE TABLE project`, which is the safe direction to fail. It rebuilds
`project` from `phase` (a rebuild, not a rename: `ordinal` had to lose `NOT NULL` and the
table-level CHECK cannot be added by ALTER), renames the requirement column, adds the four plan
columns, rewrites `PHASE-NNN` ids and the `event` rows pointing at them, and stamps
`schema_version = 6`. Old `event.payload` values still say `"phase_id"` and are left alone as the
record of what was written at the time. Plans already at `status = 'done'` are backfilled to
`approved`, not `pending` — what was already built was already agreed to.

### Verified
Schema applies clean to a fresh board (24 tables, 29 views, 45 triggers, version 6); the migration
run end to end against a seeded 6.1 board with the views read back after it; all fixtures load;
all 63 read-only guard queries in `docs/expectations.md` run clean across the `empty`, `messy` and
`maintenance` fixtures; the `brief` and `dashboard` skills' full SQL scripts executed and their
JSON keys checked. **The migration has been run against seeded boards only, never against a board
with real history.**

---

## [6.1.0] - 2026-09-02

### Changed (BREAKING)
- **The schema is the tool.** The plugin is no longer a program — it is **a schema and a set of
  skills**: `schema.sql` plus the knowledge that teaches a guild member to use it. The guild
  master's reasoning is the whole of the change:

  > When the turso CLI is already installed, we have a tool that can execute SQL. We don't need to
  > build another tool that does the same thing.

  `tursodb` **is** the tool; members write their own SQL; `skills/warehouse/` is the guide at the
  door.
- **The rules moved from the wrapper into the engine.** **CHECK constraints** carry the status
  vocabularies and enums — a value outside its enum is rejected on every connection, from every
  member, forever. **Views** carry the derived rules: the cursor rule, the review gate, node
  readiness, the matcher, the board and the brief each have exactly ONE definition, so two members
  cannot get two answers to one question. **Triggers** carry the record: every meaningful mutation
  writes an `event` row and stamps `updated_at` without anyone remembering to. *A member can forget
  to call a command; a member cannot bypass a trigger or a CHECK.*
- **There is no journal.** `event`, written by triggers, is the record — which makes `guild.db` the
  durable board rather than derived state that can be thrown away and replayed. `guild:clear-board`
  now warns that a `DELETE` is final.
- **There is no spool and no drain.** Agents write their own `work_log` and `review_finding` rows
  straight into the board instead of appending to a per-task file the orchestrator folded in.

### Removed
- **`plugins/guild/scripts/` deleted entirely** — 24 files, 34,182 lines: the `guild` dispatcher,
  all 17 `lib/` modules, the 8,918-line `test-guild.sh` harness, `dashboard.tmpl.html` and
  `scripts/README.md`. `templates/*.yaml` went too — the execution templates are knowledge now, at
  `skills/warehouse/references/templates/*.md`. **Every `guild <verb>` invocation is gone**;
  nothing replaces the command surface, because the replacement is SQL.

### What is convention, not guarantee
Several v5 guarantees were bash guards and are conventions again — documented in the `schema.sql`
header, the README and `docs/architecture.md` §4, and nowhere enforced. The largest:
**"the orchestrator owns every status transition"** cannot be expressed in SQL, which has no
identity; `guild_state.actor` is a courtesy label a member sets on itself, copied into
`event.actor` verbatim, so a lying actor produces a lying feed. Also conventional now: a requirement
may not close over a blocked task; the `failed`-task waiver is a work-log line *prefix* matched with
`LIKE`, not a column; plan-slice file disjointness is the architect's assertion; an unknown
capability inserts fine and matches nobody; `gate.status` is a column anyone can write; and the
graph is not acyclic by construction — a cycle is a silent stall in `v_ready_nodes`, undetectable
without `WITH RECURSIVE`.

### The price, stated plainly
SQLite cannot `ALTER` a CHECK in place, so widening a status vocabulary means rebuilding the table
(create / copy / drop / rename, `foreign_keys` off for the swap). **Adding a word is a migration.**
Relatedly, applying `schema.sql` over a database created by an earlier v5 stage lands the new views
and triggers but **not** the CHECKs — `CREATE TABLE IF NOT EXISTS` sees the table and moves on.

### Documentation
README rewritten for v6. New `docs/architecture.md` — the pivot, the warehouse metaphor, what
CHECK/VIEW/TRIGGER enforce, what is convention, the engine constraints and the file layout.
`docs/v5-design.md` **kept deliberately**, with a header saying which parts are historical (the
driver layer §2.2, the journal §2.3, the CLI surface §4) and which remain authoritative (the data
model §3.2, the roster and matcher §5, the execution graph and templates §6, the unattended shift
§8).

### Status
**The v5 CLI's four adversarial review rounds and 2,278-check suite do not carry over** — they
belonged to code that no longer exists. v6 ships with **no tests at all**, by the guild master's
explicit direction. What *is* verified: `schema.sql` applies cleanly and idempotently; the tursodb
engine constraints were each established by running the construct (no `WITH RECURSIVE`, no FTS5 —
observed failures, not guesses); individual queries in `references/queries.md` were run as they were
authored. What is not: nothing has exercised the guild end to end.

---

## [6.0.0] - 2026-08-15

Superseded by 6.1.0 the same cycle — the first cut of the schema-is-the-tool rewrite.

---

## [5.0.0] - 2026-08-15

### Added
- **Stages 4 and 5 of the five-stage v5 design** (`docs/v5-design.md`), completing it: the execution
  graph, segments, gates, templates, the maintenance cycle and the unattended shift. **No schema
  migration at any point** — every table shipped in `schema.sql` with Stage 1, which is why three
  stages of behaviour landed without one.
- `guild:release` is what cuts the tag.

---

## [5.0.0-beta.3] - 2026-08-14

### Added
- **The roster: a ticket declares what the work needs, not who does it.**
  `guild new task --needs implement,frontend [--prefers svelte]` writes `task_capability` rows, and
  any roster member whose capabilities cover the required set is eligible. `--agent` is no longer
  mandatory — one of the two is. Adding `agents/developer-rust.md` with the right tags makes it
  eligible with **no skill edits and no chain rewiring**.
- **`guild sync-agents` builds the roster from agent frontmatter** — idempotent; new members added,
  removed members **deactivated** rather than deleted, capability sets replaced. A file it cannot
  parse is a refusal that names the file. All 14 shipped agents declare capabilities.
- **`guild match` is deterministic — no model judgment.** Eligible = superset of the required set;
  ranked by preferred covered (desc) → total capability count (**asc**, specialist beats
  generalist) → name (asc). A **pin** is rank 1 with source `pin`, and the capability-eligible
  members are still listed under it so the deviation is visible rather than merely obeyed.
- **`guild bounties`** — open, dependency-satisfied tasks with their matched member, and underneath,
  everything that cannot be worked with a blank-free reason token (`status-blocked`, `deps:<ids>`,
  `no-eligible-agent:<caps>`).
- **`blocked` is a new task status, and it is loud.** It means *no guild member can take this
  bounty* — a roster gap, not a verdict on the work. For requirement completion it counts as open.
  **`blocked → done` is refused** — the CLI's one refused transition.
- **`guild capability-request`** records a capability the roster lacks and admits it to the
  vocabulary. One capability is one open request however many requirements need it; only
  `sync-agents` closes it. An unattended shift may never create an agent.
- **The capability vocabulary is closed** (17 words). `sync-agents` refuses an agent file declaring
  a capability outside it. The **task** side is deliberately not enforced: `--needs kotlin` is
  accepted, matches nobody, and reports `no-eligible-agent:kotlin`.

### Compatibility
A task with **no** `task_capability` rows matches its own `task.agent` directly, so every board
built by Stages 1–2 behaves exactly as before. A task that *did* declare capabilities gets no
rescue from `task.agent` — that is a roster gap, which is the point of declaring them.

Harness: **1848 checks, 0 failures.**

---

## [5.0.0-beta] - 2026-08-14

### Changed (BREAKING)
- **The board is a database, not a directory tree (Stage 1).** `.guild/guild.db` replaces the
  `{todo,in-progress,done,failed}/` ticket directories, `state.yaml` and every ticket file. **Status
  is a column**, written only by `guild move`; IDs are derived in SQL (`MAX(n) + 1` in the same
  statement as the insert, so two creates cannot collide) and the cursor is derived.
- **`guild path` is REMOVED** (breaking for custom automation) — it named a file agents used to
  Edit, and v5 has no such file. `new`, `move` and `next` print the **bare ID**. `guild migrate` and
  the pre-3.0 flat-file format are retired.
- **Migration: v4 boards are ARCHIVED, not migrated.** `guild init` moves the whole tree to
  `.guild/v4-archive/` — never deletes, never parses — with **no history import**. Only
  `.guild/docs/` and `.guild/qa/` carry over, because they are evergreen.

### Added
- **Storage modes.** Local `tursodb` by default, needing no account, token or network. `--mode
  cloud` is refused on purpose: the cloud driver has no machine-readable output flag, its FK
  preamble differs, and its URL would travel in argv. `config.yaml` stores env var **names**, never
  a credential.
- **Durability is two committed artifacts.** `journal.ndjson` is an append-only log of the resulting
  row state per mutation, with `rebuild` / `compact` / `recover` / `sync`; `guild export`
  regenerates one deterministic markdown file per requirement as the PR-reviewable snapshot.
- **Agents write through a spool** — `guild log` and `guild finding` append NDJSON, and the
  orchestrator folds them in as the single writer with `guild spool drain`. **Draining is not
  optional**: an undrained ticket renders an empty Work Log, which triage reads as never-started.
- **Direction above the board (Stage 2).** New `goal` and `phase` layers. Goals and phases
  **organize but do not gate**; `requirement.phase_id` is nullable by design.
- **Bugs and coverage are rows, not prose.** `guild bug` and `guild coverage`. `coverage list --due`
  is the brief's own predicate — never inspected, or stale past a risk-weighted threshold
  (high 14 days, medium 30, low 90).
- **Two new read surfaces and a skill for each** — `guild:brief` and `guild:dashboard`, both
  strictly read-only.
- **`guild:guild-status` is a deprecated alias** that loads `guild:brief`. It claims **no**
  natural-language triggers — two skills advertising "guild status" would make every status request
  a coin flip.

### Known limits at this point
Stages 3–5 (the capability roster, the execution graph and gates, the unattended shift) were **not**
shipped; their tables exist in `schema.sql` so no stage needs a migration, and the surfaces that
read them render as empty sections rather than errors.

---

## [4.0.0] - 2026-07-07

### Changed (BREAKING)
- **Requirements and planning move out of the ticket board entirely.** `guild:new-requirement` now
  spawns the product-owner and architect directly (not as ticket types) for a live 3-way interview
  with the user — both relay questions through the orchestrator (`AskUserQuestion` is still
  main-session-only), and the architect creates every ticket via the CLI before the skill returns.
- **`product-owner` and `architect` gain the `Agent` tool** and can spawn `guild:researcher` inline;
  the two-ticket async research-gate handoff is gone.
- **The automatic review fix-loop is gone.** The 4 reviewers now only write findings — no `Fix:`
  follow-ups, no round cap, no `ESCALATE` token. The orchestrator compiles every round into
  `.guild/reviews/REQ-NNN.md` and asks the user which findings become fix tickets.
- Developers relay unclear-requirement questions directly (`NEEDS INPUT`) instead of declaring a
  `Clarify:` follow-up.

### Added
- **Optional Agent Teams integration.** With `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` enabled, the
  product-owner and architect message each other directly during the interview; otherwise the
  orchestrator moderates between two concurrently-spawned sessions.

---

## [3.3.0] - 2026-07-07

*(from commit)* Minor version bump shipped alongside a marketplace bump; no behavioural change
recorded.

---

## [3.2.0] - 2026-07-02

### Fixed
- **"Continue where we left off" hardened end to end** — 27 adversarially-verified audit findings.
  Follow-ups are materialized *before* a ticket's terminal `guild move done` and each created line
  is annotated ` → TASK-NNN`, so a crash can no longer strand a requirement with un-created chain
  tickets. Check-in stale triage is now three-case: empty Work Log → re-queue; outcome recorded in
  the log → record it without re-dispatching; otherwise resume with a RESUMED-TASK dispatch.
- **Execution correctness.** The orchestrator now parses and passes `parallel-group` (previously
  silently dropped — dev waves degraded to sequential) and the architect's new `plan:` modifier
  (previously the plan ID never propagated, leaving `plan-slice` unresolvable). `failed/` is
  redefined as user-adjudicated (waived). The QA bug loop files each bug as a Fix + Re-verify pair.
  All CLI `for $(ls …)` loops replaced with quote-safe globs.

### Changed
- **Token efficiency.** Check-in no longer force-reads all three reference docs per session (~7k
  tokens, ~80% duplicated) — references are load-on-demand. New `guild meta <ID> [field]` prints
  frontmatter only. The dead `priority:` follow-up modifier was removed everywhere.

---

## [3.1.0] - 2026-07-02

### Changed
- **Parallel development is the default, not the escape hatch.** The architect designs plan slices
  for disjoint file sets and organizes dev tickets into `parallel-group` waves.
- **test-writer now owns unit AND integration tests**, implementing the test plan instead of
  re-deriving scope. `qa-tester` owns e2e only.
- The check-in work cycle flows continuously by default, pausing only on failure, escalation,
  collision, or requirement completion.

### Added
- **New `test-planner` agent** (Sonnet) — inventories the implemented diff into a Changed Files
  Inventory, maps acceptance criteria to unit and integration cases, and writes the plan as
  `PLAN-NNN/slice-test-plan.md`. The diff analysis happens once and is reused three times: the
  test-writer implements from it, and all 4 reviewers scope their reading to it.

---

## [3.0.0] - 2026-06-25

*(from commit)*

### Changed (BREAKING)
- **Directory-based board driven by a deterministic CLI.** Status is the subdirectory a ticket lives
  in (`requirements|plans/{todo,in-progress,done}`, tasks add `failed/`); the `status` frontmatter
  field is removed everywhere. IDs are derived from the filesystem (max existing + 1, archive
  included); the cursor is derived from `tasks/in-progress/`. `state.yaml` holds only
  `last-checkin`.
- **The orchestrator owns all status transitions** (`guild move`); agents only report done/failed
  and never move their own files. All 13 agents updated accordingly.

### Added
- **`scripts/guild`** — a dependency-free CLI (Bash 3.2+): `new req|task|plan`, `next`,
  `path`/`read`/`slice`, `move`, `list`, `board`, `status`, `next-id`, and `is-legacy`/`migrate` to
  convert pre-3.0 flat-file guilds.

---

## [2.0.0] - 2026-06-24

### Changed (BREAKING)
- **Removed `.guild/BOARD.md` entirely.** Task status lives solely in each `TASK-NNN.md`; a new
  `.guild/state.yaml` holds only the cursor and ID counters. The board is rendered as a live view by
  scanning ticket files — eliminating the dual-store reconciliation the orchestrator did every
  cycle.
- **Replaced the three-way sequencing logic** (follow-up declarations + ID-arithmetic auto-triggers
  + magic `depends-on` tokens) with a single cursor that walks tickets in ID order. Removed
  `depends-on`, the `all-developer`/`TASK-RESEARCH` tokens, the `blocked` status, and
  parallel-developer batching.
- **Development is now sequential.** Review remains per-requirement and gated on all implementation
  tickets being done, then fans out to the 4 reviewers in parallel — the only parallelism left.
- Renamed reference `board-format.md` → `state-format.md`.

### Migration
No automatic path — `/guild:clear-board` is the upgrade. Returning check-ins on a pre-2.0 guild are
offered an in-place convert or clear.

---

## [1.8.2] - 2026-06-22

*(from commit)* Release bump; no behavioural change recorded.

## [1.8.1] - 2026-06-21

*(from commit)* Ships the QA-driven fix-loop and chain-consistency repairs.

## [1.8.0] - 2026-06-21

*(from commit)*

### Added
- **The independent QA discipline** — `qa-strategist` and `qa-tester` agents, the `guild:qa` skill,
  and the `guild:qa-mindset` / `guild:qa-artifacts` reference skills.

## [1.7.0] - 2026-06-04

### Added
- `guild:verify-and-fix` — diagnoses and fixes reported errors through a structured five-phase
  workflow: detect/create the project's error-verification guide, collect the error artifact,
  investigate configured log and code sources, propose ranked solutions, then apply a test-driven
  fix.

## [1.6.2] - 2026-05-26

*(from commit)* Refines the auto-review trigger in check-in to fire once all non-review tasks across
all requirements are done, replacing the per-plan trigger after test-writer completion.

## [1.6.1] - 2026-05-24

### Changed
- `guild:svelte-env-vars-check` — stricter server-side enforcement: server files importing from
  `$env/*/public` are now a hard violation (previously advisory); migration step 5.3 added to strip
  the `PUBLIC_` prefix and rewrite imports to `$env/*/private`.

## [1.6.0] - 2026-05-24

### Added
- `guild:svelte-env-vars-check` — audits SvelteKit environment variable usage for PUBLIC/PRIVATE
  compliance and `process.env` violations; reports violations in three categories, optionally
  migrates to the correct patterns with a static/dynamic timing choice, and outputs an env var
  inventory table.

## [1.5.0] - 2026-05-14

### Added
- `guild:discuss` — a context summarizer and discussion facilitator. Open mode scans the
  conversation and groups subjects into a numbered topic map; targeted mode (`discuss [topic]`)
  scopes to a single topic. Wraps up with a closing summary and the decisions reached.

## [1.4.0] - 2026-05-14

### Added
- `guild:create-workflow` — an interactive skill for generating automation workflows (GitHub Actions
  pipelines, Python/Node/shell scripts, Makefiles); silently scans the project stack for
  context-aware suggestions and previews the generated file before writing.

## [1.3.0] - 2026-04-25

### Changed
- Check-in now exhausts all pending `product-owner` tasks before dispatching any `architect` task,
  ensuring requirements are fully written before planning begins.

## [1.2.0] - 2026-04-25

### Added
- `developer-svelte` — a Sonnet-backed specialist agent pre-loaded with Svelte 5 / SvelteKit
  knowledge via four `guild:svelte-*` reference skills (core, build-deploy, advanced,
  best-practices). The architect routes per-slice to it when work touches `.svelte`, `.svelte.ts`,
  `+page.*`, `+layout.*`, `+server.*`, hooks or `svelte.config.js`, and falls back to `developer`
  otherwise.

## [1.1.3] - 2026-04-23

*(from commit)* Check-in prioritizes product-owner tasks before architect dispatch.

## [1.1.2] - 2026-04-22

### Removed
- `guild:commit` — replaced by `software:conventional-commit` rather than maintained twice.

## [1.1.1] - 2026-04-21

### Changed
- `architect` model upgraded from Sonnet to Opus for higher-quality architectural planning.

## [1.1.0] - 2026-04-20

### Added
- `guild:commit` (conventional commits from recent developer tasks, no push) and `guild:release`
  (stamps `CHANGELOG.md`'s Unreleased, archives completed REQs to `.guild/archive/{version}/`,
  creates an annotated git tag).
- A **research gate** on the architect — auto-dispatches a researcher plus a follow-up architect
  task when it cannot plan responsibly without more information.
- `.guild/docs/` — an evergreen knowledge base where the researcher writes topic-keyed findings
  (updated in place on overlap) and the architect reads during codebase analysis. Docs survive both
  `clear-board` and `release`.
- Check-in maintains the `[Unreleased]` section of the repo-root `CHANGELOG.md` as requirements
  complete.

## [1.0.4] - 2026-04-20

### Added
- `guild:clear-board` — wipes all tasks, requirements and plans with confirmation.
  `new-requirement` delegates to it instead of duplicating the clear logic.

## [1.0.3] - 2026-04-20

### Changed
- `new-requirement` prompts to clear the board before adding a new requirement when existing work is
  present.

## [1.0.2] - 2026-04-18

### Changed
- The architect emits per-task plan slices so developers read a scoped brief instead of the full
  plan.
- `researcher` model downgraded to Haiku for cost efficiency.

## [1.0.1] - 2026-04-12

### Added
- `comprehensive-review` skill and `product-reviewer` agent, moved here from the software plugin as
  part of consolidating duplicated agents across plugins.

## [1.0.0] - 2026-04-12

### Added
- Continuous agent orchestration with persistent board management, automatic agent chains
  (product-owner → architect → developers → test-writer → 4 parallel reviewers), and session-based
  work cycles triggered by "check in".

---

## See Also

- [Marketplace CHANGELOG](../../CHANGELOG.md) — the long-form rationale for the v5–v7 entries
- [`docs/architecture.md`](docs/architecture.md) — the current design
- `docs/v5-design.md` — removed in 11.0.0 (it described version 9)
