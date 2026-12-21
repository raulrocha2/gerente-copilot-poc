# Perguntas para discussão

**Por que MCP?** Padroniza descoberta, contratos e chamadas das capacidades de domínio. A implementação usa SDKs oficiais em Go e Python e valida interoperabilidade no E2E. REST seria suficiente para uma integração convencional, mas MCP é obrigatório no case.

**O agente precisa decidir tudo com LLM?** Não. O enunciado pede fluxos determinísticos. Aqui, código controla consultas, regras, estados e escrita. A LLM resume e sugere linguagem, sob revisão humana.

**Por que OpenAI?** É a escolha do autor e é permitida pelo enunciado. O adaptador usa Responses API e saída estruturada. O modelo fica configurável; qualidade e custo precisam ser medidos no modelo realmente usado.

**Uma saída estruturada impede alucinação?** Não. Ela restringe formato. O código verifica referências e rejeita algumas afirmações inseguras, mas não prova fidelidade semântica. Valores e decisões são exibidos pelo código, e a fala é uma sugestão revisável.

**Prompt injection consegue abrir um caso?** Texto não recebe essa capacidade. A LLM não tem tools; a escrita depende do backend e de aprovação específica, validada pelo Go. Isso protege ações, mas não prova que toda fala gerada será segura. Há um caso adversarial elegível para evitar confundir bloqueio por regra com defesa do texto.

**Como funciona confirmação?** Após revisar os dados, a sessão da aplicação confirma a proposta. Um canal interno com credencial distinta gera uma aprovação vinculada ao conteúdo, à sessão e à operação. O servidor Go exige essa aprovação e revalida a elegibilidade.

**E clique duplo ou resposta perdida?** A aplicação serializa confirmações da mesma proposta. O banco guarda o resultado idempotente: retry exato retorna o mesmo protocolo. Chave reaproveitada com conteúdo diferente é conflito; índice único impede duas contestações ativas.

**O que acontece após reinício?** O banco preserva casos e idempotência. A aplicação perde sessões, conversas, propostas pendentes e o histórico local de observabilidade; o gerente recarrega e prepara novamente. Protocolo já gravado continua consultável em uma nova sessão.

**Qual é a latência?** A aba Observabilidade mostra a duração de cada execução e das chamadas MCP e OpenAI enquanto a aplicação está no ar. Consulte o relatório de validação para os ensaios anteriores, com quantidade de amostras e modo usado. Os números offline não incluem chamada real OpenAI e não representam carga de produção.

**O painel é um trace distribuído?** Não. Ele mede as chamadas a partir do Python e correlaciona os logs do Go pelo ID da execução. Não mostra etapas internas do Go nem guarda conteúdo das perguntas e respostas. O histórico tem limite de 500 execuções e desaparece ao reiniciar a aplicação.

**É seguro para dados reais?** O escopo usa apenas dados fictícios e não implementa identidade corporativa nem autorização por carteira. Não foi projetado como produto de produção ou avaliado para uso com dados bancários reais.

**Por que SQLite?** A POC tem uma instância e baixa concorrência. Transações e restrições resolvem persistência e duplicação com pouco custo operacional. A evolução para múltiplas instâncias exige revisar o banco e a estratégia de concorrência.

**Como testar?** Go com `-race`, Python isolado de rede externa, E2E em projeto Compose descartável, dataset de 18 cenários e avaliação OpenAI opt-in. A revisão humana deve avaliar clareza, fidelidade e promessas indevidas.

**O que ficou de fora?** Integrações reais, estorno, decisão de fraude, RAG, múltiplos agentes, filas, Kubernetes, identidade corporativa e observabilidade de produção. O escopo concentra-se em um atendimento completo demonstrável.
