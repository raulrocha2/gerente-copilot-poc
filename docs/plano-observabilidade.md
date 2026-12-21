# Observabilidade das chamadas MCP e OpenAI

Queremos acompanhar uma ação do gerente do início ao fim, identificar onde ela demora ou falha e medir o uso de tokens da OpenAI. A observabilidade será usada na apresentação e no diagnóstico local, com uma tela dentro do front existente.

## Decisões

- O gerente poderá abrir uma aba **Observabilidade** na aplicação local para examinar as execuções. A tela será integrada ao front, inspirada na navegação por traces do Langfuse.
- O objetivo é demonstração e diagnóstico local. Um histórico para operação contínua não faz parte do objetivo atual.
- O detalhe mostrará apenas metadados: fluxo, etapa, ferramenta MCP, duração, resultado, código de erro, modelo e tokens quando disponíveis. Perguntas, prompts, respostas, dados de cliente, credenciais e identificadores de atendimento não serão gravados na telemetria.
- A primeira versão será um **painel local enxuto**. A aplicação manterá as execuções em memória; elas desaparecerão ao reiniciar o processo ou container da aplicação, mas continuarão disponíveis ao recarregar a página. Não serão adicionados Grafana, Tempo, Prometheus ou Jaeger nesta versão.
- Cada execução mostrará a requisição web, as chamadas MCP medidas pelo cliente Python e a chamada OpenAI. O trabalho interno do Go não terá spans próprios nesta versão; o ID da execução permitirá localizar os logs existentes do Go.
- A primeira versão cobrirá **chat, recomendação de cartão e contestação**, para que o painel acompanhe os três fluxos da apresentação.
- O histórico será temporário, até o reinício da aplicação. A implementação deve limitar a quantidade de execuções mantidas para evitar crescimento indefinido da memória.

## Escopo

- Correlacionar a requisição web, as ferramentas MCP chamadas pelo Python e a chamada à OpenAI em uma execução com etapas e duração.
- Medir duração e resultado das chamadas MCP e OpenAI, incluindo erros, rejeições e uso do texto determinístico quando houver fallback.
- Registrar tokens de entrada e saída quando a API OpenAI informar o uso. Uma chamada sem resposta de uso deve aparecer como “indisponível”, não como zero.
- Visualizar latência, erros e tokens por fluxo na aba integrada. A interface mostra uma lista de execuções com filtros e, ao abrir uma delas, a duração total da API e uma linha do tempo das chamadas MCP, OpenAI e aprovação interna quando houver.
- Criar endpoints de leitura para resumo, lista filtrável e detalhe de cada execução. As chamadas desses endpoints e as verificações de saúde não devem gerar novas execuções no painel.
- Limitar a gravação aos metadados definidos acima. Falhas ao registrar telemetria não devem interromper o atendimento.

Um exemplo de detalhe seria: `Chat · 2,4 s · sucesso → perfil MCP 12 ms → ranking MCP 18 ms → OpenAI 2,1 s · 780 tokens de entrada / 145 de saída`.

## Situação anterior à implementação

- O cliente MCP em Python e o servidor Go já registram nome da ferramenta, tempo, erro e um `operation_id` em logs JSON. O Python envia esse ID ao Go pelo cabeçalho `X-Request-ID`.
- As chamadas de recomendação e contestação já registravam tokens quando a OpenAI os devolvia. O chat registrava tempo e erro, mas ainda não capturava os tokens.
- A API web ainda não criava uma execução correlacionada. O Docker Compose já continha a aplicação e o servidor MCP.

## Desenho

Uma ação do gerente criará uma execução com ID próprio. O Python registrará o início e o fim da requisição, cada ida ao MCP e a chamada à OpenAI. O painel lerá esses registros por endpoints da aplicação e mostrará resumo, lista com filtros e detalhe em linha do tempo. O mesmo ID seguirá para o MCP em Go para correlacionar seus logs com a execução exibida.

O histórico ficará em memória, com limite fixo de registros definido na implementação. Ao atingir esse limite, a aplicação descartará primeiro as execuções mais antigas. Tokens não informados pela OpenAI aparecerão como indisponíveis. Uma falha na coleta não impedirá a resposta ao gerente.

Uma recomendação, uma pergunta no chat e a preparação de uma contestação terão cada qual uma execução. A confirmação de abertura da contestação será outra execução, vinculada ao mesmo `operation_id` já usado pelo fluxo; ela pode conter apenas etapas MCP. A interface distinguirá sucesso, erro e resposta determinística de fallback.

## Etapas de implementação e validação

1. **Registrar execuções na aplicação Python.** Criar um coletor em memória com limite de registros, ID opaco, horários, duração, estado e etapas. Integrar a criação e o encerramento às rotas dos três fluxos. Validar execuções concorrentes, descarte das mais antigas e limpeza após reinício do processo.
2. **Medir MCP e OpenAI.** Instrumentar o cliente MCP compartilhado para registrar cada chamada e seu resultado. Instrumentar as três rotas da OpenAI para duração, modelo, erro e tokens informados pela API, incluindo o chat. Associar rejeição e fallback ao estado final sem gravar conteúdo ou argumentos das ferramentas. Validar sucesso, erro de MCP, erro da OpenAI, resposta rejeitada e ausência de `usage`.
3. **Expor os metadados à interface.** Adicionar endpoints de resumo, lista paginada com filtros de fluxo/estado e detalhe da execução. Excluir essas leituras, arquivos estáticos e verificações de saúde da coleta. Verificar que os retornos não incluem perguntas, prompts, respostas, dados de cliente, argumentos MCP, credenciais ou identificadores de atendimento.
4. **Criar a aba Observabilidade.** Mostrar contagem de execuções, tempo por fluxo, erros, tokens conhecidos, lista filtrável e linha do tempo por execução. Exibir tokens ausentes como “indisponível” e indicar fallback. Conferir na interface uma execução de chat, recomendação, preparação e confirmação de contestação.
5. **Validar no Docker Compose.** Subir os serviços existentes, exercitar os três fluxos com OpenAI configurada, provocar erros controlados e comparar tempos e estados da tela com os logs correlacionados pelo ID da execução. Confirmar que reiniciar apenas o container da aplicação esvazia o histórico, sem apagar dados de clientes e protocolos no Go.

## Critério de conclusão

O gerente consegue abrir a aba e identificar, para cada fluxo, onde a execução gastou tempo, se MCP e OpenAI concluíram ou falharam, se houve fallback e quantos tokens a OpenAI informou. O detalhe contém apenas metadados, a coleta não altera a resposta ao gerente e o histórico desaparece após reiniciar a aplicação.

Referência de interface: [modelo de traces do Langfuse](https://langfuse.com/docs/observability/data-model). Isso orienta a forma de navegar entre execução e etapas; não define o produto ou serviço a instalar.

## Estado da implementação

O painel local e a instrumentação foram implementados. O histórico mantém até 500 execuções em memória e é apagado ao reiniciar a aplicação. O chat registra tokens quando a OpenAI informa o uso. A leitura de etapas internas do Go continua pelos logs correlacionados; o painel mede o tempo total de cada chamada MCP a partir do Python.
