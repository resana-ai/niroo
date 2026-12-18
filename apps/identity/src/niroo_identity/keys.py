import base64
import hashlib
import json
from dataclasses import dataclass
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_identity.models import SigningKey


@dataclass(frozen=True, slots=True)
class Key:
    kid: str
    private: rsa.RSAPrivateKey

    @property
    def jwk(self) -> dict[str, Any]:
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.private.public_key()))
        return {**public, "kid": self.kid, "use": "sig", "alg": "RS256"}

    def sign(self, claims: dict[str, Any]) -> str:
        return jwt.encode(claims, self.private, algorithm="RS256", headers={"kid": self.kid})


def _pem(private: rsa.RSAPrivateKey) -> str:
    return private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


def _kid(private: rsa.RSAPrivateKey) -> str:
    der = private.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return base64.urlsafe_b64encode(hashlib.sha256(der).digest()[:12]).rstrip(b"=").decode()


def from_pem(pem: str) -> Key:
    private = serialization.load_pem_private_key(pem.encode(), password=None)
    if not isinstance(private, rsa.RSAPrivateKey):
        raise TypeError("signing key must be RSA")
    return Key(_kid(private), private)


async def load(session: AsyncSession, configured: str | None) -> list[Key]:
    if configured:
        return [from_pem(configured)]
    rows = (
        await session.scalars(
            select(SigningKey).where(SigningKey.active.is_(True)).order_by(SigningKey.created_at)
        )
    ).all()
    if rows:
        return [from_pem(row.private_pem) for row in rows]
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = Key(_kid(private), private)
    session.add(SigningKey(kid=key.kid, private_pem=_pem(private)))
    await session.flush()
    return [key]
