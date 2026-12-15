# Perguntas prováveis e respostas curtas

**Por que MCP e não uma API REST comum?**
MCP padroniza descoberta e chamada de tools por agentes, com schema
explícito. O domínio fica reutilizável por outros agentes/clientes sem
reescrever integração. REST serviria, mas acopla cada agente ao contrato.

**Por que Go no servidor e Python no agente?**
Go: binário único, concorrência e latência previsível para o domínio.
Python: ecossistema de IA e iteração rápida no agente. A fronteira MCP
deixa cada lado evoluir independente.

**E se o LLM alucinar um valor ou prometer reembolso?**
Ele só recebe fatos estruturados das tools, com instrução de não inventar
nem prometer. E mesmo que erre o texto, não consegue mudar a decisão:
elegibilidade e escrita são código, com revalidação no servidor.

**Como vocês medem qualidade?**
Na POC: testes determinísticos de regra e fluxo. Em produção: dataset
dourado de atendimentos, avaliação de grounding/fidelidade, taxa de
resolução, CSAT, latência p95 e custo por atendimento; A/B de prompt/modelo.

**Latência?**
Tools locais respondem em <1 ms (audit log mostra). O gargalo é o LLM;
por isso briefing é uma única chamada, com fallback imediato em falha.
Em produção: streaming, cache de contexto e modelo menor para tarefas simples.

**Segurança / LGPD?**
Dados fictícios, PII mascarada, segredo só por variável de ambiente,
confirmação humana para escrita e log sem PII. Produção: autenticação,
escopos por tool, redação pré-LLM, retenção e trilha de auditoria completa.

**Prompt injection?**
Texto de transação/cliente é dado, nunca instrução. A demo tem um caso
real disso. Além do prompt de sistema, a proteção forte é arquitetural:
nenhuma instrução em texto consegue pular regra ou confirmação.

**O que ficou fora e por quê?**
Persistência, UI web e autenticação: não mudam a tese da POC e consumiriam
o tempo de validar fluxo, guardrails e qualidade da resposta.

**Como isso escala para outros atendimentos?**
Novas tools no servidor Go + novos estados determinísticos no agente.
O padrão (regra em código, linguagem no LLM, humano confirma) se repete.
