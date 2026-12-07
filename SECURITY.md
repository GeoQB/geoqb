# Security Policy

GeoQB is preview software and has not had an independent security review. Do not expose it to
untrusted networks or use it with confidential data.

## Reporting a vulnerability

Please do not open a public issue for security problems. Report them through
[GitHub private vulnerability reporting](https://github.com/GeoQB/geoqb/security/advisories/new).
If that page offers no form, open an issue that only asks for a private contact, without any
detail of the problem. We will acknowledge your report and keep you informed about the fix.

## Supported versions

There has been no release. Only the current `main` branch receives fixes.

## Security properties of the API

What the API does today, so that you can judge where to run it:

- **Passwords** are stored as bcrypt hashes. **API keys** (`gqb_…`) are random and stored only
  as SHA-256 hashes; the secret is shown once when the key is created.
- **Login tokens** are JWTs signed with `SECRET_KEY` (HS256), valid for 30 minutes by default.
  Logout does not revoke them. Changing `SECRET_KEY` invalidates all login tokens, but API keys
  keep working: after a key leaks, delete it (`DELETE /api/v1/api-keys/{key_id}`).
- **An API key has the full rights of its user**: it can create further keys and delete the
  user's workspaces. Give each agent or script its own key and delete keys you no longer need.
- **Ownership** is checked on every workspace, layer, layer definition, profile and query;
  there is no sharing between accounts, with one exception. Answers from Overpass are cached
  per tag set and area and reused by every account for 24 hours (`OVERPASS_CACHE_TTL_HOURS`),
  so `from_cache` and `fetched_at` in previews and layer metadata show whether, and when,
  another account loaded the same tags for the same area within that time.
- **Signup is open** and needs no e-mail verification. It answers "Email already registered"
  for an address that has an account, so anyone can find out which addresses do. There is no
  password reset, no rate limiting of logins and no account lockout.
- **Passwords, e-mail addresses and accounts cannot be changed or deleted**, neither in the API
  nor in the dashboard, and GeoQB has no tool for operators to do it either. A user whose
  password leaked cannot change it; the only way is a direct change to the `users` table of the
  database, where passwords are bcrypt hashes.
- **Overpass queries** are built from layer tags, which are checked against a restricted
  character set before they become part of a query. Building or previewing a layer sends its
  tags and the stack's area to the Overpass servers in `OVERPASS_URLS`. The defaults are public
  servers run by third parties: overpass-api.de, overpass.kumi.systems,
  overpass.private.coffee and maps.mail.ru. If areas or topics are confidential, set
  `OVERPASS_URLS` to servers you trust or run your own.
- **CORS** allows only the origins in `CORS_ORIGINS`. The API does not check the `Host`
  header.
- **`DEBUG=true`** turns on the interactive API docs (`/docs`, `/redoc`) and also logs every
  SQL statement, without its parameter values: e-mail addresses, password hashes and uploaded
  points are hidden in the log and in database error messages. Use it only on your own
  machine, never on a shared deployment. `docker-compose.dev.yml` turns it on. If the demo API
  runs with `DEBUG=true`, the statements end up in `demo/.data/api.log`. `/openapi.json` is
  always public.

## Security properties of the dashboard

- The dashboard keeps the login token in the browser's `localStorage`, where any script that
  runs on the dashboard's origin can read it. A token taken from there works until it expires
  (30 minutes by default); logging out only removes it from the browser.
- The dashboard sets no Content-Security-Policy. Serve it from an origin that serves nothing
  else.

## Handling credentials

- Keep the API's settings in `geoqb-api/.env` or the environment. Git ignores SQLite
  databases (`*.db`, `*.db-journal`), dumps in `backups/`, `k8s/secrets.yaml` and `.env` files
  of every name (`.env`, `.env.*`, `*.env`) except the `*.example` templates. Use a long random
  `SECRET_KEY` for anything beyond a local demo.
- The demo (`demo/start.sh`) uses a fixed `SECRET_KEY` and a fixed demo password, both public
  in this repository, and stores an API key in `demo/.data/api-key` and `.mcp.json`. Anyone who
  can reach the demo API can therefore use the demo account. The API listens only on
  `127.0.0.1`: that keeps other machines out, but not other users of the same machine, and
  because the API does not check the `Host` header, a web page could reach it through DNS
  rebinding in a browser that does not block this. `.mcp.json` is readable only by you
  (mode 600), and `demo/start.sh` makes `demo/.data/` (database, log and key) readable only by
  you (mode 700). Run the demo on a machine you use alone, upload no data that is not public,
  and do not reuse its values anywhere else. `demo/.data/` and `.mcp.json` are ignored by git.
- The Docker demo (`docker compose up` in the repository root; the services are in
  `demo/docker-compose.yml`) creates a random `SECRET_KEY` for its data volume and publishes
  its ports on `127.0.0.1` only. It uses the same public demo password.
- `docker-compose.dev.yml` is for one developer machine. It publishes PostgreSQL (port 5432,
  with the password written in the file), Redis (6379, no password), the API (8000, `DEBUG` on,
  a fixed `SECRET_KEY`) and the dashboard (3000) on `127.0.0.1` only: other machines cannot
  reach them, but every user of that machine can. `make create-user` adds the account
  `test@example.com` with the password written in the `Makefile`.
  `docker-compose.prod.yml` stops unless `SECRET_KEY` and `POSTGRES_PASSWORD` are set, in the
  environment or a `.env` next to it. `.env.example`, `geoqb-api/.env.example` and
  `k8s/secrets.yaml.example` contain placeholders. Replace all of these values for any shared
  deployment.
- pyGeoQB keeps its service credentials in `pyGeoQB/env/env.sh`, which is ignored by git. Do
  not commit it.
