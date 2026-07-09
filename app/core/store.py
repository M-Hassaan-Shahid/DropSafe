"""SQLite metadata store with atomic expiry/limit enforcement.

The claim-then-serve pattern matters: the download counter increments
inside the same transaction that checks the limit, so two simultaneous
final downloads can't both succeed on a one-download link.
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "dropsafe.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    original_name TEXT NOT NULL,
    storage_ref TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    max_downloads INTEGER,            -- NULL = unlimited
    download_count INTEGER NOT NULL DEFAULT 0,
    password_hash TEXT,               -- NULL = no password
    admin_token TEXT NOT NULL,
    deleted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT NOT NULL REFERENCES files(id),
    downloaded_at REAL NOT NULL
);
"""


@dataclass
class FileMeta:
    id: str
    original_name: str
    storage_ref: str
    size_bytes: int
    created_at: float
    expires_at: float
    max_downloads: int | None
    download_count: int
    password_hash: str | None
    admin_token: str
    deleted: bool

    @property
    def expired(self) -> bool:
        return time.time() > self.expires_at

    @property
    def exhausted(self) -> bool:
        return self.max_downloads is not None and self.download_count >= self.max_downloads

    @property
    def available(self) -> bool:
        return not (self.deleted or self.expired or self.exhausted)


class Store:
    def __init__(self, path: Path = DB_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)

    def add(self, meta: FileMeta) -> None:
        self._conn.execute(
            "INSERT INTO files (id, original_name, storage_ref, size_bytes,"
            " created_at, expires_at, max_downloads, download_count,"
            " password_hash, admin_token, deleted)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,0)",
            (meta.id, meta.original_name, meta.storage_ref, meta.size_bytes,
             meta.created_at, meta.expires_at, meta.max_downloads,
             meta.download_count, meta.password_hash, meta.admin_token),
        )
        self._conn.commit()

    def get(self, file_id: str) -> FileMeta | None:
        row = self._conn.execute(
            "SELECT * FROM files WHERE id = ?", (file_id,)
        ).fetchone()
        if row is None:
            return None
        return FileMeta(**{**dict(row), "deleted": bool(row["deleted"])})

    def claim_download(self, file_id: str) -> FileMeta | None:
        """Atomically increment the counter if the link is still valid.

        Returns the (pre-increment) metadata on success, None when the
        link is expired/exhausted/deleted — the caller maps that to 410.
        """
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE files SET download_count = download_count + 1"
                " WHERE id = ? AND deleted = 0 AND expires_at > ?"
                " AND (max_downloads IS NULL OR download_count < max_downloads)",
                (file_id, time.time()),
            )
            if cursor.rowcount == 0:
                return None
            self._conn.execute(
                "INSERT INTO downloads (file_id, downloaded_at) VALUES (?, ?)",
                (file_id, time.time()),
            )
        return self.get(file_id)

    def download_log(self, file_id: str) -> list[float]:
        rows = self._conn.execute(
            "SELECT downloaded_at FROM downloads WHERE file_id = ?"
            " ORDER BY downloaded_at",
            (file_id,),
        ).fetchall()
        return [r["downloaded_at"] for r in rows]

    def mark_deleted(self, file_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE files SET deleted = 1 WHERE id = ?", (file_id,)
            )

    def purgeable(self) -> list[FileMeta]:
        """Expired/exhausted files whose bytes should be removed from storage."""
        rows = self._conn.execute(
            "SELECT * FROM files WHERE deleted = 0 AND (expires_at <= ?"
            " OR (max_downloads IS NOT NULL AND download_count >= max_downloads))",
            (time.time(),),
        ).fetchall()
        return [FileMeta(**{**dict(r), "deleted": bool(r["deleted"])}) for r in rows]
