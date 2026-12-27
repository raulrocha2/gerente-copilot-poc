import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import Agent, public_result
from chat_dispute import reply_in_chat
from config import Settings
from llm import BriefingService, LLMConfigurationError
from mcp_client import MCPError, connect
from telemetry import activate, reset, telemetry

ROOT = Path(__file__).resolve().parent


class Preparation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    client_id: str = Field(pattern=r"^cli-\d{3}$")
    transaction_id: str = Field(pattern=r"^tx-\d{4}$")
    reason: str = Field(min_length=3, max_length=280)


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class CardRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(pattern=r"^cli-\d{3}$")


class ChatQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=2, max_length=500)


def create_app(settings=None, agent_override=None):
    sessions, proposals = {}, {}
    active_calls = 0

    @asynccontextmanager
    async def capacity(info):
        nonlocal active_calls
        now = time.monotonic()
        recent = [stamp for stamp in info.get("requests", []) if now - stamp < 60]
        if active_calls >= 4 or len(recent) >= 10:
            raise HTTPException(429, "Limite de atendimento atingido. Tente novamente em um minuto.")
        info["requests"] = recent + [now]
        active_calls += 1
        try:
            yield
        finally:
            active_calls -= 1

    @asynccontextmanager
    async def lifespan(app):
        app.state.settings = settings or Settings.from_env()
        app.state.llm = BriefingService(app.state.settings) if agent_override is None else None
        app.state.agent = agent_override or Agent(app.state.settings, app.state.llm)
        yield
        if app.state.llm:
            await app.state.llm.close()

    app = FastAPI(title="Gerente Copilot", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "app", "testserver"])
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

    @app.middleware("http")
    async def safety_headers(request, call_next):
        flows = {"/api/card-recommendations": "recommendation", "/api/prepare": "dispute_prepare",
                 "/api/confirm": "dispute_confirm"}
        path = request.url.path
        flow = flows.get(path)
        if path.startswith("/api/chat/") and path.endswith("/messages") and request.method == "POST":
            flow = "chat"
        item = telemetry.begin(flow) if flow and request.method == "POST" else None
        token = activate(item) if item else None
        if request.method == "POST":
            # Limit streaming bodies too; a Content-Length check alone is insufficient.
            size = 0
            chunks = []
            async for chunk in request.stream():
                size += len(chunk)
                if size > 4096:
                    if item:
                        telemetry.finish(item, "error")
                        reset(token)
                    return JSONResponse({"detail": "Requisição muito grande"}, status_code=413)
                chunks.append(chunk)
            request._body = b"".join(chunks)
        try:
            response = await call_next(request)
            if item:
                telemetry.finish(item, "error" if response.status_code >= 400 else "success")
        except BaseException:
            if item:
                telemetry.finish(item, "error")
            raise
        finally:
            if token:
                reset(token)
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    def cleanup():
        now = time.monotonic()
        for key in list(proposals):
            if proposals[key]["expires"] < now and not proposals[key]["lock"].locked():
                del proposals[key]
        for key in list(sessions):
            if sessions[key]["expires"] < now:
                del sessions[key]

    def session(request, write=False):
        cleanup()
        sid = request.cookies.get("copilot_session", "")
        info = sessions.get(sid)
        if info is None:
            raise HTTPException(401, "Sessão expirada. Recarregue a página.")
        if write:
            origin = request.headers.get("origin")
            expected = str(request.base_url).rstrip("/")
            if origin != expected or not secrets.compare_digest(request.headers.get("x-csrf-token", ""), info["csrf"]):
                raise HTTPException(403, "Confirmação de origem inválida")
        return sid, info

    @app.exception_handler(MCPError)
    async def mcp_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(LLMConfigurationError)
    async def llm_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.get("/")
    async def index():
        return FileResponse(ROOT / "static" / "index.html")

    @app.get("/healthz")
    async def health(request: Request):
        config = request.app.state.settings
        try:
            async with httpx.AsyncClient(timeout=2) as client:
                response = await client.get(config.mcp_url.rsplit("/", 1)[0] + "/healthz")
                response.raise_for_status()
        except httpx.HTTPError:
            return JSONResponse({"status": "mcp_unavailable"}, status_code=503)
        return {"status": "ok", "llm_mode": config.mode}

    @app.get("/api/bootstrap")
    async def bootstrap(request: Request):
        cleanup()
        sid = request.cookies.get("copilot_session")
        if sid not in sessions:
            if len(sessions) >= 1000:
                raise HTTPException(503, "Limite de sessões atingido")
            sid = secrets.token_hex(32)
            sessions[sid] = {"csrf": secrets.token_hex(32), "expires": time.monotonic()+3600,
                             "chats": {}, "chat_locks": {}}
        response = JSONResponse({"csrf": sessions[sid]["csrf"], "llm_mode": request.app.state.settings.mode})
        response.set_cookie("copilot_session", sid, httponly=True, samesite="strict", max_age=3600)
        return response

    @app.get("/api/observability/summary")
    async def observability_summary(request: Request):
        session(request)
        return telemetry.summary()

    @app.get("/api/observability/executions")
    async def observability_executions(request: Request, flow: str = "", status: str = "",
                                       limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        session(request)
        if flow and flow not in {"chat", "recommendation", "dispute_prepare", "dispute_confirm"}:
            raise HTTPException(422, "Fluxo inválido")
        if status and status not in {"running", "success", "error", "fallback"}:
            raise HTTPException(422, "Estado inválido")
        return telemetry.list(flow, status, limit, offset)

    @app.get("/api/observability/executions/{execution_id}")
    async def observability_execution(execution_id: str, request: Request):
        session(request)
        if len(execution_id) != 32 or any(char not in "0123456789abcdef" for char in execution_id):
            raise HTTPException(404, "Execução não encontrada")
        result = telemetry.detail(execution_id)
        if result is None:
            raise HTTPException(404, "Execução não encontrada")
        return result

    @app.get("/api/transactions/{client_id}")
    async def transactions(client_id: str, request: Request):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("get_recent_transactions", {"client_id": client_id, "limit": 50})

    @app.get("/api/card-clients")
    async def card_clients(request: Request):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("list_card_clients", {})

    @app.get("/api/card-history/{client_id}")
    async def card_history(client_id: str, request: Request, limit: int = Query(20, ge=1, le=50),
                           offset: int = Query(0, ge=0, le=10000), category: str = "", month: str = ""):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("list_card_spend_events", {"client_id": client_id, "limit": limit,
                "offset": offset, "category": category, "month": month})

    @app.post("/api/card-recommendations")
    async def card_recommendations(body: CardRecommendationRequest, request: Request):
        _, info = session(request, write=True)
        async with capacity(info):
            return await request.app.state.agent.recommend_card(body.client_id)

    @app.get("/api/chat/{client_id}")
    async def chat_history(client_id: str, request: Request):
        _, info = session(request)
        return {"messages": info["chats"].get(client_id, [])}

    @app.post("/api/chat/{client_id}/messages")
    async def chat_message(client_id: str, body: ChatQuestion, request: Request):
        sid, info = session(request, write=True)
        if not client_id.startswith("cli-") or len(client_id) != 7 or not client_id[4:].isdigit():
            raise HTTPException(422, "Cliente inválido")
        lock = info["chat_locks"].setdefault(client_id, asyncio.Lock())
        async with capacity(info), lock:
            history = info["chats"].get(client_id, [])
            reply = await reply_in_chat(request.app.state.agent, info, sid, client_id, body.question, history)
            entry = {"question": body.question, **reply}
            info["chats"][client_id] = (history + [entry])[-8:]
            return {"message": entry, "messages": info["chats"][client_id]}

    @app.delete("/api/chat/{client_id}")
    async def clear_chat(client_id: str, request: Request):
        sid, info = session(request, write=True)
        if not client_id.startswith("cli-") or len(client_id) != 7 or not client_id[4:].isdigit():
            raise HTTPException(422, "Cliente inválido")
        lock = info["chat_locks"].get(client_id)
        if lock is None:
            return {"messages": []}
        async with lock:
            info["chats"].pop(client_id, None)
            info.get("disputes", {}).pop(client_id, None)
            info.get("card_changes", {}).pop(client_id, None)
            info.get("card_reissues", {}).pop(client_id, None)
        return {"messages": []}

    @app.post("/api/prepare")
    async def prepare(body: Preparation, request: Request):
        sid, info = session(request, write=True)
        if len(proposals) >= 1000:
            raise HTTPException(503, "Limite de atendimentos atingido")
        async with capacity(info):
            p = await request.app.state.agent.prepare(body.client_id, body.transaction_id, body.reason, sid)
        proposals[p["operation_id"]] = {"data": p, "expires": time.monotonic()+900, "lock": asyncio.Lock()}
        return public_result(p)

    @app.post("/api/confirm")
    async def confirm(body: Confirmation, request: Request):
        sid, _ = session(request, write=True)
        entry = proposals.get(body.operation_id)
        if entry is None or entry["data"]["proposal"]["session_id"] != sid:
            raise HTTPException(404, "Proposta não encontrada nesta sessão. Prepare novamente.")
        async with entry["lock"]:
            await request.app.state.agent.confirm(entry["data"])
        return public_result(entry["data"])

    @app.get("/api/cases/{client_id}")
    async def list_cases(client_id: str, request: Request):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("list_dispute_cases", {"client_id": client_id})

    @app.get("/api/protocols/{client_id}")
    async def list_protocols(client_id: str, request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("list_customer_protocols", {"client_id": client_id, "limit": limit, "offset": offset})

    @app.get("/api/cases/{client_id}/{case_id}")
    async def status(client_id: str, case_id: str, request: Request):
        session(request)
        async with connect(request.app.state.settings, secrets.token_hex(16)) as client:
            return await client.call_tool("get_case_status", {"client_id": client_id, "case_id": case_id})

    return app


app = create_app()
