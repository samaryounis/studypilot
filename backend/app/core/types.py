"""Small shared data containers (plan §3) passed between layers."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class CurrentUser:
    """The authenticated person. Built once per request by api/deps."""

    id: UUID
    email: str
