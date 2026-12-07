# Contributing to GeoQB

Bug reports, catalog entries, documentation fixes and code are welcome. Please open an
[issue](https://github.com/GeoQB/geoqb/issues) to discuss larger changes before you send a pull
request. Report security problems privately, as described in [SECURITY](SECURITY.md).

## Getting set up

Run the demo once; it creates the virtual environments you need:

```bash
demo/start.sh
```

`demo/start.sh` installs the API's packages again when `geoqb-api/requirements.txt` is newer
than its last install, though only while no API runs, and the MCP server's when
`geoqb-mcp/pyproject.toml` is newer; it installs the MCP server without its `test` extra. Install that extra for the MCP tests, and
after pulling changes to either file run these commands if you do not restart the demo, or the
tests and linters run with old versions:

```bash
geoqb-api/.venv/bin/pip install -r geoqb-api/requirements.txt
geoqb-mcp/.venv/bin/pip install -e 'geoqb-mcp[test]'
```

Then read [Development](docs/DEVELOPMENT.md) for the layout, the tests and how to make common
changes, such as adding a catalog entry or an endpoint.

## Where to contribute

| Area | Path | Notes |
|---|---|---|
| API | `geoqb-api/` | Tests required. If you change how a number is computed, update [Methods](docs/METHODS.md). |
| Catalog | `geoqb-api/app/catalog.py` | Check tags on taginfo; explain reaches that are not obvious. |
| MCP server | `geoqb-mcp/` | Keep it thin: logic belongs in the API. |
| Dashboard | `geoqb-web/` | Preview; check with lint, type check and build. |
| Documentation | `docs/`, READMEs | English, except the German documents for the internal demo team. |
| Deployment and CI | `docker-compose.dev.yml`, `docker-compose.prod.yml`, `k8s/`, `terraform/`, `.github/workflows/` | Drafts; see [Deployment](docs/DEPLOYMENT.md) for what is broken. |
| pyGeoQB | `pyGeoQB/` | Kept for reference. Not published; changes are welcome but not a priority. |

## Before you open a pull request

- [ ] API tests pass: `cd geoqb-api && .venv/bin/python -m pytest -q`
- [ ] Lint passes with the pinned versions: `.venv/bin/black --check .` and
      `.venv/bin/ruff check .` in `geoqb-api/`
- [ ] For MCP server changes: `.venv/bin/python -m pytest` in `geoqb-mcp/` (with the `test`
      extra installed, see above)
- [ ] For dashboard changes: `npm run lint`, `npm run type-check` and `npm run build` in
      `geoqb-web/`
- [ ] For endpoint changes: `geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py` and
      commit the updated `docs/API.md`
- [ ] Links and anchors in Markdown files are intact: `python3 docs/scripts/check_links.py`
- [ ] For changes to existing tables in `app/models.py` (columns, types, constraints): say in
      the pull request that databases must be recreated (there are no migrations). New tables
      need nothing; they are created at startup.
- [ ] Documentation updated, and an entry under `[Unreleased]` in [CHANGELOG](CHANGELOG.md)
- [ ] Nothing secret or local committed: no `.env` files, `demo/.data/`, `.mcp.json`, local
      databases such as `geoqb-api/geoqb.db` or dumps in `backups/`, API keys, screenshots
      that show any of these, `node_modules/` or virtual environments

Start the subject of a commit message with the part of the repository it changes, as the
recent history does: `api: …`, `web: …`, `mcp: …`, `demo: …`, `docs: …`, `ci: …` or
`pyGeoQB: …`, optionally with a scope such as `docs(methods): …`. Older commits use
[Conventional Commits](https://www.conventionalcommits.org/) (`feat: …`, `fix: …`).

## Documentation

- Write for a newcomer. Run every command you document and use real output, shortened with `…`.
- English for repository documentation. The demo guides, the agent role descriptions,
  `docs/AGENT_OPERATIONS.md` and `docs/UI_CONCEPT.md` are German for the internal demo team;
  keep them German.
- Do not link to files or headings that do not exist. This checks all relative links and
  anchors in the Markdown files; the `Docs` workflow runs it on every pull request:

  ```bash
  python3 docs/scripts/check_links.py
  ```

- Show OpenStreetMap attribution wherever results or OSM-derived data appear:
  "© OpenStreetMap contributors, ODbL".

## License

By contributing you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE).
