# shadcn-svelte — Best Practices

Copy-in UI components built on Bits UI and Tailwind. Checked 2026-12-04: CLI `shadcn-svelte` **1.8.2** (Tailwind 4, Svelte 5). Pairs with [`lib-bits-ui.md`](lib-bits-ui.md) and [`lib-tailwind.md`](lib-tailwind.md). The components are copied into the project, so they are project code: read the file before changing how a component behaves.

## Setup

1. Create the project with Tailwind: `npx sv create my-app --add tailwindcss` (or `npx sv add tailwindcss`).
2. Run `npx shadcn-svelte@latest init`. It asks for the base color and the global CSS file (default `src/routes/layout.css`, which it overwrites), the `lib`, `components`, `utils`, `hooks` and `ui` aliases, installs dependencies, adds the `cn` helper and writes CSS variables. Useful flags: `--preset <name>`, `--base-color <name>`, `--css <path>`, `--no-deps-install`.
3. Add components: `npx shadcn-svelte@latest add button` (flags: `-a` all, `-y` skip prompts, `-o` overwrite). Import from the `ui` alias:
   ```svelte
   <script lang="ts">
     import { Button } from '#lib/components/ui/button/index.js';
   </script>
   <Button>Click me</Button>
   ```
4. Change the theme or fonts later with `npx shadcn-svelte@latest apply <preset>` (`--only theme` or `--only font`).

## SvelteKit 3

- The official docs still show `$lib/...` imports. On SvelteKit 3 use the project's alias instead: CLI 1.6.0+ detects `#lib` subpath imports from `package.json` `imports`. Check that the `components.json` aliases (`lib`, `components`, `utils`, `hooks`, `ui`) point at `#lib/...`, and keep file extensions in imports.
- `tsconfig.json` extends `$app/tsconfig`. If `add` fails with `File '$app/tsconfig' not found`, run `npx svelte-kit sync`; CLI 1.7.2+ runs it when `node_modules/$app` is missing (npm can remove that folder after an install).
- Use the CLI 1.7.2 or newer on Kit 3.

## Practices

1. **Add components with the CLI, then own them.** Do not re-copy a component by hand. To re-apply upstream changes use `add <name> -o` and review the diff.
2. **Use `cn` for class merging.** Since CLI 1.7.0 `src/lib/utils.ts` re-exports `cn` from the `cn` package (`export { cn } from 'cn'`), a drop-in for `twMerge(clsx(...))`. An existing local `cn` keeps working; do not rewrite it unless asked.
   ```svelte
   <div class={cn('flex items-center', className)}></div>
   ```
3. **Style through CSS variables and the `class` prop.** Change tokens in `layout.css` (`@theme`, `@theme inline`), not by editing every component. Each element-rendering primitive has a `data-slot` attribute you can target.
4. **Forms:** build them with the `Field` component plus Formsnap and Superforms (see [`lib-superforms.md`](lib-superforms.md)). Wrap each Formsnap pair (control, label, description, errors) in a small `Form.*` component once. Add `novalidate` to the `<form>` if the schema should produce every error, otherwise the browser shows its own tooltips first and Superforms never sees the submission.
5. **Dark mode:** install `mode-watcher`, render `<ModeWatcher />` in the root layout, and use its toggle. Match the `dark` variant to a class in Tailwind (see `lib-tailwind.md`).
6. **Icons:** the manual setup installs `@lucide/svelte`.

## Migrate from older setups

- **Tailwind 3 → 4:** non-breaking for existing apps; new components keep the v3 style until you upgrade. Follow the Tailwind upgrade guide, replace PostCSS with the Vite plugin, update `layout.css`, then re-add components. Details: the shadcn-svelte [Tailwind v4 migration](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/migration/tailwind-v4.md).
- **Svelte 4 → 5:** see the [Svelte 5 migration](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/migration/svelte-5.md): update `components.json`, then upgrade components and dependencies (`bits-ui`, `lucide-svelte` → `@lucide/svelte`).

## Sources

Checked 2026-12-04: docs [CLI](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/cli.md), [SvelteKit installation](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/installation/sveltekit.md), [forms](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/forms/index.md), [dark mode](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/dark-mode/svelte.md), [`cn` changelog](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/changelog/2026-09-cn.md); [CLI changelog](https://github.com/huntabyte/shadcn-svelte/blob/main/packages/cli/CHANGELOG.md) (1.6.0 `#lib`, 1.7.0 `cn`, 1.7.2 `svelte-kit sync`); issues [#2917](https://github.com/huntabyte/shadcn-svelte/issues/2917) (docs still use `$lib`, open) and [#2953](https://github.com/huntabyte/shadcn-svelte/issues/2953).
