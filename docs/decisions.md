# Decisões de arquitetura (ADRs resumidos)

## ADR-1 — Cenário: contestação de compra no cartão
Frequente, sensível, com regras objetivas e ação de escrita. Permite
demonstrar guardrails reais, não só chat. Alternativas consideradas:
briefing pré-reunião (positivo, mas sem risco/escrita) e recomendação de
investimento (risco regulatório alto para uma POC).

## ADR-2 — MCP sobre stdio, JSON-RPC 2.0, sem SDK externo
O servidor Go implementa `initialize`, `tools/list`, `tools/call` e `ping`
direto no protocolo. Trade-off: menos conveniência que o SDK oficial, mas
zero dependência, binário único, superfície auditável e nenhum risco de
versão na véspera da demo. Em produção, eu adotaria o SDK oficial e
transporte HTTP com autenticação.

## ADR-3 — Elegibilidade é código, nunca LLM
Prazo (≤90 dias), status `settled`, valor > 0 e ausência de contestação
prévia são regras no Go. O LLM recebe o resultado pronto e apenas o explica.
Se o LLM alucinar, ele não consegue abrir um caso inelegível: o servidor
revalida na escrita.

## ADR-4 — Confirmação humana antes de escrita
`open_dispute_case` só é chamada com `--confirm` / confirmação interativa.
O agente mostra o resumo e o efeito antes. Sem confirmação, nada é escrito.

## ADR-5 — LLM opcional, com fallback determinístico
Com `ANTHROPIC_API_KEY` ou `OPENAI_API_KEY`, o LLM redige o briefing e a
fala sugerida a partir das saídas das tools (grounding). Sem chave, um
template gera o mesmo conteúdo estruturado. A demo nunca quebra por rede
ou chave — e a diferença de qualidade vira ponto de discussão, não risco.

## ADR-6 — Dados fictícios em memória, PII mascarada
Clientes, transações e faturas são fixtures no Go. CPF/cartão só aparecem
mascarados. Descrições de transação são tratadas como dado não confiável
(caso de prompt injection na demo) e nunca como instrução.

## ADR-7 — Observabilidade desde a POC
Cada execução emite audit log estruturado (JSON lines): tool chamada,
latência, decisão determinística e se houve confirmação. Sem PII no log.
Em produção: OpenTelemetry, métricas de qualidade e avaliação offline.

## O que eu faria em produção (fora do escopo da POC)
- Autenticação/autorização do gerente e do cliente (OAuth, escopos por tool)
- Persistência e idempotência na abertura de caso (chave de idempotência)
- Avaliação: dataset dourado de atendimentos, testes de regressão de prompt
- Experimentos A/B de modelo/prompt com métricas de resolução e CSAT
- Redação de PII antes do LLM e retenção conforme LGPD
