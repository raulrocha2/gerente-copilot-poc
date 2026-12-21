# Decisões de arquitetura

## ADR 1: contestação como apoio ao gerente

O cenário combina consulta a dados, contexto de atendimento, regras objetivas e escrita supervisionada. O sistema abre uma solicitação fictícia de análise; não decide fraude nem concede reembolso. Prazo de 90 dias, liquidação e demais condições são regras da POC, não políticas reais do banco.

## ADR 2: Go e Python separados por MCP oficial

O servidor usa `github.com/modelcontextprotocol/go-sdk` e o agente usa o SDK MCP Python. Streamable HTTP conecta serviços independentes no Compose. Descoberta e chamadas são validadas por clientes de linguagens diferentes. A versão inicial implementava stdio manualmente; a migração reduz código próprio de protocolo e permite separar os containers.

Alternativa: Python e Go como subprocesso no mesmo container, com stdio. Seria suficiente para o case e exigiria menos infraestrutura. Escolhemos HTTP para demonstrar fronteiras de execução e persistência compartilhada, aceitando configuração e autenticação adicionais. As versões usadas estão fixadas em `go.mod`, `go.sum` e `requirements.txt`; não são uma afirmação de que sejam as versões mais recentes.

## ADR 3: workflow determinístico e LLM para linguagem

A ordem das consultas, a decisão de abrir caso e a confirmação são código. Elegibilidade tem uma única implementação no domínio Go, reexecutada na escrita. Python usa a decisão recebida; não duplica regras bancárias. Estados e eventos permitem explicar o fluxo sem framework de agentes ou múltiplos agentes.

OpenAI usa Responses API, schema Pydantic, limite de saída e prazo total. O modelo é configurado por ambiente. Saída estruturada não prova veracidade: referências e algumas afirmações inseguras são verificadas, mas a validação semântica é limitada e a sugestão requer revisão humana. Textos não confiáveis nunca conferem capacidade de escrita.

## ADR 4: confirmação na aplicação e autorização no domínio

A proposta fica no backend e está vinculada à sessão. Depois da confirmação com CSRF e verificação de origem, a aplicação chama uma rota interna com credencial separada. Go gera um token opaco de cinco minutos e persiste apenas seu hash, o hash da proposta, expiração e consumo.

A tool de escrita exige proposta exata, token e chave de idempotência. Em uma transação SQLite, revalida regras, consome aprovação e grava caso e resultado idempotente. Repetição exata retorna o mesmo protocolo mesmo depois do consumo; outra operação ou outro token com a mesma chave é recusado. Uma restrição única protege contra casos ativos duplicados.

Limite: a identidade do gerente é simulada e o backend é confiável. Quem comprometer ambas as credenciais internas poderá criar aprovações. O mecanismo demonstra separação de capacidades, não substitui identidade corporativa, autorização por carteira ou assinatura de consentimento.

## ADR 5: SQLite persistente e uma instância Go

SQLite atende a baixa concorrência de uma demo local. WAL, busy timeout, transações de escrita imediatas, uma conexão por processo e índice único simplificam consistência. Go usa valores inteiros em centavos e calcula dias corridos a partir da data em São Paulo. O driver SQLite usa CGO; a imagem multi-stage contém compilador apenas no build.

O seed inicial e as migrações versionadas são aplicados uma vez por versão. As migrações posteriores acrescentam cartões atuais, históricos de compras e protocolos sem apagar casos existentes. Não reescrever datas ou apagar casos no startup. Para escalar para várias instâncias, revisar pool, migrações, isolamento e estratégia de banco; Postgres seria uma alternativa natural. Não há política de expurgo automática nesta POC.

## ADR 6: interface pequena e local

FastAPI serve HTML/CSS/JS sem framework de frontend. Texto externo é exibido com `textContent`, sem HTML interpretado. Cookie HttpOnly/SameSite, origem exata e token CSRF protegem mutações pelo navegador. A porta é vinculada a loopback; o cookie usa HTTP local e não pretende representar uma implantação pública HTTPS.

Sessões e propostas pendentes estão na memória e expiram. Casos, aprovações e idempotência estão no banco. Reinício da aplicação perde a sessão, mas mantém o protocolo no domínio. Todos os gerentes da demo têm acesso aos clientes fictícios; vínculo cliente/transação não equivale a autorização por carteira.

## ADR 7: offline explícito e falhas visíveis

Offline é a configuração inicial porque a chave não faz parte do repositório. Em online, chave/modelo ausentes bloqueiam inicialização; erros de autenticação, permissão ou requisição OpenAI aparecem como falha de configuração. Na recomendação e na preparação de contestação, indisponibilidade, timeout, recusa ou resposta inválida podem gerar fallback identificado. No chat, a falha é exibida ao gerente sem acrescentar uma resposta à memória. O E2E e testes unitários não consomem API; a avaliação online é opt-in.

## ADR 8: observabilidade proporcional

Python e Go emitem JSON com eventos e métricas; ID da operação correlaciona consultas e escrita. Logs evitam conteúdo do relato, prompts e segredos. A aplicação Python também mantém até 500 execuções em memória para a aba Observabilidade: duração da requisição, chamadas MCP e OpenAI, estado, modelo e tokens quando disponíveis. O detalhe não grava perguntas, prompts, respostas nem dados do cliente. A coleta mede a ida e volta ao MCP no Python; não há spans internos do Go nem infraestrutura de traces distribuídos. Reiniciar a aplicação limpa o painel. Não há promessa de latência de produção.

## Evolução fora do escopo

Autenticação corporativa, autorização por carteira, TLS entre serviços, revisão de retenção, rotação de segredos, rate limiting, avaliação com atendentes reais, scan contínuo de dependências e infraestrutura de observabilidade distribuída. A avaliação de qualidade real da OpenAI depende da chave, escolha do modelo e revisão humana dos resultados.
