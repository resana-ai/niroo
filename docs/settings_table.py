import sys
import types
import typing
from pathlib import Path
from typing import Any, Literal

from pydantic import AliasChoices, SecretStr
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings

from niroo_agent.settings import Settings as AgentSettings
from niroo_api.settings import Settings as ApiSettings
from niroo_chat.settings import Settings as ChatSettings
from niroo_common.settings import ServiceSettings
from niroo_identity.settings import Settings as IdentitySettings
from niroo_sourcing.settings import Settings as SourcingSettings

SERVICES: dict[str, type[BaseSettings]] = {
    "api": ApiSettings,
    "agent": AgentSettings,
    "chat": ChatSettings,
    "sourcing": SourcingSettings,
    "identity": IdentitySettings,
}
DESCRIBED = {"ai_model": "empty: the Claude model the deployment calls, required with a Claude key"}


def kind(annotation: Any) -> str:
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin in (types.UnionType, typing.Union):
        inner = [a for a in args if a is not type(None)]
        return " or ".join(kind(a) for a in inner) + ", optional"
    if origin is Literal:
        return " \\| ".join(f"`{a}`" for a in args)
    if annotation is SecretStr:
        return "secret"
    if origin is list:
        return f"list of {kind(args[0])}"
    if origin is dict:
        return f"map of {kind(args[0])} to {kind(args[1])}"
    return getattr(annotation, "__name__", str(annotation))


def default(field: FieldInfo) -> str:
    value = field.get_default(call_default_factory=True)
    if value is None:
        return "not set"
    if isinstance(value, SecretStr):
        return "dev-only value"
    if isinstance(value, dict):
        return "dev-only values" if value else "`{}`"
    if value == "":
        return "empty"
    if isinstance(value, bool):
        return f"`{str(value).lower()}`"
    if isinstance(value, list):
        return "`[]`" if not value else "`" + ", ".join(map(str, value)) + "`"
    return f"`{value}`"


def env_name(prefix: str, name: str, field: FieldInfo) -> str:
    alias = field.validation_alias
    if isinstance(alias, AliasChoices):
        return str(alias.choices[-1])
    return f"{prefix}{name}".upper()


def rows(settings: type[BaseSettings], prefix: str, names: list[str]) -> list[str]:
    fields = settings.model_fields
    return [
        f"| `{env_name(prefix, name, fields[name])}` | {kind(fields[name].annotation)} | "
        f"{DESCRIBED.get(name) or default(fields[name])} |"
        for name in names
    ]


def render() -> str:
    head = ["| Variable | Type | Default |", "| --- | --- | --- |"]
    shared = list(ServiceSettings.model_fields)
    lines = [
        "Every service reads the shared settings below with its own prefix "
        "(`NIROO_API_`, `NIROO_AGENT_`, `NIROO_CHAT_`, `NIROO_SOURCING_`, `NIROO_IDENTITY_`); "
        "the model keys are read without a prefix.",
        "",
        "<details>",
        "<summary>Shared by every service (shown with the <code>NIROO_API_</code> prefix)</summary>",
        "",
        *head,
        *rows(ServiceSettings, "NIROO_API_", shared),
        "",
        "</details>",
    ]
    for service, settings in SERVICES.items():
        prefix = str(settings.model_config.get("env_prefix", ""))
        own = [
            name
            for name, field in settings.model_fields.items()
            if name not in shared or field.default != ServiceSettings.model_fields[name].default
        ]
        lines += [
            "",
            "<details>",
            f"<summary><code>niroo-{service}</code></summary>",
            "",
            *head,
            *rows(settings, prefix, own),
            "",
            "</details>",
        ]
    return "\n".join(lines) + "\n"


def write(guide: Path) -> None:
    text = guide.read_text()
    section = text.index("### Every setting")
    start = text.index("\n\n", text.index("\n\n", section) + 2) + 2
    end = text.index("## API, MCP and events")
    guide.write_text(text[:start] + render() + "\n" + text[end:])


if __name__ == "__main__":
    if "--write" in sys.argv:
        write(Path(__file__).parents[1] / "DEVELOPMENT.md")
    else:
        print(render(), end="")
