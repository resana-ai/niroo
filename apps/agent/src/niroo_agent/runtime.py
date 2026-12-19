from dataclasses import dataclass

import httpx

from niroo_agent.niroo import NirooApi
from niroo_agent.settings import Settings
from niroo_common.integrations.llm import LanguageModel
from niroo_common.kv import KV
from niroo_common.platform import PlatformClient, ServiceClient, TokenProvider
from niroo_common.security import TokenVerifier


@dataclass
class Runtime:
    settings: Settings
    http: httpx.AsyncClient
    kv: KV
    tokens: TokenProvider
    platform: PlatformClient
    api: NirooApi
    chat: ServiceClient
    verifier: TokenVerifier
    ai: LanguageModel
