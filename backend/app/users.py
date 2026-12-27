"""Almacenamiento persistente de usuarios y refresh tokens en SQLite."""

import hashlib
import hmac
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import List, Optional

from app.config import settings


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt_bytes = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 100_000)
    return f"{salt_bytes.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt_bytes = bytes.fromhex(salt_hex)
        expected = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 100_000)
        return hmac.compare_digest(expected.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class UserAccount:
    username: str
    role: str
    password_hash: str
    active: bool
    created_at: datetime


class UserStore:
    """Gestiona usuarios, roles, contraseñas y revocación de refresh tokens en SQLite."""

    def __init__(self, db_path: str) -> None:
        self._lock = Lock()
        if db_path != ":memory:":
            parent = os.path.dirname(db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_defaults()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    role TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS refresh_tokens (
                    jti TEXT PRIMARY KEY,
                    username TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def _seed_defaults(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        defaults = [
            (settings.admin_username, "administrador", settings.admin_password),
            (settings.observer_username, "observador", settings.observer_password),
        ]
        with self._lock:
            for username, role, password in defaults:
                row = self._conn.execute(
                    "SELECT username FROM users WHERE username = ?", (username,)
                ).fetchone()
                if row is None:
                    self._conn.execute(
                        """
                        INSERT INTO users (username, role, password_hash, active, created_at)
                        VALUES (?, ?, ?, 1, ?)
                        """,
                        (username, role, hash_password(password), now),
                    )
            self._conn.commit()

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> UserAccount:
        return UserAccount(
            username=row["username"],
            role=row["role"],
            password_hash=row["password_hash"],
            active=bool(row["active"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def get_user(self, username: str) -> Optional[UserAccount]:
        with self._lock:
            row = self._conn.execute(
                "SELECT username, role, password_hash, active, created_at FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        return self._row_to_user(row) if row else None

    def list_users(self) -> List[UserAccount]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT username, role, password_hash, active, created_at FROM users ORDER BY username"
            ).fetchall()
        return [self._row_to_user(r) for r in rows]

    def create_user(self, username: str, password: str, role: str) -> UserAccount:
        now = datetime.now(timezone.utc).isoformat()
        pw_hash = hash_password(password)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO users (username, role, password_hash, active, created_at)
                VALUES (?, ?, ?, 1, ?)
                """,
                (username, role, pw_hash, now),
            )
            self._conn.commit()
        return UserAccount(
            username=username,
            role=role,
            password_hash=pw_hash,
            active=True,
            created_at=datetime.fromisoformat(now),
        )

    def update_user(
        self,
        username: str,
        role: Optional[str] = None,
        active: Optional[bool] = None,
        password: Optional[str] = None,
    ) -> Optional[UserAccount]:
        existing = self.get_user(username)
        if existing is None:
            return None

        new_role = role if role is not None else existing.role
        new_active = active if active is not None else existing.active
        new_hash = hash_password(password) if password is not None else existing.password_hash

        with self._lock:
            self._conn.execute(
                """
                UPDATE users SET role = ?, active = ?, password_hash = ?
                WHERE username = ?
                """,
                (new_role, 1 if new_active else 0, new_hash, username),
            )
            if not new_active:
                self._conn.execute(
                    "UPDATE refresh_tokens SET revoked = 1 WHERE username = ?",
                    (username,),
                )
            self._conn.commit()
        return self.get_user(username)

    def delete_user(self, username: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM users WHERE username = ?", (username,))
            self._conn.execute("DELETE FROM refresh_tokens WHERE username = ?", (username,))
            self._conn.commit()
            return cur.rowcount > 0

    def store_refresh_token(self, jti: str, username: str, expires_at: datetime) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO refresh_tokens (jti, username, revoked, expires_at, created_at)
                VALUES (?, ?, 0, ?, ?)
                """,
                (jti, username, expires_at.isoformat(), now),
            )
            self._conn.commit()

    def is_refresh_valid(self, jti: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT revoked, expires_at FROM refresh_tokens WHERE jti = ?",
                (jti,),
            ).fetchone()
        if row is None or bool(row["revoked"]):
            return False
        return datetime.fromisoformat(row["expires_at"]) > datetime.now(timezone.utc)

    def revoke_refresh_token(self, jti: str) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE refresh_tokens SET revoked = 1 WHERE jti = ?",
                (jti,),
            )
            self._conn.commit()


user_store = UserStore(settings.database_path)
