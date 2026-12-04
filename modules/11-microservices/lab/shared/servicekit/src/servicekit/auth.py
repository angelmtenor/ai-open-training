"""Who is calling? Bearer tokens from an identity provider, checked by every service that holds data (module 15).

Off by default: modules 11 to 14 run without it. Module 15 turns it on with settings.

    browser ──sign-in──▶ identity provider (Keycloak) ──token──▶ oauth2-proxy ──▶ web ──token──▶ crm-api
    crm-mcp ──client id + secret──▶ identity provider ──token──▶ crm-api

A token is a JWT: a JSON payload (who, for which service, until when, with which roles) signed by
the identity provider. A service checks it **locally**, with the provider's public keys (JWKS,
fetched once and cached): no call to the provider per request.

| Check                      | Rejects                                                  |
|----------------------------|----------------------------------------------------------|
| signature (RS256, JWKS)    | a token someone wrote or changed                         |
| `exp`                      | an old, maybe stolen, token                              |
| `iss` (issuer)             | a token from another identity provider                   |
| `aud` (audience)           | a token meant for another service, replayed against us   |
| a role in `realm_access`   | a valid user who is not allowed to use this service      |
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterable
from contextvars import ContextVar
from typing import Any, Protocol

import httpx
import jwt
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

# The caller's token, while a request is served, so a client can pass it on (see `forward_token`).
ACCESS_TOKEN: ContextVar[str | None] = ContextVar("access_token", default=None)
# Probes and the API's own description stay open: they hold no data, and Docker must reach them.
PUBLIC_PATHS = ("/healthz", "/readyz", "/docs", "/docs/oauth2-redirect", "/openapi.json")


class InvalidToken(Exception):
    """The token was missing, malformed, expired, not ours, or not allowed. The message is safe to return."""


class KeySource(Protocol):
    """Where the signing keys come from: PyJWT's `PyJWKClient` (the JWKS URL), or a fake in tests."""

    def get_signing_key_from_jwt(self, token: str) -> Any:  # noqa: ANN401 - a PyJWK
        """The public key that signed this token (chosen by the token's `kid` header)."""
        ...


class TokenVerifier:
    """Check a token: signature, expiry, issuer, audience and (optionally) one role."""

    def __init__(
        self, issuer: str, audience: str, jwks_url: str = "", role: str = "", keys: KeySource | None = None
    ) -> None:
        """`issuer` is the `iss` the provider writes in its tokens; `jwks_url` is where this service fetches the keys.

        They can differ: in Docker the browser sees Keycloak at `auth.localhost`, a container at `keycloak:8080`.
        """
        self.issuer, self.audience, self.role = issuer, audience, role
        # Keys are cached for 5 minutes; a token signed by a new key triggers one refetch.
        self.keys: KeySource = keys or jwt.PyJWKClient(jwks_url, lifespan=300, timeout=5)

    def verify(self, token: str) -> dict[str, Any]:
        """Return the token's claims, or raise InvalidToken."""
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],  # never accept "none" or a symmetric algorithm from the token itself
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
                leeway=30,  # clocks of different machines differ a little
            )
        except jwt.ExpiredSignatureError as err:
            raise InvalidToken("token expired") from err
        except jwt.InvalidAudienceError as err:
            raise InvalidToken(f"token is not for {self.audience}") from err
        except jwt.InvalidIssuerError as err:
            raise InvalidToken("token from an unknown issuer") from err
        except jwt.PyJWKClientError as err:
            raise InvalidToken("signing key not found") from err
        except jwt.PyJWTError as err:
            raise InvalidToken("invalid token") from err
        if self.role and self.role not in roles(claims):
            raise InvalidToken(f"missing role {self.role}")
        return claims


def roles(claims: dict[str, Any]) -> set[str]:
    """Keycloak puts the user's realm roles in `realm_access.roles`."""
    return set(claims.get("realm_access", {}).get("roles", []))


class TokenAuthMiddleware:
    """ASGI middleware: no valid token, no access (401; 403 for a valid token without the role).

    `header` is `authorization` (`Bearer <token>`) for an API. The web app reads
    `x-forwarded-access-token` instead: oauth2-proxy, in front of it, signs the user in and passes
    the token in that header.
    """

    def __init__(
        self,
        app: ASGIApp,
        verifier: TokenVerifier,
        header: str = "authorization",
        public: Iterable[str] = PUBLIC_PATHS,
    ) -> None:
        """Wrap `app`; `public` paths need no token."""
        self.app, self.verifier, self.header, self.public = app, verifier, header.lower().encode(), set(public)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check the token, then serve the request with the claims in `scope["state"]["claims"]`."""
        if scope["type"] != "http" or scope["path"] in self.public:
            await self.app(scope, receive, send)
            return
        raw = dict(scope["headers"]).get(self.header, b"").decode("latin-1")
        if self.header == b"authorization":
            token = raw[7:].strip() if raw[:7].lower() == "bearer " else ""
        else:
            token = raw.strip()
        try:
            if not token:
                raise InvalidToken("missing bearer token")
            # The first call may fetch the keys over the network: not on the event loop.
            claims = await run_in_threadpool(self.verifier.verify, token)
        except InvalidToken as err:
            status = 403 if str(err).startswith("missing role") else 401
            logger.warning("%s %s rejected: %s", scope["method"], scope["path"], err)
            headers = {"WWW-Authenticate": f'Bearer error="invalid_token", error_description="{err}"'}
            await JSONResponse({"detail": str(err)}, status, headers)(scope, receive, send)
            return
        scope.setdefault("state", {})["claims"] = claims
        reset = ACCESS_TOKEN.set(token)
        try:
            await self.app(scope, receive, send)
        finally:
            ACCESS_TOKEN.reset(reset)


def forward_token() -> str | None:
    """For a `ServiceClient`: send the token of the request being served (the user's), if any.

    The next service then sees who the user is and applies its own rules. Use it only towards
    services that need it: every service that receives a token could replay it.
    """
    return ACCESS_TOKEN.get()


class ClientCredentials:
    """For a `ServiceClient` that calls as itself (a job, an MCP server): the OAuth client-credentials grant.

    It asks the identity provider for a token with its own client id and secret, and reuses that
    token until 30 seconds before it expires.
    """

    def __init__(
        self,
        token_url: str,
        client_id: str,
        client_secret: str,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`token_url` is the provider's token endpoint, as this service reaches it."""
        self.token_url, self.client_id, self.client_secret, self.clock = token_url, client_id, client_secret, clock
        self.http = httpx.Client(timeout=5, transport=transport)
        self._token, self._until = "", 0.0
        self._lock = threading.Lock()

    def __call__(self) -> str | None:
        """A valid token, from the cache or fresh. None if the provider cannot be reached (the call then gets a 401)."""
        with self._lock:
            if self._token and self.clock() < self._until:
                return self._token
            try:
                response = self.http.post(
                    self.token_url,
                    data={"grant_type": "client_credentials"},
                    auth=(self.client_id, self.client_secret),
                )
                response.raise_for_status()
            except httpx.HTTPError as err:
                logger.warning("no token from the identity provider: %s", type(err).__name__)
                return None
            body = response.json()
            self._token, self._until = body["access_token"], self.clock() + body.get("expires_in", 60) - 30
            return self._token
