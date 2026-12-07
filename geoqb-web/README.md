# GeoQB dashboard

A web dashboard for the [GeoQB API](../geoqb-api/), built with Next.js 14, React 18,
TanStack Query, Zustand and Tailwind CSS.

Status: **preview.** It is useful to look at the stacks an agent or a script has built. It
cannot run queries yet.

## What works

| Page | Path | State |
|---|---|---|
| Landing page | `/` | Static marketing page |
| Sign up, log in | `/auth/signup`, `/auth/login` | Work against the API; the login token is kept in the browser's local storage |
| Overview | `/dashboard` | Lists workspaces and counts layers. "Queries This Month" always shows 0. |
| Workspaces | `/dashboard/workspaces` | List, create (name and description only, no area) and delete |
| Workspace detail | `/dashboard/workspaces/{id}` | Lists layers with status, feature count, resolution and bounding box; adds a layer from one tag and a bounding box; rebuilds and deletes layers. Shows a "TigerGraph" name that is not connected to anything. |
| Settings | `/dashboard/settings` | Shows the account. Saving the profile and changing the password are not implemented. |
| Billing | `/dashboard/billing` | **Static mock.** Plans, prices and the payment card are hard-coded. There is no billing backend. |

Not there yet: workspace areas, catalog search, profiles, uploads, any query, maps. A layer
editor is in development on a separate branch.

## Run it

You need Node.js 18 or later and a running API, for example from `demo/start.sh` in the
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
so open the dashboard at `localhost`, not `127.0.0.1`.

## Configuration

| Variable | Default | |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API base URL as the browser sees it. Fixed at build time for `npm run build`. |

Put it in `.env.local` (copy [`.env.local.example`](.env.local.example)) or in the environment.

## Checks

```bash
npm run lint
npm run type-check
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run build
```

All three pass. There are no tests. All API calls are in `src/lib/api.ts`.

The Dockerfiles are drafts; see [Deployment](../docs/DEPLOYMENT.md).
