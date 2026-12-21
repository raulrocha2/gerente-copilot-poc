# Apresentação e demo

## Fluxo principal: conversa e recomendação de cartões

1. A aplicação abre em **Chat**. Selecionar Beatriz e pedir um resumo; em seguida perguntar “E o pedido de troca dela, já foi concluído?”. Mostrar que o resumo é breve, a segunda pergunta usa o contexto da conversa e os fatos atuais vêm do MCP.
2. Abrir **Recomendação**. Explicar que o Go consolida 12 meses de compras liquidadas, distingue país da compra de categoria de viagem e calcula o retorno anual estimado de quatro cartões.
3. Selecionar **Fernanda Lima**. Conferir gasto internacional, gráfico mensal e compras filtradas por categoria. Mostrar **Essencial** como cartão atual, **Global Cashback** como sugestão e o ganho anual estimado.
4. Selecionar **Ricardo Nogueira**. Conferir passagens e hospedagens, inclusive nacionais. Mostrar a troca de **Cotidiano Cashback** para **Viajante Milhas** e o ganho estimado.
5. Selecionar **Beatriz Oliveira**. Mostrar que **Essencial** já é o cartão atual e que a indicação é mantê-lo.
6. Mostrar que a OpenAI explica a indicação de manter ou trocar validada pelos cálculos do Go, com fonte `openai` quando a chamada é aceita. Os valores são calculados pelo Go, e a resposta da IA não define elegibilidade de crédito. O comparativo usa R$ 0,01 por ponto como premissa documentada.
7. Voltar ao **Chat**, trocar para Fernanda e perguntar pelo motivo da troca e por contestações abertas. Retornar a Beatriz para mostrar a memória separada. Depois abrir **Contestação** e **Protocolos** e filtrar por tipo.
8. Abrir **Observabilidade** para mostrar as execuções recentes, os tempos de MCP e OpenAI, erros, fallback e tokens. O painel guarda apenas metadados e limpa ao reiniciar a aplicação.

Os dados e produtos foram gerados para o projeto. A interface foi redigida como atendimento; a apresentação deve esclarecer verbalmente a origem dos dados e que não há integração bancária ou contratação.

## Apresentação preparada: 15–20 minutos

1. Problema e persona (2 min): o gerente precisa comparar benefícios de cartões com o padrão de consumo do cliente.
2. Fluxo (3 min): conversar sobre o cliente, conferir gastos por mês e categoria, comparar cartões e revisar a explicação da IA.
3. Arquitetura (4 min): Python/FastAPI, MCP Streamable HTTP, Go, SQLite e OpenAI. Mostrar as doze tools e a rota interna de aprovação usada na contestação.
4. Garantias e limites (4 min): regras simuladas em Go, confirmação vinculada ao conteúdo, idempotência, proteção de texto no navegador, sem decisão financeira pela LLM; identidade do gerente simulada e revisão semântica ainda necessária.
5. Evidências (3 min): suíte Go com race detector, testes Python, dataset de 18 casos, E2E, persistência e painel local de observabilidade. Usar números de `validation.md`; não apresentar avaliação offline como resultado de OpenAI.
6. Trade-offs e evolução (2 min): SQLite, sessão em memória, SDKs oficiais, rede local e diferenças para produção.

## Preparação antes da sessão

- Configurar `.env` com `LLM_MODE=openai`, chave própria e modelo compatível. Confirmar uma resposta com fonte `openai`.
- Executar os testes e ler o relatório de avaliação online, inclusive as falas geradas.
- Preparar fixtures novas pelo reset explícito documentado no README. Esse reset apaga apenas os dados fictícios da demo.
- Subir os serviços, conferir saúde e abrir http://localhost:8000.
- Ter o repositório GitHub acessível, com histórico de commits; enviar o link na hora da apresentação conforme o enunciado.

## Demo ao vivo: 10 minutos

1. Mostrar que os dois containers estão saudáveis e que a interface identifica o modo OpenAI.
2. Chat: pedir um resumo de Beatriz e fazer uma pergunta de acompanhamento sobre a solicitação de troca.
3. Fernanda: abrir Recomendação, analisar, mostrar compras internacionais e o Global Cashback.
4. Ricardo: analisar passagens e hospedagem e mostrar o Viajante Milhas.
5. Beatriz: analisar e mostrar o Essencial e o retorno líquido sem anuidade.
6. Mostrar retorno estimado, anuidade, benefício líquido, filtro mensal e paginação do histórico; conferir a fonte `openai` da explicação.
7. Abrir Observabilidade e mostrar etapas MCP/OpenAI, duração e tokens. Depois abrir Contestação e Protocolos. Se houver tempo, preparar uma compra, confirmar e mostrar o registro persistido.

## Perguntas: 20 minutos

Usar `qa.md`. Distinguir o que foi medido, o que é propriedade do código/banco, o que depende do modelo e o que é uma limitação assumida.

## Contingência

Se OpenAI estiver indisponível, mostrar o aviso de fallback e continuar o fluxo determinístico. Se necessário, alterar para offline e recriar `app`. Isso permite explicar a solução, mas não substitui uma demonstração real de uso de LLM exigida pelo case. Evitar expor `.env`, cabeçalhos de autorização ou saída de `docker compose config` durante o compartilhamento de tela.
