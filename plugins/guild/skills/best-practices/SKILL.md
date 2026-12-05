---
name: best-practices
description: >
  This skill should be used when the user asks for best practices or good
  practices, or why a practice is recommended, for unit and integration testing
  ("testing best practices", "flaky tests", "slow tests", "test fixtures",
  "mocking vs fakes") or for Svelte 5 / SvelteKit 3 ("svelte best practices",
  "sveltekit best practices", "svelte performance", "svelte accessibility",
  "sveltekit seo", "sveltekit 3 migration", "svelte deprecations", "svelte 4 to 5
  migration"), or for a library commonly used in Svelte projects ("shadcn-svelte",
  "bits-ui", "tailwind with svelte", "superforms", "tanstack query svelte", "drizzle
  with sveltekit", "better-auth sveltekit", "vitest svelte", "playwright sveltekit"),
  or for Rust ("rust best practices", "rust api design", "rust clippy lints", "rust
  project layout", "rust dependencies", "rust performance", "rust deprecations").
  Not for running a QA pass (use qa) or reviewing a change set (use comprehensive-review).
version: 1.5.0
---

# Best Practices

A router to the guild's best-practice references. Each reference is guidance for one area: what to
do, what to avoid, and why. Read the reference that matches the request, plus any paired page this
file names. Do not read the rest.

**Order of authority:** the project's existing conventions and plan, then the reference. Never
rewrite a project's working conventions to match a reference.

## References

| Area | Read | Covers |
|---|---|---|
| Testing (unit and integration) | `references/testing.md` | What to test and what not to; structure and naming; the test-double boundary; test data and isolation; suite speed; determinism; reporting failures; a finish checklist |
| Svelte 5 / SvelteKit 3 | `references/svelte.md` | Supported versions; state management strategy; server-only modules; performance (loading, rendering); accessibility; SEO; TypeScript; testing with vitest and playwright; error handling; migration and compatibility; official tooling; a hygiene checklist |
| Svelte and SvelteKit deprecations | `references/svelte-deprecations.md` | Every deprecated, removed or legacy Svelte and SvelteKit API, with its status, the version it changed in and its replacement. Pairs with `svelte.md` |
| Svelte and SvelteKit migrations | `references/svelte-migrations.md` | Before and after code for each deprecated pattern: Svelte 4 → 5, SvelteKit 2 → 3, the codemods, and the behaviour changes with no compile error. Pairs with `svelte-deprecations.md` |
| Rust | `references/rust.md` | Supported versions; the core rules; the senior review checklist; an index of the `rust-*.md` pages below |
| Rust API design | `references/rust-api-design.md` | Naming, conversions, builders, `Default`, `#[non_exhaustive]`, sealed traits, semver hazards. Pairs with `rust.md` |
| Rust lints and formatting | `references/rust-lints-and-formatting.md` | Workspace `[lints]`, clippy groups, `unsafe_code = "forbid"`, rustfmt, `#[expect]` over `#[allow]`. Pairs with `rust.md` |
| Rust project layout | `references/rust-project-layout.md` | Workspaces, library plus binary crates, features, MSRV, toolchain file, `Cargo.lock` policy. Pairs with `rust.md` |
| Rust dependencies | `references/rust-dependencies.md` | Choosing crates, minimal features, cargo-deny, cargo-audit, unused dependencies, licenses. Pairs with `rust.md` |
| Rust performance | `references/rust-performance.md` | Measure first, allocations, `Cow`, `Arc`, collections, release profile. Pairs with `rust.md` |
| Rust deprecations | `references/rust-deprecations.md` | Outdated crates, APIs and patterns, with the version the replacement landed in and the replacement. Pairs with `rust.md` |

### Library pages

One page per library commonly used in Svelte and SvelteKit projects. Each states the version it was checked against and cites its sources. Read a page only when the project already depends on that library or the plan names it, plus `svelte.md`.

| Library | Read | Covers |
|---|---|---|
| shadcn-svelte | `references/lib-shadcn-svelte.md` | CLI setup, SvelteKit 3 aliases, `cn`, theming, forms, dark mode, migrations |
| Bits UI | `references/lib-bits-ui.md` | `child` snippet, `forceMount` transitions, state binding, portals, 0.x → 1.x |
| Tailwind CSS 4 | `references/lib-tailwind.md` | `sv add tailwindcss`, class detection, `@reference`, dark mode, v3 → v4 |
| Superforms (Formsnap) | `references/lib-superforms.md` | Adapters per validation library, schema caching, `untrack`, always return `{ form }` |
| TanStack Query | `references/lib-tanstack-query.md` | v6 runes API, SSR in SvelteKit, mutations, 5.x → 6.x |
| Drizzle ORM | `references/lib-drizzle.md` | Server-only `db`, `drizzle-kit` flows, `sv add drizzle` layout, 0.45 vs 1.0 RC |
| Better Auth | `references/lib-better-auth.md` | Server instance, hooks and `locals`, `sveltekitCookies`, trusted origins |
| Vitest | `references/lib-vitest.md` | Client and server projects, Vitest 5 changes, `vitest-browser-svelte` |
| Playwright | `references/lib-playwright.md` | SvelteKit config, locators, web-first assertions, traces |

### Agent practices

One page per guild agent, named for the agent: the craft that agent applies, with the board
mechanics left in its agent file. Agents do not find these pages by skill triggering; each agent
file names its own page by `${CLAUDE_PLUGIN_ROOT}` path in a `Best Practices` section. A user can
also ask for one.

| Agent | Read | Covers |
|---|---|---|
| `developer` | `references/developer.md` | Exploring the codebase; implementation principles; what to write and not write |
| `developer-svelte` | `references/developer-svelte.md` | Exploring a Svelte project; Svelte 5 implementation principles; the validation checklist. Pairs with `svelte.md` |
| `developer-rust` | `references/developer-rust.md` | The senior mindset; exploring a Rust project; which `rust-*` skill to load; implementation principles; the tests it writes; the validation commands. Pairs with `rust.md` |
| `test-writer` | `references/test-writer.md` | Test structure; doubles per level; conventions; what not to test. Pairs with `testing.md` |
| `qa-strategist` | `references/qa-strategist.md` | The strategist's emphasis on the `qa-mindset` pillars; surveying the product surface |
| `qa-tester` | `references/qa-tester.md` | Explore then automate; running the app; what to assert under the hybrid oracle rule; authoring e2e specs. Defers to `qa-mindset` for the discipline |
| `researcher` | `references/researcher.md` | Tools and what to weigh when researching |
| `librarian` | `references/librarian.md` | Which document kind a finding becomes; the decision test; the ADR and page shapes |
| `project-manager` | `references/project-manager.md` | Scope; what to uncover; questioning approach; communication style |
| `strategist` | `references/strategist.md` | Designing the work: components, boundaries, dependency order, parallel waves, risks |

## How to Use

1. Identify the area the request touches. For a test request, read `references/testing.md`. For
   a Svelte or SvelteKit request, read `references/svelte.md`; for a library the project uses,
   also read its `lib-*` page; for upgrading old code, read `svelte-deprecations.md` and
   `svelte-migrations.md`. For a Rust request, read `references/rust.md`, then only the
   `rust-*.md` page the request needs. For a question about how a guild
   agent does its job, read that agent's page. The `test-writer` and
   `developer-svelte` pages pair with `testing.md` or `svelte.md`; read both.
2. Apply the reference to the task at hand. Cite the section when explaining *why* a choice was
   made, so the user can trace the advice.
3. For a "what" or "why" question, answer from the reference and name the section. Do not recite
   the whole page.
4. When the request matches no reference, say so and fall back to the project's own conventions.
   Do not stretch a reference to an area it does not cover.

## Coexistence with Other Skills

- **Testing in a Svelte project:** read both references. Where they differ on framework details
  (vitest, playwright, component testing), `references/svelte.md` wins, and the tool pages
  `references/lib-vitest.md` and `references/lib-playwright.md` win over both for tool details;
  `references/testing.md` still governs the general rules (isolation, determinism, the
  test-double boundary).
- **Testing in a Rust project:** read `references/testing.md` for the general rules and
  `guild:rust-testing` for the Rust tools (nextest, proptest, insta, criterion). Where they differ
  on tooling, `guild:rust-testing` wins.
- **Writing Rust code:** the Rust pages here cover cross-cutting choices only. The language,
  async, services, command-line tools, tests and observability live in `guild:rust-core`,
  `guild:rust-async`, `guild:rust-backend`, `guild:rust-cli`, `guild:rust-testing` and
  `guild:rust-observability`.
- **Writing Svelte code:** the best-practice reference covers cross-cutting choices only. The
  component model, routing and deployment live in `guild:svelte-core`,
  `guild:svelte-build-deploy` and `guild:svelte-advanced`.
- **Product QA and e2e passes:** `guild:qa` and `guild:qa-mindset` own the discipline: pillars,
  hybrid oracle, what-if catalog. `references/qa-strategist.md` and `references/qa-tester.md` add
  only what those two agents do with it, and point back at `qa-mindset`.
- **Reviewing a change set:** `guild:comprehensive-review` runs the `reviewer` agent, and
  `guild:review-lenses` holds the checklist for each lens. There is no reviewer page here.

## Adding a Reference

To add an area (for example API design, logging, database migrations):

1. Create `references/<area>.md` (an agent's page is named for the agent), with no frontmatter,
   written in the same shape: numbered sections, rules with their reasons, and a finish checklist
   where it fits.
2. Add a row to the table above.
3. Add the area's trigger phrases to the `description`, each tied to the area name, so the skill
   loads for it without matching unrelated questions.
