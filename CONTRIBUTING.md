# Contributing to GeoQB

Bug reports, catalog entries, documentation fixes and code are welcome. Please open an
[issue](https://github.com/GeoQB/geoqb/issues) to discuss larger changes before you send a pull
request. Report security problems privately, as described in [SECURITY](SECURITY.md).

## Getting set up

Run the demo once; it creates the virtual environments you need:

```bash
demo/start.sh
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
| Deployment and CI | compose files, `k8s/`, `terraform/`, `.github/workflows/` | Drafts; see [Deployment](docs/DEPLOYMENT.md) for what is broken. |
| pyGeoQB | `pyGeoQB/` | Kept for reference. Not published; changes are welcome but not a priority. |

## Before you open a pull request

- [ ] API tests pass: `cd geoqb-api && .venv/bin/python -m pytest -q`
- [ ] Lint passes with the pinned versions: `.venv/bin/black --check .` and
      `.venv/bin/ruff check .` in `geoqb-api/`
- [ ] For dashboard changes: `npm run lint`, `npm run type-check` and `npm run build` in
      `geoqb-web/`
- [ ] For endpoint changes: `geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py` and
      commit the updated `docs/API.md`
- [ ] For model changes: say in the pull request that databases must be recreated (there are
      no migrations)
- [ ] Documentation updated, and an entry under `[Unreleased]` in [CHANGELOG](CHANGELOG.md)
- [ ] Nothing secret or local committed: no `.env`, `demo/.data/`, `.mcp.json`, API keys,
      `node_modules/` or virtual environments

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) as in the
existing history: `feat: …`, `fix: …`, `docs: …`, `chore: …`, `style: …`, optionally with a
scope such as `feat(demo): …`.

## Documentation

- Write for a newcomer. Run every command you document and use real output, shortened with `…`.
- English for repository documentation. The demo guides, the agent role descriptions,
  `docs/AGENT_OPERATIONS.md` and `docs/UI_CONCEPT.md` are German for the internal demo team;
  keep them German.
- Do not link to files that do not exist. This checks all relative links in Markdown files
  from the repository root:

  ```bash
  python3 - <<'EOF'
  import pathlib, re, subprocess, sys
  files = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True).stdout.split()
  broken = 0
  for name in files:
      path = pathlib.Path(name)
      text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
      for target in re.findall(r"\]\(([^)\s]+)\)", text):
          if re.match(r"[a-z]+:", target) or target.startswith("#"):
              continue
          target = target.split("#")[0].replace("%20", " ")
          if target and not (path.parent / target).exists():
              print(f"{name}: {target}")
              broken += 1
  sys.exit(1 if broken else 0)
  EOF
  ```

- Show OpenStreetMap attribution wherever results or OSM-derived data appear:
  "© OpenStreetMap contributors, ODbL".

## License

By contributing you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE).
