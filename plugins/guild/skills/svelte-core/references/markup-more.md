# More Svelte 5 markup

**Contents**

- `await` expressions (experimental)
- Declaration tags `{const}` / `{let}` (5.56+)
- Snippets and `{@render}`
- Other markup tags
- Bindings
- `class` and `style`
- `use:` actions and `{@attach}`

Part of the guild:svelte-core skill: `await` expressions, declaration tags, snippets and `{@render}`, the other markup tags, bindings, `class` and `style`, and `use:` actions and `{@attach}`.

### `await` expressions (experimental)

Flag: `compilerOptions.experimental.async: true` (5.36+). Only use if the project already enables it or the task asks for it. The flag is expected to be removed in Svelte 6.

```svelte
<p>{await getGreeting(name)}</p>
```

- `await` works at the top level of `<script>`, inside `$derived(...)`, and in markup.
- In a SvelteKit 3 project the flag goes in `vite.config`: `sveltekit({ compilerOptions: { experimental: { async: true } } })`. `svelte.config.js` is not supported in SvelteKit 3. In a SvelteKit 2 or plain Svelte + Vite project it goes in `compilerOptions` in `svelte.config.js`.
- Loading and error UI comes from `<svelte:boundary>` (`pending` / `failed` snippets) and `$effect.pending()` — see `svelte-advanced`.
- Independent `await`s in markup run in parallel. Sequential `$derived(await ...)` calls in the script create a waterfall on first run (Svelte logs an `await_waterfall` warning at runtime).

### Declaration tags `{const}` / `{let}` (5.56+)

Declare values anywhere in the template. They are lexically scoped to the surrounding block.

```svelte
{#each boxes as box}
  {const area = box.width * box.height}
  <p>{box.width} × {box.height} = {area}</p>
{/each}

{#if editing}
  {let name = $state(user.name)}
  {const greeting = $derived(`Hello ${name}`)}
  <input bind:value={name} />
  <p>{greeting}</p>
{/if}
```

- Reactive values need `$state` / `$derived` explicitly.
- Declaration tags only work in runes mode (not in legacy-mode components).
- `{@const x = y}` is **deprecated** (warns in runes mode since 5.62). In new code on 5.56+, use `{const x = $derived(y)}`. On older versions, keep using `{@const}` (it can only be the direct child of a block, component or `<svelte:boundary>`).

### Snippets and `{@render}`

Snippets are reusable markup chunks. They replace slots (`<slot>`, `$$slots` and `<svelte:fragment>` are deprecated).

```svelte
<!-- Define -->
{#snippet row(item)}
  <tr><td>{item.name}</td><td>{item.price}</td></tr>
{/snippet}

<!-- Render -->
<table>
  {#each items as item (item.id)}
    {@render row(item)}
  {/each}
</table>
```

- Parameters can have defaults and be destructured, but rest parameters are not allowed.
- Snippets are lexically scoped and can be recursive. Top-level snippets can be referenced inside `<script>`.
- Snippets that don't use instance state can be exported from `<script module>` (5.5+): `export { row };`.

Children of a component become a snippet named `children`:

```svelte
<!-- Card.svelte -->
<script>
  let { children } = $props();
</script>
<div class="card">{@render children?.()}</div>

<!-- Usage -->
<Card>Hello</Card>
```

Pass named snippet props by declaring them inside the component tag, or explicitly as props (`<DataTable {header} {row} />`):

```svelte
<DataTable {items}>
  {#snippet header()}<tr><th>Name</th></tr>{/snippet}
  {#snippet row(item)}<tr><td>{item.name}</td></tr>{/snippet}
</DataTable>
```

Type a snippet prop with `import type { Snippet } from 'svelte'` (arguments as a tuple):

```ts
let { row }: { row: Snippet<[Item]> } = $props();
```

### Other markup tags

- `{@html string}` — inject raw HTML. Sanitize first; XSS risk. The content is not scoped by component styles.
- `{@debug var1, var2}` — **deprecated since 5.60.1**; use `$inspect(...)` in new code. Pauses in devtools when listed values change (variable names only).
- `{@attach fn}` (5.29+) — attach reactive behaviour to an element (see `svelte-advanced`).

### Bindings

```svelte
<input bind:value={name} />
<input type="checkbox" bind:checked={agreed} />
<input type="number" bind:value={age} />      <!-- numeric inputs bind numbers -->
<input type="file" bind:files />
<select bind:value={selected}>...</select>
<textarea bind:value={text}></textarea>

<video bind:duration bind:currentTime bind:paused>...</video>

<div bind:clientWidth={w} bind:clientHeight={h}>...</div>
<div bind:this={el}>...</div>
```

- `bind:this` is `undefined` until the component mounts; read it in an effect or event handler.
- Binding to a component prop requires `$bindable` on the child.
- `defaultValue` / `defaultChecked` set the value restored on form reset (5.6+). `<select bind:value defaultValue="b">` works since 5.57. Before 5.63.1, server rendering of an `<input>` dropped them when `value` / `checked` was `null` or `undefined`, so a form submitted before hydration sent the wrong value.

Function bindings (5.9+) — a getter and a setter. Prefer these over effects for linked or transformed inputs:

```svelte
<input bind:value={() => name, (v) => name = v.toUpperCase()} />

<!-- read-only binding: use null as the getter -->
<div bind:clientWidth={null, redraw}>...</div>
```

### `class` and `style`

```svelte
<div class={['btn', { active, large: size === 'lg' }]}>...</div>
<div class={[faded && 'opacity-50', props.class]}>...</div>
<div style:color={theme.primary} style:--gap="8px">...</div>
```

- `class` accepts strings, arrays, or objects (5.16+), using the same rules as `clsx`. Type it with `ClassValue` from `svelte/elements` (5.19+).
- Use the `class` attribute, not the `class:` directive: `class:` is deprecated since 5.62 (`npx sv migrate class` rewrites it).
- `style:` directives win over the `style` attribute. Use `style:--name={value}` to pass JavaScript values to CSS.

### `use:` actions and `{@attach}`

```svelte
<div {@attach tooltip('Hello')}>...</div>
```

`use:` is deprecated since 5.62. On 5.29+ write `{@attach}` (see `guild:svelte-advanced`), and reuse an existing action with `{@attach fromAction(tooltip, () => 'Hello')}` (5.32+). Keep `use:` only on older versions.
