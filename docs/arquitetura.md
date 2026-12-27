# Arquitetura da aplicação

```mermaid
flowchart LR
    Gerente["Gerente<br/>Navegador"] -->|Requisições HTTP| Web

    subgraph Compose["Docker Compose"]
        subgraph Python["Container Python"]
            Web["Interface web e API"] --> Agent["Agente<br/>fluxos programados"]
            Web <--> Memory["Memória do chat<br/>por cliente e sessão"]
            Web <--> Telemetry["Execuções e etapas<br/>em memória, até 500"]
        end

        subgraph Go["Container Go"]
            MCP["Servidor MCP<br/>ferramentas e regras"] --> DB[("SQLite<br/>clientes, compras,<br/>cartões e protocolos")]
            Approval["Endpoint interno<br/>de aprovação"] --> DB
        end

        Agent -->|Ferramentas MCP via HTTP interno| MCP
        Agent -->|Solicita aprovação após confirmação| Approval
    end

    Agent -->|Contexto e pergunta| OpenAI["API OpenAI"]
    OpenAI -->|Texto gerado| Agent
    Agent -->|Dados e texto| Web
    Web -->|Resposta HTTP para exibição| Gerente
```

## Responsabilidades

- **Interface web e API Python:** recebem as ações do gerente, guardam a memória temporária do chat por sessão e apresentam os dados e textos retornados pelo agente.
- **Tela inicial:** abre na aba Chat, onde o gerente pede indicações de cartão e conduz contestações, trocas e pedidos de segunda via. Protocolos e Observabilidade são abas de consulta.
- **Agente Python:** segue fluxos programados para escolher quais ferramentas MCP chamar. Reúne os resultados e seleciona o contexto enviado à OpenAI. A OpenAI não escolhe nem chama ferramentas MCP diretamente.
- **Servidor MCP em Go:** consulta o banco, aplica as regras de contestação, calcula o benefício estimado dos cartões e reúne protocolos de contestação e solicitações de cartão. O banco SQLite persiste clientes, compras e protocolos.
- **OpenAI:** redige a explicação da recomendação, respostas do chat e sugestões de fala a partir do contexto fornecido pelo Python. Não acessa diretamente o MCP nem o banco.
- **Observabilidade local:** o Python registra a duração da requisição, de cada chamada MCP e da OpenAI, o resultado e os tokens informados pela API. A aba mostra apenas metadados e consulta esse histórico por endpoints de leitura. O Go não emite spans internos; seus logs são correlacionados pelo ID da execução. Reiniciar a aplicação apaga esse histórico.

## O que significa “resultado para revisão”

É a resposta que a API Python devolve à interface para o gerente ler. Não é um serviço separado nem implica uma alteração automática nos dados.

- **Indicação de cartão no Chat:** a resposta pode mostrar o cartão atual, o cartão indicado, o ganho estimado calculado no Go e a explicação da IA. Nenhum cartão é trocado automaticamente.
- **Chat:** mostra a resposta da IA na conversa. A cada pergunta, o Python consulta dados atuais no MCP, inclusive protocolos de contestação, segunda via e troca, e inclui até oito interações anteriores da sessão. O prompt orienta resumos breves, responde sobre gastos sem antecipar a indicação de cartão e usa perguntas de acompanhamento para aprofundar o assunto solicitado, sempre priorizando os dados atuais.
- **Contestação no Chat:** mostra os fatos da compra, a elegibilidade calculada no Go e a sugestão de fala. O protocolo só é registrado após revisão e confirmação textual explícitas do gerente; nesse momento, o Python obtém uma aprovação no endpoint interno e chama a ferramenta MCP de abertura do caso.

Assim, a seta final do diagrama representa `agente Python → API web Python → navegador`: dados estruturados e texto seguem para exibição e revisão pelo gerente.

## Contestação na conversa

A mensagem chega a `/api/chat/{client_id}/messages`. A IA identifica intenção de análise, compra e motivo a partir dos dados atuais do MCP e da conversa. Cada compra inclui `dispute_eligibility`, consultada por `check_dispute_eligibility` a cada pergunta; a IA não infere elegibilidade pela ausência de protocolos. Quando faltam dados ou há ambiguidade, pede esclarecimento. Uma saída estruturada `dispute_action=prepare` solicita `Agent.prepare`, a análise da compra sem escrita.

O Python exibe os fatos, a elegibilidade, o resumo e a fala sugerida. Somente a mensagem exata “confirmar contestação”, após uma análise elegível, chama `Agent.confirm`. A confirmação não depende de interpretação da IA. O estado fica no servidor por cliente e sessão, com trava por cliente, validade de quinze minutos e a mesma chave de idempotência nas tentativas. “cancelar contestação” e limpar a conversa descartam a análise. A OpenAI não recebe tokens de aprovação ou IDs de sessão. As etapas MCP e OpenAI aparecem na execução de Chat na observabilidade.

## Pedido de troca de cartão no chat

A IA identifica a intenção e o cartão de destino do catálogo; se o destino não estiver claro, pede esclarecimento ou usa a indicação calculada quando ela difere do cartão atual. O Python consulta o ranking atual pelo MCP e monta uma revisão temporária por cliente e sessão. Só a mensagem exata “confirmar troca de cartão” solicita uma aprovação interna específica para a troca e chama a ferramenta `open_card_change_request` no Go. O Go valida cliente e destino, verifica a aprovação vinculada e grava um protocolo com idempotência. O cartão atual não é alterado; o pedido fica em aberto para avaliação. Um pedido ativo para o mesmo destino é detectado no preparo e novamente dentro da transação de escrita no Go.

## Pedido de segunda via no chat

A IA identifica a intenção e o motivo relatado. O Python consulta o cartão atual e os protocolos pelo MCP, mostra a revisão e aguarda a mensagem exata “confirmar segunda via”. Uma rota interna de aprovação vincula cliente, motivo, sessão e operação. A ferramenta `open_card_reissue_request` grava um protocolo em aberto com idempotência; o Go verifica novamente se não existe pedido ativo. O registro não emite cartão. A migração 5 remove apenas dois protocolos iniciais de segunda via para oferecer clientes sem pedido ativo na apresentação.

As migrações 6 e 7 mantêm apenas o pedido inicial de troca de Beatriz. Elas removem os pedidos iniciais dos outros clientes somente quando identificador, cliente, status, cartões e descrição ainda correspondem à massa original e não há operação de escrita vinculada. Pedidos criados pelo chat e os demais protocolos persistem.
