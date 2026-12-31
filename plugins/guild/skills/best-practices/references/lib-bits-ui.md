# Bits UI — Best Practices

Headless, accessible component primitives for Svelte 5. Checked 2026-12-31: `bits-ui` **2.24.5** (peer `svelte` ^5.33, `@internationalized/date` ^3.8.1 for date components). shadcn-svelte is built on it: [`lib-shadcn-svelte.md`](lib-shadcn-svelte.md). Version 1 was a rewrite for Svelte 5; 0.x has a different API.

## Basics

Import the namespace and compose the parts; each part that renders an element accepts `class` and `style`:

```svelte
<script lang="ts">
  import { Accordion } from 'bits-ui';
</script>

<Accordion.Root type="single" class="w-full">
  <Accordion.Item value="a">
    <Accordion.Header><Accordion.Trigger>Title</Accordion.Trigger></Accordion.Header>
    <Accordion.Content>Body</Accordion.Content>
  </Accordion.Item>
</Accordion.Root>
```

## Practices

1. **State: bind it, or control it with function bindings.** Every prop marked `bindable` in a component's API reference can use `bind:`. For logic around changes, use a function binding (Svelte 5.9+):
   ```svelte
   <Accordion.Root type="single" bind:value={() => value, (v) => { if (allowed(v)) value = v; }}>
   ```
2. **Render your own element with the `child` snippet.** It receives `props` that you spread onto your element or component, which keeps the behavior and the accessibility attributes:
   ```svelte
   <Accordion.Trigger>
     {#snippet child({ props })}
       <MyButton {...props}>Toggle</MyButton>
     {/snippet}
   </Accordion.Trigger>
   ```
   Use it for Svelte transitions, scoped styles, your own components or exact DOM control.
3. **Transitions: `forceMount` plus `child`.** Without it, components wait for CSS transitions before unmounting. For Svelte transitions, force mount and render conditionally from the `open` value the snippet receives:
   ```svelte
   <Dialog.Content forceMount>
     {#snippet child({ props, open })}
       {#if open}<div {...props} transition:fly>...</div>{/if}
     {/snippet}
   </Dialog.Content>
   ```
   Wrap this in one reusable component rather than repeating it.
4. **Refs: `bind:ref`.** `bind:ref={el}` gives the rendered element (even through `child`) for focus and measuring.
5. **Portals are explicit.** To render dialog-style content in a portal, wrap it in the matching `.Portal` part (for example `AlertDialog.Portal` around `AlertDialog.Content`).
6. **Submitting from `AlertDialog.Action`** does not close the dialog; close it yourself after the form succeeds.
7. **Global defaults** go in `BitsConfig` (2.22.0 added a `dir` prop for the default reading direction).
8. **Dialog and AlertDialog `Content`** has `preventBodyPointerEvents` (2.21.0). Set it to `false` to let a rendered overlay block the page instead of setting `pointer-events: none` on `<body>`, which restyles every element on large pages.
9. **Escape inside a layer.** From 2.24.4, a control inside a dialog or popover that uses Escape itself (to cancel an edit) calls `event.preventDefault()` on the keydown, and the layer stays open. Older versions close it anyway.
10. **`bits-ui/experimental/agent`** (2.23.0) lets AI agents drive components. It is experimental: use it only when the plan asks.

## Upgrading to 2.24

When a project moves from 2.22 or 2.23, check these behaviour changes:

- **2.24.1:** a `required` multiple `Combobox` blocks submit until something is selected, and `TimeField` clears the bound value when a segment is cleared with Backspace.
- **2.24.4:** a `required` `RatingGroup` with nothing chosen blocks submit (before, it sent `0`). `DateRangeField`, `TimeRangeField` and `DateRangePicker` call `onValueChange` with an empty range when a segment is cleared.
- **2.24.5:** `minDays` and `maxDays` on `RangeCalendar` and `DateRangePicker` count calendar days. Before, a range that crossed the start of daylight saving time, or ended at an earlier time of day than it started, counted one day too few.

## Migrate from 0.x

| 0.x | 1.x and later |
|---|---|
| `el` prop | `ref` prop (`bind:ref`) |
| `asChild` | `child` snippet |
| `transition*` props | `forceMount` and `child` |
| `let:` directives | Snippet props (`children`, `child`) |
| `Accordion.Root multiple` | Required `type="single"` or `"multiple"` |
| `Checkbox.Indicator`, `Checkbox.Input` | `children` snippet gets `checked`; a hidden input renders when `name` is set |
| Dialog-style content rendered in place | Wrap it in the `.Portal` part to render in a portal |
| `builders` on `Button` | `child` snippet |

## Sources

Checked 2026-12-04: [getting started](https://github.com/huntabyte/bits-ui/blob/main/docs/content/getting-started.md), [child snippet](https://github.com/huntabyte/bits-ui/blob/main/docs/content/child-snippet.md), [transitions](https://github.com/huntabyte/bits-ui/blob/main/docs/content/transitions.md), [state management](https://github.com/huntabyte/bits-ui/blob/main/docs/content/state-management.md), [ref](https://github.com/huntabyte/bits-ui/blob/main/docs/content/ref.md), [migration guide](https://github.com/huntabyte/bits-ui/blob/main/docs/content/migration-guide.md), [CHANGELOG](https://github.com/huntabyte/bits-ui/blob/main/packages/bits-ui/CHANGELOG.md) (2.21.0, 2.22.0). Changelog 2.23.0 to 2.24.4 checked 2026-12-30. Changelog 2.24.5, [PR #2405](https://github.com/huntabyte/bits-ui/pull/2405) and the 2.24.5 peer dependencies checked 2026-12-31.
