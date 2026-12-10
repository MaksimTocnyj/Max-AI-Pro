import hashlib
import hmac
import logging
import time
import base64
from urllib.parse import urlencode
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import config, store, engine, mcp_client, model_registry, knowledge, knowledge_seed

logger = logging.getLogger("max_ai.api")


@asynccontextmanager
async def lifespan(app):
    store.init_db()
    knowledge_seed.seed_knowledge()
    yield


app = FastAPI(title="Max AI Platform API", version="1.5.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET", "POST", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])


class Chat(BaseModel):
    client_id: str = Field(min_length=1, max_length=100)
    user_id: str = Field(min_length=1, max_length=150)
    message: str = Field(min_length=1, max_length=12000)
    model: str | None = Field(default=None, max_length=100)


class VKChat(BaseModel):
    launch_params: dict[str, str]
    message: str = Field(min_length=1, max_length=12000)


class KnowledgeDocument(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=200000)
    source: str = Field(default="", max_length=2000)


class KnowledgeSearch(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=10)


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
            "health": "/health", "models": "/v1/models", "knowledge": "/v1/knowledge/documents"}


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


@app.get("/v1/knowledge/documents")
async def knowledge_documents(authorization: str | None = Header(default=None), limit: int = 100):
    auth(authorization)
    return {"documents": store.list_knowledge_documents(limit)}


@app.post("/v1/knowledge/documents")
async def knowledge_add(body: KnowledgeDocument, authorization: str | None = Header(default=None)):
    auth(authorization)
    digest = hashlib.sha256(body.content.encode("utf-8")).hexdigest()
    try:
        item = store.add_knowledge_document(body.title, body.content, body.source, content_hash=digest)
        return {"ok": True, "document": item}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/knowledge/upload")
async def knowledge_upload(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    source: str = Form(default=""),
    authorization: str | None = Header(default=None),
):
    auth(authorization)
    filename = (file.filename or "upload.txt").replace("\\", "/").split("/")[-1][:255]
    raw = await file.read(knowledge.MAX_UPLOAD_BYTES + 1)
    await file.close()
    try:
        text = knowledge.extract_text(filename, raw)
        digest = hashlib.sha256(raw).hexdigest()
        doc_title = title.strip() or filename
        item = store.add_knowledge_document(doc_title, text, source, filename, digest)
        return {"ok": True, "document": item, "extracted_characters": len(text)}
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/knowledge/search")
async def knowledge_search(body: KnowledgeSearch, authorization: str | None = Header(default=None)):
    auth(authorization)
    return {"results": store.search_knowledge(body.query, body.limit)}


@app.delete("/v1/knowledge/documents/{doc_id}")
async def knowledge_delete(doc_id: str, authorization: str | None = Header(default=None)):
    auth(authorization)
    if not store.delete_knowledge_document(doc_id):
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    return {"ok": True, "deleted": doc_id}



def verify_vk_launch(params: dict[str, str]) -> str:
    if not config.VK_APP_ID or not config.VK_APP_SECRET:
        raise HTTPException(status_code=503, detail="VK Mini App authentication is not configured")
    if not isinstance(params, dict) or len(params) > 80:
        raise HTTPException(status_code=401, detail="Invalid VK launch parameters")
    clean = {str(k): str(v) for k, v in params.items() if str(k).startswith("vk_")}
    signature = str(params.get("sign", ""))
    if not signature or clean.get("vk_app_id") != config.VK_APP_ID:
        raise HTTPException(status_code=401, detail="Invalid VK launch signature")
    try:
        timestamp = int(clean.get("vk_ts", "0"))
        now = int(time.time())
        if timestamp > now + 60 or now - timestamp > config.VK_LAUNCH_TTL_SECONDS:
            raise ValueError("expired")
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="VK launch parameters expired or invalid")
    signed = urlencode(sorted(clean.items()))
    digest = hmac.new(config.VK_APP_SECRET.encode(), signed.encode(), hashlib.sha256).digest()
    expected = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid VK launch signature")
    user_id = clean.get("vk_user_id", "")
    if not user_id.isdigit() or len(user_id) > 20:
        raise HTTPException(status_code=401, detail="Invalid VK user ID")
    return user_id

@app.post("/v1/vk/chat")
async def vk_chat(body: VKChat):
    user_id = verify_vk_launch(body.launch_params)
    try:
        answer = await engine.reply("vk-mini-app", user_id, body.message)
    except Exception:
        logger.exception("VK inference request failed for user_id=%s", user_id)
        raise HTTPException(status_code=502, detail="Max AI model could not process the request")
    return {"answer": answer, "user_id": user_id}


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
