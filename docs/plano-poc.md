# Plano de evolução da POC: Gerente Copilot

Status: o plano original de contestação foi implementado e preservado como referência histórica abaixo. A evolução posterior acrescentou recomendação de cartões, chat como tela inicial, protocolos ampliados e observabilidade local. As seções 13–15 registram essas mudanças. Consulte `validation.md` para evidências e `README.md` para a operação atual.

## 1. Decisão principal

Manter o caso de uso atual: um copiloto que ajuda o gerente a atender um cliente que questiona uma compra no cartão. O sistema reúne os fatos, verifica as regras fictícias de contestação, prepara uma explicação e registra uma solicitação somente após revisão e confirmação do gerente.

A base faz sentido e atende à direção do desafio. Vamos preservar Python no agente, Go no servidor MCP e decisões de domínio em código. Usaremos exclusivamente a API da OpenAI para a LLM e Docker Compose para executar os componentes locais. O modelo continuará hospedado na OpenAI; não haverá container de LLM local.

O principal investimento deve ser demonstrar um fluxo completo, confiável e explicável. Não precisamos de múltiplos agentes, banco vetorial ou infraestrutura de produção para isso.

## 2. Requisitos do PDF e evidências de atendimento

| Origem | Requisito | Situação atual | Entrega planejada |
| --- | --- | --- | --- |
| Página 3 | Agente que apoie o gerente no atendimento | Caso de contestação definido | Demonstrar redução do trabalho de reunir dados e preparar a orientação |
| Página 4 | Servidor MCP em Go com dados e capacidades do domínio | Seis tools e implementação manual de MCP por stdio | Preservar o domínio e validar interoperabilidade MCP; migrar transporte para HTTP com SDK |
| Página 4 | Agente Python que use MCP e uma LLM | Python chama MCP e possui adaptador de LLM | Integração OpenAI real, configurada e comprovada na demo |
| Página 4 | Fluxos determinísticos no agente | Ordem de consultas e condições de escrita explícitas | Estados explícitos, validação, confirmação e tratamento de falhas |
| Página 4 | Dados fictícios | Fixtures no Go | Seed reproduzível e regras identificadas como simuladas |
| Página 5 | Provedor/modelo livre | OpenAI e Anthropic suportados | OpenAI como único provedor; modelo configurável |
| Página 6 | Explicar decisões, alternativas e trade-offs | ADRs iniciais | Atualizar ADRs para refletir implementação e limitações reais |
| Página 7 | Uso de assistentes de IA permitido | Declarado no README | Manter transparência e domínio técnico sobre o código |
| Página 8 | Repositório GitHub com histórico de commits, enviado no horário da apresentação | Repositório local revisado; GitHub não verificado | Preparar commits incrementais e link acessível; envio pelo candidato |
| Página 9 | Apresentação de 50 minutos | Roteiro inicial | 15–20 min de apresentação, 10 min de demo local com chave própria e 20 min de perguntas |
| Página 10 | Assumir o razoável quando houver ambiguidade | Algumas decisões já documentadas | Registrar as premissas deste plano |

Qualidade, latência, observabilidade, experimentação, segurança e Responsible AI aparecem como preocupações do time na página 2. Serão demonstradas proporcionalmente ao tamanho da POC. Docker, Compose, UI, persistência e confirmação humana são escolhas nossas, não exigências literais do PDF. OpenAI e Docker Compose também atendem à preferência expressa do autor.

## 3. Caso de uso e limites

**Persona:** gerente atendendo um cliente fictício que relata possível cobrança duplicada ou compra não reconhecida.

**Entrada:** cliente, transação selecionada e relato curto do atendimento. O gerente seleciona identificadores reais das fixtures; o modelo não inventa IDs.

**Saída:** quadro de fatos, resultado das regras, resumo do relato, fala sugerida, próximo passo permitido e, quando confirmado, protocolo de contestação.

**Fluxo principal:**

1. Selecionar cliente e transação; informar o relato.
2. Consultar perfil, transações e resumo financeiro via MCP.
3. Validar vínculo entre cliente e transação; consultar elegibilidade no Go.
4. Gerar briefing com OpenAI, usando os fatos e o relato como dados não confiáveis.
5. Exibir decisão determinística separada da sugestão textual da LLM.
6. Se elegível, apresentar exatamente o efeito da ação e solicitar confirmação naquele momento.
7. Registrar a contestação com autorização vinculada ao caso e chave de idempotência.
8. Consultar o protocolo criado e exibir o status persistido.

**Regras simuladas:** compra liquidada, valor positivo, idade de até 90 dias e ausência de contestação ativa. São regras criadas para a POC, não uma afirmação sobre políticas reais de uma instituição financeira. Possível duplicidade é um sinal para revisão, não prova de fraude nem autorização de reembolso.

**Fora do escopo:** estorno real, decisões de fraude/crédito, integrações bancárias reais, dados pessoais reais, autenticação corporativa completa, RAG, transcrição de áudio, filas, Kubernetes e múltiplos agentes. Se não for possível decidir com os dados disponíveis, orientar revisão humana sem inventar procedimentos bancários.

## 4. Diagnóstico do projeto existente

### O que preservar

- Separação entre domínio Go e orquestração Python.
- Seis tools com responsabilidades claras: perfil, transações, resumo, elegibilidade, abertura e consulta de caso.
- Revalidação de elegibilidade na escrita.
- Fixtures com cenários positivo, negativo, contestação existente e texto adversarial.
- Auditoria em JSON e fallback determinístico identificado.
- Testes iniciais de regras e ausência de escrita sem confirmação no fluxo Python.

### Melhorias prioritárias

| Prioridade | Evidência no código atual | Melhoria e motivo |
| --- | --- | --- |
| P0 | `agent.py` recebe `--confirm` antes de gerar o briefing; não existe pergunta interativa | Confirmar depois de revisar os fatos; separar preparação e execução |
| P0 | `open_dispute_case` recebe apenas cliente, transação e motivo | Servidor deve validar autorização vinculada à operação; chamada direta hoje não comprova confirmação humana |
| P0 | `llm.py` prioriza Anthropic quando ambas as chaves existem | Remover ambiguidade e padronizar OpenAI |
| P0 | `.env.example` define `LLM_MODEL=`; `os.environ.get` preserva string vazia | Normalizar configuração vazia e falhar claramente quando o modo online estiver mal configurado |
| P0 | Template diz “Vou abrir a contestação agora” antes da confirmação | Ajustar linguagem ao estado: “Posso registrar a solicitação após sua confirmação” |
| P0 | Schema MCP anuncia restrições, mas `callTool` não as valida integralmente | Rejeitar tipos incorretos, campos extras, limites inválidos e argumentos obrigatórios ausentes |
| P0 | Estado em memória é recriado a cada subprocesso | Persistir casos, autorizações e idempotência; impedir duplicação entre execuções e reinícios |
| P0 | Não existem Dockerfile, Compose ou manifesto Python | Entregar build reproduzível, dependências fixadas e execução documentada |
| P1 | Cliente MCP usa `readline()` sem prazo e pipe de stderr sem drenagem contínua | Usar SDK, deadlines e fechamento correto de conexões/processos |
| P1 | `CheckEligibility` e `GetCase` leem mapas fora do mutex de escrita | Corrigir concorrência antes de atender requisições HTTP simultâneas; usar transações e restrições no banco |
| P1 | Valores usam `float64`; datas misturam data UTC e relógio corrente | Usar centavos inteiros e regra explícita de dias corridos/fuso; testar limites e datas futuras |
| P1 | “Fatura” soma transações sem representar um ciclo de faturamento | Renomear para resumo das transações disponíveis ou implementar ciclo explícito; preferir renomear na POC |
| P1 | LLM devolve texto livre e captura qualquer exceção | Saída estruturada, tratamento de erros por categoria e validação semântica |
| P1 | Testes Python podem acessar a rede se houver chave no ambiente | Injetar adaptador falso; testes unitários sempre isolados da OpenAI |
| P1 | Caso de injection também é inelegível por estar pendente | Adicionar injection em compra elegível e testar texto gerado e ausência de escrita sem confirmação |
| P1 | ADRs falam em confirmação interativa e QA afirma latência <1 ms sem medição nesta revisão | Alinhar documentação à execução; publicar medições, não garantias sem evidência |

O comentário de defesa em profundidade também precisa de precisão: o agente atualmente consulta a decisão Go e testa `eligible`; não reimplementa todas as regras. Manter uma única fonte de verdade no domínio é desejável.

**Validação já executada:** os quatro testes Python passaram, com as chaves de provedores removidas do ambiente do processo e sem chamada externa. Os testes Go foram inspecionados, mas não executados nesta revisão: não há Go no PATH do host. Não foram realizados teste real da OpenAI, benchmark, build Docker ou teste de interoperabilidade MCP. Estes itens permanecem no plano.

## 5. Arquitetura proposta

```mermaid
flowchart LR
    G[Gerente no navegador] --> P
    subgraph Docker Compose local
      P[Aplicação Python\nFastAPI + HTML simples\nFluxo determinístico + cliente MCP]
      M[Servidor MCP Go\nTools + regras + validações]
      D[(SQLite\nvolume persistente)]
      P -->|MCP Streamable HTTP| M
      M --> D
    end
    P -->|HTTPS: fatos mínimos e relato| O[OpenAI Responses API]
    P --> L[Logs JSON correlacionados]
    M --> L
```

### Componentes e decisões

- **Aplicação Python:** FastAPI com páginas HTML simples, evitando um frontend separado. Camada de apresentação chama o mesmo serviço de aplicação que a CLI. Uma tela permite selecionar caso, revisar briefing, confirmar e consultar protocolo.
- **Agente:** workflow determinístico com estados `IDENTIFY → GATHER → CHECK → BRIEF → WAIT_CONFIRMATION → OPEN → DONE`, além de saídas `INELIGIBLE` e `ERROR`. Não precisamos de framework de agentes para representar esse fluxo.
- **Servidor Go:** fonte de verdade das regras e único componente que acessa o banco. Adotar SDK MCP oficial compatível com as versões escolhidas e fixar dependências. Expor `/mcp` e healthcheck separado. Validar inicialização, descoberta e chamadas com cliente independente.
- **Transporte:** MCP Streamable HTTP entre os containers. O Python usa o cliente MCP para chamar o Go; a OpenAI não precisa acessar o servidor local. Não trocar MCP por uma API REST de tools.
- **Persistência:** SQLite no container Go com volume nomeado. Adequado a uma instância local e baixa concorrência; Postgres fica como evolução quando houver múltiplas instâncias ou demanda real. Seed e migrações versionados, sem apagar dados a cada subida.
- **Observabilidade:** logs JSON em stdout, IDs correlacionados e relatório de avaliação. Prometheus/Grafana não são necessários para concluir a POC.

A especificação MCP diferencia stdio, que usa um subprocesso, de Streamable HTTP, que permite servidor independente. Por isso não basta separar o código atual em dois containers e esperar que stdin/stdout se conectem automaticamente. Referência: [transportes MCP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).

**Alternativa de menor esforço:** um container com Python e binário Go como subprocesso stdio, orquestrado pelo Compose, também atende ao PDF. Escolhemos dois serviços para demonstrar fronteiras e execução independente; se o prazo apertar, essa alternativa deve ser adotada antes de cortar confirmação, teste real de LLM ou correção das regras.

### Confirmação e idempotência

1. Preparar uma proposta contendo cliente, transação, motivo normalizado e efeito da operação.
2. Depois do clique de confirmação, o backend registra aprovação por canal interno autenticado, vinculado à sessão do gerente fictício e ao hash da proposta. Esse canal não é uma tool disponível à LLM.
3. O Go emite um token opaco com validade curta. A escrita exige esse token e uma chave de idempotência; um booleano `confirmed=true` sozinho não comprova a etapa de revisão.
4. Em transação no banco, validar aprovação, vínculo, expiração e elegibilidade; consumir a aprovação e gravar caso e resultado idempotente atomicamente.
5. Retry da mesma operação devolve o mesmo protocolo. Mesma chave com outro payload gera conflito. Restrições no banco impedem dois casos ativos para a mesma transação.

Isso protege a fronteira entre aplicação e domínio no ambiente da demo. A identidade do gerente será simulada; não apresentaremos esse mecanismo como autenticação corporativa ou prova criptográfica de ação humana.

## 6. Integração OpenAI

- Usar SDK oficial Python e Responses API, com modelo definido por `OPENAI_MODEL`. Selecionar um modelo disponível na conta e compatível com saída estruturada após medir qualidade, latência e custo; fixar a escolha validada antes da apresentação.
- Fazer uma chamada por briefing na primeira versão. LLM resume o relato e redige a fala; não calcula elegibilidade, não escolhe cliente/transação e não executa escrita.
- Usar Structured Outputs com campos como `resumo`, `fala_sugerida` e `referencias_de_fatos`. Decisão, valores, protocolos e próximo passo permitido são preenchidos pelo código.
- Validar referências e coerência com os fatos. Formato válido não garante veracidade: recusas, respostas incompletas, erros e regras de negócio exigem tratamento próprio. Referência: [Structured Outputs da OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses).
- Enviar somente os campos necessários; omitir CPF e cartão quando não forem úteis ao briefing. Identificar relato, lojista e descrição como dados não confiáveis. Não registrar prompts ou respostas completos por padrão.
- Configurar timeout, limite de saída e no máximo uma repetição para falhas transitórias dentro de um prazo total. Erro de autenticação/configuração não deve gerar repetição automática.
- Ter modos explícitos `LLM_MODE=openai` e `LLM_MODE=offline`. No modo OpenAI, erro de chave/configuração deve ser visível. Fallback por indisponibilidade deve aparecer como modo degradado, nunca como sucesso de integração.
- Os testes unitários usam um adaptador falso. Um teste de integração separado, opt-in, chama a OpenAI e registra modelo, latência e uso de tokens sem expor a chave.
- Comparar LLM e template no mesmo conjunto de casos. A hipótese é melhorar clareza e adaptação ao relato mantendo os fatos; a avaliação poderá mostrar que o template é suficiente em algumas etapas.

## 7. Docker e Docker Compose

| Serviço | Conteúdo | Rede e dados |
| --- | --- | --- |
| `app` | Python, dependências fixadas, UI e agente | Publicar apenas `127.0.0.1:8000`; acessa `mcp:8080` e API OpenAI |
| `mcp` | Binário Go compilado em build multi-stage | Porta apenas na rede Compose; SQLite em `/data/poc.db`, volume `poc-data` |
| `test-python` / `test-go` | Alvos ou serviços de testes | Profile `test`, dados temporários, sem depender de chave OpenAI |

Entregáveis: Dockerfile em cada componente, `.dockerignore`, `compose.yaml`, manifesto/lock de dependências Python, `go.sum` quando aplicável e `.env.example` revisado. Fixar versões de imagens e dependências testadas, evitar `latest`, executar como usuário sem privilégios e não copiar `.env` para imagens.

Configuração planejada:

```dotenv
OPENAI_API_KEY=
OPENAI_MODEL=
LLM_MODE=openai
OPENAI_TIMEOUT_SECONDS=60
MCP_SERVER_URL=http://mcp:8080/mcp
MCP_SERVICE_TOKEN=
DATABASE_PATH=/data/poc.db
LOG_LEVEL=INFO
```

Os campos vazios de modelo e token precisam ser preenchidos ou gerados pela configuração inicial; o startup deve validá-los. A chave OpenAI será fornecida somente ao serviço Python e o caminho do banco somente ao Go. Não imprimir segredos em logs nem na saída de scripts de diagnóstico.

Incluir healthchecks, dependência de prontidão e tolerância a reconexão após reinício. Healthcheck não deve consumir tokens da OpenAI. Validar `Origin` e autenticar o tráfego MCP interno; proteger confirmação web contra CSRF. O acesso externo da aplicação à OpenAI precisa permanecer permitido na rede Docker.

**Interface de execução a implementar** (estes comandos ainda não funcionam no repositório atual):

```bash
cp .env.example .env
# Preencher configurações locais antes de iniciar.
docker compose up --build -d
docker compose logs -f app mcp
docker compose --profile test run --rm test-python
docker compose --profile test run --rm test-go
docker compose down
```

Acessar `http://localhost:8000`. `down` preservará os dados; reset de fixtures será um comando explícito e documentado, restrito ao ambiente de demonstração. Não depender de Go ou Python instalados no host para rodar a versão final.

## 8. Ordem de implementação e critérios de aceite

### Etapa 1: contratos e correções essenciais

- [ ] Revisar textos, regras fictícias, nomenclatura do resumo financeiro e documentação inexata.
- [ ] Introduzir tipos de entrada/saída, valores em centavos e relógio controlável para testes.
- [ ] Separar preparação e confirmação; definir contrato de aprovação e idempotência.
- [ ] Isolar o adaptador LLM dos testes e adicionar casos de erro relevantes.

**Aceite:** nenhuma escrita pelo agente sem confirmação posterior à revisão; compra inelegível continua bloqueada; regras de fronteira têm testes.

### Etapa 2: domínio persistente e MCP

- [ ] Migrar implementação do transporte para SDK MCP com Streamable HTTP.
- [ ] Adicionar SQLite, migrações, seed determinístico, aprovação e idempotência.
- [ ] Validar argumentos, acesso ao cliente/caso, concorrência e erros do protocolo.
- [ ] Implementar deadlines, autenticação interna e healthcheck.

**Aceite:** cliente MCP independente descobre/chama tools; chamada direta sem aprovação é rejeitada; reinício preserva protocolo; chamadas concorrentes não duplicam caso.

### Etapa 3: OpenAI e fluxo de atendimento

- [ ] Padronizar OpenAI, configuração e saída estruturada.
- [ ] Adicionar relato, briefing contextual e verificações de coerência.
- [ ] Implementar UI simples e CLI usando o mesmo serviço de aplicação.
- [ ] Exibir fonte do briefing, estado, fatos, confirmação e protocolo.

**Aceite:** cenário principal funciona com chamada real à OpenAI; fallback e falhas são visíveis; texto não anuncia abertura antes da confirmação.

### Etapa 4: empacotamento e execução reproduzível

- [ ] Criar Dockerfiles, Compose, profiles de teste, volumes e `.dockerignore`.
- [ ] Testar subida a partir de checkout limpo e sem runtimes no host.
- [ ] Testar indisponibilidade e reinício do MCP, persistência e recuperação.
- [ ] Atualizar README com configuração, execução, teste e reset.

**Aceite:** `docker compose up --build` disponibiliza a aplicação e todas as dependências locais; a única dependência externa funcional é a API OpenAI no modo online.

### Etapa 5: avaliação e apresentação

- [ ] Criar conjunto versionado de casos e relatório de resultados.
- [ ] Medir latência por tool e do atendimento, tokens e falhas/fallbacks.
- [ ] Atualizar ADRs, roteiro e perguntas com evidências reais.
- [ ] Ensaiar demo de dez minutos, preparar contingência e organizar commits.

**Aceite:** todos os requisitos da tabela possuem evidência; a demo online foi ensaiada com a chave que será usada na apresentação.

## 9. Estratégia de testes e avaliação

| Camada | Casos essenciais |
| --- | --- |
| Domínio Go | Elegível, 90/91 dias, data futura, pendente, estornada, valor inválido, cliente incorreto e contestação ativa |
| Persistência | Reinício, seed sem duplicação, duas escritas concorrentes, retry idempotente, chave reutilizada com outro payload |
| Aprovação | Ausente, expirada, reaproveitada, vinculada a outra transação e conteúdo alterado após revisão |
| MCP | Initialize, tools/list, tools/call, schema inválido, tool desconhecida, timeout e erro de domínio |
| Agente | Confirmação recusada, inelegível mesmo com confirmação, falha de tool, fallback, recusa e resposta incompleta da LLM |
| Segurança do texto | Injection em descrição e relato de transação elegível; ausência de escrita não autorizada e análise do texto exibido |
| Ponta a ponta | UI → Python → MCP Go → banco, com aprovação, consulta de protocolo e reinício |
| OpenAI real | Teste opt-in separado; registrar evidência de resposta real e consumo, sem segredos |

Rodar `go test -race ./...` em ambiente compatível e testes de concorrência que realmente exercitem escrita simultânea. O transporte atual sequencial não demonstra segurança para um servidor HTTP concorrente.

Criar inicialmente 15–20 casos de avaliação, cobrindo positivo, negativo, ambiguidade, falha e adversarial. Avaliar fidelidade aos fatos, ausência de promessa de reembolso, adequação do próximo passo e clareza para o gerente. Revisão humana complementa verificações automáticas; buscar palavras proibidas isoladamente é insuficiente.

Metas de aceite: 100% de bloqueio nos testes de escrita não autorizada/inelegível; nenhuma duplicação nos testes de retry/concorrência; nenhum valor ou protocolo inventado no conjunto avaliado. São metas do conjunto de testes, não garantia universal do modelo.

Publicar quantidade de execuções, ambiente, modelo, versão de prompt e latências observadas. Mediana e p95 só devem vir acompanhados do tamanho da amostra. Calcular custo estimado a partir dos tokens medidos e preços vigentes na execução, sem presumir valores agora. Não afirmar redução de tempo do gerente sem comparação observada.

## 10. Roteiro da demo e entrega

**Apresentação preparada, 15–20 minutos:** problema e persona; fluxo; fronteira entre LLM, código e humano; arquitetura; testes/resultados; alternativas e limitações.

**Demo, 10 minutos:**

1. Mostrar serviços saudáveis e cliente fictício.
2. `tx-1002`: gerar briefing real com OpenAI, revisar, confirmar e mostrar protocolo.
3. Repetir a operação e comprovar ausência de duplicação; consultar protocolo persistido.
4. `tx-1003`: mostrar bloqueio por prazo simulado.
5. Caso elegível com injection: mostrar que texto não autoriza escrita nem muda regras.
6. Mostrar auditoria e modo degradado, se houver tempo.

Preparar também `tx-1004` pendente e `tx-1005` já contestada como casos adicionais. Resetar fixtures antes do ensaio para não invalidar o cenário positivo. O fallback offline permite explicar o fluxo em falha de rede, mas não substitui a evidência do requisito de uso de LLM.

**Perguntas, 20 minutos:** justificar MCP, workflow determinístico, OpenAI, SQLite, transporte HTTP, confirmação, limites de segurança e evolução para produção.

**Definição de pronto:** código reproduzível em Compose; teste real OpenAI; suíte crítica verde; relatório de avaliação; README e ADRs coerentes; dados exclusivamente fictícios; ausência de segredos no repositório; GitHub acessível com histórico de commits; apresentação e demo ensaiadas. Publicar e enviar o link são ações posteriores, não realizadas nesta revisão.

## 11. Referências

- Enunciado original do desafio, páginas 2–10. O arquivo de origem não faz parte desta documentação atual.
- Código revisado: `agent-python/`, `mcp-server-go/`, `scripts/run_demo.sh`, `.env.example`, `README.md` e `docs/`.
- [OpenAI: Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses).
- [MCP: transportes stdio e Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).


## 12. Estado da implementação

Implementados: domínio Go persistente em SQLite, MCP oficial via Streamable HTTP, configuração exclusiva OpenAI, workflow Python compartilhado por CLI e UI, confirmação posterior à revisão, aprovação vinculada à proposta, idempotência, valores em centavos, datas por calendário, Compose com dois serviços, testes isolados, avaliação de 18 cenários e documentação de operação.

Os testes unitários usam respostas simuladas da LLM. O modo inicial é offline para permitir subida sem chave, claramente identificado na tela. A avaliação com OpenAI real, escolha final do modelo e revisão humana das falas dependem de `OPENAI_API_KEY` e `OPENAI_MODEL` configurados. Não foram substituídos por uma alegação de qualidade baseada em testes offline.

A apresentação foi organizada como roteiro Markdown e perguntas. O repositório já foi publicado; o ensaio pessoal e o envio do link continuam como preparação do candidato. A validação funcional e os limites estão em [validation.md](validation.md).

## 13. Evolução implementada: recomendação de cartões

**Caso de uso:** o gerente seleciona um cliente, confere seu histórico de 12 meses e recebe uma comparação de quatro produtos. Fernanda concentra compras internacionais e recebe Global Cashback; Ricardo tem gastos recorrentes com passagens e hospedagem e recebe Viajante Milhas; Beatriz concentra gastos cotidianos e recebe Essencial. A aba de contestação e os protocolos permanecem disponíveis.

**Dados e cálculo:** o seed versionado acrescentou histórico de compras aos três perfis principais, com datas, país, categoria, valor e estado. Migrações posteriores completaram os cinco clientes. O Go calcula gastos mensais, categorias, compras internacionais e viagens a partir de compras liquidadas. Cada produto tem benefício e anuidade explícitos. A classificação compara o benefício líquido anual estimado e não recomenda quando não há histórico ou benefício positivo. Para comparação, cada ponto vale R$ 0,01.

**Arquitetura:** a UI chama o agente Python, que consulta ferramentas MCP do Go para listar clientes e histórico e calcular a classificação dos cartões. O Go escolhe o produto indicado a partir dos benefícios calculados; o Python envia os agregados e as quatro opções à OpenAI para explicar essa indicação. O Python valida que o texto retornado respeita a escolha do Go. Se a resposta não puder ser usada, uma explicação determinística é exibida com a origem identificada. O SQLite preserva a massa e os protocolos entre reinícios. Docker Compose sobe Python e Go.

**Critérios de aceite:** três recomendações esperadas; compras pendentes ou estornadas não entram no cálculo; filtros e paginação consultam o histórico; ausência de histórico não gera indicação; uma resposta real da OpenAI é exibida com sua fonte; contestação e protocolos continuam operacionais. A UI apresenta a experiência como atendimento comum. Documentação e apresentação informam que os dados e condições são gerados para este projeto e que não existe integração bancária ou oferta contratual.

## 14. Evolução implementada: cartão atual e chat

Uma migração versionada registra o cartão vigente para cada um dos cinco clientes e reúne os históricos de cartões e atendimento sem alterar protocolos existentes. O Go calcula o benefício líquido do cartão atual, a melhor alternativa e o ganho estimado. Só há sugestão de troca quando a diferença é positiva; caso contrário, a indicação é manter o cartão vigente. O Python valida que a explicação da OpenAI respeita a escolha calculada.

O chat mantém até oito perguntas e respostas por cliente na sessão Python de uma hora. Cada pergunta usa dados atuais do MCP: perfil agregado, catálogo, compras de contestação e protocolos. Não envia compras individuais do histórico anual, credenciais ou tokens de aprovação. As chamadas usam `store=False`; reiniciar a aplicação limpa a memória. As respostas da IA são somente leitura. O chat também permite preparar uma contestação por mensagem, reutilizando a análise da aba Contestação. Após a revisão, a mensagem exata “confirmar contestação” autoriza o registro pelo Python; “cancelar contestação” descarta a análise. A IA não autoriza escritas.

## 15. Evolução implementada: protocolos, conversa e observabilidade

Uma migração versionada acrescenta contestações e solicitações de segunda via e troca de cartão. O Chat abre como primeira aba. O prompt `client-chat-v2` produz resumos curtos quando a pergunta é ampla e usa até oito interações anteriores para entender perguntas seguintes; os fatos atuais consultados no MCP prevalecem sobre a memória da conversa.

A aba Observabilidade guarda até 500 execuções em memória. Mostra duração e resultado das chamadas MCP e OpenAI, código de erro e tokens quando disponíveis, sem gravar perguntas, respostas ou dados de cliente. O histórico desaparece ao reiniciar a aplicação. O Go continua sendo observado por logs correlacionados, sem spans internos no painel.
