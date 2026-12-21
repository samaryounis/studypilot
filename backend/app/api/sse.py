"""Server-Sent Events: how the chat streams a reply (spec §6.5).

Each event is "event: <name>" plus one "data: <json>" line and a blank line.
The browser reads them with fetch (the stream needs the Authorization header,
which the built-in EventSource cannot send)."""

import json
from typing import Any

from pydantic import BaseModel

HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",  # proxies must pass each event on at once
}


def sse_event(name: str, data: BaseModel | dict[str, Any]) -> str:
    payload = data.model_dump_json() if isinstance(data, BaseModel) else json.dumps(data)
    return f"event: {name}\ndata: {payload}\n\n"
