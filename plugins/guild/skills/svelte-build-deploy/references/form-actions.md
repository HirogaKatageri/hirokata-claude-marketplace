# SvelteKit form actions

Part of the guild:svelte-build-deploy skill: default and named actions, `fail`, `redirect`, progressive enhancement with `enhance`, and reading the result in the page.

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
  let { form }: PageProps = $props();
</script>

<form method="POST" action="?/login" {@attach enhance()}>
  <input name="email" value={form?.email ?? ''} />
  {#if form?.missing}<p>Email required</p>{/if}
  <button>Sign in</button>
</form>

<form method="POST" action="?/logout" {@attach enhance()}>
  <button>Log out</button>
</form>
```

- Use `fail(status, data)` for validation errors — keeps user input around as the `form` prop. The enhanced response uses the `fail()` status code.
- `redirect(303, ...)` after a successful POST follows PRG.
- A route has either one `default` action or named actions (`action="?/name"`), not both.
- `{@attach enhance()}` needs Kit 3.7.0+. To pass a submit function, use `{@attach enhance(({ formData }) => { ... })}`. From 3.7.0 `use:enhance` still works but warns `enhance_action_deprecated` in dev, and so does `fromAction(enhance)`. On an older Kit `{@attach enhance()}` does not work: keep `use:enhance`, or with Svelte 5.62+ use `{@attach fromAction(enhance)}` (`fromAction` from `svelte/attachments`). See the [form actions docs](https://svelte.dev/docs/kit/form-actions#Progressive-enhancement).
- `enhance` upgrades to fetch+JS but degrades gracefully without it. A form that posts to an action on **another page** now navigates to that page; pass `update({ navigate: false })` in the enhance callback to stay on the current page.
- `update()` options: `reset`, `refreshAll`, `navigate` (`invalidateAll` is a deprecated alias).
- `ActionResult` and `SubmitFunction` types are imported from `$app/forms`.
- `handle` runs before the action but not again before the follow-up `load` — update `event.locals` when an action changes auth cookies.

For type-safe RPC-style mutations, see remote functions in `svelte-advanced` (experimental).
