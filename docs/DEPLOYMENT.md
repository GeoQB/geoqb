# Deployment

**Status: there is no verified way to deploy GeoQB yet.** The only setup that has been run end
to end is the local demo ([Getting started](GETTING_STARTED.md)): API on SQLite, MCP server
over stdio and the dashboard on one machine, either directly with `demo/start.sh` and the
dashboard in development mode, or in Docker containers.

The repository contains deployment files for Docker Compose, Kubernetes on Google Cloud and
Terraform. They were written as drafts for a hosted service and **have never run end to end**.
This page says what each file is meant to do, what is known to be wrong with it, and what a
working deployment would need. It is a review of the files, not a guide. The files are still
drafts; small fixes made to them are mentioned where they matter.

Files covered: [`docker-compose.dev.yml`](../docker-compose.dev.yml),
[`docker-compose.prod.yml`](../docker-compose.prod.yml), [`nginx.conf`](../nginx.conf),
[`geoqb-api/Dockerfile`](../geoqb-api/Dockerfile),
[`geoqb-api/Dockerfile.dev`](../geoqb-api/Dockerfile.dev),
[`geoqb-web/Dockerfile`](../geoqb-web/Dockerfile),
[`geoqb-web/Dockerfile.dev`](../geoqb-web/Dockerfile.dev), [`Makefile`](../Makefile),
[`start.sh`](../start.sh), [`start.bat`](../start.bat), [`k8s/`](../k8s/),
[`terraform/`](../terraform/) and the workflows in [`.github/workflows/`](../.github/workflows/).

## How this review was done

- Every file was read against the code on this branch.
- `docker compose config` was run on both draft compose files; both parse, the production file
  only with `SECRET_KEY` and `POSTGRES_PASSWORD` set (each with a warning that the `version`
  attribute is obsolete).
- At first no image was built and no container was started: the machine used had a Docker
  client but no Docker daemon. Later, `geoqb-web/Dockerfile` and `demo/docker/Dockerfile`
  were built and run for the Docker demo, and the images of both API Dockerfiles were built
  and started to check the fixes described below. Neither draft compose file was started.
  `terraform` and `kubectl` were not available, so nothing was planned or applied. Findings
  marked *(not run)* are read from the files and may be incomplete.

## Docker Compose for local development (`docker-compose.dev.yml`)

Meant to run PostgreSQL, Redis, the API with auto-reload and the dashboard in development mode.
Started through `make up`, `make init`, `start.sh` or `start.bat`.

Known problems *(not run)*:

- Redis is started but nothing uses it. The API's TigerGraph, SendGrid and Redis variables are
  set only because the settings class requires some of them.
- The `version: '3.8'` line is obsolete for current Docker Compose.
- `DEBUG: "True"` is set, so `/docs` works here, unlike in the demo, and the API logs every SQL
  statement, without parameter values.
- The PostgreSQL password is written in the file, and Redis has no password. Since December
  2026 all four ports (PostgreSQL 5432, Redis 6379, API 8000, dashboard 3000) are published on
  `127.0.0.1` only, as `docker compose config` shows; before, they were open on every network
  interface of the host. To use the setup from another machine, change the bindings and set
  real passwords first.

Of all the drafts, this one is the most likely to work, because the API and the dashboard
need nothing beyond a database and environment variables.

## Production-like Compose (`docker-compose.prod.yml`, `nginx.conf`)

Meant to run PostgreSQL, Redis, the production images of API and dashboard and nginx on port
80. Known problems:

- **The API cannot start.** `TIGERGRAPH_HOST`, `TIGERGRAPH_USERNAME` and `TIGERGRAPH_PASSWORD`
  are not set, and the settings class requires them (even though they are unused). Until
  December 2026 the API image itself stopped at startup as well; see [Dockerfiles](#dockerfiles).
- **The dashboard cannot reach the API.** It is built without `NEXT_PUBLIC_API_URL`, so the
  bundle calls `http://localhost:8000`, a port this setup does not publish. Setting the
  variable on the running container has no effect, because Next.js fixes it at build time.
  The API would have to be addressed through nginx (`/api/`), which needs a build argument.
- nginx adds its own `Access-Control-Allow-Origin: *` on top of the API's CORS headers, does
  not allow `PATCH` or the `X-API-Key` header, and proxies `/docs`, which is off because
  `DEBUG` is false.
- `SECRET_KEY` and `POSTGRES_PASSWORD` must be set, in the environment or the `.env` next to
  the compose file; `docker compose` stops with an error that names the missing one. Until
  December 2026 both fell back to fixed placeholder values.
- Redis is started but unused.

## Dockerfiles

- `geoqb-api/Dockerfile` *(built and started, not deployed)*: two-stage build on
  `python:3.12-slim`, non-root user, health check on `/health`. The first stage builds wheels
  for everything in `requirements.txt`, test and lint tools included, and the second stage
  installs them without contacting the package index; the image is about 600 MB. Until
  December 2026 the first stage ran `pip wheel --no-deps`, which drops the extras of
  `pydantic[email]`, `python-jose[cryptography]` and `uvicorn[standard]`. The image then had
  no `email-validator`, and the API stopped at startup with
  `ImportError: email-validator is not installed`. With the fix, the image starts with the
  required settings, accepts a signup and is reported healthy by Docker. The health check
  only shows that the process answers: `/health` returns a fixed answer without touching the
  database.
- `geoqb-web/Dockerfile` *(built and run for the Docker demo)*: two stages on
  `node:22-alpine` using Next.js standalone output. `NEXT_PUBLIC_API_URL`,
  `NEXT_PUBLIC_TILE_URL` and `NEXT_PUBLIC_TILE_ATTRIBUTION` are build arguments, because
  Next.js puts them into the browser code at build time.
- `demo/docker/Dockerfile` *(built and run)*: the demo image with API, MCP server and demo
  scripts on `python:3.12-slim`, used by `demo/docker-compose.yml`, which `compose.yaml` in the
  repository root includes, so that `docker compose up -d --build` starts the demo. It runs the API on SQLite
  with the demo's settings and is meant for local demos, not for a shared deployment.
- The two `Dockerfile.dev` files are plain single-stage images for the compose setup above.
  `geoqb-api/Dockerfile.dev` *(built)* copies only `app/`, `tests/` and `pytest.ini`; the
  tests, `black` and `ruff` pass inside the image. Until December 2026 it copied the whole
  `geoqb-api/` folder, and `geoqb-api/.dockerignore` excludes neither `.venv/` (about 200 MB
  after `demo/start.sh`) nor a local SQLite database such as `geoqb.db`, so both ended up in
  the image, the database with its accounts and password hashes.

## Makefile, `start.sh`, `start.bat`

Shortcuts around Docker Compose for the development setup.

- The `Makefile` calls Compose through its variable `COMPOSE`, by default
  `docker-compose -f docker-compose.dev.yml`. `docker-compose` is the old stand-alone binary.
  Current Docker installs only have `docker compose`; on such a machine every target that uses
  Compose fails unless `COMPOSE` is set to `docker compose -f docker-compose.dev.yml`.
  `start.sh` and `start.bat` fall back to `docker compose`.
- `make init` checks for a `.env` file with inverted logic and does not create one.
- `make create-user` needs `jq`. `make db-reset` deletes the GeoQB volumes, with all data,
  without asking. `make clean` does the same and then runs `docker system prune -f`, which
  removes the stopped containers, unused networks, dangling images and unused build cache of
  every project on the machine, not only GeoQB's, also without asking.
- `start.sh` reports "ready" five seconds after starting the containers, whether they are
  ready or not, and ends with an interactive prompt.

These are not the demo scripts. For a local run without Docker use `demo/start.sh`.

## Kubernetes (`k8s/`)

Manifests for Google Kubernetes Engine: deployments, services and autoscalers for API and
dashboard, a GCE ingress with a managed certificate, and an example secret. Known problems
*(not run)*:

- Images point to `gcr.io/PROJECT_ID/…`. The placeholder must be replaced, and Google
  Container Registry has been replaced by Artifact Registry.
- **Two to ten API replicas** are configured. The API builds layers in a background task and
  serializes Overpass requests with a lock that only works within one process. Several
  replicas would send parallel requests to public Overpass servers and lose builds when a pod
  stops. All replicas would also run `create_all` at the same time on startup. Until building
  moves to a separate worker, run exactly one API replica.
- `CORS_ORIGINS` is not set, so the API only accepts the default origin
  `http://localhost:3000` and the dashboard on another host is blocked.
- The dashboard's `NEXT_PUBLIC_API_URL` is set at runtime, which has no effect (see above).
- The secret example contains SendGrid and Stripe keys that nothing uses; the TigerGraph
  values are only needed to satisfy the settings class.
- Both probes of the API use `/health`, which returns a fixed answer without touching the
  database, so a pod stays ready while PostgreSQL is unreachable. A readiness check would need
  an endpoint that runs a trivial query (`SELECT 1`); the API has none.
- Both probes use the default timeout of 1 s. A query blocks the API process
  ([Architecture](ARCHITECTURE.md#limits-that-follow-from-the-design)), so a probe that arrives
  during a query and waits more than 1 s fails. Three failed liveness probes in a row (one
  every 10 s) restart the pod, which loses its running builds; failed readiness probes take
  it out of the service. A steady stream of long queries does both. A longer
  `timeoutSeconds` avoids this.
- The ingress routes `geoqb.io` to the dashboard and `api.geoqb.io` to the API. The managed
  certificate also lists `www.geoqb.io`, which has no rule, so its requests would go to the
  load balancer's default backend. The ingress uses the deprecated `kubernetes.io/ingress.class`
  annotation. Whether the project controls these domains is not documented.
- The ingress also serves plain HTTP (`kubernetes.io/ingress.allow-http: "true"`) and does not
  redirect to HTTPS, so passwords, login tokens and API keys could travel unencrypted. It needs
  `allow-http: "false"` or a `FrontendConfig` with `redirectToHttps`.

## Terraform (`terraform/`)

Creates a VPC, a GKE cluster with a node pool, Cloud SQL for PostgreSQL 15, a Memorystore
Redis instance, a global IP address and a backup bucket on Google Cloud. Known problems
*(not run)*:

- The state backend expects the bucket `geoqb-terraform-state` to exist already.
- Cloud SQL is configured with a private IP only, but there is no private service connection
  (`google_service_networking_connection`), which Cloud SQL needs for that.
- Redis and the backup bucket ("for TigerGraph backups") are paid resources that nothing uses.
- Nothing connects the outputs to the Kubernetes secrets.

## CI workflows (`.github/workflows/`)

| Workflow | Meant to | State |
|---|---|---|
| `backend-ci.yml` | Test and lint the API on pushes and pull requests that touch `geoqb-api/`; build an image and deploy to GKE on `main`, but only when the repository variable `GEOQB_DEPLOY` is `true` | The test job installs the pinned requirements on Python 3.12 and runs `pytest`; the same suite passes locally (142 tests). The lint job installs the `black` and `ruff` versions pinned in `requirements.txt` (26.10 and 0.1.7), which pass on the current code; until December 2026 it installed the latest releases, which fail. Build and deploy need GCP secrets that are not documented and push to `gcr.io`. |
| `frontend-ci.yml` | Lint, type-check and build the dashboard; build an image and deploy to GKE on `main`, but only when the repository variable `GEOQB_DEPLOY` is `true` | Uses Node.js 22 and a fixed `NEXT_PUBLIC_API_URL` of `https://api.geoqb.io`. Build and deploy have the same problems as the backend workflow. |
| `docs.yml` | Check the documentation on pushes and pull requests to `main`: relative links and anchors in every Markdown file (`docs/scripts/check_links.py`) and the endpoint table in `docs/API.md` (`docs/scripts/api_endpoints.py --check`) | Added in December 2026. It replaces `ci.yml`, which tested and released pyGeoQB with Poetry and could not run: Python 3.8 is no longer available, `poetry.lock` was empty and the release job waited for a `master` branch. |
| `mcp-ci.yml` | Test the MCP server on pushes and pull requests that touch `geoqb-mcp/` | Installs the server with its `test` extra on Python 3.12 and runs `pytest` in `geoqb-mcp/`; the tests replace the API with a fake. Added in December 2026. |
| `codeql-analysis.yml` | Code scanning for Python and JavaScript | Uses version 3 of the CodeQL actions (moved from the retired version 2 in December 2026). Not yet seen running on GitHub. |

Whether these workflows ran on GitHub and with what result was not checked. All of them give
the repository token read access only (`permissions: contents: read`); CodeQL may also write
its findings (`security-events: write`).

There is no CI for the demo.

The build and deploy jobs are switched off: they run only when the repository variable
`GEOQB_DEPLOY` is set to `true` (Settings → Secrets and variables → Actions → Variables).
Set it only after the GCP project, the secrets the jobs read and the cluster exist.

## What a first real deployment would need

For an internal service used by a few teams, the smallest step from the demo is:

1. One API process (uvicorn) on a server, behind a reverse proxy with TLS. That process
   computes one query at a time and answers nothing else meanwhile
   ([Architecture](ARCHITECTURE.md#limits-that-follow-from-the-design)).
2. PostgreSQL instead of SQLite, created fresh (there are no migrations).
3. A strong `SECRET_KEY`, `CORS_ORIGINS` for the dashboard's origin, dummy values for the
   unused required settings, and quotas set as wanted.
4. An Overpass instance of its own, or at least a list of public servers that is checked
   regularly. Public servers have usage policies; a shared service should not depend on them.
5. The dashboard built with `NEXT_PUBLIC_API_URL` set to the API's public URL, served by
   `next start` or the standalone server.
6. Backups of the database. Cached Overpass answers can be rebuilt; uploaded layers and
   profiles cannot. The cache itself needs a periodic cleanup, because `overpass_cache` only
   grows ([Architecture](ARCHITECTURE.md#limits-that-follow-from-the-design)).
7. Account creation restricted or monitored. Signup is open, without e-mail verification, and
   the API has no setting to close it: block `POST /api/v1/auth/signup` at the reverse proxy
   (create the accounts you need first, from inside), or watch new rows in the `users` table.

Agents keep using the MCP server over stdio on the user's machine, configured with the
hosted API's URL and a personal API key.
