"""llm-gateway: `POST /v1/messages`, the Anthropic Messages API, in front of any provider.

Because it speaks the same API, any Anthropic SDK can use it: point `base_url` at the gateway.
What the gateway adds, in one place instead of in every service:

- the provider key (no other service has one),
- model routing (clients ask for "default" or "fast"; the gateway picks the model),
- a token budget per client (`X-Client-ID`),
- one log line per call: who, which model, tokens, cost, time. Never the prompt: it may hold customer data.

Chat apps that speak OpenAI's format use `POST /v1/chat/completions` instead (openai_compat.py).
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

import anthropic
from crm_llm.llm import PRICES
from fastapi import Body, FastAPI, Header
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from servicekit import RequestIdMiddleware

from llm_gateway import __version__, telemetry
from llm_gateway.budget import TokenBudget
from llm_gateway.config import Settings, get_settings
from llm_gateway.openai_compat import to_completion, to_messages, to_stream
from llm_gateway.providers import Provider, make_provider

logger = logging.getLogger(__name__)
ClientId = Annotated[str, Header(max_length=64, description="Who is calling: each client has its own budget")]


class Message(BaseModel):
    """One turn of the conversation."""

    role: Literal["user", "assistant"]
    content: str | list[dict[str, Any]]


class MessagesRequest(BaseModel):
    """A Messages API request. Fields not listed here (tools, temperature…) are passed through as they are."""

    model_config = ConfigDict(extra="allow")

    model: str = Field(default="default", description='"default", "fast", or one of the routed model names')
    max_tokens: int = Field(default=1024, ge=1, le=16000)
    messages: list[Message] = Field(min_length=1)
    system: str | list[dict[str, Any]] | None = None


def error(status: int, kind: str, message: str) -> JSONResponse:
    """An error in the Messages API's own format, so SDK clients understand it."""
    return JSONResponse({"type": "error", "error": {"type": kind, "message": message}}, status_code=status)


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimated cost with module 05's price list (local and fake models cost nothing per token)."""
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return round((input_tokens * price_in + output_tokens * price_out) / 1_000_000, 6)


def create_app(settings: Settings | None = None, provider: Provider | None = None) -> FastAPI:
    """Build the gateway. Tests pass their own provider."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.provider = provider or make_provider(settings)
        logger.info("provider %s, models %s", settings.provider, settings.aliases)
        yield

    app = FastAPI(title="llm-gateway", version=__version__, summary="The only door to LLMs.", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    budget = TokenBudget(settings.daily_token_budget)
    routed = settings.aliases

    @app.get("/healthz", tags=["probes"])
    def healthz() -> dict[str, str]:
        """Liveness: the process answers."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"], responses={503: {"description": "Provider not configured"}})
    def readyz() -> JSONResponse:
        """Readiness: the provider is configured (Claude needs a key). Does not call the provider."""
        if settings.provider == "claude" and settings.anthropic_api_key is None:
            reason = "no API key: set ANTHROPIC_API_KEY in services/llm-gateway/.env"
            return JSONResponse({"status": "not ready", "reason": reason}, status_code=503)
        return JSONResponse({"status": "ready", "provider": settings.provider, "models": routed})

    @app.get("/v1/usage", tags=["gateway"])
    def usage() -> dict[str, Any]:
        """Tokens used today, per client, and the daily budget."""
        return {"daily_budget": settings.daily_token_budget, "used_today": budget.report()}

    def call(body: dict[str, Any], client: str) -> dict[str, Any] | JSONResponse:
        """The one path every request takes: routing, budget, the provider call, the log line."""
        model = routed.get(body["model"], body["model"])
        if model not in routed.values():
            msg = f"model {body['model']!r} not allowed: use one of {list(routed)}"
            return error(400, "invalid_request_error", msg)
        if budget.remaining(client) <= 0:
            msg = f"daily token budget of {settings.daily_token_budget} spent for client {client!r}"
            logger.warning(msg)
            return error(429, "rate_limit_error", msg)

        attrs = telemetry.attributes(settings.provider, model, client)
        start = time.perf_counter()
        try:
            reply = app.state.provider.create({**body, "model": model})
        except anthropic.APITimeoutError:
            logger.warning("provider timeout after %.0f s", settings.provider_timeout)
            telemetry.record_error(attrs, time.perf_counter() - start, "timeout")
            return error(504, "timeout_error", "the provider did not answer in time")
        except anthropic.APIStatusError as err:
            logger.warning("provider answered %s", err.status_code)
            telemetry.record_error(attrs, time.perf_counter() - start, str(err.status_code))
            status = err.status_code if err.status_code == 400 else 502  # 400: the request is wrong, say so
            return error(status, "api_error", f"provider error {err.status_code}")
        except anthropic.APIConnectionError:
            logger.warning("provider unreachable")
            telemetry.record_error(attrs, time.perf_counter() - start, "unreachable")
            return error(502, "api_error", "provider unreachable")
        seconds = time.perf_counter() - start

        tokens_in, tokens_out = reply["usage"]["input_tokens"], reply["usage"]["output_tokens"]
        budget.add(client, tokens_in + tokens_out)
        cost = cost_usd(model, tokens_in, tokens_out)
        telemetry.record_call(attrs, tokens_in, tokens_out, seconds, cost)
        fields = {
            "client": client,
            "model": model,
            "input_tokens": tokens_in,
            "output_tokens": tokens_out,
            "cost_usd": cost,
            "ms": round(seconds * 1000),
            "budget_left": budget.remaining(client),
        }
        logger.info("%s -> %s: %d + %d tokens", client, model, tokens_in, tokens_out, extra={"fields": fields})
        return reply

    @app.post(
        "/v1/messages",
        tags=["gateway"],
        response_model=None,  # the reply is the provider's Messages API answer, passed through
        responses={
            400: {"description": "Model not allowed"},
            429: {"description": "Daily token budget spent"},
            502: {"description": "The provider failed"},
            504: {"description": "The provider did not answer in time"},
        },
    )
    def messages(request: MessagesRequest, x_client_id: ClientId = "anonymous") -> dict[str, Any] | JSONResponse:
        """Send a Messages API request to the configured provider, within the client's budget."""
        return call(request.model_dump(exclude_none=True), x_client_id)

    @app.get("/v1/models", tags=["openai-compatible"])
    def models() -> dict[str, Any]:
        """The model aliases, in OpenAI's list format (chat apps read this to fill their model menu)."""
        return {
            "object": "list",
            "data": [{"id": alias, "object": "model", "owned_by": "llm-gateway"} for alias in routed],
        }

    @app.post("/v1/chat/completions", tags=["openai-compatible"], response_model=None)
    def chat_completions(
        request: Annotated[dict[str, Any], Body()],
        x_client_id: ClientId = "",
        authorization: Annotated[str, Header()] = "",
    ) -> dict[str, Any] | JSONResponse | StreamingResponse:
        """OpenAI's Chat Completions format, for chat apps. Translated to the Messages API and back."""
        if not request.get("messages"):
            return error(422, "invalid_request_error", "messages is required")
        # Chat apps send an API key, not X-Client-ID: its value names the client (there is no real key here).
        client = x_client_id or authorization.removeprefix("Bearer ").strip()[:64] or "anonymous"
        body = to_messages(request)
        reply = call(body, client)
        if isinstance(reply, JSONResponse):
            return reply
        completion = to_completion(reply, body["model"])
        if request.get("stream"):
            return StreamingResponse(iter(to_stream(completion)), media_type="text/event-stream")
        return completion

    return app
