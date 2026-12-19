# Apresentação e demo

## Fluxo principal: recomendação de cartões

1. Abrir a aba **Recomendação**. Explicar que o Go consolida 12 meses de compras liquidadas, distingue país da compra de categoria de viagem e calcula o retorno anual estimado de quatro cartões.
2. Selecionar **Fernanda Lima** com preferência **Cashback**. Conferir gasto internacional, gráfico mensal e compras filtradas por categoria. Esperado: **Global Cashback**.
3. Selecionar **Ricardo Nogueira** com preferência **Milhas**. Conferir passagens e hospedagens, inclusive nacionais. Esperado: **Viajante Milhas**.
4. Selecionar **Beatriz Oliveira** com preferência **Não pagar anuidade**. Esperado: **Essencial**. Alterar a preferência para demonstrar o impacto da escolha declarada.
5. Mostrar que a OpenAI explica a classificação feita pelo Go, com fonte `openai` quando a chamada é aceita. O texto não define produto, valor ou elegibilidade de crédito. O comparativo usa R$ 0,01 por ponto como premissa documentada.
6. Abrir **Contestação** e **Protocolos** como segundo exemplo de atendimento sobre a mesma arquitetura.

Os dados e produtos foram gerados para o projeto. A interface foi redigida como atendimento; a apresentação deve esclarecer verbalmente a origem dos dados e que não há integração bancária ou contratação.

## Apresentação preparada: 15–20 minutos

1. Problema e persona (2 min): o gerente precisa comparar benefícios de cartões com o padrão de consumo e a preferência do cliente.
2. Fluxo (3 min): selecionar cliente, conferir gastos por mês e categoria, comparar cartões e revisar a explicação da IA.
3. Arquitetura (4 min): Python/FastAPI, MCP Streamable HTTP, Go, SQLite e OpenAI. Mostrar as onze tools e a rota interna de aprovação usada na contestação.
4. Garantias e limites (4 min): regras simuladas em Go, confirmação vinculada ao conteúdo, idempotência, proteção de texto no navegador, sem decisão financeira pela LLM; identidade do gerente simulada e revisão semântica ainda necessária.
5. Evidências (3 min): suíte Go com race detector, testes Python, dataset de 18 casos, E2E e persistência. Usar números de `validation.md`; não apresentar avaliação offline como resultado de OpenAI.
6. Trade-offs e evolução (2 min): SQLite, sessão em memória, SDKs oficiais, rede local e diferenças para produção.

## Preparação antes da sessão

- Configurar `.env` com `LLM_MODE=openai`, chave própria e modelo compatível. Confirmar uma resposta com fonte `openai`.
- Executar os testes e ler o relatório de avaliação online, inclusive as falas geradas.
- Preparar fixtures novas pelo reset explícito documentado no README. Esse reset apaga apenas os dados fictícios da demo.
- Subir os serviços, conferir saúde e abrir http://localhost:8000.
- Ter o repositório GitHub acessível, com histórico de commits; enviar o link na hora da apresentação conforme o enunciado.

## Demo ao vivo: 10 minutos

1. Mostrar que os dois containers estão saudáveis e que a interface identifica o modo OpenAI.
2. Fernanda: selecionar Cashback, analisar, mostrar compras internacionais e o Global Cashback.
3. Ricardo: selecionar Milhas, analisar, mostrar passagens e hospedagem e o Viajante Milhas.
4. Beatriz: selecionar Não pagar anuidade, analisar e mostrar o Essencial. Alterar a preferência para explicar o efeito no ranking.
5. Mostrar retorno estimado, anuidade, benefício líquido, filtro mensal e paginação do histórico; conferir a fonte `openai` da explicação.
6. Abrir Contestação e Protocolos. Se houver tempo, preparar uma compra, confirmar e mostrar o registro persistido.

## Perguntas: 20 minutos

Usar `qa.md`. Distinguir o que foi medido, o que é propriedade do código/banco, o que depende do modelo e o que é uma limitação assumida.

## Contingência

Se OpenAI estiver indisponível, mostrar o aviso de fallback e continuar o fluxo determinístico. Se necessário, alterar para offline e recriar `app`. Isso permite explicar a solução, mas não substitui uma demonstração real de uso de LLM exigida pelo case. Evitar expor `.env`, cabeçalhos de autorização ou saída de `docker compose config` durante o compartilhamento de tela.
