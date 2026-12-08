# GeoQB dashboard

A web dashboard for the [GeoQB API](../geoqb-api/), built with Next.js 16, React 19,
TanStack Query, Zustand, Tailwind CSS and Leaflet.

Status: **preview.** You can create stacks on a map, build layers from a layer library with an
editor and a live preview, set up an example stack that explains itself, and look at what an
agent or a script has built. Profiles and the queries (scores, supply and demand, market
shares) are not in the dashboard yet, apart from the example's best places; use the API or an
agent for those.

The design, the idea of a layer definition as a reusable asset and the screens are described in
[`docs/UI_CONCEPT.md`](../docs/UI_CONCEPT.md) (German).

## What works

| Page | Path | State |
|---|---|---|
| Landing page | `/` | Static page: what GeoQB does, license and OpenStreetMap attribution |
| Sign up, log in | `/auth/signup`, `/auth/login` | Work against the API; the login token is kept in the browser's local storage. There is no password reset, and the login page says so: neither the dashboard nor the API can reset or change a password, and whoever runs the server can only replace it directly in the database ([Security](../SECURITY.md#security-properties-of-the-api)). A login lasts 30 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES` in the API) and is not renewed. After that, actions fail with "Could not validate credentials" or "Not authenticated", and lists can look empty; reloading the page leads to the login. |
| Overview | `/dashboard` | Lists stacks, counts layers and shows the plan; sets up the example or opens it. It does not show query usage, because the API has no endpoint for it. |
| Stacks | `/dashboard/workspaces` | List and delete stacks; create a stack by picking center and radius (up to 25 km) on a map; set up the example |
| Stack | `/dashboard/workspaces/{id}` | Area and grid; per layer tags, counting settings, status, feature count and its link to the library ("out of date · update" when the definition changed, "differs from library · reset" when the layer was changed in the stack, both ask before they overwrite; "not in library · keep"); edit, rebuild and delete layers, also a layer whose build stopped with the API ("Build stopped"); statistics on request once a layer is built (counts as one query); for the example stack: what it shows, the role and profile weight of each layer, the build progress with "Try again" for a failed or stopped build and a hint when the servers are slow, four questions to ask, its five best places on request once a layer is built (counts as one query), numbered on the map, and which of the example's layers were changed or deleted in the copy |
| Layer library | `/dashboard/layers` | Your saved layer definitions, searched by name, description, topic and tags, and the catalog, which the API also searches by German keywords such as "bibliothek"; build a definition in a stack with one click. Each card counts the layers built from it that are out of date or differ from it. |
| Layer editor | `/dashboard/layers/edit` | Define tags, value tag, polarity, weight, reach and `max_count`, with checks as you type, a decay curve for the reach, and a preview of what the tags find around a stack, in the box a build loads (counts, coverage, examples, map). Save to the library, or save and build; a saved definition without changes is built as it is ("Build in …"). The editor shows a layer's statistics on request (Show statistics), as the stack page does; each load counts as one query. Saving a layer whose build stopped with the API also builds it. |
| Settings | `/dashboard/settings` | **Design preview.** Shows name, e-mail and plan. Profile and password changes, two-factor authentication and notifications are not implemented, in the dashboard or in the API; the forms are disabled and the page says so. It also says that there is no supported way yet to change a password or e-mail address or to delete an account. |
| Billing | `/dashboard/billing` | **Design preview.** Plans and prices are not real and there is no billing backend; the page says so, and its buttons are disabled. |

Not there yet: editing profiles, query and analysis screens (apart from statistics, the
example's best places are the only answer shown), uploads, API keys, an agent activity view
and hexagon maps. `docs/UI_CONCEPT.md` section 5 sketches some of them. An agent or a script
needs an API key of the account it works for; create one with a login token and
`POST /api/v1/api-keys`, see [API key](../docs/API.md#api-key-scripts-agents).

A stack layer or a library definition may have no reach of its own, for example one an agent
built without `reach_m`. A score then uses the reach given in the query, 1000 m unless the
query sets another. The editor keeps it that way and says so at the reach; it saves a reach
only when you set one, and "Use the reach given in the query again" takes that back before you
save. Saving sends only the fields you changed, so editing a description does not raise the
version of a definition.

## Run it

You need Node.js 22.13 or later and a running API, for example from `demo/start.sh` in the
repository root.

```bash
cd geoqb-web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

Open `http://localhost:3000` and log in. With the demo the account is
`demo@geoqb.local.example.com` with the password `geoqb-local-demo`. The first page load
compiles the app and takes a while.

The API must list the dashboard's origin in `CORS_ORIGINS` (default `http://localhost:3000`),
so open the dashboard at `localhost`, not `127.0.0.1`. With `npm run dev`, a page opened at
`127.0.0.1` does not even become interactive: Next.js blocks its development connection for
other hosts, and "Sign In" only reloads the page.

If the login page says "The GeoQB API cannot be reached" while the API is running, the browser
blocked the request because the page's address is not in `CORS_ORIGINS`. Check that the
address bar shows exactly `http://localhost:3000`: when port 3000 is taken, `next dev` moves to
3001 and only prints a warning. Free port 3000, or allow the other address too. For the demo:

```bash
demo/start.sh stop
CORS_ORIGINS='["http://localhost:3000","http://localhost:3001"]' demo/start.sh
```

## Configuration

| Variable | Default | |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API base URL as the browser sees it |
| `NEXT_PUBLIC_TILE_URL` | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | Map tile server |
| `NEXT_PUBLIC_TILE_ATTRIBUTION` | `© OpenStreetMap contributors`, linked to the copyright page | Attribution shown on the map; set it when you change the tile server |

All three are fixed at build time for `npm run build`. Put them in `.env.local` (copy
[`.env.local.example`](.env.local.example)) or in the environment.

The default tiles come from the OpenStreetMap Foundation's tile server, which is meant for
light use and has a [usage policy](https://operations.osmfoundation.org/policies/tiles/). Fine
for demos; for regular use by a team, use another tile provider.

## Checks

```bash
npm run lint
npm run type-check
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run build
```

`npm run build` downloads the Inter font from Google Fonts (`fonts.googleapis.com` and
`fonts.gstatic.com`) and fails without access to them; `npm run dev` uses a fallback font
instead. The built dashboard serves the font itself, so browsers do not contact Google.

There are no tests. All API calls are in `src/lib/api.ts`.

The Dockerfiles are drafts; see [Deployment](../docs/DEPLOYMENT.md).
