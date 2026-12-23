# SvelteKit form actions

Part of the guild:svelte-build-deploy skill: default and named actions, `fail`, `redirect`, progressive enhancement with `use:enhance`, and reading the result in the page.

## Form Actions

Server-side mutations triggered by `<form>` submissions. Defined in `+page.server.ts`. Form actions are feature-complete and fully supported (new framework work goes into remote functions, which are still experimental):

```ts
// +page.server.ts
import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals }) => ({
  user: locals.user
});

export const actions: Actions = {
  login: async ({ request, cookies }) => {
    const data = await request.formData();
    const email = String(data.get('email') ?? '');
    if (!email) return fail(400, { email, missing: true });

    cookies.set('session', await login(email)); // path defaults to '/'
    redirect(303, '/dashboard');
  },

  logout: async ({ cookies }) => {
    cookies.delete('session', { path: '/' });
    redirect(303, '/');
  }
};
```

```svelte
<!-- +page.svelte -->
<script lang="ts">
  import type { PageProps } from './$types';
  import { enhance } from '$app/forms';
  import { fromAction } from 'svelte/attachments';
  let { form }: PageProps = $props();
</script>

<form method="POST" action="?/login" {@attach fromAction(enhance)}>
  <input name="email" value={form?.email ?? ''} />
  {#if form?.missing}<p>Email required</p>{/if}
  <button>Sign in</button>
</form>

<form method="POST" action="?/logout" {@attach fromAction(enhance)}>
  <button>Log out</button>
</form>
```

- Use `fail(status, data)` for validation errors — keeps user input around as the `form` prop. The enhanced response uses the `fail()` status code.
- `redirect(303, ...)` after a successful POST follows PRG.
- A route has either one `default` action or named actions (`action="?/name"`), not both.
- `enhance` is an action. Svelte 5.62 deprecates `use:`, so attach it with `fromAction` (5.32+). Older projects, and the SvelteKit docs, write `use:enhance`. To pass a submit function, use `{@attach fromAction(enhance, () => ({ formData }) => { ... })}`.
- `enhance` upgrades to fetch+JS but degrades gracefully without it. A form that posts to an action on **another page** now navigates to that page; pass `update({ navigate: false })` in the enhance callback to stay on the current page.
- `update()` options: `reset`, `refreshAll`, `navigate` (`invalidateAll` is a deprecated alias).
- `ActionResult` and `SubmitFunction` types are imported from `$app/forms`.
- `handle` runs before the action but not again before the follow-up `load` — update `event.locals` when an action changes auth cookies.

For type-safe RPC-style mutations, see remote functions in `svelte-advanced` (experimental).
