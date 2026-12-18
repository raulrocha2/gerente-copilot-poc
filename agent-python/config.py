import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    mode: str = "offline"
    model: str = ""
    api_key: str = ""
    mcp_url: str = "http://mcp:8080/mcp"
    mcp_token: str = ""
    approval_token: str = ""
    timeout: float = 60

    @classmethod
    def from_env(cls):
        value = cls(
            mode=os.getenv("LLM_MODE", "offline").strip(),
            model=os.getenv("OPENAI_MODEL", "").strip(),
            api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            mcp_url=os.getenv("MCP_SERVER_URL", "http://mcp:8080/mcp").strip(),
            mcp_token=os.getenv("MCP_SERVICE_TOKEN", "").strip(),
            approval_token=os.getenv("APPROVAL_SERVICE_TOKEN", "").strip(),
            timeout=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "60") or "60"),
        )
        if value.mode not in {"openai", "offline"}:
            raise ValueError("LLM_MODE deve ser openai ou offline")
        if value.mode == "openai" and (not value.model or not value.api_key):
            raise ValueError("Modo OpenAI exige OPENAI_API_KEY e OPENAI_MODEL")
        if not 1 <= value.timeout <= 60:
            raise ValueError("Timeout deve estar entre 1 e 60 segundos")
        if min(len(value.mcp_token), len(value.approval_token)) < 32 or value.mcp_token == value.approval_token:
            raise ValueError("Configure dois tokens internos distintos, com ao menos 32 caracteres")
        return value
