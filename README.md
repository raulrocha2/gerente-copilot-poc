# Gerente Copilot — recomendação de cartões e atendimento assistido

Repositório: `gerente-copilot-poc`.

Copiloto que permite perguntas contextualizadas por cliente na aba inicial de Chat. Também compara o cartão atual com alternativas a partir do histórico de compras, explica se vale trocar e apoia a contestação de compras: reúne fatos, verifica regras e só registra a solicitação após revisão e confirmação.

**Os dados, produtos e condições comerciais são gerados para esta demonstração. Não há conexão com sistemas bancários, contratação de cartão, decisão de crédito ou estorno real.** A interface usa linguagem de atendimento; esta documentação registra a origem dos dados e as premissas do cálculo.

## Executar localmente

Pré-requisitos: Docker com Compose. Python 3 é usado somente pelo pequeno script de configuração; os runtimes da aplicação estão nas imagens.

```bash
python3 scripts/setup_env.py
docker compose up --build -d --wait
```

Abra **http://localhost:8000**. O setup cria `.env` com dois tokens internos distintos, preserva valores existentes e não imprime segredos. O primeiro uso inicia em `LLM_MODE=offline`, identificado na tela, para validar a infraestrutura sem credenciais.

Também é possível configurar `.env` manualmente a partir de `.env.example`, preenchendo os dois tokens internos com valores aleatórios distintos de ao menos 32 caracteres. Isso elimina a necessidade de Python no host.

### Usar a OpenAI de verdade

Edite apenas no seu `.env` local:

```dotenv
LLM_MODE=openai
OPENAI_API_KEY=sua_chave_local
OPENAI_MODEL=modelo_disponivel_na_sua_conta
OPENAI_TIMEOUT_SECONDS=60
```

Escolha um modelo que suporte Responses API e Structured Outputs. Em seguida:

```bash
docker compose up -d --force-recreate app
```

O modo online exige chave e modelo não vazios. Credenciais ou modelo inválidos produzem erro visível, sem fingir sucesso. Timeout, indisponibilidade ou resposta rejeitada podem produzir `template-fallback`, com aviso na interface. A chave é fornecida somente ao container Python; não é enviada ao navegador nem copiada para as imagens.

**Uma chamada real à OpenAI foi validada em 18/12/2026 com `gpt-6.1-terra`; a avaliação completa de qualidade continua pendente.** A demo do case deve incluir uma resposta com fonte `openai`; offline/fallback são contingência.

## Indicação de cartões pelo chat

1. Na aba **Chat**, selecione Fernanda Lima e pergunte: “Qual é o cartão atual e por que o Global Cashback é indicado?” A resposta relaciona o cartão **Essencial**, os gastos internacionais e o ganho líquido estimado.
2. Selecione Ricardo Nogueira e pergunte: “Qual cartão você indica para o Ricardo e como as viagens entram no cálculo?” O cartão atual é **Cotidiano Cashback** e a indicação é **Viajante Milhas**.
3. Selecione Beatriz Oliveira e pergunte: “Vale trocar o cartão da Beatriz?” A indicação é **manter o Essencial**, pois nenhuma troca apresenta ganho líquido estimado.
4. Peça no chat a comparação de retorno, anuidade e benefício líquido estimado entre os cartões para entender a indicação.

O Go calcula os agregados e a ordem dos produtos apenas com compras liquidadas. Benefício líquido = cashback + valor de referência dos pontos − anuidade. A referência adotada é de **R$ 0,01 por ponto**; não inclui impostos, câmbio ou condições externas. A OpenAI recebe o cartão atual, o perfil agregado, os quatro produtos e a comparação calculada, e explica a indicação de manter ou trocar. O Python valida que a resposta coincide com a escolha calculada no Go; se for inválida ou indisponível, mostra uma explicação determinística identificada. A recomendação não abre proposta nem determina elegibilidade de crédito.

## Chat por cliente

O **Chat é a primeira aba e abre por padrão**. Selecione um dos cinco clientes e pergunte, por exemplo, “Qual é o cartão atual e por que valeria trocar?”, “Quais contestações estão abertas?” ou “A segunda via já foi emitida?”. O Python consulta dados atualizados no MCP para cada resposta: perfil agregado e cartões, compras disponíveis para contestação e protocolos de contestação, segunda via e troca de cartão. As compras individuais do histórico anual não são enviadas à OpenAI. Uma solicitação de troca ou segunda via em aberto não significa que o cartão foi alterado ou emitido.

A conversa guarda as últimas oito perguntas e respostas por cliente durante a sessão de uma hora. A memória fica apenas no processo Python e se perde ao reiniciar a aplicação. As chamadas usam `store=False`. O botão **Limpar conversa** apaga o histórico daquele cliente na sessão atual. Em modo offline ou falha da OpenAI, o chat mostra o erro e não acrescenta uma resposta à memória. A IA não registra solicitações nem altera cartões. O gerente pode solicitar a análise de contestação por mensagem e registrar a solicitação após revisão e confirmação textual explícita.

O prompt `client-chat-v8` responde primeiro ao assunto perguntado: perguntas sobre perfil de compras e gastos não antecipam a indicação de cartão. O gerente pode pedir a comparação em uma pergunta seguinte. Pedidos amplos de resumo recebem uma visão curta, e a conversa anterior ajuda a resolver referências como “esse cartão”; os fatos atualizados do MCP continuam prevalecendo.

## Observabilidade

A aba **Observabilidade** mostra as execuções de chat, recomendação e contestação. É possível filtrar por fluxo e resultado e abrir o histórico de uma execução em um modal, com a duração de cada chamada MCP e OpenAI, o modelo, o código de erro e os tokens informados pela API. A confirmação de contestação aparece como execução separada. O ID da execução permite correlacionar as etapas com os logs do Go.

O painel guarda até 500 execuções em memória e limpa o histórico ao reiniciar o container da aplicação. Ele não grava perguntas, prompts, respostas, dados de clientes ou argumentos das ferramentas. Tokens não informados aparecem como indisponíveis. A coleta não altera o resultado do atendimento.

## Contestação e protocolos

1. Na aba **Chat**, selecione Mariana Costa e digite: “Quero contestar a compra `tx-1002` por possível cobrança duplicada”.
2. Confira cliente, compra, valor, motivo, regras e sugestão de fala apresentados na conversa. Nenhum caso foi aberto nessa etapa.
3. Após revisar, digite **“confirmar contestação”** para registrar. Use **“cancelar contestação”** para descartar a análise sem abrir protocolo.
4. Abra a aba **Protocolos** para ver contestações, pedidos de segunda via e solicitações de troca. A tabela mostra protocolo, cliente, tipo, referência, descrição, status e data de criação. Filtre por cliente, tipo, status ou texto e use **Atualizar lista** para buscar os dados novamente. O filtro inicial **Em aberto** inclui solicitações abertas e em análise. Repetir a confirmação da mesma proposta retorna o mesmo caso.
5. Teste `tx-1003` (prazo), `tx-1004` (pendente), `tx-1005` (já contestada), `tx-1006` (injection em compra elegível) e `tx-1007` (estornada).

As compras elegíveis deixam de ser elegíveis depois de uma contestação ativa. As migrações versionadas acrescentam dez contestações e dados de atendimento para os cinco clientes. A massa inicial atual mantém pedidos de segunda via para Mariana, Carlos e Ricardo, e somente Beatriz começa com pedido de troca de cartão. Os registros são criados uma única vez, com datas relativas à migração; reiniciar containers preserva dados e datas.

A CLI usa o mesmo serviço de aplicação e pede confirmação **após** imprimir o contexto:

```bash
docker compose exec app python agent.py --transaction tx-1002
```

## Arquitetura

```mermaid
flowchart LR
    G[Gerente no navegador] --> A[Python: FastAPI e workflow]
    A -->|MCP Streamable HTTP| M[Go: SDK MCP e regras]
    A -->|HTTPS| O[OpenAI Responses API]
    M --> D[(SQLite em volume)]
    A -->|Após confirmação: canal interno autenticado| M
```

- **Python:** workflow determinístico, UI HTML/CSS/JS, cliente MCP oficial, validação de configuração, sessões locais, CSRF e adaptador OpenAI.
- **Go:** SDK MCP oficial, doze tools, valores em centavos, dias corridos no fuso de São Paulo, regras de domínio, transações SQLite e schema versionado.
- **Escrita:** token de aprovação com validade de cinco minutos, vinculado ao conteúdo, sessão e chave idempotente. Aprovação, idempotência e casos são persistidos. O banco impede dois casos ativos para a mesma compra.
- **LLM:** uma chamada por briefing, no máximo uma repetição transitória dentro do prazo total. Na recomendação, recebe agregados de compras e o catálogo calculado, sem nome do cliente ou compras individuais; na contestação, recebe apenas os fatos necessários à fala. Não recebe tools ou credenciais internas. Fatos numéricos e próximos passos de ação vêm do código.
- **Rede:** apenas a UI é publicada, em `127.0.0.1:8000`; MCP fica na rede interna. A aplicação tem uma rede adicional para acessar OpenAI. Containers executam sem privilégios e com healthchecks.

Tools de contestação: `get_client_profile`, `get_recent_transactions`, `get_transaction_summary`, `check_dispute_eligibility`, `open_dispute_case`, `get_case_status` e `list_dispute_cases`. A consulta `list_customer_protocols` reúne contestações, pedidos de segunda via e solicitações de troca para a interface e o chat. Tools de recomendação: `list_card_clients`, `list_card_spend_events`, `get_card_spending_profile` e `rank_card_recommendations`. O resumo de contestação representa as transações disponíveis, não uma fatura.

A aprovação é uma rota interna com credencial diferente da credencial MCP. Não é uma tool oferecida à LLM. A identidade do gerente é simulada: não equivale a autenticação corporativa ou a uma prova criptográfica de consentimento humano.

## Testes e avaliação

```bash
# Testes isolados, sem chamada OpenAI:
docker compose --profile test run --build --rm test-go
docker compose --profile test run --build --rm test-python

# Teste ponta a ponta + 18 cenários + reinício de app/MCP:
./scripts/test_e2e.sh
```

O E2E usa um projeto Compose isolado, porta 18000 e volume próprio. Ao terminar, remove apenas os containers e volumes desse teste. Relatórios são salvos em `output/`. Não execute duas instâncias desse script simultaneamente.

Para avaliar OpenAI com dados novos, inicie uma instância separada e execute a avaliação antes de registrar casos. O comando a seguir faz chamadas cobradas à API e exige configuração online:

```bash
mkdir -p output
docker compose exec -T app python evaluate.py --live-openai > output/evaluation-openai.json
```

O dataset presume fixtures sem novas contestações. O relatório compara as respostas com o template, registra tokens e latência e deixa revisão semântica humana pendente. Uma resposta em fallback conta como falha na avaliação online. Não confundir 18 cenários offline aprovados com avaliação da qualidade de uma LLM real.

## Operação e reset

```bash
docker compose ps
docker compose logs -f app mcp
docker compose down
```

`down` preserva o banco. Para **apagar somente os dados fictícios desta demo** e recriar as fixtures, execute explicitamente:

```bash
docker compose down -v
docker compose up -d --wait
```

Propostas em revisão e sessões ficam em memória na aplicação (15 minutos e uma hora, respectivamente). Reiniciar a aplicação invalida essas telas: recarregue e prepare novamente. Casos já gravados continuam consultáveis pelo protocolo. Logs contêm eventos, IDs e métricas, não prompts completos, tokens de aprovação ou chaves.

## Documentação

- [Plano e rastreabilidade dos requisitos](docs/plano-poc.md)
- [Decisões e limitações](docs/decisions.md)
- [Relatório de validação](docs/validation.md)
- [Plano e limites da observabilidade](docs/plano-observabilidade.md)

O uso de assistentes de IA no desenvolvimento está declarado conforme permitido pelo enunciado. O repositório já foi publicado no GitHub; os scripts locais não fazem publicação nem envio do link da apresentação.

## Limites de atendimento

A API permite até quatro análises simultâneas por processo e dez solicitações de análise por sessão a cada minuto, contando chat, recomendação e preparação de contestação. Ao atingir o limite, retorna HTTP 429. O contexto do chat inclui no máximo vinte protocolos, priorizando os ativos, e informa à IA quando a lista é parcial. As consultas de protocolos aceitam paginação.

Uma aprovação expirada pode ser renovada na confirmação somente depois de o domínio verificar que aquela tentativa não corresponde a uma operação já concluída. Falhas com resultado de escrita incerto preservam o token para a consulta idempotente. O painel distingue o ID da execução do ID da operação de confirmação.

## Contestação dentro do chat

Digite, por exemplo: “Quero contestar uma compra”. O chat pede a compra e o motivo que faltarem e esclarece referências ambíguas. Você também pode informar tudo em uma mensagem: “Quero contestar a compra tx-3001 porque não reconheço a cobrança”.

Com os dados completos, o sistema consulta o MCP, verifica elegibilidade e apresenta fatos, resumo e fala sugerida na conversa. Para registrar após a revisão, digite **confirmar contestação**. Para descartar, digite **cancelar contestação**. O protocolo retornado pelo MCP aparece na conversa e a lista de protocolos é atualizada.

A IA extrai a compra e o motivo e solicita apenas a análise; não autoriza registros. O Python reconhece a confirmação textual exata e executa a operação de confirmação com validações, autorização e idempotência. Um “sim” isolado não registra a solicitação.

A análise pendente fica separada por cliente e sessão no Python por quinze minutos. Recarregar a página preserva a conversa durante a sessão; limpar a conversa, cancelar, expirar a sessão ou reiniciar a aplicação descarta a análise. Protocolos já registrados permanecem no banco. A memória contém até oito interações; chamadas à OpenAI usam `store=False`.

O contexto do chat inclui a elegibilidade atual de cada compra disponível, consultada no MCP a cada pergunta. A IA distingue compras elegíveis de compras bloqueadas, sem inferir elegibilidade pela lista de protocolos. O contexto é restrito ao cliente selecionado.

## Solicitação de troca de cartão pelo chat

O gerente pode pedir, por exemplo, “Quero solicitar a troca para o Global Cashback”. O chat prepara uma revisão com cartão atual, destino e anuidade. A mensagem exata **“confirmar troca de cartão”** registra um protocolo de solicitação no MCP; **“cancelar troca de cartão”** descarta a revisão. A abertura do protocolo não altera o cartão atual nem aprova a troca. A revisão é vinculada ao cliente e à sessão por quinze minutos. A aprovação interna vincula o destino e a operação; a escrita é idempotente. A lista de protocolos é atualizada após o registro. Se já houver pedido ativo para o mesmo cartão de destino, o chat mostra o protocolo existente e não abre outro.

## Segunda via pelo chat

O gerente pode pedir “Quero solicitar uma segunda via; o cartão foi danificado”. Com o motivo informado, o chat mostra o cartão atual e o relato para revisão. Somente a mensagem exata **“confirmar segunda via”** registra o pedido; **“cancelar segunda via”** o descarta. A emissão não é automática. O MCP exige aprovação vinculada ao cliente e ao motivo, preserva idempotência e impede outro pedido ativo de segunda via para o mesmo cliente.

A migração 5 deixa Fernanda e Beatriz sem o pedido inicial de segunda via, permitindo demonstrar a abertura do protocolo. Ricardo mantém o pedido `req-4001` para consulta. A migração remove apenas as duas linhas iniciais com identificadores e descrições esperados; protocolos registrados depois continuam no banco.

As migrações 6 e 7 removem apenas os pedidos iniciais de troca de Fernanda, Mariana, Carlos e Ricardo, conferindo identificador, cliente, status, cartões, descrição e ausência de operação de escrita vinculada. Beatriz mantém `req-5002` para demonstrar um pedido em análise. Os outros quatro clientes podem abrir pedidos de troca pelo chat. Reiniciar os containers não limpa o volume; pedidos novos permanecem registrados.
