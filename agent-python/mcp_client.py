"""Minimal MCP client over stdio (JSON-RPC 2.0), standard library only."""
import json
import os
import subprocess
import time
from pathlib import Path


class MCPError(RuntimeError):
    pass


def default_server_cmd():
    env = os.environ.get("MCP_SERVER_CMD")
    if env:
        return env.split()
    here = Path(__file__).resolve().parent.parent / "mcp-server-go"
    binary = here / "bin" / "mcp-server"
    if binary.exists():
        return [str(binary)]
    return ["go", "run", "."]  # cwd set below


class MCPClient:
    def __init__(self, cmd=None, audit=None):
        self.cmd = cmd or default_server_cmd()
        cwd = None
        if self.cmd[:2] == ["go", "run"]:
            cwd = str(Path(__file__).resolve().parent.parent / "mcp-server-go")
        self.proc = subprocess.Popen(
            self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, cwd=cwd)
        self._id = 0
        self.audit = audit or (lambda event: None)
        self._request("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "gerente-copilot-agent", "version": "0.1.0"}})
        self._notify("notifications/initialized", {})

    def _send(self, payload):
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def _notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def _request(self, method, params):
        self._id += 1
        rid = self._id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.poll() is not None else ""
            raise MCPError(f"MCP server closed connection. {err}".strip())
        resp = json.loads(line)
        if resp.get("id") != rid:
            raise MCPError(f"out-of-order MCP response: {resp}")
        if "error" in resp:
            raise MCPError(str(resp["error"]))
        return resp["result"]

    def list_tools(self):
        return self._request("tools/list", {})["tools"]

    def call_tool(self, name, arguments):
        started = time.monotonic()
        result = self._request("tools/call", {"name": name, "arguments": arguments})
        latency_ms = round((time.monotonic() - started) * 1000, 2)
        text = result["content"][0]["text"]
        data = json.loads(text)
        self.audit({"event": "tool_call", "tool": name,
                    "latency_ms": latency_ms, "is_error": bool(result.get("isError"))})
        if result.get("isError"):
            raise MCPError(data.get("error", text))
        return data

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
