import httpx
import pytest

from app.ingestion.supabase_storage import StorageError, SupabaseStorage


def storage_with(handler) -> tuple[SupabaseStorage, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    storage = SupabaseStorage(
        "https://proj.supabase.co/", "secret", transport=httpx.MockTransport(record)
    )
    return storage, seen


async def test_upload_and_download_use_the_private_bucket_with_the_key():
    files: dict[str, bytes] = {}

    def handler(request):
        if request.method == "POST":
            files[request.url.path] = request.content
            return httpx.Response(200, json={"Key": "x"})
        return httpx.Response(200, content=files[request.url.path])

    storage, seen = storage_with(handler)
    await storage.upload("c1/m1/lecture.pdf", b"%PDF-1.7", "application/pdf")
    assert await storage.download("c1/m1/lecture.pdf") == b"%PDF-1.7"
    upload = seen[0]
    assert (
        str(upload.url) == "https://proj.supabase.co/storage/v1/object/materials/c1/m1/lecture.pdf"
    )
    assert upload.headers["apikey"] == "secret"
    assert upload.headers["Content-Type"] == "application/pdf"


async def test_errors_become_storage_errors():
    storage, _ = storage_with(lambda r: httpx.Response(500, text="boom"))
    with pytest.raises(StorageError):
        await storage.download("a/b.pdf")


async def test_deleting_a_missing_file_is_fine():
    storage, _ = storage_with(lambda r: httpx.Response(404, json={"error": "not_found"}))
    await storage.delete("a/b.pdf")


async def test_existing_bucket_is_fine():
    storage, seen = storage_with(
        lambda r: httpx.Response(400, json={"message": "The resource already exists"})
    )
    await storage.ensure_bucket()
    assert seen[0].url.path == "/storage/v1/bucket"


@pytest.mark.parametrize("path", ["../secrets", "/etc/passwd", "a/../../b"])
async def test_paths_cannot_escape_the_bucket(path):
    storage, _ = storage_with(lambda r: httpx.Response(200))
    with pytest.raises(ValueError):
        await storage.download(path)
