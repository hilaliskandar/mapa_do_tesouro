# Plano de trabalho — produção, calendário de atualizações e UX

**Referência:** 30/11/2026  
**Base de situação:** inventários e evidências consolidados até 27/11/2026  
**Escopo:** plataforma Finanças Municipais SP e trilhas publicáveis já reunidas no repositório  
**Princípio de execução:** preservar a produção funcional e avançar por cortes pequenos, verificáveis e reversíveis. Este plano não propõe reconstruir a plataforma nem reabrir pesquisas cuja aquisição já está persistida e auditada.

## Resumo executivo

| Frente | Ponto de partida | Resultado pretendido | Dependência principal |
|---|---|---|---|
| 1. Atualizar a plataforma publicada | Produção documentada como v0.6.0; branch de integração ainda sem release | Release incremental v0.7.0, com apenas os dados e funções que passarem homologação | Fechar CI e prévia isolada da candidata, corrigir três achados do workflow e validar corte de publicação |
| 2. Implantar o calendário | Catálogo v0.2 com 18 fontes, todas desabilitadas; gerador e ledger operam em dry-run | Agendamento controlado para fontes prontas, com persistência, idempotência, evidência e publicação separada | Classificar fontes por prontidão e provar o ciclo sem efeitos externos antes de habilitar agenda |
| 3. Melhorar UX | Interface estática existente com filtros globais e seções de panorama, séries, comparação, mapa e documentação | Tornar tarefas principais mais claras, especialmente seleção de recorte, interpretação de cobertura e descoberta das novas consultas | Revisar a interface real da produção e da prévia aprovada para priorizar mudanças concretas |

As frentes podem ser preparadas em paralelo, mas a publicação da nova plataforma depende da frente 1; o calendário não deve publicar automaticamente; e a UX deve ser testada sobre a versão funcional atual e sobre o corte candidato, sem redesign amplo por antecipação.

## Estado de referência

- A última produção documentada é a release `v0.6.0`, publicada e homologada em 25/11/2026. A branch `integration/mapa-tesouro-unificado-20261127` reúne incrementos selecionados para `v0.7.0`, ainda em revisão.
- O workflow `.github/workflows/pages-sp645-production.yml` é acionado manualmente (`workflow_dispatch`) e recebe uma release tag existente; há QA local e remoto e rollback documentado. A atualização não exige substituir a arquitetura nem migrar de serviço.
- O corte candidato documentado reúne a base fiscal SP645, agregados Transferegov por município proponente/ano/etapa e a opção de incluir o catálogo territorial validado da RMRP. Não incorporar linhas individuais ou camadas financeiras ainda não homologadas.
- O calendário está descrito em `data/catalogs/source_refresh_calendar.json` (`version 0.2`, `status: dry_run_only`, timezone `America/Sao_Paulo`); as 18 fontes estão `enabled: false`. `pipeline/refresh_calendar.py` planeja tarefas; `pipeline/refresh_ledger.py` registra operações em SQLite local e declara `dispatch_count: 0`. O workflow `source-refresh-calendar-dry-run.yml` simula 2027, sem coletar ou publicar, e hoje só é acionado por `push` de seu próprio arquivo na branch operacional antiga — precisa ser habilitado para a branch de integração, com modo manual de dry-run, antes de servir como gate.
- A interface é HTML/CSS/JavaScript static-first; os requisitos funcionais e contratos existentes estão em `governance/FUNCTIONAL_REQUIREMENTS.md`, `governance/FRONTEND_CANDIDATE_0_1.md` e `app/README.md`.

## Frente 1 — atualizar a plataforma publicada

### Objetivo

Publicar a próxima versão estável somente depois de provar que a integração preserva o produto fiscal existente e acrescenta o corte aprovado de dados novos. A release pode ser pequena: v0.7.0 só deve incluir o que estiver elegível e aprovado nos gates abaixo.

### Escopo candidato

1. Preservar a série FINBRA/DCA 2013–2025, os 72 universos e os controles de conservação da v0.6.0.
2. Incluir os agregados estaduais de Transferegov no grão município proponente × ano × etapa, derivados do snapshot com SHA-256 fixado. Mostrar cobertura e estado da informação; não somar pagamento e desembolso.
3. Incluir o catálogo RMRP de 34 municípios e quatro sub-regiões somente se a revisão da opção de materialização e o QA visual forem aprovados.
4. Manter Siconfi/TCESP 2026, pagamentos individualizados, SIAFEM não homologado e candidatos de obra fora do núcleo da release até que cada fonte satisfaça seu gate específico.

### Sequência e gates

| Ordem | Ação | Evidência para avançar |
|---:|---|---|
| 1 | Fechar revisão da branch e delimitar diff da release | PR com lista explícita de arquivos, dados e funções incluídos; nenhum snapshot rebaixado ou reprocessado sem motivo. |
| 2 | Corrigir os três achados da candidata: validar o alias para impedir `main`; fazer o QA de navegador seguir o alias do dispatch; corrigir a inserção literal `\\n` no HTML | Revisão do código e regressões específicas; workflow de preview não pode apontar para o alias de produção. |
| 3 | Rodar CI e workflow de prévia isolada existente a partir do artefato fiscal aprovado | Build concluído, aliases de prévia isolados, relatório de artefato, QA de dados/API e navegador desktop/mobile. |
| 4 | Examinar o site candidato em tarefas centrais | Seleção de universo/município/ano/indicador, consulta de cobertura, comparação, mapa, documentação e novo agregado Transferegov sem erro ou ambiguidade. |
| 5 | Confirmar integridade do corte | Hash do snapshot de entrada; schema e cobertura municipal; agregados conciliados ao QA de origem; nenhuma coluna ou registro individual vedado na saída pública. |
| 6 | Preparar release formal e executar o workflow de produção | Tag `v0.7.0`, notas de release, manifesto/hashes e versão; execução explícita de `pages-sp645-production.yml`; QA remoto do domínio produtivo e evidência de rollback. |
| 7 | Atualizar estado canônico | README e relatório de integração com URL, tag, commit, run, artefato, hashes, resultado remoto e limites remanescentes. |

### Critério de conclusão

Produção entrega a versão prevista no release, API/JSON respondem com MIME e conteúdo corretos, os 645 municípios e invariantes fiscais permanecem íntegros, os agregados Transferegov são reproduzíveis e claramente identificados, o catálogo RMRP (se incluído) navega corretamente, e há um rollback utilizável. Deploy isolado ou QA local não conta como publicação.

## Frente 2 — implantar o calendário de atualizações

### Objetivo

Transformar o catálogo existente em operação previsível e auditável, habilitando primeiro as fontes que já têm coletor e contrato confiáveis. O agendador deve iniciar consultas e persistência em staging; não deve promover dados diretamente para produção.

### Ondas de prontidão

| Onda | Fontes | Situação no catálogo | Decisão de ativação |
|---|---|---|---|
| A — piloto agendável após generalização | FINBRA/DCA, RREO e RGF | Coletor ativo, mas precisa de scheduler e validação de janela/retificação | Priorizar; começar em dry-run e depois executar aquisição em staging para poucos produtos/períodos. |
| B — atualização validada com cobertura parcial | TCESP receitas/despesas | Refresh RMRP validado; extensão estadual pendente | Completar mapeamento e QA estadual antes de ampliar escopo. |
| C — contrato/coletor incompleto | MSC, SIAFEM, RCL, programas/ações TCESP, TCM-SP e Seade | `collector_pending`, `partial_collector` ou `pending` | Não agendar coleta produtiva até validar endpoint, formato, cobertura e semântica. |
| D — migração de fonte a verificar | Transferegov e ObrasGov | `migration_validation_required` | Confirmar APIs/layouts atuais, paginação, limites e versionamento; só então criar tarefas de refresh. |
| E — fontes auxiliares | População, PIB, RAIS, Novo Caged e dimensões territoriais | Cadência proposta; implementação pendente | Agendar conforme calendário oficial de divulgação e com versão temporal explícita. |

### Implementação por etapa

1. **Congelar e validar catálogo.** Revisar os 18 registros, identificadores, datas de referência, periodicidades, URLs/contratos, dependências e ação prevista (`probe`, `refresh`, histórico). Corrigir regras de calendário e testar as fronteiras de mês/ano e feriados quando aplicável.
2. **Completar o planejador.** Converter datas do catálogo pela timezone `America/Sao_Paulo`; simular um ano e conferir volume, sobreposições, janelas pós-prazo e comportamento de ano novo. O catálogo deve deixar visível o que é sondagem leve e o que baixa dados.
3. **Persistir ledger entre execuções.** O SQLite local existente é adequado ao modelo, mas o runner efêmero não o torna durável. Reutilizar o R2 privado e a serialização dos workflows já existentes para guardar snapshot versionado do ledger e eventos, com hash e leitura de retorno; serializar o dispatcher para evitar dois escritores. Não criar um banco/serviço novo sem necessidade demonstrada.
4. **Executar em dry-run.** Ajustar o workflow existente para rodar na branch de integração e por acionamento manual, sem chamadas externas; comparar o plano gerado com o calendário operacional, confirmar chaves idempotentes, retries, leases, exclusão mútua por fonte e estados terminais. Registrar plano e resumo como artefatos auditáveis.
5. **Fazer piloto manual em staging.** Para um conjunto pequeno da Onda A, disparar sondagem/aquisição manual e verificar `unchanged`, `persisted`, `quarantined` e `failed`; preservar o último snapshot válido quando uma coleta falhar ou vier vazia.
6. **Habilitar um único dispatcher recorrente.** Depois do piloto, ativar workflow na branch padrão que lê o catálogo em horário definido, calcula as tarefas do dia em horário de São Paulo e executa apenas ações elegíveis. Evitar 18 cron jobs independentes. Deixar as fontes não prontas desabilitadas no próprio catálogo.
7. **Manter promoção separada.** A execução automática pode validar e persistir em staging. Build candidato, homologação e release seguem o workflow de produção e exigem gate de publicação próprio.
8. **Operar e revisar.** Expor data de referência, última consulta bem-sucedida, cobertura e próxima janela; monitorar falhas/retries e envelhecimento do dado. Rever cadências por evidência de publicação da fonte, sem baixar tudo em cada rodada.

### Critério de conclusão

O calendário executa sem duplicar operações; o ledger e as evidências sobrevivem à troca de runner; fontes prontas têm aquisição staging verificável; falhas/vazios não apagam última versão válida nem viram zero; a agenda recorrente processa somente tarefas elegíveis; e nenhuma tarefa automática publica um release.

## Frente 3 — melhorar UX

### Objetivo

Reduzir esforço para localizar, comparar e interpretar informações, respeitando a interface static-first já funcional. A primeira entrega deve priorizar hierarquia e estados explicativos; mudança visual ampla só entra se a observação demonstrar necessidade.

### Jornadas a priorizar

1. **Encontrar um município e seu contexto:** escolher universo válido, município e ano, entendendo se o recorte selecionado é SP645, RA, RG, RM/AU ou baseline.
2. **Comparar com cobertura explícita:** selecionar indicador e grupo comparável, ler valores/status e distinguir zero observado de dado ausente, parcial ou não aplicável.
3. **Entender um indicador:** localizar “Como ler”, fórmula, fonte, período, limitações e link da fonte sem perder filtros.
4. **Consultar programas e ações TCESP:** localizar o município pelo nome ou código IBGE e consultar por município ou por um recorte RA, RG, RM/AU.
5. **Consultar os fluxos novos:** acessar Transferegov e dimensão territorial RMRP com rótulos claros de município proponente, ano, etapa e limites de interpretação.

O requisito 4 é **P0 funcional** desta frente. O painel fiscal já possui catálogo e seletor dos universos territoriais; essa estrutura deve ser reaproveitada. A página separada `app/static/tcesp-investimentos.html` solicita apenas o código IBGE em campo de texto e busca diretamente o JSON municipal em `data/api/v2/tcesp/{ano}/municipios/{codigo}.json`. Portanto, a prioridade é ligar a consulta de programas/ações à navegação territorial existente, acrescentando busca por nome, sem criar um segundo catálogo geográfico.

### Entregas incrementais

| Prioridade | Entrega | Critério de aceitação |
|---|---|---|
| P0 | Auditoria rápida da produção e da prévia, em desktop e celular, cobrindo as cinco jornadas acima | Lista curta de problemas observados, classificados por bloqueio, confusão ou refinamento; sem redesign especulativo. |
| P0 funcional | Na consulta de programas/ações TCESP, permitir localizar município por nome e por código IBGE; reaproveitar o seletor existente para escolher SP645, RA, RG, RM ou AU e o recorte pelo nome | O nome é a forma principal de descoberta, código IBGE continua como identificador estável; RA/RG e RM/AU permanecem dimensões distintas e exibem os municípios cobertos pelo recorte selecionado. A busca por nome admite acentos e nomes homônimos com desambiguação pelo código. |
| P1 | Hierarquia de controles e navegação: grupo territorial → recorte → município → ano → indicador; seções mais fáceis de localizar; foco e estado ativo perceptíveis | Usuário chega às consultas principais sem confundir unidades territoriais e sem perder a seleção ao trocar de seção. |
| P1 | Estados de cobertura e linguagem: fonte, referência temporal, ausência/zero, atualização, universo e limites perto do resultado | Nenhum valor aparece sem status e contexto; pagamentos e desembolsos têm rótulos distintos. |
| P1 | Consulta Transferegov integrada à navegação principal e catálogo RMRP com entrada coerente | Links e filtros não sugerem que município proponente seja local da obra ou que desembolso seja investimento liquidado. |
| P2 | Ajustes responsivos e acessibilidade: tabulação/teclado, foco visível, rótulos, contraste, tabelas roláveis, SVGs com descrição | Jornadas completáveis em viewport estreita e sem depender de hover ou cor isolada. |
| P2 | Refinar leitura visual de séries, cobertura e mapas: legendas, unidades, casas decimais, períodos e estados ausentes | Mesmo dado mantém formato e interpretação consistentes entre cartão, tabela, série e mapa. |

### Forma de validar

- Usar o site atualmente publicado como baseline e comparar com a prévia candidata; registrar screenshots e roteiro por jornada.
- Para programas/ações, testar consulta por nome e por IBGE7, cada recorte RA/RG/RM/AU, nomes com acentos, homônimos, municípios sem registros e cobertura territorial incompleta.
- Materializar a consulta regional a partir dos dados e do catálogo territorial já aprovados, em artefatos estáticos por exercício/estágio/recorte quando necessário; medir tamanho dos JSONs e chamadas antes de optar por carregar detalhes municipais em sequência. A seleção regional não deve disparar centenas de downloads no navegador.
- Em consultas regionais, agregar valores monetários no território somente com cobertura e estágio identificados. Como a classificação TCESP de programa/ação é municipal, preservar município, código e descrição nas linhas; não somar códigos iguais entre municípios como se fossem uma classificação harmonizada. Eventual ranking consolidado por programa/ação depende de crosswalk e QA próprios.
- Validar desktop e celular, navegação por teclado, links, filtros, estados de carregamento/vazio/erro e consistência entre gráfico/tabela/exportação.
- Conferir com dados de exemplos que cubram observação, zero, ausência, não aplicável, recorte regional e município com lacuna.
- Não adicionar framework ou backend para resolver problemas de apresentação que HTML/CSS/JavaScript existentes conseguem tratar.

### Critério de conclusão

As cinco jornadas principais são concluídas sem perda de contexto; programas/ações são encontráveis por nome ou código e filtráveis por RA/RG/RM/AU; os recortes ficam identificados com sua composição e cobertura; conteúdo e links respondem em desktop e celular; os requisitos funcionais existentes continuam atendidos; e a interface mantém funcionamento offline/estático onde já previsto.

## Ordem consolidada e pontos de decisão

1. **Agora — preparação:** delimitar a release candidata e corrigir os três achados de segurança/QA; auditar o catálogo do calendário; registrar problemas observáveis da UX atual.
2. **Primeiro gate integrado:** executar CI e prévia isolada para o corte público mínimo; a revisão UX da prévia ajuda a decidir os ajustes P0/P1, sem bloquear uma release por refinamentos P2.
3. **Publicação incremental:** promover apenas a release que passar os gates da frente 1; manter a v0.6.0 identificada como versão anterior e rollback.
4. **Piloto do calendário:** validar dry-run e ledger persistente; ativar apenas fontes da Onda A aprovadas, inicialmente sem publicação automática.
5. **Melhoria UX:** aplicar P0/P1 em incrementos pequenos e publicar em versão própria ou no release subsequente, conforme o risco de regressão; P2 segue depois da revisão com usuários.
6. **Expansão operacional:** habilitar outras fontes calendário a calendário, após prova de contrato, coletor, persistência e cobertura.

## Registro de execução

Atualizar esta tabela a cada gate concluído. Não marcar como concluído com base em workflow disparado, resposta HTTP isolada ou upload sem leitura de retorno.

| Frente/gate | Estado inicial em 30/11/2026 | Evidência a registrar |
|---|---|---|
| Release incremental | Planejada; v0.6.0 é a referência de produção; integração v0.7 pendente de gates | PR/tag, commit, run, artefato, hashes, QA de prévia, QA remoto produtivo, URL e rollback. |
| Calendário dry-run | Código existente; catálogo v0.2; 18 fontes desabilitadas | Catálogo validado, simulação anual, plano, resumo e ledger com hash/readback. |
| Calendário piloto | Não habilitado | Fontes/escopo, consulta, snapshot de staging, resultado de idempotência e falhas/vazios. |
| UX P0 | A fazer sobre baseline e candidata; busca nominal e recortes territoriais para programas/ações TCESP definida como prioridade | Roteiro, screenshots, achados classificados, consulta por nome/código e QA de recortes/cobertura. |
| UX P1/P2 | Não priorizado por evidência ainda | Alterações específicas, verificação das cinco jornadas e regressão de acessibilidade/responsividade. |

### Registro desta retomada — 30/11/2026

- **Release/segurança da prévia:** corrigida a validação do alias de deploy, o destino dinâmico do QA de navegador e a quebra de linha literal no materializador territorial RMRP. O deploy de produção permanece sem alteração.
- **Recuperação dos artefatos:** verificado que o workflow integrado apontava para o artefato expirado `40317752109`. Foi atualizado para recuperar o artefato aprovado v0.6.0 do run `45591975254`, disponível até 25/12/2026, e usar alias isolado novo. Os objetos TCESP 2023–2025 existem no R2 privado; manifestos e QAs consultados indicam `pass`, zero divergências internas e 644 municípios. O workflow agora lê os CSVs de R2 por `deployment/download_r2_source.py` e confere cada SHA-256 contra `data/catalogs/tcesp_investimentos_r2_2023_2025.json`.
- **Calendário:** o workflow de dry-run foi habilitado para a branch de integração e acionamento manual com intervalo informado; mantém artefato de plano e não consulta fontes. Simulação anual 2027: 862 source-days, 966 operações planejadas, repetição idempotente acrescentou zero operações e `dispatch_count=0`. Testes locais do planejador (5) e ledger (6) passaram.
- **UX TCESP P0:** a página agora lê o catálogo compartilhado de municípios/universos da API v2, permite nome ou IBGE7 e mantém a consulta individual, acrescentando RA, RG, RM e AU. Cada linha regional conserva código e nome municipal, informa integrantes sem cobertura e não soma códigos locais entre cidades. O exportador e a prévia isolada passaram a exigir QA dos pacotes territoriais e medir tamanho; limite configurado em 25 MB por universo/ano.
- **Validação local do exportador e staging:** base sintética compatível com o schema real, 644 municípios × 3 exercícios, gerou 1.932 fichas e 12 pacotes territoriais RA/RG/RM/AU; o maior pacote teve 39.748 bytes, e a exclusão nominal da capital foi preservada. O overlay substituiu apenas o namespace e a interface TCESP aprovados, atualizou o rótulo para prévia e preservou o hash do manifesto fiscal. QA de exportação e do site passou; a prova não substitui a geração com os CSVs reais.
- **Validação ainda pendente:** a base SQLite e o artefato do site não estão baixados neste checkout; o workflow agora contém a recuperação dos originais aprovados do R2 e do artefato v0.6.0. `pytest` não está instalado. Passaram `node --check`, `py_compile`, parse dos workflows YAML, 11 testes de calendário/ledger, 4 verificações de contrato do workflow e 6 testes de staging executados no runner local, além do smoke integrado sintético de exportação/overlay e `git diff --check`. O QA Chromium foi tentado, mas o executável do navegador está ausente (o wrapper do sistema aponta para um caminho inexistente).
- **Integração com PR:** a branch deste checkout (`cc1434f`) e o head remoto do PR #235 (`e64a815`) partiram da mesma base (`e7f012e`), mas divergiram. A consulta de 30/11 confirmou o PR aberto em rascunho, com 38 arquivos e sem status checks no head remoto. Não foi feito push para não substituir o recorte isolado do PR por uma linha local 79 commits à frente. O `gh` local não está autenticado; o workflow remoto ainda não foi executado.
- **Estado de publicação:** nenhuma nova prévia foi implantada nem release promovida. A produção continua identificada como v0.6.0 até completar a construção com os artefatos validados, QA de dados/navegador e fluxo formal de release.

## Documentos-base

- [Frentes e integração](WORKSTREAMS_AND_INTEGRATION_2026_11_27.md)
- [Calendário e regras de atualização](CALENDARIO_ATUALIZACAO_FONTES_SP645.md)
- [Catálogo de refresh](../data/catalogs/source_refresh_calendar.json)
- [Arquitetura](ARCHITECTURE.md), [metodologia](METHODOLOGY.md), [modelo de dados](DATA_MODEL.md)
- [Requisitos funcionais](FUNCTIONAL_REQUIREMENTS.md), [frontend candidato](FRONTEND_CANDIDATE_0_1.md) e [contrato da aplicação](../app/README.md)
- [Plano de passivos SP645](PLANO_RECUPERACAO_PASSIVOS_SP645.md)
- [QA de produção v0.6.0](QA_V060_FINBRA_TCESP_2026_11_25.md)
