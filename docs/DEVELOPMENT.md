# Development

How the repository is laid out, how to run tests and linters, and how to make common changes.
How to contribute is in [CONTRIBUTING](../CONTRIBUTING.md).

## Layout

```
geoqb-api/            REST API (FastAPI): the core of GeoQB
  app/
    main.py           application, middleware, routers
    config.py         settings (see docs/CONFIGURATION.md)
    models.py         database tables
    schemas.py        request and response models
    auth.py           passwords, JWT, API keys
    catalog.py        ready-made layer definitions
    examples.py       example stacks that accounts set up on request
    api/v1/           routers: auth, api_keys, workspaces, layers, query, catalog, layer_assets,
                      examples
    services/         overpass, ingestion, geo, potential, query, spatial_models, quota,
                      layer_preview
  tests/              pytest suite
geoqb-mcp/            MCP server for agents
  geoqb_mcp/server.py all 19 tools
  agents/             role descriptions for agents (German)
geoqb-web/            dashboard (Next.js 16); src/components/layers/ holds the layer editor,
                      src/components/examples/ the example's guide
demo/                 local demo: start.sh, connect_agent.py, analysis/, mcp/; the Docker
                      demo's services in docker-compose.yml and its image in docker/
docs/                 documentation; docs/scripts/ holds documentation tooling
pyGeoQB/              original 2022 library and CLI (not published, not used by the API)
workspace/            sample output of pyGeoQB (Erfurt and other German cities, 2022)
compose.yaml          the Docker demo ("docker compose up"); includes demo/docker-compose.yml
docker-compose*.yml, nginx.conf, Makefile, start.sh, start.bat, k8s/, terraform/
                      deployment drafts, never run end to end (see docs/DEPLOYMENT.md)
.github/workflows/    CI drafts (see docs/DEPLOYMENT.md#ci-workflows-githubworkflows)
```

## API

### Set up

Python 3.10 to 3.12. The pinned requirements do not build on 3.13.

```bash
cd geoqb-api
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

`demo/start.sh` creates the same environment and installs the packages again when
`requirements.txt` is newer than its last install, though not while the API runs. If you do
not run the script after a pull that changes `requirements.txt`, run
`.venv/bin/pip install -r requirements.txt` again, or the tests and linters run with the old
versions. To run the API by hand, set the required settings
([Configuration](CONFIGURATION.md#required)), for example in `geoqb-api/.env`:

```bash
cp .env.example .env    # then edit SECRET_KEY and DATABASE_URL
.venv/bin/uvicorn app.main:app --reload
```

### Tests

```bash
cd geoqb-api
.venv/bin/python -m pytest -q
```

```
165 passed, 2477 warnings in 56.74s
```

The tests use an in-memory SQLite database and never contact Overpass; Overpass answers are
replaced with fixed features. `tests/test_overpass_cache.py` uses a temporary SQLite file
instead, so that two threads can share it. `pytest.ini` adds coverage reports (`htmlcov/`,
`coverage.xml`, both ignored by git). The warnings are deprecation warnings, and all but two of
them (2 475 of the 2 477 above) come from GeoQB's own code on Python 3.12: `datetime.utcnow()`
in `app/`, also as column default in `app/models.py`, where SQLAlchemy raises the warning;
Pydantic's class-based `Config`, `@validator` and `min_items`/`max_items` in `app/config.py`
and `app/schemas.py`; FastAPI's `on_event` in `app/main.py`; and the old import of
`declarative_base` in `app/database.py`. The other two come from libraries: Starlette imports
python-multipart under its old name `multipart`, and passlib imports the `crypt` module, which
Python 3.13 removes.

### Lint and format

CI checks the API with `black` and `ruff`. Use the versions pinned in `requirements.txt`
(black 26.10, ruff 0.1.7). Newer ruff releases report errors on the current code, and newer
black releases may format it differently:

```bash
cd geoqb-api
.venv/bin/black --check .
.venv/bin/ruff check .
```

Run `black` on the `app` and `tests` folders, or exclude `.venv`, if your editor does not
respect `.gitignore`. The MCP server's code passes the same two checks: run them in
`geoqb-mcp/` with the API's `black` and `ruff`. CI runs them only for the API.

### Database schema and migrations

Tables are created at startup with SQLAlchemy's `create_all`, which creates missing tables
but never changes existing ones. There are no migrations, although `alembic` is in the
requirements. **After a change to an existing table in `app/models.py`, use a fresh database.** New tables
are created at startup, so adding a table (as the layer library did with `layer_assets` and
`layer_asset_uses`) works with an existing database. For the demo:

```bash
demo/start.sh stop && rm demo/.data/geoqb-demo.db && demo/start.sh
```

If the API is still building layers, `demo/start.sh stop` says so and exits with 1, and the
database stays; run the line again later ([Getting started](GETTING_STARTED.md#8-stop-and-reset)).
This deletes all accounts, stacks and cached Overpass answers; the next start creates a new
demo account and key and writes it to `.mcp.json`. Restart a running agent afterwards: the MCP
server reads the key only when it starts, and with the old one every tool answers with error
401. Setting up Alembic is a precondition for any deployment that keeps data across versions
(see [RELEASING](../RELEASING.md)).

### Reset a user's password

There is no password-reset endpoint or CLI: passwords are bcrypt hashes (passlib) in the
`password_hash` column of the `users` table, so you reset one by writing a new hash into the
database. List the accounts, then set a new password for one by e-mail (from the repository
root, after `demo/start.sh`):

```bash
# list the accounts
geoqb-api/.venv/bin/python -c 'import sqlite3; [print(r[0]) for r in sqlite3.connect("demo/.data/geoqb-demo.db").execute("SELECT email FROM users")]'

# set a new password for one of them
EMAIL="demo@geoqb.local.example.com"
NEWPASS="choose-a-new-password"
HASH=$(geoqb-api/.venv/bin/python -c 'import sys;from passlib.context import CryptContext;print(CryptContext(schemes=["bcrypt"],deprecated="auto").hash(sys.argv[1]))' "$NEWPASS")
geoqb-api/.venv/bin/python -c "import sqlite3,sys;c=sqlite3.connect('demo/.data/geoqb-demo.db');n=c.execute('UPDATE users SET password_hash=? WHERE email=?',(sys.argv[1],sys.argv[2])).rowcount;c.commit();print('rows updated:',n)" "$HASH" "$EMAIL"
```

`rows updated: 1` confirms it. The API reads the hash on each login, so no restart is needed;
already-issued JWTs stay valid until they expire. With Docker the database is inside the
`geoqb-demo` container at `/data/geoqb-demo.db`, so run the same two Python commands with
`docker exec geoqb-demo /opt/geoqb/geoqb-api/.venv/bin/python …`. A harmless `error reading
bcrypt version` line comes from passlib 1.7.4 with bcrypt 4.x and does not affect the hash.

### Add a catalog entry

Catalog entries live in `CATALOG` in `geoqb-api/app/catalog.py`. An entry:

```python
{
    "id": "libraries",                  # unique, snake_case
    "topic": "learning",                # existing topic or a new one
    "label": "Libraries",               # used as layer name
    "keywords": ["bibliothek", "library", "lernort"],   # lower case, English and German
    "tags": {"amenity": "library"},     # any tag matches; "a|b" alternatives, "*" any value
    "polarity": "positive",             # or "negative"
    "reach_m": 1500,                    # distance at which a place stops counting, at most 10 000
    "max_count": 2,                     # 1 to 5 nearest places count
    # "value_tag": "capacity",          # optional: tag whose number is the feature value;
                                        # letters, digits, _ : - only
},
```

1. Look up the tags on the [OpenStreetMap wiki](https://wiki.openstreetmap.org/wiki/Map_features)
   and check on [taginfo](https://taginfo.openstreetmap.org/) that they are used in practice.
2. Choose `reach_m` and `max_count` the way the existing entries do: short reach for everyday
   places, long for rare ones; `max_count` 1 when one place is enough. Write down your reasoning
   in a comment if it is not obvious; these values are assumptions ([Methods](METHODS.md#7-limitations)).
3. Run the tests. `test_catalog_entries_are_valid_layer_definitions` checks that every entry
   passes layer creation and the library (tags, polarity, `reach_m` at most 10 000,
   `max_count` 1 to 5, the characters of `value_tag`), that ids are unique and that keywords
   are lower case.
4. Build the layer for a city you know and check it with `stats` and `describe`.
5. Update the table of entries in [Concepts](CONCEPTS.md#catalog).

The API reads the catalog at startup; restart it to see the change.

### Add or change an example

Examples live in `EXAMPLES` in `geoqb-api/app/examples.py`. An example has an `id`, a `name`, a
`summary` (it becomes the stack's description), a `description`, an `area`, `layers` as catalog
ids with the `role` each plays, `profiles` with weights by catalog id, and `questions`, each with
the `query` (`stats`, `top-cells`, `describe` or `score`) and its `arguments`. The layers take
name, tags and counting settings from the catalog.

1. Keep it small. `test_example_definitions_are_valid` checks that the layers fit the free
   plan's default layer limit with room to spare, that profiles weigh only the example's layers
   and that questions use known queries and profiles.
2. Choose an area the stack page's map shows well: at its default height the map shows a radius
   of up to about 2 km at zoom 12; larger areas appear small.
3. Set it up against the real Overpass servers and ask every question;
   `test_example_answers_its_questions` asks them against fixed data.
4. The dashboard offers the first example in the list. Copies that accounts set up earlier keep
   their old layers and profiles: they are ordinary stacks.

### Add or change an endpoint

1. Implement it in a router in `app/api/v1/` and, if it needs new logic, in `app/services/`.
2. Add tests.
3. Regenerate the endpoint table in [API](API.md):

   ```bash
   geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py
   ```

4. If agents should use it, add an MCP tool (below).
5. If it changes what a number means, update [Methods](METHODS.md).

## MCP server

```bash
cd geoqb-mcp
python3.12 -m venv .venv
.venv/bin/pip install -e .
```

Never install it into the API's virtual environment: it needs newer versions of shared
packages (Pydantic, httpx, Starlette), and the API breaks with them.

Unit tests are in `geoqb-mcp/tests`. They replace the API with a fake and need no running API.
In `geoqb-mcp/` run `.venv/bin/pip install -e '.[test]'`, then `.venv/bin/python -m pytest`;
the `MCP server` workflow runs them on pull requests that touch `geoqb-mcp/`. To try the server
against a real API, start the demo and call the tools with the MCP Python client from the
server's environment:

```python
import asyncio, json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    config = json.load(open(".mcp.json"))["mcpServers"]["geoqb"]
    params = StdioServerParameters(command=config["command"], env=config["env"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print([tool.name for tool in (await session.list_tools()).tools])
            result = await session.call_tool("geoqb_list_stacks", {})
            print(result.content[0].text)

asyncio.run(main())
```

Save it as a file and run it from the repository root with `geoqb-mcp/.venv/bin/python`.

When you add a tool, add it to the table in [`geoqb-mcp/README.md`](../geoqb-mcp/README.md)
and, if it changes the agent workflow, to `INSTRUCTIONS` in `server.py` and to
[Agents](AGENTS.md). The number of tools (17) is also written in `README.md`,
`RELEASING.md`, `geoqb-mcp/README.md`, `demo/README.md`, `docs/ARCHITECTURE.md`,
`docs/GETTING_STARTED.md`, `docs/AGENTS.md` (a heading, which `docs/UI_CONCEPT.md` links to),
`docs/AGENT_OPERATIONS.md` and the layout at the top of this page. Update all of them and add
an entry to the [CHANGELOG](../CHANGELOG.md). Recorded runs such as `demo/mcp/sample-run.md`
keep the number of their run.

## Dashboard

Node.js 22.13 or later; CI and the images use Node.js 22.

```bash
cd geoqb-web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
npm run lint
npm run type-check
npm run build
```

`npm ci` warns three times "ERESOLVE overriding peer dependency": eslint-plugin-import,
eslint-plugin-jsx-a11y and eslint-plugin-react, which eslint-config-next brings in, accept
ESLint up to 9, and the dashboard uses ESLint 10. The warnings are expected until those
plugins accept ESLint 10; `npm run lint` works with them.

There are no tests. All API calls are in `src/lib/api.ts`.

## Documentation

- Repository documentation is in English. The documents for the internal demo team are in
  German and marked as such in the [index](README.md).
- File names in `docs/` are upper case with underscores (`GETTING_STARTED.md`).
- Run every command you document, and use real output.
- Before you commit, run `python3 docs/scripts/check_links.py` and
  `geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py --check`. The `Docs` workflow runs
  both on every pull request.

## CI

The workflows in `.github/workflows/` are drafts; [Deployment](DEPLOYMENT.md#ci-workflows-githubworkflows)
describes their state. Until they are fixed, run the API tests and linters and the dashboard
checks above before you push.
