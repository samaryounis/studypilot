"""Where uploaded files live (plan §9.3). Only this module knows.

LocalStorage: a folder on local disk (development and tests). The deployed
app uses SupabaseStorage (supabase_storage.py) with the same methods.
"""

from pathlib import Path
from typing import Protocol


class StorageClient(Protocol):
    async def upload(self, path: str, content: bytes, mime: str) -> str: ...
    async def download(self, path: str) -> bytes: ...
    async def delete(self, path: str) -> None: ...


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def _full(self, path: str) -> Path:
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root):
            raise ValueError("Path escapes the storage folder")
        return full

    async def upload(self, path: str, content: bytes, mime: str) -> str:
        full = self._full(path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(content)
        return path

    async def download(self, path: str) -> bytes:
        return self._full(path).read_bytes()

    async def delete(self, path: str) -> None:
        self._full(path).unlink(missing_ok=True)
