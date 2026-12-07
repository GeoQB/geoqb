# Security Policy

GeoQB is alpha software and has not had an independent security review. Do not expose it to
untrusted networks or use it with production data.

## Reporting a vulnerability

Please do not open a public issue for security problems. Report them through
[GitHub private vulnerability reporting](https://github.com/GeoQB/geoqb/security/advisories/new).
We will acknowledge your report and keep you informed about the fix.

## Handling credentials

- Keep service credentials in `pyGeoQB/env/env.sh` or a local `.env` file. Both are ignored by git.
- The values in `.env.example` and `docker-compose.yml` are for local development only. Replace them for any shared deployment.
