import pytest

from app.core.errors import Unauthorized
from app.core.security import JWTVerifier
from tests.fakes.tokens import OTHER_KEY, SUPABASE_URL, StaticJWKClient, make_token


@pytest.fixture
def verifier():
    return JWTVerifier(SUPABASE_URL, jwk_client=StaticJWKClient())


def test_valid_token_gives_the_user(verifier):
    claims = verifier.verify(make_token(email="me@uni.edu", sub="abc"))
    assert (claims.sub, claims.email) == ("abc", "me@uni.edu")


@pytest.mark.parametrize(
    "token",
    [
        make_token(expires_in=-60),  # expired
        make_token(key=OTHER_KEY),  # forged: not signed by Supabase's key
        make_token(issuer="https://evil.example/auth/v1"),  # another project
        make_token(audience="anon"),  # not a signed-in user's token
        "not-a-jwt",
        "",
    ],
)
def test_bad_tokens_are_refused(verifier, token):
    with pytest.raises(Unauthorized):
        verifier.verify(token)


def test_unsigned_token_is_refused(verifier):
    import jwt

    unsigned = jwt.encode({"sub": "x", "exp": 9999999999}, key=None, algorithm="none")
    with pytest.raises(Unauthorized):
        verifier.verify(unsigned)
