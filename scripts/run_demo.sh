#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/setup_env.py
docker compose up --build -d
printf 'Interface: http://localhost:8000\nCLI com confirmação após revisão:\n  docker compose exec app python agent.py --transaction tx-1002\n'
