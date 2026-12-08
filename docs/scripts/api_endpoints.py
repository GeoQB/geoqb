"""
Regenerate the endpoint table in docs/API.md from the API's OpenAPI schema.

The table sits between the markers <!-- BEGIN ENDPOINTS --> and
<!-- END ENDPOINTS -->. Run from the repository root with the API's
virtual environment:

    geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py          # rewrite
    geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py --check  # exit 1 if stale

The schema is taken from the application object, so no server and no database
with data is needed. Placeholder settings are used only if none are set. No file
.env is read: the settings would read one from the current directory and stop at
names they do not know, such as POSTGRES_PASSWORD in the .env for
docker-compose.prod.yml in the repository root. An endpoint is marked as needing
authentication when its operation in the schema has a security requirement.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "API.md"
BEGIN, END = "<!-- BEGIN ENDPOINTS -->", "<!-- END ENDPOINTS -->"

# Settings are read when the app is imported; these placeholders only allow the import.
for name, value in {
    "SECRET_KEY": "placeholder-for-schema-export-only",
    "DATABASE_URL": "sqlite:///:memory:",
    "REDIS_URL": "redis://localhost:6379/0",
    "TIGERGRAPH_HOST": "unused",
    "TIGERGRAPH_USERNAME": "unused",
    "TIGERGRAPH_PASSWORD": "unused",
}.items():
    os.environ.setdefault(name, value)
sys.path.insert(0, str(ROOT / "geoqb-api"))

# Import the app from an empty directory, so that no .env is read (see above).
_cwd = os.getcwd()
with tempfile.TemporaryDirectory() as _empty:
    os.chdir(_empty)
    try:
        from app.main import app  # noqa: E402
    finally:
        os.chdir(_cwd)

ORDER = ["get", "post", "put", "patch", "delete"]


def first_line(operation: dict) -> str:
    """The first paragraph of the endpoint's docstring, on one line."""
    text = (operation.get("description") or "").strip()
    paragraph = text.split("\n\n")[0] if text else ""
    line = " ".join(part.strip() for part in paragraph.splitlines())
    return line or operation.get("summary", "")


def table() -> str:
    schema = app.openapi()
    rows = [
        "| Method | Path | Auth | What it does |",
        "|---|---|---|---|",
    ]
    for path, operations in schema["paths"].items():
        for method in sorted(operations, key=ORDER.index):
            auth = "yes" if operations[method].get("security") else "no"
            summary = first_line(operations[method]).replace("|", "\\|")
            rows.append(f"| `{method.upper()}` | `{path}` | {auth} | {summary} |")
    return "\n".join(rows)


def main() -> int:
    text = DOC.read_text(encoding="utf-8")
    start, stop = text.index(BEGIN) + len(BEGIN), text.index(END)
    updated = text[:start] + "\n" + table() + "\n" + text[stop:]
    if "--check" in sys.argv:
        if updated != text:
            print("docs/API.md is out of date. Run docs/scripts/api_endpoints.py.")
            return 1
        print("docs/API.md matches the API.")
        return 0
    DOC.write_text(updated, encoding="utf-8")
    print("docs/API.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
