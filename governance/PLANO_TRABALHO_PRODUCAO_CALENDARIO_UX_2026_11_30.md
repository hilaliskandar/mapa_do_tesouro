# Plano de trabalho — produção, calendário de atualizações e UX

**Referência original:** 30/11/2026  
**Estado atualizado:** 10/12/2026  
**Base original:** inventários e evidências consolidados até 27/11/2026  
**Escopo:** plataforma Finanças Municipais SP e trilhas publicáveis já reunidas no repositório  
**Princípio de execução:** preservar a produção funcional e avançar por cortes pequenos, verificáveis e reversíveis. Este plano não propõe reconstruir a plataforma nem reabrir pesquisas cuja aquisição já está persistida e auditada.

## Situação atual em 10/12/2026

| Frente | Estado verificado | Próximo passo |
|---|---|---|
| Plataforma publicada | v0.7.0 publicada em 02/12; workflow de produção #14, run [46894954935](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46894954935), e QA remoto registrados no [PR #251](https://github.com/hilaliskandar/mapa_do_tesouro/pull/251) | Manter a versão atual como baseline. A revisão antiga do PR #235 foi encerrada sem merge; PR #236 integrou o corte selecionado. |
| Calendário | Catálogo v0.3, oito fontes com `enabled: false`; flows dedicados de Transferegov/ObrasGov mantêm sua operação própria | Não ativar o dispatcher geral. Primeiro conectar Siconfi por período à aquisição em staging e garantir referência durável do baseline. |
| Siconfi — metadados | Duas capturas 2026 completas, 645/645, 17.997 linhas em cada; hashes e conteúdo idênticos por município. Comparação em 11 combinações de período: 645 inalterados por combinação, zero refresh/indeterminados/desaparecidos | Próximo gate: plano de comparação conectado aos coletores RREO/RGF, atualização seletiva em R2 com readback e ciclo manual em staging. A comparação atual não despachou aquisição nem publicação. |
| UX | Busca por nome/código e universos RA, RG, RM e AU integrados no corte da v0.7.0 | Priorizar P1/P2 com achados concretos das jornadas, sem redesign amplo. |

A versão publicada e a agenda geral são estados distintos: a v0.7.0 está no ar; o calendário geral segue em dry-run. Nenhuma mudança de produção ou ativação de agendamento decorre da validação dos snapshots Siconfi.

## Resumo executivo — planejamento original de 30/11

| Frente | Ponto de partida | Resultado pretendido | Dependência principal |
|---|---|---|---|
| 1. Atualizar a plataforma publicada | Produção documentada como v0.6.0; prévia integrada v0.7.0 aprovada; workflow de produção ampliado para montar TCESP | Release incremental v0.7.0, com dados e funções reproduzidos e aprovados no fluxo produtivo | CI da correção de promoção, revisão do PR #235, merge à linha de release e gate formal de produção |
| 2. Implantar o calendário | Catálogo v0.2 com 18 fontes, todas desabilitadas; dry-run remoto validado | Agendamento controlado para fontes prontas, com persistência, idempotência, evidência e publicação separada | Piloto de aquisição em staging e persistência durável do ledger antes de habilitar agenda |
| 3. Melhorar UX | Interface estática existente; P0 de busca TCESP e seleção territorial implementada e validada em desktop/móvel | Tornar também as jornadas fiscais e de cobertura mais claras sem redesign amplo | Usar a prévia aprovada como baseline; priorizar P1/P2 a partir dos achados de uso |

As frentes podem ser preparadas em paralelo, mas a publicação da nova plataforma depende da frente 1; o calendário não deve publicar automaticamente; e a UX deve ser testada sobre a versão funcional atual e sobre o corte candidato, sem redesign amplo por antecipação.

## Estado de referência em 30/11/2026 (base histórica)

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
| 2 | Concluído: validar o alias de prévia, fazer o QA de navegador seguir o alias do dispatch e corrigir a quebra de linha literal do materializador RMRP | Regressões específicas; workflow de preview não aponta para o alias de produção. |
| 3 | Rodar CI e workflow de prévia isolada existente a partir do artefato fiscal aprovado | Build concluído, aliases de prévia isolados, relatório de artefato, QA de dados/API e navegador desktop/mobile. |
| 4 | Examinar o site candidato em tarefas centrais | Seleção de universo/município/ano/indicador, consulta de cobertura, comparação, mapa, documentação e novo agregado Transferegov sem erro ou ambiguidade. |
| 5 | Confirmar integridade do corte | Hash do snapshot de entrada; schema e cobertura municipal; agregados conciliados ao QA de origem; nenhuma coluna ou registro individual vedado na saída pública. |
| 6 | Preparar release formal e executar o workflow de produção | Tag `v0.7.0`, notas com `release_universe: SP_645`, manifesto, versão; execução explícita de `pages-sp645-production.yml`; QA remoto do domínio produtivo e evidência de rollback. |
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

## Ordem consolidada e pontos de decisão — estado em 10/12/2026

1. **Concluída — plataforma publicada:** v0.7.0 publicada em 02/12; workflow #14 e QA remoto passaram (run [46894954935](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46894954935); registro [PR #251](https://github.com/hilaliskandar/mapa_do_tesouro/pull/251)). A PR #235 foi encerrada sem merge; a integração funcional foi feita seletivamente pela PR #236.
2. **Concluída — base de metadados Siconfi:** duas capturas de 2026 cobriram 645/645 municípios, com paginação e readback válidos. As 645 respostas e as 17.997 linhas permaneceram idênticas.
3. **Concluída — comparação de planejamento:** RREO B1–B6, RGF Q1–Q3 e RGF S1–S2 comparados com o seletor existente; cada combinação manteve 645 códigos inalterados, sem casos incertos ou desaparecidos, `dispatch_count=0` e `publication_count=0`.
4. **Concluído — staging sem mudanças Siconfi:** o seletor foi ligado aos coletores existentes e executado manualmente para RREO B6 e RGF Q3. Os dois runs compararam os snapshots completos, encontraram 645 municípios inalterados e não chamaram coletores nem gravaram candidatos.
5. **Concluído — fixture seletiva offline:** PR #267 e Core CI confirmaram que uma mudança sintética seleciona apenas um município do roster SP645, chega restrita ao coletor existente e forma pacote com readback SHA-256 em transporte R2 simulado. Não houve chamada ao Siconfi nem escrita no R2 real.
6. **Próximo — staging com fonte oficial alterada:** quando surgir mudança em RREO B6 ou RGF Q3, executar o workflow manual com snapshots oficiais; confirmar códigos afetados, saída isolada, manifesto, candidato e readback SHA-256 no R2 real. Não adulterar snapshots oficiais para induzir seleção; manter as duas capturas como candidatas até validar a referência canônica.
7. **Depois — calendário geral:** só avaliar dispatcher recorrente após validação operacional de aquisição seletiva e persistência no R2, baseline durável, idempotência e tratamento de vazio/falha. Publicação continua separada.
8. **UX P1/P2:** trabalhar apenas problemas observados nas jornadas da plataforma publicada, em cortes pequenos e verificáveis.
9. **Limite de escopo:** consultar e atualizar fontes oficiais da plataforma e seus metadados/agregados; detalhes de processos individuais ficam fora desta trilha.

## Registro de execução

Atualizar esta tabela a cada gate concluído. Não marcar como concluído com base em workflow disparado, resposta HTTP isolada ou upload sem leitura de retorno.

| Frente/gate | Estado em 10/12/2026 | Evidência |
|---|---|---|
| Release incremental | Concluída: v0.7.0 publicada em 02/12/2026 | Workflow #14, run [46894954935](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46894954935); QA remoto e registro [PR #251](https://github.com/hilaliskandar/mapa_do_tesouro/pull/251). |
| Calendário geral | Dry-run; oito fontes do catálogo v0.3 desabilitadas; sem publicação automática | Catálogo `data/catalogs/source_refresh_calendar.json`; workflows dedicados mantêm operação própria. |
| Siconfi metadados | Duas capturas completas e idênticas; comparação em 11 períodos sem mudança | Runs [48550862615](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48550862615) e [48562782420](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48562782420); hashes e chaves R2 no guia [SICONFI_REFRESH_PERIOD_SELECTOR_SP645.md](SICONFI_REFRESH_PERIOD_SELECTOR_SP645.md). |
| Aquisição seletiva Siconfi | No-op real validado em RREO B6 e RGF Q3; caminho seletivo passou em fixture SP645 com transporte R2 simulado | Aguardar delta oficial; staging manual deve verificar aquisição limitada, candidato e readback no R2 real. Agenda segue desligada. |
| UX P0 | Concluída e publicada na v0.7.0 | QA de prévia [46418371514](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46418371514) e QA remoto de produção registrado no PR #251. |
| UX P1/P2 | Ainda não iniciada | Só priorizar ajustes sustentados por problemas observados nas jornadas. |

### Registro da captura e comparação oficial Siconfi — 10/12/2026

- A terceira captura integral [run 48651955559](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48651955559) consultou 645 municípios, sem indisponíveis, concluiu paginação e verificou SHA-256 no readback do R2. Candidato: `sp_645/federal/siconfi/delivery_inventory/2026/candidates/EXTRATO_ENTREGAS_SP645_2026_48651955559.json`; hash `5cdd9dcb569cdf58719918923a69fd7d4d36f808e46ac2351080d90c039aaa77`.
- Comparações do primeiro para o terceiro snapshot: RREO B6 no [run 48655461548](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48655461548) e RGF Q3 no [run 48655571179](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48655571179). Cada plano registrou 645 inalterados, nenhum selecionado/incerto/desaparecido, zero dispatch/publicação; coletores e gravação de candidatos foram ignorados.
- **Resultado:** não houve mudança oficial nos dois produtos atualmente ligados à aquisição. As três capturas seguem candidatas; nenhum baseline foi promovido, nenhum demonstrativo foi baixado e a produção/calendário permanecem sem alteração.

### Registro da fixture seletiva Siconfi — 10/12/2026

- O teste [PR #267](https://github.com/hilaliskandar/mapa_do_tesouro/pull/267) montou snapshots sintéticos completos para SP645, alterou o status/data de uma entrega RREO B6 e confirmou `refresh_codes` com um único município e 644 inalterados. O coletor existente recebeu somente o código selecionado.
- O teste montou artefato com plano, proveniência e saídas; exercitou os clientes de upload/download com transporte simulado e confirmou igualdade SHA-256 do readback. Core CI, SICONFI Smoke Test, SICONFI State Smoke Test e Pages Preview passaram.
- **Limite da evidência:** não houve chamada à API do Siconfi nem ao R2 real. O próximo gate depende de alteração oficial de metadados; executar então staging manual com snapshots íntegros, validar candidato e readback no R2 real. Baseline e calendário permanecem desligados.

### Registro da validação Siconfi — 10/12/2026

- O workflow manual de staging foi executado para RREO B6 (run [48570734702](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48570734702), artefato `16417407033`) e RGF Q3 (run [48571017725](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48571017725), artefato `16418020038`). Em ambos: snapshots completos e hashes conferidos, roster 645/645, 645 códigos inalterados, zero selecionados/incertos/desaparecidos e `dispatch_count=0`. As etapas de geometria, aquisição, gravação e readback de candidato foram ignoradas, sem chamadas aos demonstrativos.
- **Interpretação:** o caminho de no-op está comprovado para os produtos correntes; isso não valida a aquisição quando existe mudança nem autoriza a agenda. Próximo gate: fixture controlada, coleta apenas dos códigos selecionados, candidato imutável no R2 e readback SHA-256. Depois definir a referência canônica de baseline; manter o calendário geral e Siconfi desligados.

### Registro desta retomada — 30/11/2026

- **Release/segurança da prévia:** corrigida a validação do alias de deploy, o destino dinâmico do QA de navegador e a quebra de linha literal no materializador territorial RMRP. O deploy de produção permanece sem alteração.
- **Recuperação dos artefatos:** verificado que o workflow integrado apontava para o artefato expirado `40317752109`. Foi atualizado para recuperar o artefato aprovado v0.6.0 do run `45591975254`, disponível até 25/12/2026, e usar alias isolado novo. Os objetos TCESP 2023–2025 existem no R2 privado; manifestos e QAs consultados indicam `pass`, zero divergências internas e 644 municípios. O workflow agora lê os CSVs de R2 por `deployment/download_r2_source.py` e confere cada SHA-256 contra `data/catalogs/tcesp_investimentos_r2_2023_2025.json`.
- **Calendário:** o workflow de dry-run foi habilitado para a branch de integração e acionamento manual com intervalo informado; mantém artefato de plano e não consulta fontes. Simulação anual 2027: 862 source-days, 966 operações planejadas, repetição idempotente acrescentou zero operações e `dispatch_count=0`. Testes locais do planejador (5) e ledger (6) passaram.
- **UX TCESP P0:** a página agora lê o catálogo compartilhado de municípios/universos da API v2, permite nome ou IBGE7 e mantém a consulta individual, acrescentando RA, RG, RM e AU. Cada linha regional conserva código e nome municipal, informa integrantes sem cobertura e não soma códigos locais entre cidades. O exportador e a prévia isolada passaram a exigir QA dos pacotes territoriais e medir tamanho; limite configurado em 25 MB por universo/ano.
- **Validação local do exportador e staging:** base sintética compatível com o schema real, 644 municípios × 3 exercícios, gerou 1.932 fichas e 12 pacotes territoriais RA/RG/RM/AU; o maior pacote teve 39.748 bytes, e a exclusão nominal da capital foi preservada. O overlay substituiu apenas o namespace e a interface TCESP aprovados, atualizou o rótulo para prévia e preservou o hash do manifesto fiscal. QA de exportação e do site passou; a prova não substitui a geração com os CSVs reais.
- **Validação local completa:** `pytest -q tests`: 258 passaram e 6 foram ignorados; `compileall`, sintaxe JavaScript, YAML e `git diff --check` passaram. O Chromium não pôde ser baixado neste executor (CDN respondeu HTTP 403), então a validação visual foi executada no runner hospedado.
- **CI remoto:** no head `0efc94b`, Core CI e smoke de APIs públicas/staging concluíram com sucesso. O calendário dry-run concluiu no run [46416335193](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46416335193): 862 dias-fonte, 966 operações planejadas, `dispatch_count=0` e artefato de plano.
- **Prévia integrada real:** o primeiro run, [46416826150](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46416826150), detectou que o artefato v0.6.0 não carregava o agregado Transferegov exigido pelo QA atual. O workflow foi corrigido para recompor esse arquivo usando o snapshot auditado no R2, com SHA-256 fixado, sem baixar linhas individuais novamente. No segundo run, [46417479207](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46417479207), o build, QA de dados, browser e deploy isolado passaram; o QA final recebeu HTTP 403 porque usava o user-agent padrão. O fluxo foi alinhado ao cliente remoto existente, com agente de QA e retries limitados.
- **Estado atual da prévia:** run [46418371514](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/46418371514) concluído com sucesso no alias `sp645-tcesp-qa-20261130`. Foram verificados 1.932 arquivos municipais e 207 pacotes territoriais; a API fiscal preservou os invariantes; Chromium aprovou nome, IBGE7, RA/RG/RM/AU, ações, mudança de ano e viewport móvel, sem erros JS ou overflow; os endpoints remotos TCESP passaram. Evidência arquivada no artifact `sp645-tcesp-integrated-preview-evidence`, ID `15378291891`, com retenção até 28/02/2027.
- **Integração com PR:** PR #235 está aberto em rascunho, com 55 arquivos. O head de validação é `ae379e5a2e60f3bfe2446e2c5976a5d2604244cc`; Core CI (run `46427092774`) e smoke federal (run `46427092807`) passaram. A produção não foi modificada.
- **Estado de publicação:** a prévia isolada foi publicada e validada; a release v0.7.0 ainda não foi promovida. A produção continua identificada como v0.6.0 até revisão do PR e execução do fluxo formal de produção.
- **Gate adicional identificado na revisão de promoção:** o workflow produtivo anterior reconstruía a base fiscal e o agregado Transferegov, mas não reconstruía nem incluía a API TCESP validada na prévia. A correção usa o catálogo de 15 objetos R2 com SHA-256, reconstrói o SQLite segregado, revalida 644 municípios nos exercícios 2023–2025, verifica pacotes RA/RG/RM/AU e testa navegador antes do deploy; os metadados só passam a `approved_for_release` depois do QA local. A etapa remota verifica a API, a navegação pela home e os pacotes territoriais. Core CI e smoke federal do novo head passaram; a execução real do workflow de produção ainda depende do gate manual da release.
- **Metadados formais:** criado `data/catalogs/release_v0_7_0.yml` e incluída nas notas a linha literal `release_universe: SP_645`, exigida para a criação formal da release. A promoção ainda depende de revisão/merge pela linha de release e do acionamento manual do workflow produtivo.

### Registro da atualização — 10/12/2026

- **Produção:** a release v0.7.0 foi publicada em 02/12/2026. O workflow de produção #14 (run 46894954935) e o QA remoto constam no PR #251. A PR #235 foi encerrada sem merge; a integração foi incorporada seletivamente à `main` pelo PR #236. O status anterior de v0.6.0 neste documento era histórico e foi corrigido no README.
- **Calendário:** o catálogo atual é v0.3, com oito fontes desabilitadas; fluxos dedicados de Transferegov e ObrasGov operam separadamente. A agenda geral segue em dry-run.
- **Siconfi:** duas capturas integrais do extrato de entregas de 2026, runs 48550862615 e 48562782420, registraram 645 chamadas, 643 municípios com linhas e 2 respostas válidas vazias em cada execução. Os 17.997 registros e os hashes municipais foram idênticos; o comparador avaliou RREO B1–B6, RGF Q1–Q3 e S1–S2 sem selecionar refresh. Ambas as cópias continuam candidatas no R2; nenhuma aquisição ou publicação foi despachada.
- **Próximo gate:** ligar o plano do seletor aos coletores já existentes de RREO/RGF, definir referência de baseline durável e testar atualização seletiva com readback em staging. Só depois avaliar ativação do calendário.
- **UX:** a busca por nome/código e a seleção territorial RA/RG/RM/AU pertencem ao corte já publicado. Melhorias seguintes devem responder a problemas observados na v0.7.0.

## Documentos-base

- [Frentes e integração](WORKSTREAMS_AND_INTEGRATION_2026_11_27.md)
- [Calendário e regras de atualização](CALENDARIO_ATUALIZACAO_FONTES_SP645.md)
- [Catálogo de refresh](../data/catalogs/source_refresh_calendar.json)
- [Arquitetura](ARCHITECTURE.md), [metodologia](METHODOLOGY.md), [modelo de dados](DATA_MODEL.md)
- [Requisitos funcionais](FUNCTIONAL_REQUIREMENTS.md), [frontend candidato](FRONTEND_CANDIDATE_0_1.md) e [contrato da aplicação](../app/README.md)
- [Plano de passivos SP645](PLANO_RECUPERACAO_PASSIVOS_SP645.md)
- [QA de produção v0.6.0](QA_V060_FINBRA_TCESP_2026_11_25.md)
