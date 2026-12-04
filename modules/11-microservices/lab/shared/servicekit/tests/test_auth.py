"""Bearer tokens: the checks of TokenVerifier, the middleware's answers, and the two ways to send a token."""

import time
from types import SimpleNamespace

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from servicekit import ACCESS_TOKEN, ClientCredentials, InvalidToken, ServiceClient, TokenAuthMiddleware, TokenVerifier
from servicekit.auth import forward_token

ISSUER = "http://auth.localhost:8080/realms/acme"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwks:
    """Stands in for PyJWKClient: always the public half of KEY."""

    def get_signing_key_from_jwt(self, token):
        return SimpleNamespace(key=KEY.public_key())


def token(key=KEY, **claims) -> str:
    now = int(time.time())
    body = {"iss": ISSUER, "aud": "crm-api", "sub": "u1", "iat": now, "exp": now + 300} | claims
    body["realm_access"] = {"roles": claims.pop("roles", ["crm-reader"])}
    return jwt.encode({k: v for k, v in body.items() if v is not None}, key, algorithm="RS256")


def verifier(role="crm-reader") -> TokenVerifier:
    return TokenVerifier(ISSUER, "crm-api", role=role, keys=FakeJwks())


def test_a_good_token_gives_its_claims():
    assert verifier().verify(token())["sub"] == "u1"


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (token(exp=int(time.time()) - 120), "token expired"),
        (token(aud="llm-gateway"), "token is not for crm-api"),
        (token(iss="http://evil.example/realms/acme"), "token from an unknown issuer"),
        (token(key=OTHER_KEY), "invalid token"),  # signed by someone else
        (token(sub=None), "invalid token"),  # a required claim is missing
        (token(roles=["guest"]), "missing role crm-reader"),
        ("not.a.jwt", "invalid token"),
    ],
)
def test_bad_tokens_are_rejected(bad, reason):
    with pytest.raises(InvalidToken, match=reason):
        verifier().verify(bad)


def test_an_unsigned_token_is_rejected():
    unsigned = jwt.encode({"iss": ISSUER, "aud": "crm-api", "sub": "u1"}, None, algorithm="none")
    with pytest.raises(InvalidToken):
        verifier().verify(unsigned)


def api(header="authorization") -> TestClient:
    app = FastAPI()

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/me")
    def me(request: Request):
        return {"sub": request.state.claims["sub"], "forwarded": forward_token() is not None}

    app.add_middleware(TokenAuthMiddleware, verifier=verifier(), header=header)
    return TestClient(app)


def test_middleware_lets_a_valid_token_through_and_exposes_it():
    r = api().get("/me", headers={"Authorization": f"Bearer {token()}"})
    assert r.status_code == 200
    assert r.json() == {"sub": "u1", "forwarded": True}


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 401),
        ({"Authorization": token()}, 401),  # no "Bearer " in front
        ({"Authorization": "Bearer nonsense"}, 401),
        ({"Authorization": f"Bearer {token(roles=[])}"}, 403),  # who you are is fine, what you may do is not
    ],
)
def test_middleware_rejects(headers, status):
    r = api().get("/me", headers=headers)
    assert r.status_code == status
    assert r.headers["WWW-Authenticate"].startswith("Bearer")


def test_probes_need_no_token():
    assert api().get("/healthz").status_code == 200


def test_the_web_app_reads_the_header_oauth2_proxy_sets():
    r = api(header="x-forwarded-access-token").get("/me", headers={"X-Forwarded-Access-Token": token()})
    assert r.status_code == 200


def test_service_client_forwards_the_users_token():
    seen = []
    client = ServiceClient(
        "crm-api",
        "http://crm-api",
        1,
        auth=forward_token,
        transport=httpx.MockTransport(lambda r: seen.append(r) or httpx.Response(200, json={})),
    )
    client.get("/x")  # outside a request: no token, no header
    reset = ACCESS_TOKEN.set("abc")
    client.get("/x")
    ACCESS_TOKEN.reset(reset)
    assert "authorization" not in seen[0].headers
    assert seen[1].headers["authorization"] == "Bearer abc"


def test_client_credentials_caches_the_token_until_it_nearly_expires():
    calls, now = [], [0.0]

    def provider(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"access_token": f"t{len(calls)}", "expires_in": 300})

    creds = ClientCredentials("http://kc/token", "crm-mcp", "s3cret", httpx.MockTransport(provider), lambda: now[0])
    assert creds() == "t1"
    now[0] = 200
    assert creds() == "t1"  # still valid: no new call
    now[0] = 280  # within 30 s of expiry: fetch a new one
    assert creds() == "t2"
    assert b"grant_type=client_credentials" in calls[0].content
    assert calls[0].headers["authorization"].startswith("Basic ")  # the client id and secret


def test_client_credentials_returns_none_when_the_provider_is_down():
    def down(request):
        raise httpx.ConnectError("refused")

    assert ClientCredentials("http://kc/token", "a", "b", httpx.MockTransport(down))() is None
