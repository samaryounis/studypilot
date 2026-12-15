"""Verifies Supabase sign-in tokens (plan §9.1, spec §8).

The browser signs in with Supabase Auth and sends its access token (a JWT) as
"Authorization: Bearer ...". We check the token's signature against Supabase's
public keys (JWKS), its expiry, issuer and audience. No secret is needed: the
public keys are fetched once from Supabase and cached.
"""

from dataclasses import dataclass
from typing import Any

import jwt

from app.core.errors import Unauthorized


@dataclass(frozen=True, slots=True)
class TokenClaims:
    sub: str  # the user's id in Supabase (auth.users.id)
    email: str
    exp: int


class JWTVerifier:
    # Asymmetric only: Supabase signs with a private key we never see.
    _ALGORITHMS = ["RS256", "ES256", "EdDSA"]

    def __init__(self, supabase_url: str, audience: str = "authenticated", jwk_client: Any = None):
        base = supabase_url.rstrip("/")
        self._issuer = f"{base}/auth/v1"
        self._jwks_url = f"{self._issuer}/.well-known/jwks.json"
        self._audience = audience
        self._jwk_client = jwk_client  # injectable for tests

    def _keys(self) -> Any:
        if self._jwk_client is None:
            self._jwk_client = jwt.PyJWKClient(self._jwks_url, cache_keys=True, lifespan=3600)
        return self._jwk_client

    def verify(self, token: str) -> TokenClaims:
        """The token's claims, or Unauthorized. Blocking (may fetch keys):
        call it from a worker thread."""
        if not token or not token.strip():
            raise Unauthorized("Please sign in.")
        try:
            key = self._keys().get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                key.key,
                algorithms=self._ALGORITHMS,
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise Unauthorized("Your sign-in has expired. Please sign in again.") from exc
        sub = str(payload.get("sub", "")).strip()
        if not sub:
            raise Unauthorized("Please sign in.")
        return TokenClaims(sub=sub, email=str(payload.get("email", "")), exp=int(payload["exp"]))
