# Superforms — Best Practices

Server and client form handling for SvelteKit form actions. Checked 2026-12-04: `sveltekit-superforms` **3.1.0** (peers: `@sveltejs/kit` ^2.12.0 or ^3.0.0, `svelte` ^5.56.4). 3.0.0 had no breaking changes beyond those peer versions. Formsnap (`formsnap` 2.1.0) wires Superforms state to markup; shadcn-svelte's form guide uses both ([`lib-shadcn-svelte.md`](lib-shadcn-svelte.md)). SvelteKit remote `form` functions are experimental and are a different route: use Superforms only with form actions.

## Setup

`npm i -D sveltekit-superforms` plus one validation library. Pick the adapter that matches the installed library: `zod4` and `zod4Client` for Zod 4, `zod` and `zodClient` for Zod 3, `valibot`, `arktype`, `yup`, `vine`, `typebox`, `superstruct`, `effect`, `joi`, `classvalidator`, `schemasafe`, and `standard` for any Standard Schema library. All come from `sveltekit-superforms/adapters`. The `standard` adapter needs the `defaults` option.

```ts
// schema.ts — a shared file (not .server), so the client can validate with the same schema
import { z } from 'zod';
export const schema = z.object({ name: z.string().min(2) });
```

```ts
// +page.server.ts
import { fail } from '@sveltejs/kit';
import { superValidate, message } from 'sveltekit-superforms';
import { zod4 } from 'sveltekit-superforms/adapters';
import { schema } from './schema'; // module top level, never created inside load

export const load = async () => ({ form: await superValidate(zod4(schema)) });

export const actions = {
  default: async ({ request }) => {
    const form = await superValidate(request, zod4(schema));
    if (!form.valid) return fail(400, { form });
    // use form.data here
    return message(form, 'Saved');
  }
};
```

```svelte
<!-- +page.svelte -->
<script lang="ts">
  import { fromAction } from 'svelte/attachments';
  import { superForm } from 'sveltekit-superforms';
  import { zod4Client } from 'sveltekit-superforms/adapters';
  import { untrack } from 'svelte';
  import { schema } from './schema';

  let { data } = $props();
  const { form, errors, message, enhance } = superForm(untrack(() => data.form), {
    validators: zod4Client(schema)
  });
</script>

<form method="POST" {@attach fromAction(enhance)}>
  {#if $message}<p>{$message}</p>{/if}
  <input name="name" bind:value={$form.name} aria-invalid={$errors.name ? 'true' : undefined} />
  {#if $errors.name}<span>{$errors.name}</span>{/if}
  <button>Save</button>
</form>
```

## Practices

1. **Define the schema at module top level.** The adapter is memoized by its arguments, so a schema, its options and its defaults must stay the same objects. Creating them inside `load` defeats the cache. Put the schema in a shared file (not `.server`) so the client can validate with the same one.
2. **Always return `{ form }`** (directly or through `message`, `setError`, `fail(400, { form })`) in every code path of a load function and action, except when you call `redirect` or `error`. Otherwise errors and messages never reach the client.
3. **Wrap the initial value in `untrack`** in runes mode: `superForm(untrack(() => data.form))`. `superForm` owns the state after it starts; it must not re-initialize when the page data changes.
4. **One `superForm` instance per form**, and every input needs a `name` attribute (unless you use nested data).
5. **Validate on both sides.** Client validation (`validators`) is for speed and needs JavaScript and `enhance` (attached with `fromAction`, because Svelte 5.62 deprecates `use:`; the Superforms docs still write `use:enhance`); the server `superValidate` is the one that counts. This `enhance` is Superforms' own, so do not write `{@attach enhance()}` for it; on SvelteKit 3.7.0 Superforms 3.1.0 still causes Kit's `enhance_action_deprecated` dev warning from inside the library. The full adapter (`zod4`, not `zod4Client`) is needed if you switch schemas on the client.
6. **Fill the form from the database** by passing the data first: `superValidate(user, zod4(schema))`; errors show for populated forms but not for empty ones.
7. **Use the browser's validation attributes** with `{...$constraints.name}` (`required`, `minlength`, `pattern`) from the schema, and add `novalidate` to the `<form>` if the schema should produce every message.
8. **Do not put secrets or large objects in `form.data`.** The whole object is sent to the client when you return it.
9. **Debug with `SuperDebug`** while building, and remove it before release.

## Sources

Checked 2026-12-04: [CHANGELOG](https://github.com/ciscoheat/sveltekit-superforms/blob/main/CHANGELOG.md) (3.0.0, 3.1.0, 2.30.0 Standard Schema), [adapter exports](https://github.com/ciscoheat/sveltekit-superforms/blob/main/src/lib/adapters/index.ts), [get started](https://superforms.rocks/get-started), [API](https://superforms.rocks/api), [client validation](https://superforms.rocks/concepts/client-validation); shadcn-svelte [forms guide](https://github.com/huntabyte/shadcn-svelte/blob/main/docs/content/forms/index.md) (`novalidate`); `npm view sveltekit-superforms@3.1.0 peerDependencies`.
