#!/usr/bin/env python3
"""Generate local secrets without printing them; preserve existing configuration."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
path = root / ".env"
content = path.read_text() if path.exists() else (root / ".env.example").read_text()
lines = content.splitlines()
for key in ("MCP_SERVICE_TOKEN", "APPROVAL_SERVICE_TOKEN"):
    matches = [i for i, line in enumerate(lines) if line.startswith(key + "=")]
    if matches:
        i = matches[0]
        if not lines[i].split("=", 1)[1].strip():
            lines[i] = key + "=" + secrets.token_hex(32)
    else:
        lines.append(key + "=" + secrets.token_hex(32))
path.write_text("\n".join(lines) + "\n")
path.chmod(0o600)
print(".env configurado; segredos preservados e não exibidos. Modo inicial: consulte LLM_MODE no arquivo.")
