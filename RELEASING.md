# Releasing

GeoQB has not been released yet. This document lists where versions live today, proposes a
scheme and gives a checklist for the first release. **What gets a version number, and which,
is not decided yet**; the proposals below are for the owner to accept or change.

## Where versions live

| File | Value | What it versions |
|---|---|---|
| [`geoqb-api/app/config.py`](geoqb-api/app/config.py) (`APP_VERSION`) | `1.0.0` | The API. Shown by `/health`, `/` and in `/openapi.json`; can be overridden by the environment variable `APP_VERSION`. |
| [`geoqb-api/app/__init__.py`](geoqb-api/app/__init__.py) (`__version__`) | `1.0.0` | The API package; no code reads it |
| [`geoqb-mcp/pyproject.toml`](geoqb-mcp/pyproject.toml) | `0.1.0` | The MCP server package |
| [`geoqb-web/package.json`](geoqb-web/package.json) and `package-lock.json` | `1.0.0` | The dashboard (marked `private`, not published) |
| [`pyproject.toml`](pyproject.toml) (root, Poetry, package name `pyGeoQB`) | `0.0.1` | pyGeoQB; its release job in `ci.yml` was removed in December 2026 |
| [`pyGeoQB/pyproject.toml`](pyGeoQB/pyproject.toml) | `0.0.1` | pyGeoQB |
| [`pyGeoQB/geoanalysis/setup.py`](pyGeoQB/geoanalysis/setup.py) | `0.0.1` | pyGeoQB |
| [`pyGeoQB/geoanalysis/__init__.py`](pyGeoQB/geoanalysis/__init__.py) (`__version__`) | `0.0.1` | pyGeoQB |
| [`pyGeoQB/geoanalysis/geoqb/__init__.py`](pyGeoQB/geoanalysis/geoqb/__init__.py) (`version`, printed on import) | `0.2.0` | pyGeoQB |

`geoqb-mcp/geoqb_mcp/__init__.py` has no `__version__`.

### Inconsistencies

1. The API and the dashboard claim `1.0.0`, although both are previews and nothing has been
   released. `1.0.0` suggests a stable interface.
2. pyGeoQB has two versions at once: `0.0.1` in four places and `0.2.0` in the banner it prints
   when imported.
3. pyGeoQB is configured twice: in the root `pyproject.toml` and in `pyGeoQB/pyproject.toml`,
   both named `pyGeoQB`. Both also configure python-semantic-release (branch `main`) to write
   versions into pyGeoQB files. Nothing runs it: the release job in `ci.yml` that called it,
   and that only started on a `master` branch, which does not exist, was removed.
4. The MCP server (`0.1.0`) and the API (`1.0.0`) have unrelated numbers, although the MCP
   server only works with an API that has the matching endpoints.

## Proposed scheme

For the owner to decide:

- **One version for the GeoQB release**, shared by the API, the MCP server and the dashboard,
  because they are developed together and the MCP server and the dashboard depend on the
  API's endpoints. Tag the repository `vX.Y.Z`.
- **Start at `0.1.0`**, following [Semantic Versioning](https://semver.org/) with the 0.x rule
  that minor versions may break the interface. Move to `1.0.0` when the API is meant to be
  stable and has migrations.
- **pyGeoQB keeps its own number** and is not part of the release, as it is not published.
  Reconcile its `0.0.1` and `0.2.0` when somebody works on it again, and remove or move the
  root `pyproject.toml`, which nothing uses since `ci.yml` was removed.
- Set the version in four places: `APP_VERSION` in `geoqb-api/app/config.py`, `__version__`
  in `geoqb-api/app/__init__.py` (or delete it, as nothing reads it),
  `geoqb-mcp/pyproject.toml` and `geoqb-web/package.json` (plus `npm install
  --package-lock-only` to update the lockfile).

## Checklist for a release

Before:

- [ ] Decide what is released and the version number (see above).
- [ ] All API tests pass: `cd geoqb-api && .venv/bin/python -m pytest -q`.
- [ ] The MCP server's tests pass: `cd geoqb-mcp && .venv/bin/python -m pytest`, with the
      `test` extra installed (`.venv/bin/pip install -e '.[test]'` in `geoqb-mcp/`;
      `demo/start.sh` installs the server without it).
- [ ] Lint passes with the pinned tools: `.venv/bin/black --check .` and `.venv/bin/ruff check .`
      in `geoqb-api/`.
- [ ] Dashboard checks pass: `npm run lint`, `npm run type-check`, `npm run build` in
      `geoqb-web/`.
- [ ] From a fresh clone: `demo/start.sh` works, the demo account can log in to the
      dashboard, an agent sees 19 tools, the demo account can set up the example in the
      dashboard, `demo/analysis/run_demo.py` completes, and `demo/start.sh stop` stops the API.
- [ ] The endpoint table is current:
      `geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py --check`.
- [ ] No broken links or anchors in Markdown files: `python3 docs/scripts/check_links.py`.
- [ ] No credentials in the repository or its history. Most secret scanners read only text:
      they do not read images or PDFs, and not all of them open archives. Open every file
      that git treats as binary and that is new since the previous release (for the first
      release, all of them), and the notebooks, whose outputs can hold images, and look at
      what they show. `git ls-files --eol | grep -F 'i/-text'` lists the binary files and
      `git ls-files '*.ipynb'` the notebooks. For the first release, also open the binary
      files that exist only in the history;
      `comm -23 <(git log --all --diff-filter=A --name-only --format= | sort -u) <(git ls-files | sort)`
      lists every file that was added once and is gone now. Scan the text files and the
      history with a secret scanner such as gitleaks. Deleting a file does not remove it from
      the history: revoke every credential that was ever pushed.
- [ ] Every file from a third party that is new since the previous release has a recorded
      origin and license, and its credit is given where its license asks for one: see
      "License and data" in the [README](README.md#license-and-data),
      [`workspace/README.md`](workspace/README.md#sources-and-licenses) and
      [Third-party files](pyGeoQB/README.md#third-party-files) in pyGeoQB's README. Do not add
      documents from vendors; link to them.
- [ ] [Methods](docs/METHODS.md) still matches `geoqb-api/app/services/`.
- [ ] Version set in all places listed under the proposed scheme.
- [ ] The documentation shows the new version where it shows the old one. Search with the old
      number, for example
      `git grep -nE '"version":"1\.0\.0"|APP_VERSION.*1\.0\.0' -- '*.md' '*.example'`; today
      this finds `docs/API.md`, `docs/GETTING_STARTED.md`, `docs/CONFIGURATION.md`,
      `geoqb-api/.env.example` and the table above.
- [ ] [CHANGELOG](CHANGELOG.md): move the `[Unreleased]` entries under the new version with
      the date, add a new empty `[Unreleased]` section and update the compare links.
- [ ] If `geoqb-api/requirements.txt`, `geoqb-mcp/pyproject.toml` or
      `geoqb-web/package-lock.json` changed since the previous release: say under "Notes for
      upgrading" in the changelog that the packages must be installed again. `demo/start.sh`
      does that for the API and the MCP server when their files are newer than its last
      install, for the API only while no API runs; the dashboard needs `npm ci`.
- [ ] If an existing table in `geoqb-api/app/models.py` changed since the previous release
      (columns, types, constraints): say in the changelog that older databases must be
      recreated, until migrations exist. New tables need nothing; they are created at startup.
- [ ] Private vulnerability reporting is enabled (repository Settings → Advanced Security →
      Private vulnerability reporting), so that the link in
      [SECURITY](SECURITY.md#reporting-a-vulnerability) opens a form. It was off in December
      2026.
- [ ] The repository variable `GEOQB_DEPLOY` is not `true`, unless the release is meant to be
      deployed. When it is, a merge to `main` that changes `geoqb-api/`, `geoqb-web/` or their
      workflow files runs the build and deploy jobs: images to `gcr.io`, deployment to GKE
      ([Deployment](docs/DEPLOYMENT.md#ci-workflows-githubworkflows)).

Release:

- [ ] The workflows in `.github/workflows/` pass on the pull request that brings the release
      to `main`. Backend CI/CD runs only when the pull request changes `geoqb-api/`, Frontend
      CI/CD only when it changes `geoqb-web/`, MCP server only when it changes `geoqb-mcp/` or
      its workflow file; Docs and CodeQL always run.
- [ ] Merge to `main`.
- [ ] Tag: `git tag -a vX.Y.Z -m "GeoQB X.Y.Z"` and push the tag.
- [ ] Create a GitHub release from the tag with the changelog section as notes.
- [ ] Do not publish pyGeoQB or any other package to PyPI or npm (decision of the owner).

After:

- [ ] Check that the README on GitHub shows the right status and links.
- [ ] [SECURITY](SECURITY.md#supported-versions): "Supported versions" names the new release.

## Before a release can be called stable

These are not needed for a preview release, but are for a `1.0.0`:

- database migrations (Alembic is already a dependency);
- CI that has been seen passing on GitHub, with tests for the dashboard (CI only lints,
  type-checks and builds it) and for the MCP server against a running API (its tests replace
  the API with a fake);
- a deployment that has run end to end ([Deployment](docs/DEPLOYMENT.md));
- removal of the unused settings that are required at startup (TigerGraph, Redis).
