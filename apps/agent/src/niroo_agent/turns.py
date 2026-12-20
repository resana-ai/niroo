from typing import Any, Literal

from pydantic import BaseModel, Field


class TurnIn(BaseModel):
    turn_id: str = Field(min_length=1, max_length=120)
    party: Literal["owner", "candidate"]
    channel: Literal["bale", "telegram", "web", "sms"] = "web"
    conversation: str = Field(min_length=1, max_length=200)
    business_id: str | None = None
    user_id: str | None = None
    user_name: str | None = None
    candidate_id: str | None = None
    text: str = Field(default="", max_length=4000)
    action: str | None = Field(default=None, max_length=200)
    from_voice: bool = False
    context: dict[str, Any] = Field(default_factory=dict)
