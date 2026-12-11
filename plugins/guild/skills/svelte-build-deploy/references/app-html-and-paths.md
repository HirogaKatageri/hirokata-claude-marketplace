# `app.html`, links and paths

Part of `guild:svelte-build-deploy`. Read it when the work touches `src/app.html`, base paths, asset paths or links.

Edit `src/app.html` to customize the HTML shell:

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    %sveltekit.head%
  </head>
  <body data-sveltekit-preload-data="hover">
    <div style="display: contents">%sveltekit.body%</div>
  </body>
</html>
```

Other placeholders: `%sveltekit.assets%`, `%sveltekit.nonce%`, `%sveltekit.version%`, `%sveltekit.env.NAME%` (public vars only).

Link options go on `<a>` or any ancestor: `data-sveltekit-preload-data` (`hover` | `tap`), `data-sveltekit-preload-code` (`eager` | `viewport` | `hover` | `tap`), `data-sveltekit-reload`, `data-sveltekit-replacestate`, `data-sveltekit-reset="false"` (keep scroll and focus). Disable an option with `"false"` — `"off"` was removed.

Build app-internal URLs with `$app/paths` so `paths.base` is respected. Paths take **no leading slash**; route IDs do:

```ts
import { asset, resolve } from '$app/paths';
asset('logo.png');
resolve('blog/hello-world');
resolve('/blog/[slug]', { slug: 'hello-world' });
```

`base`, `assets` and `resolveRoute` exports were removed from `$app/paths`.
