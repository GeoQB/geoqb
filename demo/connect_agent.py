"""
Give an agent access to the local demo API.

Creates the demo user if needed, issues an API key and writes .mcp.json in the
repository root, so that an MCP-capable agent started there gets the GeoQB tools.
The key is also stored in demo/.data/api-key for the demo scripts.

Called by demo/start.sh.
"""
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "demo" / ".data"
KEY_FILE = DATA / "api-key"
MCP_CONFIG = ROOT / ".mcp.json"

# A local account for demos (the API only listens on 127.0.0.1). The password is kept
# in step with the database by demo/ensure_demo_user.py on each start, so it can change
# here without a stale account blocking a later login.
DEMO_EMAIL = "demo@geoqb.io"
DEMO_PASSWORD = "demodemo"
DEMO_NAME = "GeoQB Demo"


def key_works(api_url: str, key: str) -> bool:
    response = httpx.get(
        f"{api_url}/api/v1/workspaces", headers={"X-API-Key": key}, timeout=30
    )
    return response.status_code == 200


def create_key(api_url: str) -> str:
    base = f"{api_url}/api/v1"
    credentials = {"email": DEMO_EMAIL, "password": DEMO_PASSWORD}
    login = httpx.post(f"{base}/auth/login", json=credentials, timeout=30)
    if login.status_code != 200:
        signup = httpx.post(
            f"{base}/auth/signup",
            json={**credentials, "full_name": DEMO_NAME},
            timeout=30,
        )
        # 400 means the account already exists (ensure_demo_user may have made it);
        # only another failure is fatal. Either way, log in again.
        if signup.status_code not in (200, 201, 400):
            signup.raise_for_status()
        login = httpx.post(f"{base}/auth/login", json=credentials, timeout=30)
    login.raise_for_status()
    token = login.json()["access_token"]
    created = httpx.post(
        f"{base}/api-keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "demo-agent"},
        timeout=30,
    )
    created.raise_for_status()
    return created.json()["key"]


def main() -> None:
    api_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    DATA.mkdir(parents=True, exist_ok=True)

    key = KEY_FILE.read_text().strip() if KEY_FILE.exists() else ""
    if not key or not key_works(api_url, key):
        key = create_key(api_url)
        KEY_FILE.write_text(key + "\n")
        KEY_FILE.chmod(0o600)

    config = json.loads(MCP_CONFIG.read_text()) if MCP_CONFIG.exists() else {}
    servers = config.setdefault("mcpServers", {})
    env = {"GEOQB_API_URL": api_url, "GEOQB_API_KEY": key}
    changed = "geoqb" in servers and servers["geoqb"].get("env") != env
    servers["geoqb"] = {
        "command": str(ROOT / "geoqb-mcp" / ".venv" / "bin" / "geoqb-mcp"),
        "env": env,
    }
    MCP_CONFIG.write_text(json.dumps(config, indent=2) + "\n")
    MCP_CONFIG.chmod(0o600)

    print(f"Agent access is set up: {MCP_CONFIG}")
    if changed:
        # The MCP server reads both only when it starts (geoqb-mcp/geoqb_mcp/server.py)
        print(
            "The API's address or key changed. Restart an agent that is already "
            "running (or its geoqb MCP server): until then its GeoQB tools fail, "
            "with error 401 for an old key."
        )
    print("Start your agent in the repository root to use the GeoQB tools.")
    # The demo password is documented (README / GETTING_STARTED); do not log it here.
    print(f"Dashboard login: {DEMO_EMAIL} (demo password: see the README)")


if __name__ == "__main__":
    main()
