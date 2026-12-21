import uuid

from sqlalchemy import insert

from app.db.models import Profile
from app.db.session import session_scope
from tests.api.helpers import create_course


async def test_create_list_and_get_course(client):
    response = await client.post("/api/v1/courses", json={"name": "Databases", "code": "CS201"})
    assert response.status_code == 201
    created = response.json()
    assert created["role"] == "admin"
    assert len(created["invite_code"]) == 8

    listed = (await client.get("/api/v1/courses")).json()
    assert [c["name"] for c in listed] == ["Databases"]

    detail = (await client.get(f"/api/v1/courses/{created['id']}")).json()
    assert detail["material_count"] == 0


async def test_unknown_course_is_404(client):
    await create_course(client)
    response = await client.get(f"/api/v1/courses/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_existing_profile_without_flag_can_still_create_in_single_user_mode(client, settings):
    # A profile made before the flag existed (as in Phase 0) starts with false.
    state = client._transport.app.state
    async with session_scope(state.session_factory) as session:
        await session.execute(insert(Profile).values(id=settings.dev_user_id, display_name="me"))
    await create_course(client)


async def test_admin_renames_a_course(client):
    course_id = await create_course(client, "Databses")
    response = await client.patch(f"/api/v1/courses/{course_id}", json={"name": "  Databases "})
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Databases"
    assert [c["name"] for c in (await client.get("/api/v1/courses")).json()] == ["Databases"]


async def test_a_course_needs_a_name(client):
    course_id = await create_course(client)
    response = await client.patch(f"/api/v1/courses/{course_id}", json={"name": ""})
    assert response.status_code == 422


async def test_deleted_course_is_gone_everywhere(client):
    keep = await create_course(client, "Keep")
    gone = await create_course(client, "Gone")
    assert (await client.delete(f"/api/v1/courses/{gone}")).status_code == 204
    assert [c["id"] for c in (await client.get("/api/v1/courses")).json()] == [keep]
    assert (await client.get(f"/api/v1/courses/{gone}")).status_code == 404
    assert (await client.get(f"/api/v1/courses/{gone}/materials")).status_code == 404
    assert (await client.delete(f"/api/v1/courses/{gone}")).status_code == 404
