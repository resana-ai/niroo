import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from niroo_common.kv import KV, as_text

Party = Literal["owner", "candidate"]


@dataclass
class Conversation:
    conversation: str
    party: Party
    channel: str
    business_id: str
    chat_ref: str | None = None
    user_id: str | None = None
    user_name: str | None = None
    candidate_id: str | None = None
    org_id: str | None = None
    businesses: list[dict[str, str]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    pending: dict[str, Any] = field(default_factory=dict)

    @property
    def resana_org(self) -> str | None:
        for business in self.businesses:
            if business["id"] == self.business_id:
                return business.get("org_id") or None
        return self.org_id

    @property
    def key(self) -> str:
        if self.chat_ref and self.channel in {"bale", "telegram"}:
            return f"chat:conv:{self.channel}:{self.chat_ref}"
        return f"chat:web:{self.conversation}"


class ConversationStore:
    def __init__(self, kv: KV, ttl_days: int = 30) -> None:
        self.kv = kv
        self.ttl = ttl_days * 86_400

    async def _load(self, key: str) -> Conversation | None:
        raw = await self.kv.get(key)
        if not raw:
            return None
        return Conversation(**json.loads(raw))

    async def by_chat(self, platform: str, chat_ref: str) -> Conversation | None:
        return await self._load(f"chat:conv:{platform}:{chat_ref}")

    async def by_conversation(self, conversation: str) -> Conversation | None:
        return await self._load(f"chat:web:{conversation}")

    async def by_candidate(self, candidate_id: str) -> Conversation | None:
        key = await self.kv.get(f"chat:cand:{candidate_id}")
        return await self._load(as_text(key)) if key else None

    async def save(self, conv: Conversation) -> None:
        await self.kv.set(conv.key, json.dumps(asdict(conv), ensure_ascii=False), ex=self.ttl)
        if conv.candidate_id and conv.channel in {"bale", "telegram"}:
            await self.kv.set(f"chat:cand:{conv.candidate_id}", conv.key, ex=self.ttl)

    async def forget(self, conv: Conversation) -> None:
        await self.kv.delete(conv.key)
