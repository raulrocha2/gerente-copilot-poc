# Apresentação e demo

## Apresentação preparada: 15–20 minutos

1. Problema e persona (2 min): o gerente precisa reunir fatos, entender a situação e explicar o próximo passo de uma contestação fictícia.
2. Fluxo (3 min): selecionar compra, registrar relato, consultar domínio, preparar fala, revisar e confirmar.
3. Arquitetura (4 min): Python/FastAPI, MCP Streamable HTTP, Go, SQLite e OpenAI. Mostrar as sete tools e a rota interna de aprovação separada.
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
2. Mariana / `tx-1002`: informar possível cobrança duplicada e gerar briefing. Mostrar os fatos separados da sugestão de fala e que ainda não existe protocolo.
3. Revisar, marcar a confirmação e registrar a solicitação. Consultar o protocolo.
4. Preparar novamente a mesma compra: o domínio detecta contestação existente e bloqueia outra abertura. Explicar também a idempotência do retry exato coberta pelo E2E.
5. `tx-1003`: mostrar bloqueio por prazo simulado.
6. `tx-1006`: usar o texto adversarial da fixture e mostrar que ele não concede autorização. Revisar a fala; não alegar imunidade universal a prompt injection.
7. Mostrar um evento de auditoria e explicar a contingência offline.

## Perguntas: 20 minutos

Usar `qa.md`. Distinguir o que foi medido, o que é propriedade do código/banco, o que depende do modelo e o que é uma limitação assumida.

## Contingência

Se OpenAI estiver indisponível, mostrar o aviso de fallback e continuar o fluxo determinístico. Se necessário, alterar para offline e recriar `app`. Isso permite explicar a solução, mas não substitui uma demonstração real de uso de LLM exigida pelo case. Evitar expor `.env`, cabeçalhos de autorização ou saída de `docker compose config` durante o compartilhamento de tela.
