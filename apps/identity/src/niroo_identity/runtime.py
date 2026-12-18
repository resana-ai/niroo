from dataclasses import dataclass

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from niroo_common.integrations.sms import Kavenegar
from niroo_common.kv import KV
from niroo_common.security import TokenVerifier
from niroo_identity.keys import Key
from niroo_identity.settings import Settings


@dataclass
class Runtime:
    settings: Settings
    sessionmaker: async_sessionmaker[AsyncSession]
    kv: KV
    http: httpx.AsyncClient
    keys: list[Key]
    sms: Kavenegar | None
    verifier: TokenVerifier

    @property
    def key(self) -> Key:
        return self.keys[-1]
