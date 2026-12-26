"""Who the current request is for, so the AI usage log (ai/usage.py) can say
whom each AI call was for without the student being passed through every
function on the way.

The sign-in check (api/deps.py) notes the student once per request. Work the
request starts in the background (FastAPI background tasks, asyncio tasks)
sees the same student, because Python copies this into them. Outside a
request it is None: work nobody asked for, such as catching up after a
restart.
"""

from contextvars import ContextVar
from uuid import UUID

_asker: ContextVar[UUID | None] = ContextVar("asker", default=None)


def note_asker(user_id: UUID | None) -> None:
    _asker.set(user_id)


def current_asker() -> UUID | None:
    return _asker.get()
