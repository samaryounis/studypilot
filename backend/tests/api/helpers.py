from httpx import AsyncClient

PPTX_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


async def create_course(client: AsyncClient, name: str = "Databases") -> str:
    response = await client.post("/api/v1/courses", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def upload(client: AsyncClient, course_id: str, name: str, content: bytes):
    mime = "application/pdf" if name.endswith(".pdf") else PPTX_TYPE
    return await client.post(
        f"/api/v1/courses/{course_id}/materials", files={"file": (name, content, mime)}
    )
