"""Uploaded files in Supabase Storage (plan §9.3), for the deployed app.

Free hosts like Render wipe local disk on every restart, so uploads must live
elsewhere. Same three methods as LocalStorage; nothing else knows which is used.
Uses the Storage REST API with the project's secret key, which never leaves
the server. The bucket is private: students never download files directly.
"""

import httpx

from app.core.errors import AppError


class StorageError(AppError):
    code, status_code = "storage_error", 502


class SupabaseStorage:
    def __init__(
        self,
        supabase_url: str,
        secret_key: str,
        bucket: str = "materials",
        transport: httpx.AsyncBaseTransport | None = None,  # injectable for tests
    ):
        self.bucket = bucket
        self._client = httpx.AsyncClient(
            base_url=f"{supabase_url.rstrip('/')}/storage/v1",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            timeout=60,
            transport=transport,
        )

    async def ensure_bucket(self) -> None:
        """Create the private bucket on first start; fine if it already exists."""
        response = await self._client.post(
            "/bucket", json={"id": self.bucket, "name": self.bucket, "public": False}
        )
        exists = response.status_code in (400, 409) and "exist" in response.text.lower()
        if response.is_error and not exists:
            raise StorageError(f"Could not create storage bucket ({response.status_code})")

    async def upload(self, path: str, content: bytes, mime: str) -> str:
        response = await self._client.post(
            self._object(path),
            content=content,
            headers={"Content-Type": mime, "x-upsert": "true"},
        )
        self._check(response, "upload")
        return path

    async def download(self, path: str) -> bytes:
        response = await self._client.get(self._object(path))
        self._check(response, "download")
        return response.content

    async def delete(self, path: str) -> None:
        response = await self._client.delete(self._object(path))
        if response.status_code != 404:  # already gone is fine
            self._check(response, "delete")

    async def aclose(self) -> None:
        await self._client.aclose()

    def _object(self, path: str) -> str:
        if ".." in path.split("/") or path.startswith("/"):
            raise ValueError("Invalid storage path")
        return f"/object/{self.bucket}/{path}"

    @staticmethod
    def _check(response: httpx.Response, action: str) -> None:
        if response.is_error:
            raise StorageError(f"File {action} failed ({response.status_code})")
