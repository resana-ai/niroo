from dataclasses import dataclass, field
from typing import Any

Buttons = list[list[dict[str, str]]]


@dataclass(slots=True)
class Out:
    text: str
    buttons: Buttons = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "buttons": self.buttons}


@dataclass(slots=True)
class TurnResult:
    messages: list[Out]
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"messages": [m.to_dict() for m in self.messages], "context": self.context}


def say(
    *texts: str, buttons: Buttons | None = None, context: dict[str, Any] | None = None
) -> TurnResult:
    messages = [Out(t) for t in texts if t]
    if buttons and messages:
        messages[-1].buttons = buttons
    elif buttons:
        messages.append(Out("", buttons))
    return TurnResult(messages, context if context is not None else {})
