# Gerente Copilot — POC Itaú Case Técnico

Agente de IA que apoia o gerente no atendimento a um cliente que contesta uma
compra no cartão de crédito. O agente prepara o briefing do atendimento,
verifica a elegibilidade da contestação com regras determinísticas e só abre
o caso após confirmação humana explícita.

> Todos os dados são fictícios. Nenhum dado real de cliente é usado.

## Por que este cenário

Contestação de compra é um atendimento frequente, sensível e com regras
claras: prazo, status da transação, duplicidade e necessidade de confirmação
antes de qualquer ação. É o cenário ideal para mostrar a fronteira certa:

- **Código decide** o que envolve dinheiro, regra e risco.
- **LLM ajuda** onde linguagem ajuda: resumir, explicar e redigir a fala do gerente.
- **Humano confirma** antes de qualquer escrita.

## Arquitetura

```text
Gerente (CLI/demo)
      |
      v
Agente Python  ---- deterministic state machine / guardrails / audit log
      |  MCP over stdio (JSON-RPC 2.0)
      v
Servidor MCP em Go ---- tools do domínio + dados fictícios
      |
      +-- get_client_profile
      +-- get_recent_transactions
      +-- get_card_bill_summary
      +-- check_dispute_eligibility   (regras determinísticas)
      +-- open_dispute_case           (escrita, exige confirmação)
      +-- get_case_status

LLM (Anthropic/OpenAI, opcional) <- apenas resumo e rascunho de fala,
                                    sempre ancorado nas saídas das tools.
                                    Sem chave, um template determinístico
                                    mantém a demo funcionando.
```

## Como rodar

Pré-requisitos: Go 1.23+ e Python 3.11+. Sem dependências externas.

```bash
# testes
(cd mcp-server-go && go test ./...)
python3 -m unittest discover -s agent-python/tests -v

# demo completa (3 casos: elegível, inelegível, prompt injection)
./scripts/run_demo.sh

# caso interativo
python3 agent-python/agent.py --client cli-001 --transaction tx-1002
```

Para usar LLM de verdade na demo:

```bash
export ANTHROPIC_API_KEY=...   # ou OPENAI_API_KEY=...
python3 agent-python/agent.py --client cli-001 --transaction tx-1002 --confirm
```

A chave nunca é commitada; veja `.env.example`.

## Decisões e trade-offs

Veja `docs/decisions.md`. Resumo: MCP stdio sem SDK externo (superfície
mínima, fácil de auditar), dados em memória (foco no fluxo, não em infra),
regras de elegibilidade no servidor Go (fonte única da verdade do domínio)
e também validadas no agente (defesa em profundidade).

## Uso de IA no desenvolvimento

Este projeto foi desenvolvido com apoio de assistente de IA, conforme
permitido no enunciado do case. As decisões de arquitetura, escopo e
trade-offs estão documentadas em `docs/` para discussão na apresentação.
