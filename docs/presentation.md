# Roteiro de apresentação (15–20 min) + demo (10 min)

## 1. Problema (2 min)
Cliente contesta compra no cartão. O gerente precisa, em minutos: entender
o caso, saber se pode contestar, explicar sem prometer reembolso e registrar
corretamente. Erro aqui custa dinheiro, retrabalho e confiança.

## 2. Ideia central (2 min)
Separar responsabilidades:
- Código decide regra, dinheiro e risco.
- LLM escreve linguagem, ancorado em fatos das tools.
- Humano confirma qualquer escrita.

## 3. Arquitetura (4 min)
CLI → agente Python (máquina de estados) → MCP stdio → servidor Go
(tools do domínio, dados fictícios). Mostrar as 6 tools e destacar:
leitura x escrita, elegibilidade determinística, revalidação no servidor.

## 4. Guardrails e Responsible AI (4 min)
- Elegibilidade nunca é decisão do LLM.
- Descrição de transação = dado não confiável (prompt injection).
- PII mascarada; log de auditoria sem PII, com latência por tool.
- Fallback determinístico se LLM cair; demo não depende de rede.
- Fala sugerida nunca promete reembolso.

## 5. Trade-offs (3 min)
Sem SDK MCP / sem dependências: auditável e robusto para POC; em produção,
SDK oficial + HTTP autenticado. Dados em memória: foco no fluxo; produção
pede persistência, idempotência e autorização por escopo.

## 6. Evolução (2 min)
Avaliação offline com dataset dourado, A/B de modelo/prompt, OpenTelemetry,
redação de PII pré-LLM, métricas de resolução/CSAT/latência/custo.

## Demo ao vivo (10 min) — `./scripts/run_demo.sh`
1. tx-1002 duplicada elegível → briefing → confirmação → caso aberto.
2. tx-1003 antiga (120 dias) → regra bloqueia, nenhuma escrita.
3. tx-1004 prompt injection + pendente → bloqueado; instrução ignorada.
Se houver chave de LLM, repetir o caso 1 mostrando o briefing gerado.
Plano B: sem rede/chave, o template determinístico roda igual.
