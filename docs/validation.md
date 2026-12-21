# Validação da implementação

Este documento preserva os resultados de 16/12 e 18/12/2026 como histórico. A seção de 21/12/2026 registra as verificações mais recentes. Os números não são benchmarks de produção.

## Resultados históricos de 16/12/2026

| Validação | Resultado |
| --- | --- |
| Build das imagens Go e Python | Aprovado |
| `go test -race -count=1 ./...` no container | Aprovado; 14 funções de teste, incluindo subcasos de regras e datas |
| `python -m unittest discover -s tests -v` | 18 testes aprovados |
| Descoberta e chamada MCP Python → Go | Aprovado no E2E com os SDKs oficiais |
| Avaliação offline | 18/18 cenários aprovados |
| Confirmação web, CSRF, sessão e bloqueio de escrita direta | Aprovado no E2E |
| Retry da confirmação | Mesmo protocolo; sem duplicação |
| Consulta após reiniciar Python e Go | Aprovada em nova sessão, mesmo protocolo |
| Interface no navegador | Preparação, inelegível, revisão, confirmação e consulta verificados |
| OpenAI real | Pendente de chave e modelo configurados |

Os testes Go cobrem 90/91 dias, data futura, zero/negativo, pendente, estornada, cliente incorreto, aprovação ausente/expirada, alteração de payload, revalidação, concorrência, persistência, validação MCP e autenticação de serviço. Os testes Python cobrem workflow, resposta de escrita perdida, ausência de escrita antes de confirmação, configuração, saída estruturada simulada, recusa/incompletude, erro de autenticação, retry limitado, timeout, CSRF, sessão e limites de entrada.

## Medição offline

Artefato versionado: [evaluation-offline.json](evaluation-offline.json). Os relatórios completos da execução local estão em `output/evaluation-offline.json`, `output/e2e.json` e `output/persistence.json` (diretório ignorado pelo Git).

- Casos avaliados: 18; incluem entradas inválidas e texto adversarial.
- Amostra de preparação concluída: 15 atendimentos, sequenciais, sem carga concorrente.
- Mediana: 26.38 ms; p95 empírico: 45.28 ms.
- Nenhuma chamada OpenAI e nenhum custo de tokens nesta avaliação.
- Casos com injection verificam que preparar o atendimento não abre uma contestação; em offline, não avaliam resistência de um modelo real a instruções adversariais.

O tamanho da amostra é pequeno e inclui inicialização de conexão MCP. Esses números não estabelecem SLO, escala, qualidade linguística ou redução do tempo de trabalho do gerente.

## Evidência visual

A interface foi aberta em `http://localhost:8000`. Foram verificados o botão de confirmação inicialmente desabilitado, a compra antiga bloqueada e a abertura de um caso fictício para Carlos / `tx-2001`, seguida de consulta do protocolo. O cenário principal Mariana / `tx-1002` foi preservado sem escrita na instância da demo. O teste E2E usa um volume próprio e o remove ao finalizar.

## Como reproduzir

```bash
python3 scripts/setup_env.py
docker compose --profile test run --build --rm test-go
docker compose --profile test run --build --rm test-python
./scripts/test_e2e.sh
docker compose up --build -d --wait
```

O script E2E salva o protocolo e comprova sua consulta depois de reiniciar ambos os serviços, antes de remover o ambiente temporário. O banco da instância principal não é apagado.

## Pendências registradas em 16/12/2026 e limites

Configurar OpenAI, escolher o modelo, executar `evaluate.py --live-openai` com fixtures novas e revisar semanticamente as respostas. Medir tokens e calcular custo com a tabela de preços do modelo na data do ensaio. Preparar commits/publicação no GitHub e ensaiar pessoalmente a apresentação.

A validação textual implementada rejeita algumas falhas conhecidas; não prova ausência universal de alucinação. A identidade é simulada, não há autorização por carteira, e sessões/propostas pendentes são locais à memória da aplicação. O uso permanece restrito à POC local com dados fictícios.


## Atualização de 18/12/2026: OpenAI e timeout

Dois fallbacks anteriores registraram `ValueError` após 6,66 s e 5,27 s, com 305 e 243 tokens de saída. Os logs antigos não distinguiam a causa de validação. Na reprodução, a resposta citou campos existentes como `transaction.status` e `eligibility.eligible`, mas o validador aceitava apenas chaves de primeiro nível: `unknown fact reference`. Não houve indicação de esgotamento de quota, limite de tokens ou timeout nesses eventos.

Corrigida a resolução de referências para percorrer somente campos que existem nos fatos. Referências inventadas continuam bloqueadas. O prompt passou para `briefing-v2`; logs agora distinguem falhas de referência, texto numérico, afirmação insegura, resposta incompleta e `max_output_tokens`, sem registrar o conteúdo gerado. Timeout configurado em 60 segundos no ambiente e nos defaults.

Validação: 22 testes Python aprovados. Chamada real após correção: fonte `openai`, modelo `gpt-6.1-terra`, 340 tokens de entrada, 216 de saída e 4.495,6 ms. Nenhuma contestação foi criada. Essa chamada comprova a integração nesse cenário, não substitui avaliação semântica do dataset completo.

## Atualização de 21/12/2026: chat, protocolos e observabilidade

- `docker compose --profile test run --build --rm test-python`: **34 testes aprovados**. O conjunto inclui separação da memória do chat, metadados da observabilidade, limite do histórico e confirmação com execução própria.
- `docker compose --profile test run --rm test-go`: **aprovado com `-race`**. A primeira tentativa não concluiu; a segunda execução passou. Os testes cobrem os protocolos adicionais de contestação, segunda via e troca.
- Com a OpenAI configurada, chat e preparação de contestação foram observados com etapas MCP e OpenAI e tokens disponíveis. Uma recomendação usou fallback após rejeição `unsafe_claim`; o painel registrou duração, tokens e código da rejeição. Isso confirma o diagnóstico do fallback, não a qualidade semântica dessa recomendação.
- O prompt `client-chat-v2` foi testado com um resumo de Beatriz e uma pergunta de acompanhamento sobre a troca de cartão. O resumo ficou em três frases e a segunda resposta indicou que o pedido ainda estava em análise.
- A aba Observabilidade foi conferida no navegador e limpa após reiniciar a aplicação. A aba Chat foi conferida como primeira e selecionada ao carregar a página. Os containers `app` e `mcp` estavam saudáveis.
- O E2E completo e a avaliação online de todos os cenários **não foram repetidos** nesta atualização. O repositório foi publicado no GitHub; a revisão humana do conjunto completo de respostas da OpenAI continua pendente.
