#!/usr/bin/env python3
"""Gerente Copilot: deterministic flow first, LLM for language only.

State machine: IDENTIFY -> GATHER -> CHECK_ELIGIBILITY -> BRIEF ->
(CONFIRM -> OPEN_CASE | STOP). The write tool is reachable only from
CONFIRM, and the Go server re-validates eligibility on write.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llm import llm_briefing
from mcp_client import MCPClient, MCPError


def audit_log(path):
    def emit(event):
        line = json.dumps(event, ensure_ascii=False)
        print(f"[audit] {line}", file=sys.stderr)
        if path:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    return emit


def run(client_id, transaction_id, reason, confirm, audit_path=None, client=None):
    audit = audit_log(audit_path)
    own = client is None
    client = client or MCPClient(audit=audit)
    try:
        audit({"event": "flow_start", "client_id": client_id,
               "transaction_id": transaction_id})
        profile = client.call_tool("get_client_profile", {"client_id": client_id})
        txs = client.call_tool("get_recent_transactions",
                               {"client_id": client_id, "limit": 20})
        tx = next((t for t in txs if t["id"] == transaction_id), None)
        if tx is None:
            raise MCPError(f"transaction {transaction_id} not found for {client_id}")
        bill = client.call_tool("get_card_bill_summary", {"client_id": client_id})
        elig = client.call_tool("check_dispute_eligibility",
                                {"client_id": client_id, "transaction_id": transaction_id})
        audit({"event": "eligibility_decided_by_rules", "eligible": elig["eligible"],
               "reasons": elig["reasons"]})

        ctx = {"client": profile, "transaction": tx, "bill": bill, "eligibility": elig}
        briefing, provider = llm_briefing(ctx)
        print(f"Cliente: {profile['name']} ({profile['segment']}, cartao {profile['masked_card']})")
        print(f"Fatura ficticia: liquidado R$ {bill['settled_total_brl']:.2f} | "
              f"pendente R$ {bill['pending_total_brl']:.2f}")
        print(f"\n--- Briefing do gerente (fonte: {provider}) ---")
        print(briefing)

        if not elig["eligible"]:
            audit({"event": "flow_end", "outcome": "ineligible_no_write"})
            print("\nNenhuma escrita realizada: caso inelegivel pelas regras.")
            return {"eligible": False, "case": None}
        if not confirm:
            audit({"event": "flow_end", "outcome": "awaiting_human_confirmation"})
            print("\nAguardando confirmacao humana. Rode com --confirm para abrir o caso.")
            return {"eligible": True, "case": None}
        case = client.call_tool("open_dispute_case", {
            "client_id": client_id, "transaction_id": transaction_id, "reason": reason})
        audit({"event": "case_opened_after_confirmation", "case_id": case["id"]})
        print(f"\nCaso aberto apos confirmacao: {case['id']} (status {case['status']})")
        return {"eligible": True, "case": case}
    finally:
        if own:
            client.close()


def main():
    p = argparse.ArgumentParser(description="Gerente Copilot (POC)")
    p.add_argument("--client", default="cli-001")
    p.add_argument("--transaction", default="tx-1002")
    p.add_argument("--reason", default="compra duplicada nao reconhecida")
    p.add_argument("--confirm", action="store_true",
                   help="confirmacao humana para abrir o caso")
    p.add_argument("--audit-log", default=None)
    args = p.parse_args()
    try:
        run(args.client, args.transaction, args.reason, args.confirm, args.audit_log)
    except MCPError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
