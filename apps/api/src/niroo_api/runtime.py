from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from niroo_api.settings import Settings
from niroo_common.bus import Publisher
from niroo_common.integrations.llm import LanguageModel
from niroo_common.kv import KV
from niroo_common.platform import PlatformClient, ServiceClient, TokenProvider
from niroo_common.security import TokenVerifier


@dataclass
class Runtime:
    settings: Settings
    sessionmaker: async_sessionmaker[AsyncSession]
    kv: KV
    http: httpx.AsyncClient
    tokens: TokenProvider
    platform: PlatformClient
    sourcing: ServiceClient
    chat: ServiceClient
    verifier: TokenVerifier
    publisher: Publisher
    ai: LanguageModel
    extras: dict[str, Any] = field(default_factory=dict)
    # Resana Core's keys, for the agent tokens its MCP gateway sends (platform=resana only)
    core_verifier: TokenVerifier | None = None
