import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from niroo_common.contracts import PUBLIC
from niroo_common.ids import new_id

PUBLIC_TYPES = frozenset(PUBLIC)


def topic_for(event_type: str) -> str:
    parts = event_type.split(".")
    if event_type.startswith("niroo.int."):
        return f"niroo-int.{parts[2]}"
    return f"{parts[0]}.{parts[1]}"


@dataclass(slots=True)
class CloudEvent:
    type: str
    source: str
    subject: str
    data: dict[str, Any]
    tenant_id: str | None = None
    id: str = field(default_factory=lambda: new_id("evt"))
    time: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def topic(self) -> str:
        return topic_for(self.type)

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "specversion": "1.0",
            "id": self.id,
            "source": self.source,
            "type": self.type,
            "subject": self.subject,
            "time": self.time.isoformat().replace("+00:00", "Z"),
            "datacontenttype": "application/json",
            "data": self.data,
        }
        if self.tenant_id:
            body["tenantid"] = self.tenant_id
        return body

    def to_bytes(self) -> bytes:
        return json.dumps(
            self.to_dict(), ensure_ascii=False, separators=(",", ":"), default=str
        ).encode()

    @classmethod
    def from_bytes(cls, raw: bytes) -> CloudEvent:
        body = json.loads(raw)
        return cls(
            type=body["type"],
            source=body["source"],
            subject=body.get("subject", ""),
            data=body.get("data") or {},
            tenant_id=body.get("tenantid"),
            id=body["id"],
            time=datetime.fromisoformat(body["time"].replace("Z", "+00:00")),
        )
