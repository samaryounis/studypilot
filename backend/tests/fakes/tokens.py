"""Sign-in tokens like Supabase's, signed with a key made for the tests."""

import time
import uuid
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

SUPABASE_URL = "https://test-project.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"
PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())  # a key Supabase never used


class StaticJWKClient:
    """Stands in for PyJWKClient: always returns our public key."""

    def get_signing_key_from_jwt(self, token: str):
        return SimpleNamespace(key=PRIVATE_KEY.public_key())


def make_token(
    email: str = "me@uni.edu",
    sub: str | None = None,
    expires_in: int = 3600,
    key=PRIVATE_KEY,
    issuer: str = ISSUER,
    audience: str = "authenticated",
) -> str:
    now = int(time.time())
    claims = {
        "sub": sub or str(uuid.uuid4()),
        "email": email,
        "aud": audience,
        "iss": issuer,
        "iat": now,
        "exp": now + expires_in,
    }
    return jwt.encode(claims, key, algorithm="ES256")
