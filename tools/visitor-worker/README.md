# Visitor statistics

The site stays on GitHub Pages. The optional [Cloudflare Worker](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/) has one SQLite-backed [Durable Object](https://developers.cloudflare.com/durable-objects/get-started/). No DNS change, separate database ID, public token or API key in the site is needed.

## Deployment

1. Review the Worker name in `wrangler.toml` and the origin allowlist in `worker.mjs`. Check the signed-in Cloudflare account and plan. Do not overwrite an existing unrelated Worker. Log in using Wrangler's browser prompt; never put credentials in the repository.
2. From the repository root, after approval to deploy, run:

   ```sh
   npx wrangler@4.176.2 login --scopes account:read user:read workers_scripts:write
   npx wrangler@4.176.2 whoami
   npx wrangler@4.176.2 deploy --config tools/visitor-worker/wrangler.toml --strict
   ```

3. Use the actual HTTPS origin from the output, without a trailing slash. Check it before enabling collection:

   ```sh
   curl -fsS -H 'Origin: https://junkejiang.com' 'https://junkejiang-visitors.junkejiang-academic-github-io.workers.dev/stats'
   ```

   On a new deployment, expect empty country, device and source counts and 30 zero daily counts. This GET does not increment a counter. Opening the endpoint as a standalone browser page without an allowed Origin returns 403.
4. Set `visitorApi` in `js/profile.js` to that origin. Publish the site through its usual GitHub Pages workflow. Setting it back to an empty string disables both reads and writes in the site. Keep credentials, local Wrangler state and any test database outside the published directory.

## Counting and privacy

Each visit is an estimate, not a distinct person. One sessionStorage flag per origin and browser tab suppresses repeated writes across pages, reloads and language changes. The flag is not an identifier and is never sent. Private browsing, tabs copied from another tab, blocked requests, privacy controls and bots affect counts. A tab with denied storage does not post. The site does not send a cookie, a referrer URL or a request body. It classifies sources locally into fixed categories. DNT and GPC suppress recording; loading the map can still request the aggregate statistics.

Cloudflare processes incoming requests. The Worker uses only the [country or region code](https://developers.cloudflare.com/workers/runtime-apis/request/#incomingrequestcfproperties) and a coarse device classification. It does not write IPs, browser strings, coordinates, request logs, individual events or cross-tab identifiers to storage. Four separate histograms store cumulative country, source and device counts and rolling UTC day counts (older days are pruned on the next visit). Unknown locations count towards totals but have no marker. No historical traffic is inferred. The read endpoint returns public aggregates, including small counts. The origin allowlist and bot checks discourage incidental traffic; they do not prove a human visited or prevent intentional inflation.

## Local checks

Use temporary dependencies outside the website root. These commands do not deploy anything:

```sh
deps=$(mktemp -d)
npm install --prefix "$deps" wrangler@4.176.2 miniflare@5.20261217.1
NODE_PATH="$deps/node_modules" node --test tools/visitor-worker/test.cjs
"$deps/node_modules/.bin/wrangler" deploy --dry-run --config tools/visitor-worker/wrangler.toml --outdir "$deps/out"
```

## Offline geographic assets

The checked-in assets are sufficient for normal builds. `tools/build_visitor_assets.cjs` samples [Natural Earth 5.1.2 map units](https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_50m_admin_0_map_units.geojson) (public domain) into a dot lattice and representative label positions. Three.js maths is bundled separately under its MIT licence. To reproduce them from the repository root:

```sh
deps=$(mktemp -d)
npm install --prefix "$deps" three@0.188.0 esbuild@0.28.2 @turf/bbox@7.5.1 @turf/boolean-point-in-polygon@7.5.1
curl -fsSL https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_map_units.geojson -o "$deps/regions.geojson"
NODE_PATH="$deps/node_modules" node tools/build_visitor_assets.cjs "$deps/regions.geojson"
```
