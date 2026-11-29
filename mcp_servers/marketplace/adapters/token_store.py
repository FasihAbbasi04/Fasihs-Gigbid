"""Encrypted per-user OAuth token store (E4).

Tokens are encrypted with Fernet using TOKEN_ENCRYPTION_KEY, stored per (user, provider), and
never logged. Every read and write is scoped by user id.
"""

from __future__ import annotations

import os
import sqlite3
import time

from cryptography.fernet import Fernet, InvalidToken

from agent.settings import db_path


def _fernet() -> Fernet:
    key = os.getenv("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not set; generate one with Fernet.generate_key().")
    return Fernet(key.encode())


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path()))
    conn.execute("CREATE TABLE IF NOT EXISTS oauth_tokens (user_id TEXT, provider TEXT, ciphertext BLOB,"
                 " updated_at REAL, PRIMARY KEY (user_id, provider))")
    return conn


def save_token(user_id: str, provider: str, token: str) -> None:
    ciphertext = _fernet().encrypt(token.encode())
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO oauth_tokens VALUES (?,?,?,?)",
                     (user_id, provider, ciphertext, time.time()))


def load_token(user_id: str, provider: str) -> str | None:
    with _db() as conn:
        row = conn.execute("SELECT ciphertext FROM oauth_tokens WHERE user_id=? AND provider=?",
                           (user_id, provider)).fetchone()
    if not row:
        return None
    try:
        return _fernet().decrypt(row[0]).decode()
    except (InvalidToken, RuntimeError):
        return None


def delete_token(user_id: str, provider: str) -> None:
    with _db() as conn:
        conn.execute("DELETE FROM oauth_tokens WHERE user_id=? AND provider=?", (user_id, provider))
