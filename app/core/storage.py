"""File storage backend.

Local disk for the MVP. An S3/Backblaze backend implements the same
three methods; lifecycle deletion is driven by the metadata store
either way (S3 lifecycle rules become a belt-and-braces extra).
"""
from pathlib import Path
from typing import BinaryIO

_BASE = Path(__file__).resolve().parent.parent.parent / "data" / "files"


class LocalStorage:
    def __init__(self, base: Path = _BASE) -> None:
        self.base = base
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, ref: str) -> Path:
        safe = Path(ref).name
        return self.base / safe

    def save(self, ref: str, stream: BinaryIO, max_bytes: int) -> int:
        """Stream to disk, enforcing the size cap. Returns bytes written."""
        path = self._path(ref)
        written = 0
        try:
            with path.open("wb") as out:
                while chunk := stream.read(1024 * 1024):
                    written += len(chunk)
                    if written > max_bytes:
                        raise ValueError("File exceeds the size limit.")
                    out.write(chunk)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return written

    def open(self, ref: str) -> BinaryIO:
        return self._path(ref).open("rb")

    def delete(self, ref: str) -> None:
        self._path(ref).unlink(missing_ok=True)


storage = LocalStorage()
