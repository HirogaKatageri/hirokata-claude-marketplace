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

`await match(url)` returns the route ID and parameters of a path or URL, or `null` when it is outside the app or no route matches. Relative paths resolve against the current location. During a client-side navigation that is still the page being left, so inside `load` pass `new URL(path, url)` instead.

Since Kit 3.7.1 the server follows the same rules as the browser. The origin of the request and `paths.origin` both count as the app's own, but while prerendering an absolute URL of the app matches only when `paths.origin` is set. In remote `query` and `prerender` functions, which are shared between pages, `resolve` and `asset` return the full path including `paths.base`. ([kit 3.7.1](https://github.com/sveltejs/kit/releases/tag/%40sveltejs%2Fkit%403.7.1), PR [#18194](https://github.com/sveltejs/kit/pull/18194), checked 2027-01-01.)
