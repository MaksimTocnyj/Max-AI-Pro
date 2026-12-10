import hmac
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import config, store, engine, mcp_client, model_registry

logger = logging.getLogger("max_ai.api")


@asynccontextmanager
async def lifespan(app):
    store.init_db()
    yield


app = FastAPI(title="Max AI Platform API", version="1.3.0", lifespan=lifespan)


class Chat(BaseModel):
    client_id: str = Field(min_length=1, max_length=100)
    user_id: str = Field(min_length=1, max_length=150)
    message: str = Field(min_length=1, max_length=12000)
    model: str | None = Field(default=None, max_length=100)


def auth(value: str | None) -> None:
    if not config.MAX_API_KEYS:
        raise HTTPException(status_code=503, detail="API authentication is not configured")
    if not value or not value.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid API key")
    supplied = value[7:]
    if not any(hmac.compare_digest(supplied, key) for key in config.MAX_API_KEYS):
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/")
async def root():
    return {"service": "Max AI", "api_version": app.version, "docs": "/docs",
            "health": "/health", "models": "/v1/models", "mcp": "/v1/mcp/tools"}


@app.get("/health")
async def health():
    return {"ok": True, "service": "max-ai-pro", "version": app.version}


@app.get("/health/ready")
async def readiness():
    headers = {"Authorization": f"Bearer {config.MODEL_API_KEY}"} if config.MODEL_API_KEY else {}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(config.MODEL_BASE_URL.rstrip("/") + "/models", headers=headers)
            response.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Inference service is not ready")
    return {"ok": True, "model_service": "ready", "models": model_registry.available_models()}


@app.get("/v1/models")
async def models(authorization: str | None = Header(default=None)):
    auth(authorization)
    return {"object": "list", "data": model_registry.available_models()}


@app.get("/v1/mcp/tools")
async def mcp_tools(authorization: str | None = Header(default=None)):
    auth(authorization)
    try:
        tools, errors = await mcp_client.list_tools()
        return {"servers": len(mcp_client.configured_servers()), "tools": tools, "errors": errors}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/chat/completions")
async def chat(body: Chat, authorization: str | None = Header(default=None)):
    auth(authorization)
    try:
        profile = model_registry.get_model(body.model)
        answer = await engine.reply(body.client_id, body.user_id, body.message, profile["id"])
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown model. See GET /v1/models")
    except Exception:
        logger.exception("Inference request failed for client_id=%s", body.client_id)
        raise HTTPException(status_code=502, detail="The AI model could not process the request")
    return {"id": "max-ai", "object": "chat.completion", "model": profile["id"],
            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer},
                         "finish_reason": "stop"}]}


@app.post("/v1/sessions/reset")
async def reset(client_id: str, user_id: str, authorization: str | None = Header(default=None)):
    auth(authorization)
    store.clear(client_id, user_id)
    return {"ok": True}
