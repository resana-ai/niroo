import time
from dataclasses import dataclass, field
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from niroo_common.security import TokenVerifier

ISSUER = "http://identity.test"

OWNER_SCOPES = (
    "niroo.hires:read niroo.hires:write niroo.candidates:read niroo.candidates:write niroo.decisions:write "
    "niroo.interviews:read niroo.interviews:write niroo.approvals:write niroo.settings:read niroo.settings:write "
    "niroo.billing:write niroo.exports:write"
)


@dataclass
class KeyRing:
    kid: str = "test-key"
    private: rsa.RSAPrivateKey = field(
        default_factory=lambda: rsa.generate_private_key(public_exponent=65537, key_size=2048)
    )

    def verifier(self) -> TokenVerifier:
        return TokenVerifier(
            jwks_url="http://identity.test/jwks",
            issuer=ISSUER,
            static_keys={self.kid: self.private.public_key()},
        )

    def token(
        self,
        sub: str,
        *,
        audience: str = "niroo",
        actor: str = "user",
        scope: str = OWNER_SCOPES,
        ttl: int = 600,
        **claims: Any,
    ) -> str:
        now = int(time.time())
        payload = {
            "iss": ISSUER,
            "sub": sub,
            "aud": audience,
            "iat": now,
            "exp": now + ttl,
            "scope": scope,
            "resana:actor": actor,
            **claims,
        }
        return jwt.encode(payload, self.private, algorithm="RS256", headers={"kid": self.kid})

    def user(self, sub: str = "usr_owner", **claims: Any) -> str:
        claims.setdefault("phone_number_verified", True)
        claims.setdefault("phone_number", "+989120000001")
        claims.setdefault("name", "Mr Rezaei")
        return self.token(sub, **claims)

    def service(self, client_id: str, *, actor: str = "service") -> str:
        return self.token(
            client_id, audience="niroo-internal", actor=actor, scope="niroo.internal", azp=client_id
        )
