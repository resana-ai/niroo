from dataclasses import dataclass

import httpx

from niroo_common.integrations.llm import LanguageModel
from niroo_common.platform import PlatformClient, ServiceClient, TokenProvider
from niroo_common.security import TokenVerifier
from niroo_sourcing.settings import Settings
from niroo_sourcing.storage import Storage


@dataclass
class Runtime:
    settings: Settings
    http: httpx.AsyncClient
    tokens: TokenProvider
    platform: PlatformClient
    api: ServiceClient
    chat: ServiceClient
    storage: Storage
    verifier: TokenVerifier
    ai: LanguageModel
