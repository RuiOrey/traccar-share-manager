import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS shares (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id INTEGER NOT NULL,
    device_name TEXT NOT NULL,
    unique_id TEXT NOT NULL,
    token TEXT NOT NULL,
    temp_user_id INTEGER,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_shares_device_active
    ON shares(device_id, revoked_at, expires_at);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(path: str):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db(path: str) -> None:
    with connect(path) as con:
        con.executescript(SCHEMA)


def create_share(path, device, token, temp_user_id, expires_at):
    with connect(path) as con:
        cur = con.execute(
            """INSERT INTO shares
               (device_id, device_name, unique_id, token, temp_user_id, created_at, expires_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                int(device["id"]),
                str(device.get("name") or ""),
                str(device.get("uniqueId") or ""),
                token,
                temp_user_id,
                _now(),
                expires_at,
            ),
        )
        return int(cur.lastrowid)


def list_active(path):
    with connect(path) as con:
        rows = con.execute(
            """SELECT * FROM shares
               WHERE revoked_at IS NULL AND expires_at > ?
               ORDER BY created_at DESC""",
            (_now(),),
        ).fetchall()
        return [dict(row) for row in rows]


def active_for_device(path, device_id):
    with connect(path) as con:
        row = con.execute(
            """SELECT * FROM shares
               WHERE device_id = ? AND revoked_at IS NULL AND expires_at > ?
               ORDER BY created_at DESC LIMIT 1""",
            (int(device_id), _now()),
        ).fetchone()
        return dict(row) if row else None


def get_share(path, share_id):
    with connect(path) as con:
        row = con.execute(
            "SELECT * FROM shares WHERE id = ?", (int(share_id),)
        ).fetchone()
        return dict(row) if row else None


def revoke(path, share_id):
    with connect(path) as con:
        con.execute(
            "UPDATE shares SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
            (_now(), int(share_id)),
        )
