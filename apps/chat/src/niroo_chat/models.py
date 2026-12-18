from typing import Any, Literal

from pydantic import BaseModel, Field


class Voice(BaseModel):
    file_id: str
    duration: int = Field(ge=0)
    content_type: str = "audio/ogg"


class Document(BaseModel):
    file_id: str
    name: str = "file"
    content_type: str = "application/octet-stream"
    size: int = Field(default=0, ge=0)


class Contact(BaseModel):
    phone: str = Field(min_length=5, max_length=20)
    user_ref: str | None = None


class Update(BaseModel):
    update_id: str = Field(min_length=1, max_length=120)
    platform: Literal["bale", "telegram"]
    chat_ref: str = Field(min_length=1, max_length=120)
    user_ref: str | None = None
    user_name: str | None = Field(default=None, max_length=120)
    text: str | None = Field(default=None, max_length=4000)
    callback: str | None = Field(default=None, max_length=200)
    callback_id: str | None = Field(default=None, max_length=200)
    voice: Voice | None = None
    document: Document | None = None
    contact: Contact | None = None
    language: str | None = Field(default=None, max_length=10)


class DeliveryIn(BaseModel):
    message_id: str
    business_id: str
    hire_id: str | None = None
    recipient: Literal["owner", "candidate"]
    kind: str
    text: str
    buttons: list[list[dict[str, str]]] = Field(default_factory=list)
    urgent: bool = False
    target: dict[str, Any] = Field(default_factory=dict)


class WebTurnIn(BaseModel):
    turn_id: str = Field(min_length=1, max_length=120)
    party: Literal["owner", "candidate"]
    conversation: str
    business_id: str
    user_id: str | None = None
    candidate_id: str | None = None
    text: str = Field(default="", max_length=4000)
    action: str | None = Field(default=None, max_length=200)
    hire_id: str | None = None
