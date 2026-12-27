"""Official MCP SDK, Streamable HTTP. Sessions live in a single async task."""
import json
import time
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from audit import emit
from telemetry import current, telemetry

def trace_id(fallback):
    return current()["id"] if current() else fallback

class ApprovalExpired(RuntimeError):
    pass



class MCPError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, session, operation_id):
        self.session = session
        self.operation_id = operation_id

    async def call_tool(self, name, arguments):
        start = time.monotonic()
        error = True
        error_code = None
        try:
            result = await self.session.call_tool(name, arguments)
            if result.isError:
                if any(getattr(c, "text", "").strip() == "approval_expired" for c in result.content):
                    raise ApprovalExpired("Aprovação expirada")
                raise MCPError("Operação recusada pelo domínio. Revise os dados e a elegibilidade.")
            if result.structuredContent is not None:
                data = result.structuredContent
            else:
                data = json.loads(next(c.text for c in result.content if c.type == "text"))
            error = False
            return data
        except Exception as exc:
            error_code = type(exc).__name__
            raise
        finally:
            emit("tool_call", operation_id=self.operation_id, tool=name,
                 latency_ms=round((time.monotonic()-start)*1000, 2), is_error=error)
            telemetry.step(current(), "mcp", name, start, status="error" if error else "success",
                           error_code=error_code)


@asynccontextmanager
async def connect(settings, operation_id):
    # Don't raise application/domain errors through the SDK's anyio task groups.
    operation_id = trace_id(operation_id)
    caught = None
    try:
        async with streamablehttp_client(
            settings.mcp_url,
            headers={"Authorization": "Bearer " + settings.mcp_token,
                     "X-Request-ID": operation_id}, timeout=10,
            sse_read_timeout=10,
        ) as (read, write, _):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
                await session.initialize()
                try:
                    yield MCPClient(session, operation_id)
                except Exception as exc:
                    caught = exc
    except Exception as exc:
        raise MCPError("Servidor MCP indisponível ou resposta inválida. Tente novamente.") from exc
    if caught is not None:
        raise caught


async def approve(settings, proposal):
    url = settings.mcp_url.rsplit("/", 1)[0] + "/internal/approvals"
    start = time.monotonic()
    error_code = None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=proposal,
                headers={"Authorization": "Bearer " + settings.approval_token,
                         "X-Request-ID": trace_id(proposal["idempotency_key"])})
            if response.status_code != 200:
                raise MCPError("Aprovação recusada. Prepare novamente e confira a elegibilidade.")
            return response.json()["approval_token"]
    except httpx.HTTPError as exc:
        error_code = type(exc).__name__
        raise MCPError("Não foi possível registrar a aprovação. Tente novamente.") from exc
    except Exception as exc:
        error_code = type(exc).__name__
        raise
    finally:
        telemetry.step(current(), "approval", "register_approval", start,
                       status="error" if error_code else "success", error_code=error_code)

async def approve_card_change(settings, proposal):
    url = settings.mcp_url.rsplit('/', 1)[0] + '/internal/card-change-approvals'
    start = time.monotonic()
    error_code = None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=proposal,
                headers={'Authorization': 'Bearer ' + settings.approval_token,
                         'X-Request-ID': trace_id(proposal['idempotency_key'])})
            if response.status_code != 200:
                raise MCPError('Aprovação da troca recusada. Revise o cartão de destino.')
            return response.json()['approval_token']
    except Exception as exc:
        error_code = type(exc).__name__
        raise
    finally:
        telemetry.step(current(), 'approval', 'card_change_approval', start,
                       status='error' if error_code else 'success', error_code=error_code)

async def approve_reissue(settings, proposal):
    url = settings.mcp_url.rsplit('/', 1)[0] + '/internal/reissue-approvals'
    start = time.monotonic()
    error_code = None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=proposal,
                headers={'Authorization': 'Bearer ' + settings.approval_token,
                         'X-Request-ID': trace_id(proposal['idempotency_key'])})
            if response.status_code != 200:
                raise MCPError('Aprovação da segunda via recusada. Revise a solicitação.')
            return response.json()['approval_token']
    except Exception as exc:
        error_code = type(exc).__name__
        raise
    finally:
        telemetry.step(current(), 'approval', 'reissue_approval', start,
                       status='error' if error_code else 'success', error_code=error_code)
