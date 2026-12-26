"""Durable user preferences and idempotent demo change requests."""
import json
import sqlite3
import time
import uuid

from .security import Principal, require_safe


class Store:
    def __init__(self, path: str):
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS preferences (
                  tenant TEXT, subject TEXT, value TEXT, expires REAL,
                  PRIMARY KEY (tenant, subject));
                CREATE TABLE IF NOT EXISTS requests (
                  id TEXT PRIMARY KEY, tenant TEXT, subject TEXT, nonce TEXT,
                  payload TEXT, status TEXT, approver TEXT,
                  UNIQUE (tenant, subject, nonce));
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def remember(self, principal: Principal, preference: str):
        if preference not in {"concise", "detailed"}:
            raise ValueError("Only the two explicit response preferences may be retained.")
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?,?,?)",
                       (principal.tenant, principal.subject, preference, time.time() + 86400 * 30))

    def recall(self, principal: Principal) -> str:
        with self.connect() as db:
            row = db.execute("SELECT value FROM preferences WHERE tenant=? AND subject=? AND expires>?",
                             (principal.tenant, principal.subject, time.time())).fetchone()
        return row[0] if row else "concise"

    def forget(self, principal: Principal):
        with self.connect() as db:
            db.execute("DELETE FROM preferences WHERE tenant=? AND subject=?",
                       (principal.tenant, principal.subject))

    def propose(self, principal: Principal, nonce: str, payload: dict) -> str:
        encoded = json.dumps(payload, sort_keys=True)
        require_safe(encoded)
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO requests VALUES (?,?,?,?,?,?,?)",
                       (str(uuid.uuid4()), principal.tenant, principal.subject, nonce, encoded, "pending", None))
            row = db.execute("SELECT id,payload FROM requests WHERE tenant=? AND subject=? AND nonce=?",
                             (principal.tenant, principal.subject, nonce)).fetchone()
            if row[1] != encoded:
                raise ValueError("An idempotency key cannot be reused for different parameters.")
        return row[0]

    def approve(self, principal: Principal, request_id: str) -> dict:
        if "approver" not in principal.roles:
            raise PermissionError("An authenticated approver is required.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT subject,payload,status FROM requests WHERE id=? AND tenant=?",
                             (request_id, principal.tenant)).fetchone()
            if not row or row[0] == principal.subject:
                raise PermissionError("A different approver in the same tenant is required.")
            db.execute("UPDATE requests SET status='approved',approver=? WHERE id=?",
                       (principal.subject, request_id))
        return {"request_id": request_id, "status": "approved", "action": json.loads(row[1])}
