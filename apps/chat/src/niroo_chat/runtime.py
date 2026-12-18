import asyncio
from dataclasses import dataclass, field

import httpx

from niroo_chat.settings import Settings
from niroo_chat.store import ConversationStore
from niroo_chat.streams import Streams
from niroo_chat.upstream import Upstream
from niroo_common.integrations.messengers import MessengerBot
from niroo_common.integrations.sms import Kavenegar
from niroo_common.integrations.speech import Transcriber
from niroo_common.kv import KV
from niroo_common.platform import PlatformClient, ServiceClient, TokenProvider
from niroo_common.security import TokenVerifier


@dataclass
class Runtime:
    settings: Settings
    http: httpx.AsyncClient
    kv: KV
    store: ConversationStore
    streams: Streams
    tokens: TokenProvider
    platform: PlatformClient
    api: Upstream
    agent: ServiceClient
    identity: ServiceClient
    verifier: TokenVerifier
    bots: dict[str, MessengerBot] = field(default_factory=dict)
    sms: Kavenegar | None = None
    speech: Transcriber | None = None
    usernames: dict[str, str] = field(default_factory=dict)
    tasks: set[asyncio.Task[None]] = field(default_factory=set)
