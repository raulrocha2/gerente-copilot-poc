#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Separate volumes/network/project; no use of the interactive demo's data.
export APP_PORT=18000 LLM_MODE=offline
project=itau-copilot-check
mkdir -p output
cleanup() { docker compose -p "$project" down -v --remove-orphans; }
trap cleanup EXIT
docker compose -p "$project" up --build -d --wait
docker compose -p "$project" exec -T app python evaluate.py > output/evaluation-offline.json
docker compose -p "$project" exec -T -e ALLOW_E2E_WRITES=1 app python e2e.py > output/e2e.json
docker compose -p "$project" restart mcp app
docker compose -p "$project" up -d --wait
case_id=$(python3 -c 'import json; print(json.load(open("output/e2e.json"))["case_id"])')
docker compose -p "$project" exec -T app python -c 'import asyncio, json, sys; import httpx
async def check():
    async with httpx.AsyncClient(base_url="http://app:8000", timeout=10) as c:
        await c.get("/api/bootstrap")
        r = await c.get("/api/cases/cli-001/"+sys.argv[1])
        assert r.status_code == 200, r.text
        assert r.json()["id"] == sys.argv[1]
    print(json.dumps({"passed": True, "check": "protocol lookup after app and MCP restart", "case_id":sys.argv[1]}))
asyncio.run(check())' "$case_id" > output/persistence.json
printf 'E2E, avaliação e persistência: PASS. Relatórios em output/.\n'
