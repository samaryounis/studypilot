"""Every table must have Row Level Security on: on Supabase, a table without it
is readable by anyone holding the public (publishable) key."""

from sqlalchemy import text


async def test_every_table_has_row_level_security(client):
    state = client._transport.app.state
    async with state.session_factory() as session:
        rows = await session.execute(
            text(
                "SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity"
            )
        )
        unprotected = sorted(r[0] for r in rows)
    assert unprotected == [], f"Enable RLS on: {unprotected}"


async def test_the_app_still_works_with_rls_on(client):
    created = await client.post("/api/v1/courses", json={"name": "RLS check"})
    assert created.status_code == 201
    assert [c["name"] for c in (await client.get("/api/v1/courses")).json()] == ["RLS check"]
