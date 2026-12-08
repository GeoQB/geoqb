"""Ensure the demo login exists in the demo database (idempotent).

Creates or updates the demo account (``connect_agent.DEMO_EMAIL`` /
``DEMO_PASSWORD``) with a fresh bcrypt password hash, so a demo always has a working
login — including after the demo credentials change, which a plain sign-up cannot do
(the sign-up endpoint rejects a known e-mail, and will not shorten the password rules
either). It writes straight to the SQLite database named by ``DATABASE_URL``, so it
needs no app settings. ``demo/start.sh`` and the Docker entrypoint run it once the API
is up (so the tables exist), before ``connect_agent`` logs in.
"""

import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone

import bcrypt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connect_agent as ca  # noqa: E402

EMAIL = ca.DEMO_EMAIL
PASSWORD = ca.DEMO_PASSWORD
NAME = getattr(ca, "DEMO_NAME", "GeoQB Demo")


def _sqlite_path(url: str):
    """The file path from a SQLite SQLAlchemy URL, or None for another database."""
    if not url.startswith("sqlite"):
        return None
    # sqlite:///relative/path or sqlite:////absolute/path
    return url.split("sqlite:///", 1)[-1] or None


def main() -> None:
    path = _sqlite_path(os.environ.get("DATABASE_URL", ""))
    if not path:
        print("ensure_demo_user: DATABASE_URL is not SQLite; skipping", file=sys.stderr)
        return

    hashed = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" ")
    conn = sqlite3.connect(path)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "users" not in tables:
            print(
                "ensure_demo_user: users table not found yet; skipping", file=sys.stderr
            )
            return

        updated = conn.execute(
            "UPDATE users SET password_hash=?, full_name=?, is_verified=1, updated_at=?"
            " WHERE email=?",
            (hashed, NAME, now, EMAIL),
        ).rowcount
        if updated:
            action = "updated"
        else:
            # Copy another row's enum spelling so a first insert stays consistent.
            sample = conn.execute("SELECT plan, status FROM users LIMIT 1").fetchone()
            plan, status = sample if sample else ("FREE", "ACTIVE")
            conn.execute(
                "INSERT INTO users (id, email, password_hash, full_name, plan, status,"
                " is_verified, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (str(uuid.uuid4()), EMAIL, hashed, NAME, plan, status, now, now),
            )
            action = "created"
        conn.commit()

        row = conn.execute(
            "SELECT password_hash FROM users WHERE email=?", (EMAIL,)
        ).fetchone()
        ok = bool(row) and bcrypt.checkpw(PASSWORD.encode(), row[0].encode())
        print(f"ensure_demo_user: {action} {EMAIL} (verifies: {ok})")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
