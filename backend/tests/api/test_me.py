async def test_first_call_creates_the_profile(client):
    response = await client.get("/api/v1/me")
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "me@studypilot.local"
    assert body["display_name"] == "me"
    assert body["timezone"] == "Africa/Cairo"
    assert body["language"] == "en"


async def test_patch_updates_only_given_fields(client):
    response = await client.patch("/api/v1/me", json={"display_name": "Sara", "language": "ar"})
    assert response.status_code == 200
    assert response.json()["display_name"] == "Sara"
    assert response.json()["language"] == "ar"

    again = (await client.get("/api/v1/me")).json()
    assert again["display_name"] == "Sara"
    assert again["timezone"] == "Africa/Cairo"


async def test_patch_rejects_bad_values_with_standard_error(client):
    response = await client.patch("/api/v1/me", json={"timezone": "Mars/Base"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_patch_rejects_unknown_fields(client):
    response = await client.patch("/api/v1/me", json={"can_create_course": True})
    assert response.status_code == 422
