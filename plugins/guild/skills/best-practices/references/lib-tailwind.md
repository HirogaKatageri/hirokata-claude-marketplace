# Tailwind CSS — Best Practices

Using Tailwind CSS 4 in a Svelte or SvelteKit project. Checked 2026-12-04: `tailwindcss` and `@tailwindcss/vite` 4.3.5. Pairs with [`lib-shadcn-svelte.md`](lib-shadcn-svelte.md). Version 4 targets Safari 16.4+, Chrome 111+ and Firefox 128+; for older browsers stay on 3.4 (`v3-lts` dist-tag, 3.4.19).

## Setup

`npx sv add tailwindcss` is the supported route. It installs `tailwindcss` and `@tailwindcss/vite`, adds the `tailwindcss()` plugin to `vite.config.ts`, writes `@import 'tailwindcss';` to `src/routes/layout.css` and imports that file in `+layout.svelte`. Plugins are chosen with `npx sv add tailwindcss="plugins:typography,forms"` and load in CSS:

```css
/* src/routes/layout.css */
@import 'tailwindcss';
@plugin '@tailwindcss/forms';
@plugin '@tailwindcss/typography';
```

- There is no `tailwind.config.js` and no PostCSS step. Configure the design tokens in CSS with `@theme`. Keep one global stylesheet and import it once, in the root layout.
- Do not add the `@tailwind base/components/utilities` directives: they were removed in v4 (use `@import 'tailwindcss'`).

## Practices

1. **Write complete class names.** Tailwind scans source files as plain text and cannot follow string building. `class="text-{{ color }}-600"` produces nothing. Map the state to full names instead:
   ```svelte
   <script lang="ts">
     let { error = false } = $props();
   </script>
   <p class={[error ? 'text-red-600' : 'text-green-600', 'font-medium']}>...</p>
   ```
   Use `class={[...]}` or `class={{...}}` (Svelte 5.16+) for conditions, not the `class:` directive.
2. **Let the component own its base classes and accept `class`.** Spread `class` last through an array: `class={['rounded px-3', props.class]}`. Merge conflicting utilities with `cn` (see `lib-shadcn-svelte.md`).
3. **Use `@reference` in component `<style>` blocks.** A `<style>` block that uses `@apply` or `@variant` cannot see your theme. Add `@reference` to the main stylesheet at the top of that block, so no CSS is duplicated: `@reference "../app.css";`. Subpath imports work too, so a `#` alias from `package.json` `imports` is allowed. Prefer utility classes in markup over `@apply`.
4. **Class-based dark mode needs a custom variant.** The default `dark:` follows `prefers-color-scheme`. To toggle with a class (for example with `mode-watcher`), add to the stylesheet:
   ```css
   @custom-variant dark (&:where(.dark, .dark *));
   ```
5. **Set a border color.** v4 changed the default for `border-*` and `divide-*` to `currentColor`; write `border-gray-200` where v3 relied on the default.

## Migrate from v3

Run `npx @tailwindcss/upgrade` in a new branch (Node 20+), then review the diff. It moves the config to CSS and updates templates. Check by hand: renamed utilities (`shadow-sm` → `shadow-xs`, `shadow` → `shadow-sm`, `drop-shadow-sm` → `drop-shadow-xs`, `drop-shadow` → `drop-shadow-sm`), the default border color, and the CLI, which is now `@tailwindcss/cli`.

```css
-@tailwind base;
-@tailwind components;
-@tailwind utilities;
+@import 'tailwindcss';
```

## Sources

Checked 2026-12-04: [upgrade guide](https://github.com/tailwindlabs/tailwindcss.com/blob/main/src/docs/upgrade-guide.mdx), [detecting classes](https://github.com/tailwindlabs/tailwindcss.com/blob/main/src/docs/detecting-classes-in-source-files.mdx), [dark mode](https://github.com/tailwindlabs/tailwindcss.com/blob/main/src/docs/dark-mode.mdx), [functions and directives](https://github.com/tailwindlabs/tailwindcss.com/blob/main/src/docs/functions-and-directives.mdx), [`sv add tailwindcss`](https://github.com/sveltejs/cli/blob/main/documentation/docs/30-add-ons/50-tailwind.md) and its [add-on source](https://github.com/sveltejs/cli/blob/main/packages/sv/src/addons/tailwindcss.ts), [Svelte `class`](https://github.com/sveltejs/svelte/blob/main/documentation/docs/03-template-syntax/18-class.md).
