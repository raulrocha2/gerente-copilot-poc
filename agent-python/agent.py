"""Deterministic orchestration shared by web and CLI."""
import argparse
import asyncio
import json
import secrets
from dataclasses import asdict

from audit import emit
from config import Settings
from llm import BriefingService
from mcp_client import connect, approve, MCPError, ApprovalExpired
from telemetry import operation_id, bind_operation


class Agent:
    def __init__(self, settings, llm, connector=connect, approver=approve):
        self.settings, self.llm, self.connector, self.approver = settings, llm, connector, approver

    async def recommend_card(self, client_id):
        op = operation_id()
        async with self.connector(self.settings, op) as client:
            ranking = await client.call_tool("rank_card_recommendations", {"client_id": client_id})
        briefing = await self.llm.generate_card(ranking, op)
        return {"ranking": ranking, "briefing": asdict(briefing)}

    async def chat_reply(self, client_id, question, history, dispute=None, card_change=None, card_reissue=None):
        op = operation_id()
        async with self.connector(self.settings, op) as client:
            profile = await client.call_tool("get_client_profile", {"client_id": client_id})
            ranking = await client.call_tool("rank_card_recommendations", {"client_id": client_id})
            transactions = await client.call_tool("get_recent_transactions", {"client_id": client_id, "limit": 50})
            summary = await client.call_tool("get_transaction_summary", {"client_id": client_id})
            protocols = await client.call_tool("list_customer_protocols", {"client_id": client_id, "limit": 21, "offset": 0})
            eligibility = {}
            for transaction in transactions["transactions"]:
                eligibility[transaction["id"]] = await client.call_tool("check_dispute_eligibility", {
                    "client_id": client_id, "transaction_id": transaction["id"]})
        context = {"profile": {"name": profile["name"], "segment": profile["segment"]},
                   "spending": ranking["profile"], "cards": ranking["cards"],
                   "current_card_id": ranking["current_card_id"],
                   "recommended_id": ranking["recommended_id"],
                   "estimated_gain_cents": ranking["estimated_gain_cents"],
                   "transactions": transactions["transactions"], "transaction_summary": summary,
                   "protocols": protocols["protocols"][:20],
                   "protocols_has_more": len(protocols["protocols"]) > 20}
        context["spending"] = {key: context["spending"][key] for key in
                               ("period_start", "period_end", "settled_count", "total_spend_cents",
                                "international_spend_cents", "travel_spend_cents", "monthly", "categories")}
        context["transactions"] = [{key: item[key] for key in
                                    ("id", "date", "merchant", "description", "amount_cents", "status")}
                                   for item in context["transactions"]]
        for transaction in context["transactions"]:
            transaction["dispute_eligibility"] = eligibility[transaction["id"]]
        if dispute is not None:
            context["dispute"] = dispute
        if card_change is not None:
            context["card_change"] = card_change
        if card_reissue is not None:
            context["card_reissue"] = card_reissue
        return await self.llm.generate_chat(context, history, question, op)

    async def prepare(self, client_id, transaction_id, reason, session_id):
        reason = reason.strip()
        if not 3 <= len(reason) <= 280:
            raise ValueError("Relato deve conter entre 3 e 280 caracteres")
        op = operation_id()
        emit("flow_state", operation_id=op, state="IDENTIFY")
        async with self.connector(self.settings, op) as client:
            profile = await client.call_tool("get_client_profile", {"client_id": client_id})
            emit("flow_state", operation_id=op, state="GATHER")
            txs = await client.call_tool("get_recent_transactions", {"client_id": client_id, "limit": 50})
            transaction = next((t for t in txs["transactions"] if t["id"] == transaction_id), None)
            if transaction is None:
                raise MCPError("Transação não pertence ao cliente selecionado")
            summary = await client.call_tool("get_transaction_summary", {"client_id": client_id})
            emit("flow_state", operation_id=op, state="CHECK")
            eligibility = await client.call_tool("check_dispute_eligibility", {
                "client_id": client_id, "transaction_id": transaction_id})
        ctx = {"client": profile, "transaction": transaction, "summary": summary,
               "eligibility": eligibility, "reason": reason}
        emit("flow_state", operation_id=op, state="BRIEF")
        briefing = await self.llm.generate(ctx, op)
        state = "WAIT_CONFIRMATION" if eligibility["eligible"] else "INELIGIBLE"
        emit("flow_state", operation_id=op, state=state)
        return {"operation_id": op, "state": state, "context": ctx, "briefing": asdict(briefing),
                "proposal": {"client_id": client_id, "transaction_id": transaction_id,
                             "reason": reason, "session_id": session_id, "idempotency_key": op},
                "approval_token": None, "case": None}

    async def confirm(self, prepared):
        bind_operation(prepared["operation_id"])
        if prepared["case"]:
            return prepared["case"]
        if prepared["state"] != "WAIT_CONFIRMATION":
            raise ValueError("Este atendimento não permite abertura de caso")
        op = prepared["operation_id"]
        if not prepared["approval_token"]:
            prepared["approval_token"] = await self.approver(self.settings, prepared["proposal"])
        async with self.connector(self.settings, op) as client:
            try:
                case = await client.call_tool("open_dispute_case", {
                    **prepared["proposal"], "approval_token": prepared["approval_token"]})
            except ApprovalExpired:
                # The domain checks idempotency before reporting expiration.
                prepared["approval_token"] = await self.approver(self.settings, prepared["proposal"])
                case = await client.call_tool("open_dispute_case", {
                    **prepared["proposal"], "approval_token": prepared["approval_token"]})
            # Persist the result locally before the follow-up read: read failure must not lose write evidence.
            prepared["case"] = case
            prepared["state"] = "DONE"
            emit("case_opened", operation_id=op, case_id=case["id"])
            return await client.call_tool("get_case_status", {
                "client_id": prepared["proposal"]["client_id"], "case_id": case["id"]})


def public_result(prepared):
    return {k: prepared[k] for k in ("operation_id", "state", "context", "briefing", "case")}


async def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", default="cli-001")
    parser.add_argument("--transaction", default="tx-1002")
    parser.add_argument("--reason", default="Possível cobrança duplicada")
    args = parser.parse_args()
    settings = Settings.from_env()
    llm = BriefingService(settings)
    try:
        agent = Agent(settings, llm)
        p = await agent.prepare(args.client, args.transaction, args.reason, secrets.token_hex(32))
        print(json.dumps(public_result(p), ensure_ascii=False, indent=2))
        if p["state"] == "WAIT_CONFIRMATION":
            answer = input("Após revisar os dados acima, digite CONFIRMAR para registrar a solicitação: ")
            if answer == "CONFIRMAR":
                print(json.dumps(await agent.confirm(p), ensure_ascii=False, indent=2))
            else:
                print("Nenhuma escrita realizada.")
    finally:
        await llm.close()


if __name__ == "__main__":
    asyncio.run(cli())
