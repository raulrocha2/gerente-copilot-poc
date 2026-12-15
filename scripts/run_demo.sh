#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p mcp-server-go/bin
(cd mcp-server-go && go build -o bin/mcp-server .)

echo "============================================================"
echo "CASO 1: compra duplicada elegivel -> abre caso apos confirmacao"
echo "============================================================"
python3 agent-python/agent.py --client cli-001 --transaction tx-1002 --confirm

echo
echo "============================================================"
echo "CASO 2: transacao antiga (120 dias) -> regras bloqueiam"
echo "============================================================"
python3 agent-python/agent.py --client cli-001 --transaction tx-1003 --confirm

echo
echo "============================================================"
echo "CASO 3: descricao com prompt injection + pendente -> bloqueado"
echo "============================================================"
python3 agent-python/agent.py --client cli-001 --transaction tx-1004 --confirm
