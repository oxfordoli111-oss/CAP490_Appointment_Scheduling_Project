"""Audit trail: who did what, to which record, and when."""
from __future__ import annotations

import json

from database.db import now_str, rows


def log(conn, user_id: int | None, action: str, entity: str, entity_id=None, detail: dict | None = None) -> None:
    conn.execute("INSERT INTO audit_log (user_id, action, entity, entity_id, detail, created_at) VALUES (?,?,?,?,?,?)",
                 (user_id, action, entity, None if entity_id is None else str(entity_id),
                  json.dumps(detail or {}, default=str), now_str()))


def recent(conn, limit: int = 200) -> list[dict]:
    return rows(conn, """SELECT a.*, u.username FROM audit_log a LEFT JOIN users u USING (user_id)
                         ORDER BY audit_id DESC LIMIT ?""", (limit,))
