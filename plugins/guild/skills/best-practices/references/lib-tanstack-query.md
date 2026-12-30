# TanStack Query — Best Practices

Client-side caching, polling and mutations for Svelte. Checked 2026-12-30: `@tanstack/svelte-query` **6.4.15** (peer `svelte` ^5.25.0; built on `@tanstack/query-core` 5). Version 6 is a rewrite for runes: it replaces the store-based API of 5.x. For loading data on navigation, plain SvelteKit `load` functions and form actions are simpler; add TanStack Query where you need client caching, refetching, polling or optimistic updates.

## Setup

```svelte
<!-- src/routes/+layout.svelte -->
<script lang="ts">
  import { browser } from '$app/env'; // SvelteKit 2: $app/environment
  import { QueryClient, QueryClientProvider } from '@tanstack/svelte-query';
  let { children } = $props();

  const queryClient = new QueryClient({
    defaultOptions: { queries: { enabled: browser } } // do not run queries during SSR
  });
</script>

<QueryClientProvider client={queryClient}>{@render children()}</QueryClientProvider>
```

```svelte
<script lang="ts">
  import { createQuery } from '@tanstack/svelte-query';

  const todos = createQuery(() => ({
    queryKey: ['todos'],
    queryFn: () => fetch('/api/todos').then((r) => r.json())
  }));
</script>

{#if todos.isPending}<p>Loading…</p>
{:else if todos.isError}<p>{todos.error.message}</p>
{:else}{#each todos.data as todo (todo.id)}<p>{todo.title}</p>{/each}{/if}
```

## Practices

1. **Pass options as a function:** `createQuery(() => ({ ... }))`. The function is tracked, so state you read inside it (`$state`, props) re-runs the query with no store or `$derived` wrapper.
2. **Do not destructure the result** and do not use `$`. The return value is a proxy whose properties resolve on read; read `query.data` in the template or inside an effect.
3. **Disable queries on the server** with `enabled: browser`. Otherwise they keep running after the HTML is sent.
4. **Set `staleTime` above 0 when you prefetch on the server** (for example `60 * 1000`), so the client does not refetch at once.
5. **Prefetch with `initialData` or `queryClient.query`.** Simplest: return data from `load` and pass it as `initialData` (works with `+page.server.ts`; `dataUpdatedAt` is the page load time). Fewer props to pass down: create the `QueryClient` in `+layout.ts`, return it, wrap the app in `<QueryClientProvider client={data.queryClient}>`, and in `+page.ts` call `await queryClient.query({ queryKey, queryFn }).catch(noop)` using the `fetch` from `load`. This second way does not work with `+page.server.ts` / `+layout.server.ts`, and the API must be reachable from the browser.
6. **Invalidate after a mutation.** Return the promise so the mutation stays pending until the refetch is done:
   ```ts
   const add = createMutation(() => ({
     mutationFn: (text: string) => fetch('/api/todos', { method: 'POST', body: JSON.stringify({ text }) }),
     onSettled: (_d, _e, _v, _r, context) => context.client.invalidateQueries({ queryKey: ['todos'] })
   }));
   ```
7. **Optimistic updates:** in `onMutate` cancel the query, snapshot with `getQueryData`, write with `setQueryData` and return the snapshot; in `onError` restore it; in `onSettled` invalidate. Or render `mutation.variables` while `mutation.isPending`.
8. **Keep query keys structured and shared**, for example `['todos', id]`, built by one helper next to the `queryFn`, and use `queryOptions()` to share key and function between components.
9. **With `experimental_createQueryPersister`,** a `setQueryData` made while a save is scheduled is not stored: storage keeps the fetched data (`@tanstack/query-persist-client-core` 5.108.11+). Call `persistQueryByKey()` to save your manual update.

## Migrate from 5.x (stores) to 6.x

```ts
-const query = createQuery({ queryKey: ['todos'], queryFn: fetchTodos });
+const query = createQuery(() => ({ queryKey: ['todos'], queryFn: fetchTodos }));
```

```svelte
-{#if $query.isSuccess}{#each $query.data as t}...
+{#if query.isSuccess}{#each query.data as t}...
```

```ts
-const interval = writable(1000);
-const q = createQuery(derived(interval, ($i) => ({ queryKey: ['x'], queryFn, refetchInterval: $i })));
+let interval = $state(1000);
+const q = createQuery(() => ({ queryKey: ['x'], queryFn, refetchInterval: interval }));
```

Make sure the component is in runes mode (a leftover store can keep it in legacy mode): add `<svelte:options runes={true} />` per file, or set `compilerOptions.runes` project-wide once no store syntax is left.

## Sources

Checked 2026-12-04: [migrate v5 → v6](https://github.com/TanStack/query/blob/main/docs/framework/svelte/migrate-from-v5-to-v6.md), [quick start](https://github.com/TanStack/query/blob/main/docs/framework/svelte/quick-start.md), [SSR and SvelteKit](https://github.com/TanStack/query/blob/main/docs/framework/svelte/ssr.md), [mutations](https://github.com/TanStack/query/blob/main/docs/framework/svelte/guides/mutations.md), [optimistic updates](https://github.com/TanStack/query/blob/main/docs/framework/svelte/guides/optimistic-updates.md); `npm view @tanstack/svelte-query@6.4.7 peerDependencies`. Checked 2026-12-30: [svelte-query CHANGELOG](https://github.com/TanStack/query/blob/main/packages/svelte-query/CHANGELOG.md) 6.4.8 to 6.4.15 (dependency updates only), [query-core CHANGELOG](https://github.com/TanStack/query/blob/main/packages/query-core/CHANGELOG.md) to 5.109.0, [persister CHANGELOG](https://github.com/TanStack/query/blob/main/packages/query-persist-client-core/CHANGELOG.md). The SSR docs import `browser` from `$app/environment`; on SvelteKit 3 that module is deprecated in favour of `$app/env` (see `svelte-deprecations.md`).
