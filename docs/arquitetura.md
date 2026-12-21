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
- **Tela inicial:** abre na aba Chat. Recomendação, Contestação, Protocolos e Observabilidade são abas independentes.
- **Agente Python:** segue fluxos programados para escolher quais ferramentas MCP chamar. Reúne os resultados e seleciona o contexto enviado à OpenAI. A OpenAI não escolhe nem chama ferramentas MCP diretamente.
- **Servidor MCP em Go:** consulta o banco, aplica as regras de contestação, calcula o benefício estimado dos cartões e reúne protocolos de contestação e solicitações de cartão. O banco SQLite persiste clientes, compras e protocolos.
- **OpenAI:** redige a explicação da recomendação, respostas do chat e sugestões de fala a partir do contexto fornecido pelo Python. Não acessa diretamente o MCP nem o banco.
- **Observabilidade local:** o Python registra a duração da requisição, de cada chamada MCP e da OpenAI, o resultado e os tokens informados pela API. A aba mostra apenas metadados e consulta esse histórico por endpoints de leitura. O Go não emite spans internos; seus logs são correlacionados pelo ID da execução. Reiniciar a aplicação apaga esse histórico.

## O que significa “resultado para revisão”

É a resposta que a API Python devolve à interface para o gerente ler. Não é um serviço separado nem implica uma alteração automática nos dados.

- **Recomendação:** mostra o cartão atual, o cartão indicado, o ganho estimado calculado no Go e a explicação da IA. Nenhum cartão é trocado.
- **Chat:** mostra a resposta da IA na conversa. A cada pergunta, o Python consulta dados atuais no MCP, inclusive protocolos de contestação, segunda via e troca, e inclui até oito interações anteriores da sessão. O prompt orienta resumos breves e respostas de acompanhamento, sempre priorizando os dados atuais.
- **Contestação:** mostra os fatos da compra, a elegibilidade calculada no Go e a sugestão de fala. O protocolo só é registrado após revisão e confirmação explícitas do gerente; nesse momento, o Python obtém uma aprovação no endpoint interno e chama a ferramenta MCP de abertura do caso.

Assim, a seta final do diagrama representa `agente Python → API web Python → navegador`: dados estruturados e texto seguem para exibição e revisão pelo gerente.
