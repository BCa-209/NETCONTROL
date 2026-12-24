"""Registro persistente de auditoría administrativa en SQLite."""

import os
import sqlite3
from datetime import datetime, timezone
from threading import Lock
from typing import List, Optional

from app.config import settings
from app.schemas import AuditLogItem


class AuditStore:
    """Almacena cada operación administrativa (usuario, fecha, operación, recurso, resultado)."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._lock = Lock()
        if db_path != ":memory:":
            parent = os.path.dirname(db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    role TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    result TEXT NOT NULL,
                    detail TEXT,
                    timestamp TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def record(
        self,
        username: str,
        role: str,
        operation: str,
        resource: str,
        result: str,
        detail: Optional[str] = None,
    ) -> AuditLogItem:
        ts = datetime.now(timezone.utc).isoformat()
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT INTO audit_logs (username, role, operation, resource, result, detail, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (username, role, operation, resource, result, detail, ts),
            )
            self._conn.commit()
            row_id = cur.lastrowid
        return AuditLogItem(
            id=row_id,
            username=username,
            role=role,
            operation=operation,
            resource=resource,
            result=result,
            detail=detail,
            timestamp=datetime.fromisoformat(ts),
        )

    def list_logs(
        self,
        limit: int = 100,
        username: Optional[str] = None,
        operation: Optional[str] = None,
    ) -> List[AuditLogItem]:
        query = "SELECT id, username, role, operation, resource, result, detail, timestamp FROM audit_logs"
        clauses = []
        params: list = []
        if username:
            clauses.append("username = ?")
            params.append(username)
        if operation:
            clauses.append("operation = ?")
            params.append(operation)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            rows = self._conn.execute(query, params).fetchall()

        return [
            AuditLogItem(
                id=r["id"],
                username=r["username"],
                role=r["role"],
                operation=r["operation"],
                resource=r["resource"],
                result=r["result"],
                detail=r["detail"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
            )
            for r in rows
        ]


audit_store = AuditStore(settings.database_path)
