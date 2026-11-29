"""Users, password hashing, signed session tokens and per-user settings.

Tokens are HMAC-signed with APP_SECRET_KEY. Every query that touches user data is scoped by the
user id taken from the verified token (tenant scoping).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from agent.persistence import connection

TOKEN_TTL_SECONDS = 7 * 24 * 3600
DEFAULT_SETTINGS: dict[str, Any] = {
    "persona_id": "sample-ai-engineer",
    "autonomy": "suggest",  # suggest | auto_skip_low_fit (never auto-send)
    "weekly_connects_budget": 60,
    "hourly_rate_floor": 25,
    "minimum_project_budget": 150,
    "saved_searches": [{"query": "python", "every_hours": 6}],
    "marketplace": "gigsim",
}


def _secret() -> bytes:
    return (os.getenv("APP_SECRET_KEY") or "dev-only-insecure-secret").encode()


def _init() -> None:
    conn = connection()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, salt TEXT NOT NULL,
            display_name TEXT, created_at REAL);
        CREATE TABLE IF NOT EXISTS user_settings (user_id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS user_portfolio (
            user_id TEXT NOT NULL, evidence_id TEXT NOT NULL, data TEXT NOT NULL, created_at REAL,
            PRIMARY KEY (user_id, evidence_id));
        """
    )
    conn.commit()


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()


def create_user(username: str, password: str, display_name: str | None = None) -> dict[str, Any]:
    _init()
    username = username.strip().lower()
    if not username or len(password) < 8:
        raise ValueError("Username required and password must be at least 8 characters.")
    conn = connection()
    if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
        raise ValueError("That username is taken.")
    salt = secrets.token_hex(16)
    conn.execute("INSERT INTO users VALUES (?,?,?,?,?)",
                 (username, _hash(password, salt), salt, display_name or username, time.time()))
    conn.commit()
    return {"username": username, "display_name": display_name or username}


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    _init()
    row = connection().execute(
        "SELECT * FROM users WHERE username=?", (username.strip().lower(),)
    ).fetchone()
    if not row or not hmac.compare_digest(row["password_hash"], _hash(password, row["salt"])):
        return None
    return {"username": row["username"], "display_name": row["display_name"]}


def get_user(username: str) -> dict[str, Any] | None:
    _init()
    row = connection().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    return {"username": row["username"], "display_name": row["display_name"]} if row else None


def issue_token(username: str) -> str:
    body = json.dumps({"u": username, "exp": int(time.time()) + TOKEN_TTL_SECONDS}).encode()
    payload = base64.urlsafe_b64encode(body).decode().rstrip("=")
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_token(token: str) -> str | None:
    try:
        payload, sig = token.split(".", 1)
    except ValueError:
        return None
    expected = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if data.get("exp", 0) < time.time():
        return None
    return str(data["u"])


def ensure_reviewer() -> None:
    """Preload the reviewer login (credentials from env; never commit real values)."""
    _init()
    username = os.getenv("REVIEWER_USERNAME", "reviewer")
    password = os.getenv("REVIEWER_PASSWORD", "gigbid-review")
    if not get_user(username):
        create_user(username, password, "Reviewer (demo persona)")
        # The reviewer is preloaded with a persona and skips onboarding.
        save_settings(username, {**DEFAULT_SETTINGS, "onboarded": True})


def get_settings(user_id: str) -> dict[str, Any]:
    _init()
    row = connection().execute("SELECT data FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    return {**DEFAULT_SETTINGS, **(json.loads(row["data"]) if row else {})}


def save_settings(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    _init()
    merged = {**get_settings(user_id), **data}
    connection().execute("INSERT OR REPLACE INTO user_settings VALUES (?,?)",
                         (user_id, json.dumps(merged)))
    connection().commit()
    return merged


def user_portfolio(user_id: str) -> list[dict[str, Any]]:
    _init()
    rows = connection().execute(
        "SELECT data FROM user_portfolio WHERE user_id=? ORDER BY created_at", (user_id,)
    ).fetchall()
    return [json.loads(r["data"]) for r in rows]


def add_portfolio_item(user_id: str, item: dict[str, Any]) -> dict[str, Any]:
    _init()
    evidence_id = str(item.get("evidence_id") or f"user-{secrets.token_hex(4)}")
    item = {**item, "evidence_id": evidence_id, "source": item.get("source") or "uploaded in GigBid"}
    connection().execute("INSERT OR REPLACE INTO user_portfolio VALUES (?,?,?,?)",
                         (user_id, evidence_id, json.dumps(item), time.time()))
    connection().commit()
    return item


def delete_portfolio_item(user_id: str, evidence_id: str) -> None:
    _init()
    connection().execute("DELETE FROM user_portfolio WHERE user_id=? AND evidence_id=?",
                         (user_id, evidence_id))
    connection().commit()
