from typing import TypedDict
from uuid import UUID


class AgentState(TypedDict):
    messages: list[dict]
    user_id: str
    explicit_confirmation: bool
    high_value_confirmation: bool
    high_value_confirmation_pending: bool
    pending_confirmation_id: UUID | None