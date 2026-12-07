# Security Policy

GeoQB is preview software and has not had an independent security review. Do not expose it to
untrusted networks or use it with confidential data.

## Reporting a vulnerability

Please do not open a public issue for security problems. Report them through
[GitHub private vulnerability reporting](https://github.com/GeoQB/geoqb/security/advisories/new).
We will acknowledge your report and keep you informed about the fix.

## Supported versions

There has been no release. Only the current `main` branch receives fixes.

## Security properties of the API

What the API does today, so that you can judge where to run it:

- **Passwords** are stored as bcrypt hashes. **API keys** (`gqb_…`) are random and stored only
  as SHA-256 hashes; the secret is shown once when the key is created.
- **Login tokens** are JWTs signed with `SECRET_KEY` (HS256), valid for 30 minutes by default.
  Logout does not revoke them. Changing `SECRET_KEY` invalidates all tokens.
- **An API key has the full rights of its user**: it can create further keys and delete the
  user's workspaces. Give each agent or script its own key and delete keys you no longer need.
- **Ownership** is checked on every workspace, layer, profile and query; there is no sharing
  between accounts.
- **Signup is open** and needs no e-mail verification. There is no password reset, no rate
  limiting of logins and no account lockout.
- **Overpass queries** are built from layer tags, which are checked against a restricted
  character set before they become part of a query.
- **CORS** allows only the origins in `CORS_ORIGINS`.
- The interactive API docs are off unless `DEBUG=true`; `/openapi.json` is always public.

## Handling credentials

- Keep the API's settings in `geoqb-api/.env` or the environment. `.env` files are ignored by
  git. Use a long random `SECRET_KEY` for anything beyond a local demo.
- The demo (`demo/start.sh`) uses a fixed `SECRET_KEY`, a fixed demo password and stores an API
  key in `demo/.data/api-key` and `.mcp.json`. The API listens only on `127.0.0.1`. Do not reuse
  these values anywhere else. `demo/.data/` and `.mcp.json` are ignored by git.
- The values in `.env.example`, `docker-compose.dev.yml` and `k8s/secrets.yaml.example` are
  placeholders for local development; replace them for any shared deployment.
- pyGeoQB keeps its service credentials in `pyGeoQB/env/env.sh`, which is ignored by git. Do
  not commit it.
